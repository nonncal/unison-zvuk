"""Fetch a song by link or search query, attach lyrics, hand it to the audio pipeline.

The download runs in the task's main thread, not inside asyncio: Celery's soft time limit
is delivered there, so a slow source fails the import right away instead of waiting for
the thread pool and getting killed with the upload still reserved.
"""

import asyncio
import hashlib
import logging
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import cast
from uuid import UUID, uuid4

from celery import Task
from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, load_settings
from app.contracts.models import SongSource
from app.db import models as dbm
from app.domain.errors import DomainError
from app.domain.media import Media
from app.domain.rooms import Rooms
from app.resources import Resources
from app.services.analytics import Analytics
from app.services.covers import normalize_cover, square_cover
from app.services.lyrics import dump, parse_lyrics
from app.services.music_library import download_cover, lookup
from app.services.security import Security
from app.services.song_import import (
    FetchedSong,
    ImportFailed,
    fetch,
    find_lyrics,
    public_network_only,
    target,
)
from app.services.storage import Storage
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def media_service(settings: Settings, resources: Resources) -> Media:
    return Media(Rooms(settings, Security(settings)), Storage(resources))


async def locked_upload(
    session: AsyncSession, media: Media, upload_id: UUID
) -> tuple[dbm.Upload, dbm.Room] | None:
    """The upload, re-read after taking the room lock like the audio worker and cleanup."""
    upload = await session.get(dbm.Upload, upload_id)
    if upload is None:
        return None
    try:
        room = await media.rooms.room(session, upload.room_id)
    except DomainError:
        return None
    await session.refresh(upload)
    return upload, room


async def pending_key(upload_id: UUID) -> str | None:
    settings = load_settings()
    resources = Resources(settings)
    try:
        async with resources.sessions() as db:
            upload = await db.get(dbm.Upload, upload_id)
            return upload.object_key if upload and upload.status == "reserved" else None
    finally:
        await resources.close()


async def fail(upload_id: UUID, code: str) -> None:
    settings = load_settings()
    resources = Resources(settings)
    media = media_service(settings, resources)
    try:
        async with resources.sessions.begin() as db:
            found = await locked_upload(db, media, upload_id)
            if found is None or found[0].status != "reserved":
                return
            upload = found[0]
            upload.status = "failed"
            track = await db.get(dbm.Track, upload.track_id)
            if track is not None:
                track.status = "failed"
                track.error_code = code
                await db.flush()
                await media.emit_track(db, track)
        await Analytics(resources.sessions, settings).upload_result(upload, code, source="import")
    finally:
        await resources.close()


def find_cover(song: FetchedSong) -> bytes | None:
    """Album art from a music library, else the source's own thumbnail. Never raises."""
    found = lookup(song.artist, song.title)
    candidates = [(found.cover_url, False)] if found and found.cover_url else []
    if song.thumbnail_url:
        candidates.append((song.thumbnail_url, True))
    for url, wide in candidates:
        with public_network_only():
            raw = download_cover(url) if url else None
        if not raw:
            continue
        try:
            return square_cover(raw) if wide else normalize_cover(raw)
        except DomainError:
            continue
    return None


async def finish(
    upload_id: UUID,
    song: FetchedSong,
    data: bytes,
    lyrics: str | None,
    cover: bytes | None = None,
) -> None:
    settings = load_settings()
    resources = Resources(settings)
    media = media_service(settings, resources)
    try:
        async with resources.sessions() as db:
            upload = await db.get(dbm.Upload, upload_id)
            if upload is None or upload.status != "reserved":
                return
            key = upload.object_key
        await asyncio.to_thread(
            resources.storage.put_object,
            Bucket=resources.bucket,
            Key=key,
            Body=data,
            ContentType=song.content_type,
        )
        async with resources.sessions.begin() as db:
            found = await locked_upload(db, media, upload_id)
            if found is None or found[0].status != "reserved":
                return
            current, room = found
            track = await db.get(dbm.Track, current.track_id)
            assert track is not None
            if room.status != "active" or room.expires_at <= datetime.now(UTC):
                current.status = "failed"
                track.status = "failed"
                track.error_code = "ROOM_CLOSED"
                await db.flush()
                await media.emit_track(db, track)
                return
            track.title = song.title
            track.artist = song.artist
            track.source_uri = song.page_url or track.source_uri
            if cover is not None and track.cover_data is None:
                track.cover_data = cover
                track.cover_version += 1
            if lyrics and not track.lyrics:
                try:
                    track.lyrics = dump(parse_lyrics(lyrics, "lrclib"))
                    track.lyrics_version += 1
                except DomainError:
                    pass  # Lyrics are optional.
            current.content_type = song.content_type
            current.actual_size = len(data)
            current.complete_checksum = hashlib.sha256(data).hexdigest()
            current.status = "processing"
            current.job_id = uuid4()
            track.status = "processing"
            db.add(
                dbm.Outbox(
                    room_id=current.room_id,
                    revision=0,
                    event_type="upload.process",
                    payload={"uploadId": str(current.id), "jobId": str(current.job_id)},
                )
            )
            await db.flush()
            await media.emit_track(db, track)
    finally:
        await resources.close()


def import_song(task: Task, upload_id: str, query: str, source: str = "youtube") -> None:
    parsed = UUID(upload_id)
    kind = cast(SongSource, source if source in {"youtube", "soundcloud"} else "youtube")
    settings = load_settings()
    try:
        if asyncio.run(pending_key(parsed)) is None:
            return
        with tempfile.TemporaryDirectory(prefix="unison-import-") as raw:
            song = fetch(
                target(query, kind),
                Path(raw),
                max_bytes=settings.upload_max_bytes,
                max_duration_ms=settings.audio_max_duration_ms,
            )
            data = song.path.read_bytes()
        lyrics = find_lyrics(song.artist, song.title, song.duration_ms)
        try:
            cover = find_cover(song)
        except Exception:  # noqa: BLE001 - a cover is optional, never worth the import
            cover = None
        asyncio.run(finish(parsed, song, data, lyrics, cover))
    except ImportFailed as error:
        asyncio.run(fail(parsed, error.code))
    except SoftTimeLimitExceeded:
        asyncio.run(fail(parsed, "PROCESSING_TIMEOUT"))
    except Exception as error:
        # Any other failure must not leave the upload reserved and the room's quota taken.
        logger.warning("Song import failed: %s", type(error).__name__)
        asyncio.run(fail(parsed, "PROCESSING_UNAVAILABLE"))


import_song_task = celery_app.task(
    name="unison.import.fetch", bind=True, time_limit=200, soft_time_limit=180
)(import_song)
