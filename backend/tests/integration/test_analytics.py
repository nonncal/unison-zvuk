from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.config import load_settings
from app.db.models import AnalyticsEvent
from app.services.analytics import Analytics
from tests.integration.test_rooms import clients as clients  # noqa: F401
from tests.integration.test_social_rooms import create, join, token

pytestmark = pytest.mark.integration

TELEGRAM = (
    "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124 Mobile Telegram-Android/10.9"
)


async def events(database: AsyncEngine, name: str | None = None) -> list[AnalyticsEvent]:
    await Analytics.drain()  # API writes are background tasks
    async with async_sessionmaker(database, expire_on_commit=False)() as db:
        statement = select(AnalyticsEvent).order_by(AnalyticsEvent.created_at)
        if name is not None:
            statement = statement.where(AnalyticsEvent.name == name)
        return list((await db.scalars(statement)).all())


async def test_server_events_follow_the_funnel(
    clients: list[AsyncClient],  # noqa: F811
    database: AsyncEngine,
) -> None:
    host, guest, *_ = clients
    room = await create(host, title="Вечер")
    room_id = UUID(str(room["roomId"]))
    preview = await guest.post(
        "/api/v1/invites/preview",
        json={"inviteToken": token(room)},
        headers={"User-Agent": TELEGRAM},
    )
    assert preview.status_code == 200
    joined = await join(guest, room, "Анна")
    membership = joined["membership"]
    assert isinstance(membership, dict)
    await join(guest, room, "Анна")  # a repeated entry must not double count
    bad = await guest.post(
        f"/api/v1/rooms/{room_id}/join",
        json={"inviteToken": "x" * 43, "displayName": "Анна"},
    )
    assert bad.status_code == 404
    closed = await host.post(f"/api/v1/rooms/{room_id}/close", json={"expectedPlaybackRevision": 0})
    assert closed.status_code == 200
    assert (
        await host.post(f"/api/v1/rooms/{room_id}/close", json={"expectedPlaybackRevision": 0})
    ).status_code == 200

    rows = await events(database)
    by_name: dict[str, list[AnalyticsEvent]] = {}
    for row in rows:
        by_name.setdefault(row.name, []).append(row)
    assert [e.room_id for e in rows] == [room_id] * len(rows)
    (created,) = by_name["room_created"]
    assert str(created.participant_id) == room["participantId"] and not created.is_test
    (opened,) = by_name["invite_opened"]
    assert opened.props == {"ua_family": "telegram", "is_inapp": True}
    assert opened.participant_id is None
    (ok,) = by_name["join_success"]
    assert str(ok.participant_id) == membership["participantId"]
    assert ok.props == {"waited_in_lobby": False}
    (failed,) = by_name["join_failed"]
    assert failed.props == {"code": "INVITE_INVALID"}
    (done,) = by_name["room_closed"]
    assert done.props == {"reason": "host"}
    serialized = " ".join(str(row.props) for row in rows)
    assert "Анна" not in serialized and "Вечер" not in serialized and token(room) not in serialized


async def test_lobby_wait_and_test_rooms_are_marked(
    clients: list[AsyncClient],  # noqa: F811
    database: AsyncEngine,
) -> None:
    host, guest, *_ = clients
    room = await create(host, title="[TeSt] smoke", moderated=True)
    base = f"/api/v1/rooms/{room['roomId']}"
    assert (await join(guest, room))["status"] == "pending"
    waiting = (await host.get(base + "/waiting")).json()["items"]
    await host.post(base + f"/waiting/{waiting[0]['id']}", json={"admit": True})
    assert (await join(guest, room))["status"] == "admitted"
    (ok,) = await events(database, "join_success")
    assert ok.props == {"waited_in_lobby": True}
    assert all(row.is_test for row in await events(database))


