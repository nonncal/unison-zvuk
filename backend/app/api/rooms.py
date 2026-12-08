from collections.abc import AsyncIterator
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts import models as wire
from app.db import models as dbm
from app.db.models import Session
from app.domain.errors import DomainError
from app.domain.rooms import Rooms
from app.resources import Resources
from app.services.analytics import INAPP_FAMILIES, Analytics, user_agent_family
from app.services.rate_limit import RateLimiter
from app.services.runtime import Runtime
from app.services.security import Security

router = APIRouter(prefix="/api/v1")


def services(request: Request) -> tuple[Resources, Security, Rooms, RateLimiter]:
    resources: Resources = request.app.state.resources
    security = Security(request.app.state.settings)
    runtime: Runtime | None = getattr(request.app.state, "runtime", None)
    if runtime is not None and not runtime.ready:
        raise DomainError("UNAVAILABLE", "Сервис комнат временно недоступен", 503)
    return (
        resources,
        security,
        runtime.rooms if runtime is not None else Rooms(security.settings, security),
        RateLimiter(resources.redis, security),
    )


def analytics(request: Request) -> Analytics:
    """One background writer per app: handlers never wait for an analytics insert."""
    state = request.app.state
    instance: Analytics | None = getattr(state, "analytics", None)
    if instance is None:
        resources: Resources = state.resources
        instance = Analytics(resources.sessions, state.settings, background=True)
        state.analytics = instance
    return instance


async def join_failed(request: Request, room_id: UUID, error: DomainError) -> None:
    if error.code == "RATE_LIMITED":  # the limiter must keep capping database writes
        return
    await analytics(request).record("join_failed", room_id, props={"code": error.code})


async def join_succeeded(
    request: Request,
    db: AsyncSession,
    session: Session,
    room_id: UUID,
    membership: wire.JoinRoomResult,
) -> None:
    status = await db.scalar(
        select(dbm.Admission.status).where(
            dbm.Admission.room_id == room_id, dbm.Admission.session_id == session.id
        )
    )
    await analytics(request).record(
        "join_success",
        room_id,
        participant_id=membership.participant_id,
        user_id=session.user_id,
        props={"waited_in_lobby": status == "admitted"},
        title=membership.snapshot.room.title,
        dedupe_key=f"join_success:{room_id}:{membership.participant_id}",
    )


async def transaction(request: Request) -> AsyncIterator[AsyncSession]:
    resources: Resources = request.app.state.resources
    async with resources.sessions.begin() as db:
        yield db


Database = Annotated[AsyncSession, Depends(transaction, scope="function")]


async def actor_session(
    request: Request, db: AsyncSession, mutation: bool = False, *, lock: bool | None = None
) -> Session:
    _, security, _, _ = services(request)
    if mutation:
        security.check_origin(request.headers.get("origin"))
    session = await security.session(
        db,
        request.cookies.get(security.settings.session_cookie),
        lock=mutation if lock is None else lock,
    )
    if mutation:
        security.check_csrf(session, request.headers.get("x-csrf-token"))
    return session


async def limit_request(request: Request, operation: str, session: Session | None = None) -> None:
    _, security, _, limiter = services(request)
    limit = {
        "create": security.settings.create_per_minute,
        "join": security.settings.join_per_minute,
        "preview": security.settings.join_per_minute,
        "bootstrap": security.settings.bootstrap_per_minute,
        "upload": security.settings.upload_per_minute,
        "song-search": security.settings.song_search_per_minute,
    }[operation]
    ip = request.client.host if request.client else "unknown"
    await limiter.check(operation + ":ip", ip, limit)
    if session is not None:
        await limiter.check(operation + ":session", str(session.id), limit)


@router.get("/bootstrap", response_model=wire.Bootstrap)
async def bootstrap(request: Request, response: Response, db: Database) -> wire.Bootstrap:
    _, security, _, _ = services(request)
    if request.headers.get("origin") is not None:
        security.check_origin(request.headers["origin"])
    await limit_request(request, "bootstrap")
    cookie = request.cookies.get(security.settings.session_cookie)
    try:
        session = await security.session(db, cookie)
    except DomainError as error:
        if error.code != "SESSION_EXPIRED":
            raise
        session, cookie = await security.new_session(db)
    assert cookie is not None
    security.set_cookie(response, session, cookie)
    return wire.Bootstrap(
        csrf_token=security.csrf(cookie),
        limits={
            "capacity": 2,
            "maxUploadBytes": security.settings.upload_max_bytes,
            "maxDurationMs": security.settings.audio_max_duration_ms,
            "maxRoomFiles": security.settings.room_max_files,
            "maxRoomSourceBytes": security.settings.room_max_source_bytes,
            "maxPendingUploads": security.settings.room_max_pending_uploads,
        },
    )


@router.post("/rooms", status_code=201, response_model=wire.CreateRoomResult)
async def create_room(
    request: Request,
    db: Database,
    payload: wire.CreateRoom,
    idempotency_key: Annotated[UUID, Header()],
) -> wire.CreateRoomResult:
    session = await actor_session(request, db, mutation=True)
    await limit_request(request, "create", session)
    _, _, rooms, _ = services(request)
    result = await rooms.create(db, session, idempotency_key, payload)
    await analytics(request).record(
        "room_created",
        result.room_id,
        participant_id=result.participant_id,
        user_id=session.user_id,
        title=payload.title,
        dedupe_key=f"room_created:{result.room_id}",
    )
    return result


