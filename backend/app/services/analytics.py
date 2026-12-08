"""Product analytics events.

Events store no names, e-mails, file names, tokens or IPs. Signed-in users are referenced by
``user_id`` (pseudonymous: it links to the account row), which is cleared when the account is
deleted. Writing never breaks the calling request: failures are logged and swallowed and the
insert uses its own short transaction.

In the API (``background=True``) an event is written by a background task after the handler
moves on, so a request never waits for a second pool connection; at most two writes run at
once and at most ``MAX_PENDING`` wait, extra events are dropped with a warning. Workers keep
the awaited mode.
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.db import models as dbm

TEST_PREFIX = "[test]"
MAX_PENDING = 500
WRITE_TIMEOUT_SECONDS = 2
_pending: set[asyncio.Task[None]] = set()
INAPP_FAMILIES = frozenset({"telegram", "vk", "whatsapp", "instagram"})
# Order matters: in-app markers first, then Chromium derivatives before plain Chrome/Safari.
UA_MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("telegram", ("telegram",)),
    ("vk", ("vkandroid", "vkclient", "vkapp", "vk_", "vkontakte")),
    ("whatsapp", ("whatsapp",)),
    ("instagram", ("instagram",)),
    ("edge", ("edg/", "edga/", "edgios/", "edge/")),
    ("opera", ("opr/", "opera", "opt/")),
    ("yandex", ("yabrowser",)),
    ("samsung", ("samsungbrowser",)),
    ("firefox", ("firefox/", "fxios/")),
    ("chrome", ("chrome/", "crios/")),
    ("safari", ("safari/",)),
)


def user_agent_family(user_agent: str | None) -> str:
    """Return only a coarse family; the raw User-Agent is never stored."""
    lowered = (user_agent or "").lower()
    for family, markers in UA_MARKERS:
        if any(marker in lowered for marker in markers):
            return family
    return "other"


def is_test_title(title: str | None) -> bool:
    return title is not None and title.strip().casefold().startswith(TEST_PREFIX)


class Analytics:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        settings: Settings,
        *,
        background: bool = False,
    ) -> None:
        self.sessions = sessions
        self.settings = settings
        self.background = background
        self._gate = asyncio.Semaphore(2) if background else None

    @staticmethod
    async def drain() -> None:
        """Wait for background writes (shutdown and tests)."""
        while _pending:
            await asyncio.gather(*list(_pending), return_exceptions=True)

    async def record(
        self,
        name: str,
        room_id: UUID,
        *,
        participant_id: UUID | None = None,
        props: dict[str, Any] | None = None,
        title: str | None = None,
        dedupe_key: str | None = None,
        user_id: UUID | None = None,
    ) -> None:
        write = self._write(name, room_id, participant_id, props, title, dedupe_key, user_id)
        if not self.background:
            await write
            return
        if len(_pending) >= MAX_PENDING:
            write.close()
            logging.getLogger("unison").warning(
                "analytics_event_dropped", extra={"eventName": name}
            )
            return
        task = asyncio.get_running_loop().create_task(write)
        _pending.add(task)
        task.add_done_callback(_pending.discard)

    async def _write(
        self,
        name: str,
        room_id: UUID,
        participant_id: UUID | None,
        props: dict[str, Any] | None,
        title: str | None,
        dedupe_key: str | None,
        user_id: UUID | None,
    ) -> None:
        insert_event = self._insert(
            name, room_id, participant_id, props, title, dedupe_key, user_id
        )
        try:
            if self._gate is None:
                # Bounded: a busy pool must not stall the caller for the pool timeout.
                await asyncio.wait_for(insert_event, timeout=WRITE_TIMEOUT_SECONDS)
            else:
                async with self._gate:
                    await asyncio.wait_for(insert_event, timeout=WRITE_TIMEOUT_SECONDS)
        except Exception as error:
            insert_event.close()
            logging.getLogger("unison").warning(
                "analytics_event_failed",
                extra={"exceptionType": type(error).__name__, "eventName": name},
            )

    async def _insert(
        self,
        name: str,
        room_id: UUID,
        participant_id: UUID | None,
        props: dict[str, Any] | None,
        title: str | None,
        dedupe_key: str | None,
        user_id: UUID | None,
    ) -> None:
        async with self.sessions.begin() as db:
            if user_id is None and participant_id is not None:
                # Signed-in participants carry their account id; guests stay anonymous.
                user_id = await db.scalar(
                    select(func.coalesce(dbm.Participant.user_id, dbm.Session.user_id))
                    .select_from(dbm.Participant)
                    .join(dbm.Session, dbm.Participant.session_id == dbm.Session.id)
                    .where(dbm.Participant.id == participant_id)
                )
            if user_id is not None:
                # FOR SHARE waits for a concurrent account deletion (it holds FOR UPDATE), so an
                # event can never keep the id of a user that was just deleted.
                user_id = await db.scalar(
                    select(dbm.User.id).where(dbm.User.id == user_id).with_for_update(read=True)
                )
            if title is None:
                title = await db.scalar(select(dbm.Room.title).where(dbm.Room.id == room_id))
            statement = insert(dbm.AnalyticsEvent).values(
                name=name,
                room_id=room_id,
                participant_id=participant_id,
                user_id=user_id,
                props=props or {},
                is_test=is_test_title(title),
                build=self.settings.app_build,
                dedupe_key=dedupe_key,
            )
            if dedupe_key is not None:
                statement = statement.on_conflict_do_nothing(
                    index_elements=["dedupe_key"], index_where=text("dedupe_key IS NOT NULL")
                )
            await db.execute(statement)

    async def upload_result(
        self,
        upload: dbm.Upload,
        code: str | None = None,
        now: datetime | None = None,
        source: str | None = None,
    ) -> None:
        """Terminal result of an upload or import (code is None on success)."""
        if source is None:
            try:
                imported = await asyncio.wait_for(
                    self._import_job(upload.room_id, upload.id), timeout=WRITE_TIMEOUT_SECONDS
                )
                source = "import" if imported else "upload"
            except Exception:
                source = "upload"
        elapsed = (now or datetime.now(UTC)) - upload.created_at
        await self.record(
            "upload_result",
            upload.room_id,
            participant_id=upload.owner_participant_id,
            props={
                "ok": code is None,
                "code": code,
                "source": source,
                "duration_ms": max(0, int(elapsed.total_seconds() * 1000)),
            },
            dedupe_key=f"upload_result:{upload.id}",
        )

    async def _import_job(self, room_id: UUID, upload_id: UUID) -> bool:
        # Outbox rows go away with their room (ON DELETE CASCADE), so this scan stays small.
        async with self.sessions() as db:
            found = await db.scalar(
                select(dbm.Outbox.id)
                .where(
                    dbm.Outbox.room_id == room_id,
                    dbm.Outbox.event_type == "import.fetch",
                    dbm.Outbox.payload["uploadId"].astext == str(upload_id),
                )
                .limit(1)
            )
        return found is not None

    async def purge(self, now: datetime | None = None) -> None:
        cutoff = (now or datetime.now(UTC)) - timedelta(days=self.settings.analytics_retention_days)
        try:
            async with self.sessions.begin() as db:
                await db.execute(
                    delete(dbm.AnalyticsEvent).where(dbm.AnalyticsEvent.created_at <= cutoff)
                )
        except Exception as error:
            logging.getLogger("unison").warning(
                "analytics_purge_failed", extra={"exceptionType": type(error).__name__}
            )
