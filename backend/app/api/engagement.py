"""Room chat and track ratings."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Request, Response
from sqlalchemy import case, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.media import media
from app.api.rooms import Database, actor_session
from app.contracts import models as wire
from app.db import models as dbm
from app.domain.errors import DomainError
from app.domain.rooms import milliseconds

router = APIRouter(prefix="/api/v1")
HISTORY = 50
BURST = 5
BURST_SECONDS = 10


def message(row: dbm.ChatMessage) -> wire.ChatMessage:
    return wire.ChatMessage(
        id=row.id,
        participant_id=row.participant_id,
        display_name=row.display_name,
        text=row.body,
        created_at=milliseconds(row.created_at),
    )


async def revision(db: AsyncSession, room_id: UUID) -> int:
    state = await db.get(dbm.PlaybackState, room_id)
    return state.playback_revision if state else 0


@router.get("/rooms/{room_id}/messages", response_model=wire.ChatHistory)
async def history(request: Request, db: Database, room_id: UUID) -> wire.ChatHistory:
    session = await actor_session(request, db)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    await service.rooms.member(db, room, session.id)
    service.rooms.active(room)
    rows = (
        await db.scalars(
            select(dbm.ChatMessage)
            .where(dbm.ChatMessage.room_id == room_id)
            .order_by(dbm.ChatMessage.created_at.desc(), dbm.ChatMessage.id.desc())
            .limit(HISTORY)
        )
    ).all()
    return wire.ChatHistory(items=[message(row) for row in reversed(rows)])


@router.post("/rooms/{room_id}/messages", status_code=201, response_model=wire.ChatMessage)
async def send_message(
    request: Request, db: Database, room_id: UUID, payload: wire.SendChat
) -> wire.ChatMessage:
    session = await actor_session(request, db, mutation=True)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    actor = await service.rooms.member(db, room, session.id)
    service.rooms.active(room)
    recent = await db.scalar(
        select(func.count())
        .select_from(dbm.ChatMessage)
        .where(
            dbm.ChatMessage.participant_id == actor.id,
            dbm.ChatMessage.created_at > datetime.now(UTC) - timedelta(seconds=BURST_SECONDS),
        )
    )
    if (recent or 0) >= BURST:
        raise DomainError("RATE_LIMITED", "Подождите немного перед следующим сообщением", 429)
    row = dbm.ChatMessage(
        room_id=room_id,
        participant_id=actor.id,
        display_name=actor.display_name,
        body=payload.text,
        created_at=datetime.now(UTC),
    )
    db.add(row)
    await db.flush()
    wire_message = message(row)
    db.add(
        dbm.Outbox(
            room_id=room_id,
            revision=await revision(db, room_id),
            event_type="chat.message",
            payload=wire_message.model_dump(mode="json", by_alias=True),
        )
    )
    return wire_message


async def summary(
    db: AsyncSession, room_id: UUID, participant_id: UUID, track_id: UUID | None = None
) -> list[wire.RatingSummary]:
    query = (
        select(
            dbm.TrackRating.track_id,
            func.sum(dbm.TrackRating.stars),
            func.count(),
            func.max(
                case((dbm.TrackRating.participant_id == participant_id, dbm.TrackRating.stars))
            ),
        )
        .where(dbm.TrackRating.room_id == room_id)
        .group_by(dbm.TrackRating.track_id)
    )
    if track_id is not None:
        query = query.where(dbm.TrackRating.track_id == track_id)
    return [
        wire.RatingSummary(track_id=row[0], total=int(row[1]), count=row[2], mine=row[3])
        for row in (await db.execute(query)).all()
    ]


@router.get("/rooms/{room_id}/ratings", response_model=wire.RatingList)
async def ratings(request: Request, db: Database, room_id: UUID) -> wire.RatingList:
    session = await actor_session(request, db)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    actor = await service.rooms.member(db, room, session.id)
    service.rooms.active(room)
    return wire.RatingList(items=await summary(db, room_id, actor.id))


async def publish(
    db: AsyncSession, room_id: UUID, participant_id: UUID, track_id: UUID
) -> wire.RatingSummary:
    found = await summary(db, room_id, participant_id, track_id)
    current = found[0] if found else wire.RatingSummary(track_id=track_id, total=0, count=0)
    db.add(
        dbm.Outbox(
            room_id=room_id,
            revision=await revision(db, room_id),
            event_type="rating.updated",
            payload={
                "trackId": str(track_id),
                "total": current.total,
                "count": current.count,
            },
        )
    )
    return current


@router.put("/rooms/{room_id}/tracks/{track_id}/rating", response_model=wire.RatingSummary)
async def rate(
    request: Request, db: Database, room_id: UUID, track_id: UUID, payload: wire.SetRating
) -> wire.RatingSummary:
    session = await actor_session(request, db, mutation=True)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    actor = await service.rooms.member(db, room, session.id)
    service.rooms.active(room)
    await service.track(db, room_id, track_id)
    row = await db.get(dbm.TrackRating, (room_id, track_id, actor.id))
    if row is None:
        db.add(
            dbm.TrackRating(
                room_id=room_id, track_id=track_id, participant_id=actor.id, stars=payload.stars
            )
        )
    else:
        row.stars = payload.stars
        row.updated_at = datetime.now(UTC)
    await db.flush()
    return await publish(db, room_id, actor.id, track_id)


@router.delete("/rooms/{room_id}/tracks/{track_id}/rating", status_code=204)
async def unrate(request: Request, db: Database, room_id: UUID, track_id: UUID) -> Response:
    session = await actor_session(request, db, mutation=True)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    actor = await service.rooms.member(db, room, session.id)
    service.rooms.active(room)
    removed = await db.execute(
        delete(dbm.TrackRating).where(
            dbm.TrackRating.room_id == room_id,
            dbm.TrackRating.track_id == track_id,
            dbm.TrackRating.participant_id == actor.id,
        )
    )
    if getattr(removed, "rowcount", 0):  # Nothing to announce for a track never rated here.
        await publish(db, room_id, actor.id, track_id)
    return Response(status_code=204)
