from datetime import UTC, datetime
from uuid import UUID

from anyio import to_thread
from fastapi import APIRouter, BackgroundTasks, Request, Response
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert

from app.api.rooms import Database, actor_session, services
from app.contracts import models as wire
from app.db import models as dbm
from app.domain.errors import DomainError
from app.domain.rooms import milliseconds
from app.services.history import recent_history, record_history
from app.services.passwords import DUMMY_HASH, hash_password, verify_password
from app.services.runtime import Runtime

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def profile(user: dbm.User) -> wire.AccountProfile:
    return wire.AccountProfile(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        initials="".join(word[0] for word in user.display_name.split()[:2]).upper()[:2],
    )


def stop_sockets(request: Request, sessions: dict[UUID, str | None]) -> None:
    runtime: Runtime | None = getattr(request.app.state, "runtime", None)
    if runtime is None:
        return
    for connection in tuple(runtime.manager.connections.values()):
        if connection.session_id in sessions and sessions[connection.session_id] in {
            None,
            connection.session_token_hash,
        }:
            connection.stop(1012)


async def limit_auth(request: Request, operation: str, email: str, limit: int) -> None:
    _, _, _, limiter = services(request)
    ip = request.client.host if request.client else "unknown"
    await limiter.check(f"auth:{operation}:ip", ip, limit * 2)
    await limiter.check(f"auth:{operation}:email", email, limit)


async def bind(
    request: Request,
    response: Response,
    tasks: BackgroundTasks,
    db: Database,
    session: dbm.Session,
    user: dbm.User,
) -> wire.AuthResult:
    _, security, rooms, _ = services(request)
    room_ids = (
        await db.scalars(
            select(dbm.Participant.room_id)
            .join(dbm.Room, dbm.Room.id == dbm.Participant.room_id)
            .where(
                dbm.Participant.session_id == session.id,
                dbm.Room.status == "active",
                dbm.Room.expires_at > datetime.now(UTC),
            )
            .order_by(dbm.Participant.room_id)
            .with_for_update(of=dbm.Room)
        )
    ).all()
    session.user_id = user.id
    old_token_hash = session.token_hash
    cookie = security.rotate_session(session)
    for room_id in room_ids:
        participant = await rooms.membership(db, room_id, session)
        assert participant is not None
        participant.user_id = user.id
        if participant.left_at is not None:
            continue
        room = await rooms.room(db, room_id)
        participant.display_name = user.display_name
        room.presence_seq += 1
        await rooms.emit_snapshot(db, room)
        state = await db.get(dbm.PlaybackState, room_id)
        if state and state.status == "playing" and state.track_id and rooms.presence:
            connection_state, _ = rooms.presence(participant.id, participant.connection_generation)
            if connection_state == "online":
                await record_history(db, state.track_id, {user.id})
    await db.execute(
        update(dbm.Admission)
        .where(dbm.Admission.session_id == session.id)
        .values(display_name=user.display_name)
    )
    security.set_cookie(response, session, cookie)
    tasks.add_task(stop_sockets, request, {session.id: old_token_hash})
    return wire.AuthResult(user=profile(user), csrf_token=security.csrf(cookie))


@router.get("/me", response_model=wire.AuthState)
async def me(request: Request, db: Database) -> wire.AuthState:
    try:
        session = await actor_session(request, db)
    except DomainError as error:
        if error.code == "SESSION_EXPIRED":
            return wire.AuthState(user=None)
        raise
    user = await db.get(dbm.User, session.user_id) if session.user_id else None
    return wire.AuthState(user=profile(user) if user else None)