async def test_client_events_validation_auth_and_dedupe(
    clients: list[AsyncClient],  # noqa: F811
    database: AsyncEngine,
) -> None:
    host, guest, outsider, *_ = clients
    room = await create(host)
    await join(guest, room)
    url = f"/api/v1/rooms/{room['roomId']}/events"
    track = str(uuid4())
    started = {
        "name": "playback_started",
        "props": {"trackId": track, "revision": 3, "msSinceCommand": 850},
    }
    assert (await host.post(url, json=started)).status_code == 204
    assert (await host.post(url, json=started)).status_code == 204
    assert (await guest.post(url, json=started)).status_code == 204
    copied = {"name": "invite_copied", "props": {"channel": "qr"}}
    assert (await host.post(url, json=copied)).status_code == 204
    unlocked = {"name": "audio_unlocked", "props": {"engine": "decoded", "uaFamily": "safari"}}
    assert (await guest.post(url, json=unlocked)).status_code == 204
    reconnect = {"name": "reconnect_result", "props": {"ok": True, "durationMs": 1200}}
    assert (await guest.post(url, json=reconnect)).status_code == 204

    started_rows = await events(database, "playback_started")
    assert len(started_rows) == 2  # once per revision per participant
    assert started_rows[0].props == {"track_id": track, "revision": 3, "ms_since_command": 850}
    assert (await events(database, "audio_unlocked"))[0].props == {
        "engine": "decoded",
        "ua_family": "safari",
    }

    invalid = [
        {"name": "room_created", "props": {}},
        {"name": "invite_copied", "props": {"channel": "email"}},
        {"name": "invite_copied", "props": {"channel": "qr", "name": "Анна"}},
        {"name": "invite_copied", "props": {"channel": "qr"}, "extra": 1},
        {"name": "audio_unlocked", "props": {"engine": "decoded", "uaFamily": "Mozilla/5.0"}},
        {"name": "playback_started", "props": {"trackId": "x", "revision": 1, "msSinceCommand": 1}},
        {
            "name": "playback_started",
            "props": {"trackId": track, "revision": -1, "msSinceCommand": 1},
        },
        {"name": "reconnect_result", "props": {"ok": "yes", "durationMs": 1}},
    ]
    for body in invalid:
        assert (await host.post(url, json=body)).status_code == 422, body
    before = len(await events(database))

    assert (await outsider.post(url, json=copied)).status_code == 403
    unknown_room = f"/api/v1/rooms/{uuid4()}/events"
    assert (await host.post(unknown_room, json=copied)).status_code == 404
    no_csrf = await host.post(url, json=copied, headers={"X-CSRF-Token": "bad"})
    assert no_csrf.status_code == 403
    bad_origin = await host.post(url, json=copied, headers={"Origin": "https://evil.example"})
    assert bad_origin.status_code == 403
    assert len(await events(database)) == before


async def test_client_events_are_rate_limited(
    clients: list[AsyncClient],  # noqa: F811
    database: AsyncEngine,
) -> None:
    host, *_ = clients
    room = await create(host)
    url = f"/api/v1/rooms/{room['roomId']}/events"
    body = {"name": "invite_copied", "props": {"channel": "copy"}}
    limit = load_settings().events_per_minute
    for _ in range(limit):
        assert (await host.post(url, json=body)).status_code == 204
    limited = await host.post(url, json=body)
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "RATE_LIMITED"
    assert int(limited.headers["retry-after"]) >= 1


async def test_retention_purges_old_events(database: AsyncEngine) -> None:
    settings = load_settings()
    sessions = async_sessionmaker(database, expire_on_commit=False)
    analytics = Analytics(sessions, settings)
    room_id = uuid4()
    await analytics.record("invite_copied", room_id, title="x")
    await analytics.record("room_closed", room_id, title="x", dedupe_key="k")
    await analytics.record("room_closed", room_id, title="x", dedupe_key="k")
    assert len(await events(database)) == 2
    await analytics.purge(datetime.now(UTC) + timedelta(days=settings.analytics_retention_days - 1))
    assert len(await events(database)) == 2
    await analytics.purge(datetime.now(UTC) + timedelta(days=settings.analytics_retention_days + 1))
    assert await events(database) == []


async def test_upload_result_reports_duration_and_code(database: AsyncEngine) -> None:
    from types import SimpleNamespace
    from typing import Any, cast

    from app.db.models import Upload
    from app.services.processing import Processing

    settings = load_settings()
    sessions = async_sessionmaker(database, expire_on_commit=False)
    processing = Processing(cast(Any, SimpleNamespace(sessions=sessions)), settings)
    started = datetime.now(UTC) - timedelta(seconds=12)
    upload = Upload(id=uuid4(), room_id=uuid4(), owner_participant_id=uuid4(), created_at=started)
    await processing.report(upload, "CHECKSUM_MISMATCH")
    await processing.report(upload, "CHECKSUM_MISMATCH")
    (row,) = await events(database, "upload_result")
    assert row.participant_id == upload.owner_participant_id
    assert row.props["ok"] is False and row.props["code"] == "CHECKSUM_MISMATCH"
    assert 12_000 <= row.props["duration_ms"] < 20_000
    ready = Upload(
        id=uuid4(), room_id=upload.room_id, owner_participant_id=uuid4(), created_at=started
    )
    await processing.report(ready)
    ok = [r for r in await events(database, "upload_result") if r.props["ok"]]
    assert len(ok) == 1 and ok[0].props["code"] is None


async def test_account_deletion_clears_user_id(
    clients: list[AsyncClient],  # noqa: F811
    database: AsyncEngine,
) -> None:
    host, *_ = clients
    credentials = {"email": "analytics@example.com", "password": "moonlight-42"}
    registered = await host.post(
        "/api/v1/auth/register", json={**credentials, "displayName": "Ведущий"}
    )
    assert registered.status_code == 201
    host.headers["X-CSRF-Token"] = registered.json()["csrfToken"]
    room = await create(host, title="Вечер")
    created = [
        e for e in await events(database, "room_created") if e.room_id == UUID(str(room["roomId"]))
    ]
    assert len(created) == 1 and created[0].user_id is not None
    deleted = await host.request(
        "DELETE", "/api/v1/auth/me", json={"password": credentials["password"]}
    )
    assert deleted.status_code == 204
    assert all(e.user_id is None for e in await events(database))
