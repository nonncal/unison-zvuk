import asyncio
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request, Response

from app.api.rooms import Database, actor_session, analytics, limit_request, services
from app.contracts import models as wire
from app.domain.errors import DomainError
from app.domain.media import Media
from app.domain.playlist import editor
from app.domain.rooms import milliseconds
from app.services import song_import
from app.services.storage import Storage

router = APIRouter(prefix="/api/v1")


def search_text(query: str) -> str:
    try:
        return wire.plain_text(query)
    except ValueError as error:
        raise DomainError("VALIDATION_ERROR", "Проверьте строку поиска", 422) from error


def media(request: Request) -> Media:
    resources, _, rooms, _ = services(request)
    return Media(rooms, Storage(resources))


@router.get("/tracks", response_model=wire.TrackList)
async def catalog(
    request: Request,
    db: Database,
    query: Annotated[str, Query(max_length=100)] = "",
    cursor: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> wire.TrackList:
    await actor_session(request, db)
    return await media(request).list_tracks(db, None, search_text(query), cursor, limit)


@router.get("/rooms/{room_id}/tracks", response_model=wire.TrackList)
async def room_tracks(
    request: Request,
    db: Database,
    room_id: UUID,
    query: Annotated[str, Query(max_length=100)] = "",
    cursor: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> wire.TrackList:
    session = await actor_session(request, db)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    await service.rooms.member(db, room, session.id)
    service.rooms.active(room)
    return await service.list_tracks(db, room_id, search_text(query), cursor, limit)


@router.post("/rooms/{room_id}/uploads", status_code=201, response_model=wire.ReserveUploadResult)
async def reserve(
    request: Request,
    db: Database,
    room_id: UUID,
    payload: wire.ReserveUpload,
    idempotency_key: Annotated[UUID, Header()],
) -> wire.ReserveUploadResult:
    session = await actor_session(request, db, mutation=True)
    await limit_request(request, "upload", session)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    actor = await service.rooms.member(db, room, session.id)
    editor(room, actor)
    service.rooms.active(room)
    return await service.reserve(db, room, actor, idempotency_key, payload)


@router.get("/rooms/{room_id}/song-search", response_model=wire.SongSearchResult)
async def song_search(
    request: Request,
    db: Database,
    room_id: UUID,
    query: Annotated[str, Query(min_length=2, max_length=100)],
    source: wire.SongSource = "youtube",
) -> wire.SongSearchResult:
    """Find songs on YouTube or SoundCloud to import into the room."""
    session = await actor_session(request, db)
    await limit_request(request, "song-search", session)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    await service.rooms.member(db, room, session.id)
    service.rooms.active(room)
    if not service.settings.song_import_enabled:
        raise DomainError("IMPORT_DISABLED", "Импорт по ссылке отключён", 503)
    try:
        found = await asyncio.wait_for(
            asyncio.to_thread(song_import.search, search_text(query), source, 6), timeout=20
        )
    except (song_import.ImportFailed, TimeoutError) as error:
        raise DomainError("IMPORT_UNAVAILABLE", "Поиск песен сейчас недоступен", 503) from error
    return wire.SongSearchResult(
        items=[wire.SongCandidate.model_validate(vars(item)) for item in found]
    )


@router.post("/rooms/{room_id}/imports", status_code=202, response_model=wire.ImportTrackResult)
async def import_track(
    request: Request, db: Database, room_id: UUID, payload: wire.ImportTrack
) -> wire.ImportTrackResult:
    """Add a song by link (YouTube, SoundCloud, Bandcamp, direct file…) or search query."""
    session = await actor_session(request, db, mutation=True)
    await limit_request(request, "upload", session)
    if song_import.is_url(payload.query):
        # Resolve before taking the room lock: a slow DNS name must not stall the room.
        try:
            await asyncio.wait_for(
                asyncio.to_thread(song_import.public_url, payload.query), timeout=5
            )
        except (song_import.ImportFailed, TimeoutError) as error:
            raise DomainError("IMPORT_INVALID_URL", "Ссылка недоступна для импорта", 422) from error
    service = media(request)
    room = await service.rooms.room(db, room_id)
    actor = await service.rooms.member(db, room, session.id)
    editor(room, actor)
    service.rooms.active(room)
    return await service.start_import(db, room, actor, payload)


@router.post(
    "/rooms/{room_id}/uploads/{upload_id}/complete",
    status_code=202,
    response_model=wire.CompleteUploadResult,
)
async def complete(
    request: Request, db: Database, room_id: UUID, upload_id: UUID, payload: wire.CompleteUpload
) -> wire.CompleteUploadResult:
    session = await actor_session(request, db, mutation=True)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    actor = await service.rooms.member(db, room, session.id)
    editor(room, actor)
    service.rooms.active(room)
    return await service.complete(db, await service.upload(db, room, actor, upload_id), payload)


@router.delete("/rooms/{room_id}/uploads/{upload_id}", status_code=204, response_class=Response)
async def cancel(request: Request, db: Database, room_id: UUID, upload_id: UUID) -> Response:
    session = await actor_session(request, db, mutation=True)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    actor = await service.rooms.member(db, room, session.id)
    editor(room, actor)
    service.rooms.active(room)
    upload = await service.upload(db, room, actor, upload_id)
    await service.cancel(db, upload)
    await analytics(request).upload_result(upload, "UPLOAD_CANCELLED")  # source looked up
    return Response(status_code=204)


@router.get("/rooms/{room_id}/tracks/{track_id}", response_model=wire.Track)
async def track_info(request: Request, db: Database, room_id: UUID, track_id: UUID) -> wire.Track:
    session = await actor_session(request, db)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    await service.rooms.member(db, room, session.id)
    service.rooms.active(room)
    return await service.wire_track(db, await service.track(db, room_id, track_id))


@router.post("/rooms/{room_id}/tracks/{track_id}/playback-url", response_model=wire.PlaybackURL)
async def playback_url(
    request: Request, db: Database, room_id: UUID, track_id: UUID, payload: wire.EmptyPayload
) -> wire.PlaybackURL:
    from app.db.models import Asset
    from app.domain.errors import DomainError

    session = await actor_session(request, db, mutation=True)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    await service.rooms.member(db, room, session.id)
    service.rooms.active(room)
    track = await service.track(db, room_id, track_id)
    asset = await db.get(Asset, track.playback_asset_id) if track.playback_asset_id else None
    if track.status != "ready" or asset is None:
        raise DomainError("TRACK_NOT_READY", "Аудио ещё обрабатывается")
    try:
        head = await service.storage.head(asset.object_key)
    except DomainError as error:
        raise DomainError("MEDIA_UNAVAILABLE", "Аудиофайл временно недоступен", 503) from error
    if head["ContentLength"] != asset.size_bytes:
        raise DomainError("MEDIA_UNAVAILABLE", "Аудиофайл временно недоступен", 503)
    url, expires = service.storage.playback_url(asset)
    return wire.PlaybackURL(
        url=url,
        expires_at=milliseconds(expires),
        media_version=asset.media_version,
        checksum=asset.checksum,
        content_type=asset.content_type,
    )


async def account(request: Request, db: Database, *, mutation: bool = False) -> UUID:
    session = await actor_session(request, db, mutation=mutation, lock=False)
    if session.user_id is None:
        raise DomainError("ACCOUNT_REQUIRED", "Войдите, чтобы пользоваться библиотекой", 403)
    return session.user_id


@router.get("/library", response_model=wire.LibraryList)
async def library(request: Request, db: Database) -> wire.LibraryList:
    """Tracks the signed-in listener uploaded or imported; they outlive the rooms."""
    return await media(request).library(db, await account(request, db))


@router.delete("/library/{track_id}", status_code=204, response_class=Response)
async def forget_track(request: Request, db: Database, track_id: UUID) -> Response:
    await media(request).forget(db, await account(request, db, mutation=True), track_id)
    return Response(status_code=204)


@router.post("/rooms/{room_id}/library-tracks", status_code=201, response_model=wire.Track)
async def add_library_track(
    request: Request, db: Database, room_id: UUID, payload: wire.AddLibraryTrack
) -> wire.Track:
    session = await actor_session(request, db, mutation=True)
    if session.user_id is None:
        raise DomainError("ACCOUNT_REQUIRED", "Войдите, чтобы добавлять треки из библиотеки", 403)
    service = media(request)
    room = await service.rooms.room(db, room_id)
    actor = await service.rooms.member(db, room, session.id)
    editor(room, actor)
    service.rooms.active(room)
    track = await service.add_from_library(db, room, session.user_id, payload.track_id)
    await analytics(request).record(
        "upload_result",
        room_id,
        participant_id=actor.id,
        props={"ok": True, "code": None, "source": "library", "duration_ms": 0},
        title=room.title,
        dedupe_key=f"upload_result:{track.id}",
    )
    return track