@router.post("/register", status_code=201, response_model=wire.AuthResult)
async def register(
    payload: wire.SignUp, request: Request, response: Response, tasks: BackgroundTasks, db: Database
) -> wire.AuthResult:
    session = await actor_session(request, db, mutation=True)
    if session.user_id is not None:
        raise DomainError("ALREADY_SIGNED_IN", "Сначала выйдите из аккаунта", 409)
    email = payload.email.casefold()
    await limit_auth(request, "register", email, 3)
    encoded = await to_thread.run_sync(
        hash_password, payload.password.get_secret_value(), limiter=request.app.state.password_jobs
    )
    user = await db.scalar(
        insert(dbm.User)
        .values(email=email, password_hash=encoded, display_name=payload.display_name)
        .on_conflict_do_nothing(index_elements=[dbm.User.email])
        .returning(dbm.User)
    )
    if user is None:
        raise DomainError("EMAIL_IN_USE", "Для этого адреса уже есть аккаунт", 409)
    return await bind(request, response, tasks, db, session, user)


@router.post("/login", response_model=wire.AuthResult)
async def login(
    payload: wire.SignIn, request: Request, response: Response, tasks: BackgroundTasks, db: Database
) -> wire.AuthResult:
    session = await actor_session(request, db, mutation=True)
    email = payload.email.casefold()
    await limit_auth(request, "login", email, 5)
    user = await db.scalar(select(dbm.User).where(dbm.User.email == email))
    valid = await to_thread.run_sync(
        verify_password,
        payload.password.get_secret_value(),
        user.password_hash if user else DUMMY_HASH,
        limiter=request.app.state.password_jobs,
    )
    if user is None or not valid:
        raise DomainError("INVALID_CREDENTIALS", "Неверный email или пароль", 401)
    if session.user_id not in {None, user.id}:
        raise DomainError("ALREADY_SIGNED_IN", "Сначала выйдите из аккаунта", 409)
    return await bind(request, response, tasks, db, session, user)


@router.post("/logout", status_code=204)
async def logout(
    request: Request, response: Response, tasks: BackgroundTasks, db: Database
) -> None:
    session = await actor_session(request, db, mutation=True)
    _, security, _, _ = services(request)
    session.expires_at = datetime.now(UTC)
    response.delete_cookie(security.settings.session_cookie, secure=security.settings.cookie_secure)
    tasks.add_task(stop_sockets, request, {session.id: None})


@router.get("/history", response_model=wire.AccountHistory)
async def history(request: Request, db: Database) -> wire.AccountHistory:
    session = await actor_session(request, db)
    if session.user_id is None:
        raise DomainError("ACCOUNT_REQUIRED", "Войдите, чтобы увидеть историю", 403)
    return wire.AccountHistory(
        items=[
            wire.ListeningEntry(
                track_id=item.track_id,
                title=item.title,
                artist=item.artist,
                played_at=milliseconds(item.played_at),
            )
            for item in await recent_history(db, session.user_id, 100)
        ]
    )


@router.delete("/me", status_code=204)
async def delete_account(
    payload: wire.AccountPassword,
    request: Request,
    response: Response,
    tasks: BackgroundTasks,
    db: Database,
) -> None:
    session = await actor_session(request, db, mutation=True, lock=False)
    _, security, _, _ = services(request)
    user = (
        await db.get(dbm.User, session.user_id, with_for_update=True) if session.user_id else None
    )
    if user is None:
        raise DomainError("ACCOUNT_REQUIRED", "Войдите, чтобы удалить аккаунт", 403)
    await limit_auth(request, "delete", user.email, 5)
    valid = await to_thread.run_sync(
        verify_password,
        payload.password.get_secret_value(),
        user.password_hash,
        limiter=request.app.state.password_jobs,
    )
    if not valid:
        raise DomainError("INVALID_CREDENTIALS", "Неверный email или пароль", 401)
    await db.execute(
        update(dbm.AnalyticsEvent).where(dbm.AnalyticsEvent.user_id == user.id).values(user_id=None)
    )
    session_ids = (
        await db.scalars(
            update(dbm.Session)
            .where(dbm.Session.user_id == user.id)
            .values(expires_at=datetime.now(UTC))
            .returning(dbm.Session.id)
        )
    ).all()
    await db.execute(
        delete(dbm.Track).where(dbm.Track.user_id == user.id, dbm.Track.scope == "library")
    )
    await db.delete(user)
    response.delete_cookie(security.settings.session_cookie, secure=security.settings.cookie_secure)
    tasks.add_task(stop_sockets, request, dict.fromkeys(session_ids))
