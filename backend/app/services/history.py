from collections.abc import Collection, Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import models as dbm

HISTORY_RETENTION = timedelta(days=90)


def history_cutoff() -> datetime:
    return datetime.now(UTC) - HISTORY_RETENTION


async def recent_history(
    db: AsyncSession, user_id: UUID, limit: int
) -> Sequence[dbm.ListeningHistory]:
    return (
        await db.scalars(
            select(dbm.ListeningHistory)
            .where(
                dbm.ListeningHistory.user_id == user_id,
                dbm.ListeningHistory.played_at >= history_cutoff(),
            )
            .order_by(dbm.ListeningHistory.played_at.desc(), dbm.ListeningHistory.track_id)
            .limit(limit)
        )
    ).all()


async def record_history(db: AsyncSession, track_id: UUID, users: Collection[UUID]) -> None:
    if not users:
        return
    track = await db.get(dbm.Track, track_id)
    if track is None:
        return
    now = datetime.now(UTC)
    statement = insert(dbm.ListeningHistory).values(
        [
            {
                "user_id": user_id,
                "track_id": track.id,
                "title": track.title,
                "artist": track.artist,
                "duration_ms": track.duration_ms,
                "played_at": now,
            }
            for user_id in sorted(users)
        ]
    )
    await db.execute(
        statement.on_conflict_do_update(
            index_elements=["user_id", "track_id"],
            set_={
                "title": statement.excluded.title,
                "artist": statement.excluded.artist,
                "duration_ms": statement.excluded.duration_ms,
                "played_at": statement.excluded.played_at,
            },
            where=dbm.ListeningHistory.played_at < statement.excluded.played_at,
        )
    )


async def record_room_play(db: AsyncSession, room_id: UUID, track_id: UUID) -> None:
    statement = insert(dbm.RoomPlay).values(
        room_id=room_id, track_id=track_id, played_at=datetime.now(UTC)
    )
    await db.execute(
        statement.on_conflict_do_update(
            index_elements=["room_id", "track_id"],
            set_={"played_at": statement.excluded.played_at},
        )
    )
