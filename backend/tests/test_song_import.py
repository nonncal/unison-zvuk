import socket
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from app.contracts.models import ImportTrack
from app.services import song_import
from app.services.song_import import ImportFailed, find_lyrics, public_url, split_title, target


def resolve_to(monkeypatch: pytest.MonkeyPatch, address: str) -> None:
    def fake(host: str, port: Any, *args: Any, **kwargs: Any) -> list[Any]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 0))]

    monkeypatch.setattr(socket, "getaddrinfo", fake)


@pytest.mark.parametrize(
    "address", ["127.0.0.1", "10.0.0.5", "172.18.0.3", "192.168.1.1", "169.254.169.254", "::1"]
)
def test_links_into_private_networks_are_rejected(
    monkeypatch: pytest.MonkeyPatch, address: str
) -> None:
    resolve_to(monkeypatch, address)
    with pytest.raises(ImportFailed) as error:
        public_url("https://storage/unison-audio")
    assert error.value.code == "IMPORT_INVALID_URL"


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/song.mp3",
        "https://user:pass@example.com/song.mp3",
        "https://example.com:9000/song.mp3",
        "file:///etc/passwd",
    ],
)
def test_unsafe_link_shapes_are_rejected(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    resolve_to(monkeypatch, "93.184.215.14")
    with pytest.raises(ImportFailed):
        public_url(url)


def test_public_links_pass_and_text_becomes_a_search(monkeypatch: pytest.MonkeyPatch) -> None:
    resolve_to(monkeypatch, "142.250.74.14")
    assert target("https://www.youtube.com/watch?v=x") == "https://www.youtube.com/watch?v=x"
    assert target("Кино - Группа крови") == "ytsearch1:Кино - Группа крови"
    assert target("Кино", "soundcloud") == "scsearch1:Кино"


def test_titles_are_split_and_cleaned() -> None:
    assert split_title({"title": "Кино - Группа крови (Official Video)"}) == (
        "Группа крови",
        "Кино",
    )
    assert split_title({"track": "Song", "artist": "Band", "title": "ignored"}) == ("Song", "Band")
    assert split_title({"title": "Song", "uploader": "Band - Topic"}) == ("Song", "Band")
    assert split_title({}) == ("Без названия", "")


def test_import_query_strips_control_characters() -> None:
    with pytest.raises(ValueError):
        ImportTrack.model_validate({"query": "Кино‮"})
    assert ImportTrack.model_validate({"query": "  Кино  "}).query == "Кино"


def lrclib(handler: Any) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_synced_lyrics_are_preferred() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/get"):
            assert request.url.params["duration"] == "285"
            return httpx.Response(200, json={"plainLyrics": "plain", "syncedLyrics": None})
        return httpx.Response(
            200,
            json=[
                {"duration": 400, "syncedLyrics": "[00:01.00]wrong song"},
                {"duration": 286, "syncedLyrics": "[00:01.00]right"},
            ],
        )

    assert find_lyrics("Кино", "Группа крови", 285_000, lrclib(handler)) == "[00:01.00]right"


def test_plain_lyrics_are_a_fallback_and_errors_mean_no_lyrics() -> None:
    def plain(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/get"):
            return httpx.Response(200, json={"plainLyrics": "line"})
        return httpx.Response(200, json=[])

    assert find_lyrics("A", "B", None, lrclib(plain)) == "line"

    def broken(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline")

    assert find_lyrics("A", "B", None, lrclib(broken)) is None

    def instrumental(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"instrumental": True, "plainLyrics": "x"})

    assert find_lyrics("A", "B", None, lrclib(instrumental)) is None


class FakeYDL:
    info: dict[str, Any] = {}
    write: str | None = None
    error: Exception | None = None

    def __init__(self, options: dict[str, Any]) -> None:
        self.options = options

    def __enter__(self) -> "FakeYDL":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def extract_info(self, url: str, download: bool) -> dict[str, Any]:
        if FakeYDL.error:
            raise FakeYDL.error
        if FakeYDL.write:
            Path(self.options["outtmpl"].replace("%(ext)s", FakeYDL.write)).write_bytes(b"audio")
        return FakeYDL.info


@pytest.fixture
def ydl(monkeypatch: pytest.MonkeyPatch) -> type[FakeYDL]:
    import yt_dlp

    FakeYDL.info, FakeYDL.write, FakeYDL.error = {}, None, None
    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL)
    return FakeYDL


def test_fetch_maps_the_downloaded_file(ydl: type[FakeYDL], tmp_path: Path) -> None:
    ydl.info = {
        "title": "Band - Song",
        "duration": 200,
        "webpage_url": "https://soundcloud.com/band/song",
    }
    ydl.write = "webm"
    song = song_import.fetch("scsearch1:x", tmp_path, max_bytes=100, max_duration_ms=900_000)
    assert (song.content_type, song.title, song.artist) == ("audio/webm", "Song", "Band")
    assert song.duration_ms == 200_000
    assert song.page_url == "https://soundcloud.com/band/song"


def test_fetch_reports_why_nothing_was_downloaded(ydl: type[FakeYDL], tmp_path: Path) -> None:
    ydl.info = {"title": "Long", "duration": 3600}
    with pytest.raises(ImportFailed) as error:
        song_import.fetch("x", tmp_path, max_bytes=100, max_duration_ms=900_000)
    assert error.value.code == "DURATION_LIMIT"

    ydl.info = {"entries": []}
    with pytest.raises(ImportFailed) as error:
        song_import.fetch("x", tmp_path, max_bytes=100, max_duration_ms=900_000)
    assert error.value.code == "IMPORT_NOT_FOUND"

    from yt_dlp.utils import DownloadError

    ydl.error = DownloadError("Video unavailable")
    with pytest.raises(ImportFailed) as error:
        song_import.fetch("x", tmp_path, max_bytes=100, max_duration_ms=900_000)
    assert error.value.code == "IMPORT_UNAVAILABLE"


def test_fetch_rejects_unknown_containers(ydl: type[FakeYDL], tmp_path: Path) -> None:
    ydl.info = {"title": "Clip"}
    ydl.write = "flv"
    with pytest.raises(ImportFailed) as error:
        song_import.fetch("x", tmp_path, max_bytes=100, max_duration_ms=900_000)
    assert error.value.code == "UNSUPPORTED_MEDIA"


def test_the_download_thread_cannot_reach_private_addresses() -> None:
    socket.getaddrinfo("localhost", 80)  # other threads are untouched
    with song_import.public_network_only(), pytest.raises(socket.gaierror):
        socket.getaddrinfo("localhost", 80)
    socket.getaddrinfo("localhost", 80)


def test_redirects_and_page_links_to_private_hosts_are_blocked(tmp_path: Path) -> None:
    """A real yt-dlp download from a local server: the guard refuses the connection."""
    import http.server
    import threading

    class Handler(http.server.BaseHTTPRequestHandler):
        hits = 0

        def do_GET(self) -> None:
            Handler.hits += 1
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.end_headers()
            self.wfile.write(b"\xff\xfb" + b"\0" * 1000)

        def log_message(self, *args: object) -> None:
            return None

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with pytest.raises(ImportFailed):
            song_import.fetch(
                f"http://localhost:{server.server_address[1]}/song.mp3",
                tmp_path,
                max_bytes=10_000,
                max_duration_ms=900_000,
            )
        assert Handler.hits == 0
    finally:
        server.shutdown()


def test_streams_without_a_declared_size_are_capped(ydl: type[FakeYDL], tmp_path: Path) -> None:
    class Streaming(FakeYDL):
        def extract_info(self, url: str, download: bool) -> dict[str, Any]:
            for hook in self.options["progress_hooks"]:
                hook({"downloaded_bytes": 10})
                hook({"downloaded_bytes": 101})
            return {}

    import yt_dlp

    original = yt_dlp.YoutubeDL
    yt_dlp.YoutubeDL = Streaming
    try:
        with pytest.raises(ImportFailed) as error:
            song_import.fetch("x", tmp_path, max_bytes=100, max_duration_ms=900_000)
        assert error.value.code == "FILE_TOO_LARGE"
    finally:
        yt_dlp.YoutubeDL = original


def test_worker_marks_every_failure_instead_of_leaving_the_upload_reserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from uuid import uuid4

    from celery.exceptions import SoftTimeLimitExceeded

    from app.workers import song_import as worker

    failed: list[str] = []

    async def pending(upload_id: Any) -> str:
        return "key"

    async def fail(upload_id: Any, code: str) -> None:
        failed.append(code)

    monkeypatch.setattr(worker, "pending_key", pending)
    monkeypatch.setattr(worker, "fail", fail)
    monkeypatch.setattr(worker, "target", lambda query, kind: query)
    monkeypatch.setattr(
        worker,
        "load_settings",
        lambda: SimpleNamespace(upload_max_bytes=100, audio_max_duration_ms=900_000),
    )
    for error, code in [
        (ImportFailed("DURATION_LIMIT"), "DURATION_LIMIT"),
        (SoftTimeLimitExceeded(), "PROCESSING_TIMEOUT"),
        (RuntimeError("boom"), "PROCESSING_UNAVAILABLE"),
    ]:

        def boom(*args: Any, error: BaseException = error, **kwargs: Any) -> Any:
            raise error

        monkeypatch.setattr(worker, "fetch", boom)
        worker.import_song(None, str(uuid4()), "q")
        assert failed[-1] == code


def png(width: int, height: int) -> bytes:
    from io import BytesIO

    from PIL import Image

    output = BytesIO()
    Image.new("RGB", (width, height), (200, 30, 30)).save(output, format="PNG")
    return output.getvalue()


def test_import_cover_prefers_library_art_then_a_square_thumbnail(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from io import BytesIO

    from PIL import Image

    from app.services.music_library import LibraryTrack
    from app.workers import song_import as worker

    song = song_import.FetchedSong(
        tmp_path / "a.m4a",
        "audio/mp4",
        "Медведица",
        "Мумий Тролль",
        200_000,
        None,
        "https://i.ytimg.com/vi/x/maxresdefault.jpg",
    )
    fetched: list[str] = []

    def download(url: str) -> bytes:
        fetched.append(url)
        return png(1280, 720)

    monkeypatch.setattr(worker, "download_cover", download)
    monkeypatch.setattr(
        worker,
        "lookup",
        lambda a, t: LibraryTrack(t, a, None, None, "https://cdn.deezer/1000.jpg", "deezer"),
    )
    assert worker.find_cover(song) is not None
    assert fetched == ["https://cdn.deezer/1000.jpg"]

    fetched.clear()
    monkeypatch.setattr(worker, "lookup", lambda a, t: None)
    cover = worker.find_cover(song)
    assert fetched == ["https://i.ytimg.com/vi/x/maxresdefault.jpg"]
    assert cover is not None
    with Image.open(BytesIO(cover)) as image:
        assert image.width == image.height  # the 16:9 thumbnail was cropped square


def test_a_failing_cover_lookup_never_fails_the_import(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from uuid import uuid4

    from app.workers import song_import as worker

    finished: list[object] = []
    audio = tmp_path / "audio.m4a"
    audio.write_bytes(b"x")
    song = song_import.FetchedSong(audio, "audio/mp4", "T", "A", 1000, None)

    async def pending(upload_id: Any) -> str:
        return "key"

    async def finish(upload_id: Any, song: Any, data: bytes, lyrics: Any, cover: Any) -> None:
        finished.append(cover)

    def broken(song: Any) -> None:
        raise AttributeError("odd library body")

    monkeypatch.setattr(worker, "pending_key", pending)
    monkeypatch.setattr(worker, "finish", finish)
    monkeypatch.setattr(worker, "target", lambda query, kind: query)
    monkeypatch.setattr(worker, "fetch", lambda *args, **kwargs: song)
    monkeypatch.setattr(worker, "find_lyrics", lambda *args: None)
    monkeypatch.setattr(worker, "find_cover", broken)
    monkeypatch.setattr(
        worker,
        "load_settings",
        lambda: SimpleNamespace(upload_max_bytes=100, audio_max_duration_ms=900_000),
    )
    worker.import_song(None, str(uuid4()), "q")
    assert finished == [None]
