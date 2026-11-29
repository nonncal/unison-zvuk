import json
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.db.models import Asset, Outbox, Track, Upload
from tests.integration.test_media_api import media_clients  # noqa: F401
from tests.integration.test_social_rooms import create, join

pytestmark = pytest.mark.integration


async def test_import_reserves_a_track_and_queues_the_fetch(
    media_clients: list[AsyncClient],  # noqa: F811
    database: AsyncEngine,
) -> None:
    host, guest, _ = media_clients
    room = await create(host)
    room_id = room["roomId"]
    started = await host.post(
        f"/api/v1/rooms/{room_id}/imports", json={"query": "Кино - Группа крови"}
    )
    assert started.status_code == 202, started.text
    track_id = UUID(started.json()["trackId"])
    sessions = async_sessionmaker(database, expire_on_commit=False)
    async with sessions() as db:
        track = await db.get(Track, track_id)
        assert track is not None and track.status == "uploading"
        upload = await db.scalar(select(Upload).where(Upload.track_id == track_id))
        assert upload is not None and upload.status == "reserved"
        event = await db.scalar(select(Outbox).where(Outbox.event_type == "import.fetch"))
        assert event is not None
        assert event.payload == {
            "uploadId": str(upload.id),
            "query": "Кино - Группа крови",
            "source": "youtube",
        }

    private = await host.post(
        f"/api/v1/rooms/{room_id}/imports", json={"query": "http://127.0.0.1:8000/x.mp3"}
    )
    assert private.status_code == 422
    assert private.json()["error"]["code"] == "IMPORT_INVALID_URL"

    await join(guest, room)
    forbidden = await guest.post(f"/api/v1/rooms/{room_id}/imports", json={"query": "Кино"})
    assert forbidden.status_code == 403


async def ready_track(database: AsyncEngine, room_id: str, lyrics: dict[str, object]) -> str:
    sessions = async_sessionmaker(database, expire_on_commit=False)
    async with sessions.begin() as db:
        asset = Asset(
            object_key="test/" + uuid4().hex,
            checksum="a" * 64,
            media_version="a" * 64,
            content_type="audio/mpeg",
            size_bytes=4,
        )
        db.add(asset)
        await db.flush()
        track = Track(
            room_id=UUID(room_id),
            scope="room",
            title="Песня",
            artist="Группа",
            status="ready",
            duration_ms=60_000,
            playback_asset_id=asset.id,
            lyrics=json.dumps(lyrics),
            lyrics_version=1,
        )
        db.add(track)
        await db.flush()
        return str(track.id)


async def test_battle_goes_from_singing_to_votes_to_a_winner(
    media_clients: list[AsyncClient],  # noqa: F811
    database: AsyncEngine,
) -> None:
    host, guest, listener = media_clients
    room = await create(host, capacity=3)
    room_id = str(room["roomId"])
    host_id = str(room["participantId"])
    guest_id = str((await join(guest, room, "Гость"))["membership"]["participantId"])  # type: ignore[index]
    await join(listener, room, "Слушатель")

    plain = await ready_track(database, room_id, {"kind": "plain", "source": "text", "text": "a"})
    refused = await host.post(
        f"/api/v1/rooms/{room_id}/battle", json={"trackId": plain, "singerIds": [host_id, guest_id]}
    )
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "BATTLE_NEEDS_LYRICS"

    lines = [{"t": t, "text": f"строка {t}"} for t in (0, 1000, 10_000, 11_000, 30_000)]
    track_id = await ready_track(
        database, room_id, {"kind": "synced", "source": "lrc", "lines": lines}
    )
    by_guest = await guest.post(
        f"/api/v1/rooms/{room_id}/battle",
        json={"trackId": track_id, "singerIds": [host_id, guest_id]},
    )
    assert by_guest.status_code == 403
    started = await host.post(
        f"/api/v1/rooms/{room_id}/battle",
        json={"trackId": track_id, "singerIds": [host_id, guest_id]},
    )
    assert started.status_code == 200, started.text
    battle = started.json()["battle"]
    assert battle["status"] == "singing"
    assert [t["singerId"] for t in battle["turns"]] == [host_id, guest_id]

    seen = await listener.get(f"/api/v1/rooms/{room_id}")
    assert seen.json()["battle"]["id"] == battle["id"]

    assert (
        await host.post(
            f"/api/v1/rooms/{room_id}/battle/scores", json={"turnIndex": 0, "score": 90}
        )
    ).status_code == 200
    wrong = await host.post(
        f"/api/v1/rooms/{room_id}/battle/scores", json={"turnIndex": 1, "score": 100}
    )
    assert wrong.status_code == 403
    assert (
        await guest.post(
            f"/api/v1/rooms/{room_id}/battle/scores", json={"turnIndex": 1, "score": 60}
        )
    ).status_code == 200

    early = await listener.post(
        f"/api/v1/rooms/{room_id}/battle/votes", json={"singerId": guest_id}
    )
    assert early.status_code == 409
    assert (
        await host.post(f"/api/v1/rooms/{room_id}/battle/stage", json={"stage": "voting"})
    ).status_code == 200
    for voter in (listener, host):
        voted = await voter.post(
            f"/api/v1/rooms/{room_id}/battle/votes", json={"singerId": guest_id}
        )
        assert voted.status_code == 200, voted.text
    finished = await host.post(f"/api/v1/rooms/{room_id}/battle/stage", json={"stage": "finished"})
    result = finished.json()["battle"]
    totals = {s["participantId"]: s["total"] for s in result["singers"]}
    # Host sang 90 without votes; the guest sang 60 and got two votes (+40).
    assert totals == {host_id: 90, guest_id: 100}
    assert result["winnerId"] == guest_id
    assert "votes" not in result

    assert (await host.delete(f"/api/v1/rooms/{room_id}/battle")).status_code == 204
    assert (await listener.get(f"/api/v1/rooms/{room_id}")).json().get("battle") is None