@router.post("/invites/preview", response_model=wire.PreviewResult)
async def preview(
    request: Request, db: Database, payload: wire.PreviewInvite
) -> wire.PreviewResult:
    session = await actor_session(request, db, mutation=True)
    await limit_request(request, "preview", session)
    _, _, rooms, _ = services(request)
    result = await rooms.preview(db, payload.invite_token)
    member = await db.scalar(
        select(dbm.Participant.id).where(
            dbm.Participant.room_id == result.room_id, dbm.Participant.session_id == session.id
        )
    )
    if member is None:  # the host or an admitted guest re-opening the link is not a new visitor
        family = user_agent_family(request.headers.get("user-agent"))
        await analytics(request).record(
            "invite_opened",
            result.room_id,
            user_id=session.user_id,
            props={"ua_family": family, "is_inapp": family in INAPP_FAMILIES},
            title=result.title,
            # Once per browser session and room: reloads and StrictMode double mounts don't count.
            dedupe_key=f"invite_opened:{result.room_id}:{session.id}",
        )
    return result


@router.post("/rooms/{room_id}/join", response_model=wire.JoinRoomResult)
async def join(
    request: Request, db: Database, room_id: UUID, payload: wire.JoinRoom
) -> wire.JoinRoomResult:
    session = await actor_session(request, db, mutation=True)
    try:
        await limit_request(request, "join", session)
        _, _, rooms, _ = services(request)
        result = await rooms.join(db, session, room_id, payload)
    except DomainError as error:
        await join_failed(request, room_id, error)
        raise
    await join_succeeded(request, db, session, room_id, result)
    return result


@router.get("/rooms/{room_id}", response_model=wire.Snapshot)
async def snapshot(request: Request, db: Database, room_id: UUID) -> wire.Snapshot:
    session = await actor_session(request, db)
    _, _, rooms, _ = services(request)
    room = await rooms.room(db, room_id)
    await rooms.member(db, room, session.id)
    rooms.active(room)
    return await rooms.snapshot(db, room)


@router.get("/rooms/{room_id}/invite", response_model=wire.InviteResult)
async def invitation(request: Request, db: Database, room_id: UUID) -> wire.InviteResult:
    from app.domain.rooms import milliseconds

    session = await actor_session(request, db)
    _, _, rooms, _ = services(request)
    room = await rooms.room(db, room_id)
    await rooms.member(db, room, session.id, host=True)
    rooms.active(room)
    return wire.InviteResult(
        invite_url=rooms.invite_url(room), expires_at=milliseconds(room.expires_at)
    )


@router.post("/rooms/{room_id}/leave", status_code=204, response_class=Response)
async def leave(
    request: Request, db: Database, room_id: UUID, payload: wire.EmptyPayload
) -> Response:
    session = await actor_session(request, db, mutation=True)
    _, _, rooms, _ = services(request)
    room = await rooms.room(db, room_id)
    actor = await rooms.member(db, room, session.id)
    rooms.active(room)
    await rooms.leave(db, room, actor)
    return Response(status_code=204)


@router.post("/rooms/{room_id}/close", response_model=wire.Snapshot)
async def close(
    request: Request, db: Database, room_id: UUID, payload: wire.CloseRoom
) -> wire.Snapshot:
    session = await actor_session(request, db, mutation=True)
    _, _, rooms, _ = services(request)
    room = await rooms.room(db, room_id)
    await rooms.member(db, room, session.id, host=True)
    snapshot = await rooms.close(db, room, payload.expected_playback_revision)
    await analytics(request).record(
        "room_closed",
        room_id,
        props={"reason": "host"},
        title=room.title,
        dedupe_key=f"room_closed:{room_id}",
    )
    return snapshot


@router.post("/rooms/{room_id}/events", status_code=204, response_class=Response)
async def client_event(
    request: Request, db: Database, room_id: UUID, payload: wire.ClientEvent
) -> Response:
    session = await actor_session(request, db, mutation=True)
    _, security, rooms, limiter = services(request)
    await limiter.check("events:session", str(session.id), security.settings.events_per_minute)
    room = await rooms.room(db, room_id, lock=False)
    actor = await rooms.member(db, room, session.id)
    props = payload.props.model_dump(mode="json")
    key = None
    if payload.name == "playback_started":
        key = f"playback_started:{actor.id}:{props['track_id']}:{props['revision']}"
    await analytics(request).record(
        payload.name,
        room_id,
        participant_id=actor.id,
        user_id=session.user_id,
        props=props,
        title=room.title,
        dedupe_key=key,
    )
    return Response(status_code=204)


def error_body(request: Request, error: DomainError) -> dict[str, Any]:
    body: dict[str, Any] = {
        "code": error.code,
        "message": error.message,
        "requestId": request.state.request_id,
    }
    if error.details is not None:
        body["details"] = error.details
    return {"error": body}
