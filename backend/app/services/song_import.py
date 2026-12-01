"""Song lookup by link or search query (yt-dlp) and lyrics lookup (LRCLIB)."""

import ipaddress
import re
import socket
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx
from celery.exceptions import SoftTimeLimitExceeded

SearchSource = Literal["youtube", "soundcloud"]

SEARCH_PREFIX: dict[SearchSource, str] = {"youtube": "ytsearch", "soundcloud": "scsearch"}
CONTENT_TYPES = {
    "m4a": "audio/mp4",
    "mp4": "audio/mp4",
    "mp3": "audio/mpeg",
    "webm": "audio/webm",
    "ogg": "audio/ogg",
    "opus": "audio/ogg",
    "wav": "audio/wav",
}
AUDIO_FORMAT = (
    "bestaudio[ext=m4a]/bestaudio[ext=mp3]/bestaudio[ext=webm]/bestaudio[ext=ogg]"
    "/bestaudio[ext=opus]/bestaudio"
)
LRCLIB = "https://lrclib.net/api"
USER_AGENT = "Unison/0.1 (listen-together web app)"
NOISE = re.compile(
    r"\s*[\(\[][^)\]]*(official|video|audio|lyric|lyrics|клип|текст|hd|hq|4k|mv|visuali[sz]er)"
    r"[^)\]]*[\)\]]",
    re.IGNORECASE,
)


class ImportFailed(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class SongCandidate:
    title: str
    artist: str
    duration_ms: int | None
    url: str
    thumbnail_url: str | None


@dataclass(frozen=True)
class FetchedSong:
    path: Path
    content_type: str
    title: str
    artist: str
    duration_ms: int | None
    page_url: str | None
    thumbnail_url: str | None = None


def is_url(query: str) -> bool:
    return query.lower().startswith(("http://", "https://"))


def is_public(address: str) -> bool:
    return ipaddress.ip_address(address.split("%")[0]).is_global


def public_url(url: str) -> str:
    """Reject links that point to the server's own network (first line of the SSRF guard)."""
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise ImportFailed("IMPORT_INVALID_URL")
    if parts.username or parts.password or parts.port not in {None, 80, 443}:
        raise ImportFailed("IMPORT_INVALID_URL")
    try:
        addresses = {str(info[4][0]) for info in socket.getaddrinfo(parts.hostname, None)}
    except (socket.gaierror, UnicodeError) as error:
        raise ImportFailed("IMPORT_INVALID_URL") from error
    if not all(is_public(address) for address in addresses):
        raise ImportFailed("IMPORT_INVALID_URL")
    return url


# Second line of the SSRF guard. yt-dlp follows redirects and fetches URLs found inside
# pages and manifests, and resolves hosts itself (DNS rebinding). Every connection goes
# through socket.getaddrinfo, so in the download thread it only returns public addresses.
_guard = threading.local()
_original_getaddrinfo = socket.getaddrinfo


def _guarded_getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
    results = _original_getaddrinfo(host, *args, **kwargs)
    if not getattr(_guard, "active", False):
        return results
    allowed = [item for item in results if is_public(str(item[4][0]))]
    if not allowed:
        raise socket.gaierror(socket.EAI_NONAME, "Private address blocked for song import")
    return allowed


socket.getaddrinfo = _guarded_getaddrinfo


@contextmanager
def public_network_only() -> Iterator[None]:
    """Within this block, the current thread can only connect to public addresses."""
    previous = getattr(_guard, "active", False)
    _guard.active = True
    try:
        yield
    finally:
        _guard.active = previous


def target(query: str, source: SearchSource = "youtube") -> str:
    query = query.strip()
    if is_url(query):
        return public_url(query)
    return f"{SEARCH_PREFIX[source]}1:{query}"


def split_title(info: dict[str, Any]) -> tuple[str, str]:
    title = str(info.get("track") or info.get("title") or "").strip()
    artist = str(info.get("artist") or info.get("creator") or "").strip()
    if not artist and " - " in title:
        artist, title = (part.strip() for part in title.split(" - ", 1))
    if not artist:
        artist = str(info.get("uploader") or info.get("channel") or "").strip()
        artist = artist.removesuffix(" - Topic").removesuffix("VEVO").strip()
    title = NOISE.sub("", title).strip() or title
    return title[:200] or "Без названия", artist[:200]


def duration_ms(info: dict[str, Any]) -> int | None:
    value = info.get("duration")
    return int(float(value) * 1000) if isinstance(value, int | float) and value > 0 else None


def base_options() -> dict[str, Any]:
    return {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "cachedir": False,
        "socket_timeout": 15,
        "retries": 2,
        "extractor_retries": 1,
        "http_headers": {"User-Agent": USER_AGENT},
    }


def search(query: str, source: SearchSource = "youtube", limit: int = 5) -> list[SongCandidate]:
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    options = base_options() | {"extract_flat": "in_playlist", "skip_download": True}
    try:
        with public_network_only(), YoutubeDL(options) as ydl:
            result = ydl.extract_info(f"{SEARCH_PREFIX[source]}{limit}:{query}", download=False)
    except DownloadError as error:
        raise ImportFailed("IMPORT_UNAVAILABLE") from error
    found: list[SongCandidate] = []
    for entry in (result or {}).get("entries") or []:
        url = entry.get("webpage_url") or entry.get("url")
        if not isinstance(url, str) or not is_url(url):
            continue
        title, artist = split_title(entry)
        thumbs = entry.get("thumbnails") or []
        thumbnail = entry.get("thumbnail") or (thumbs[-1].get("url") if thumbs else None)
        found.append(
            SongCandidate(
                title=title,
                artist=artist,
                duration_ms=duration_ms(entry),
                url=url,
                thumbnail_url=thumbnail if isinstance(thumbnail, str) else None,
            )
        )
    return found


def fetch(resolved: str, directory: Path, *, max_bytes: int, max_duration_ms: int) -> FetchedSong:
    """Download audio for a target from :func:`target` (a checked URL or a search key)."""
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError, match_filter_func

    seconds = max_duration_ms // 1000
    oversized = False

    def limit_size(progress: dict[str, Any]) -> None:
        # max_filesize only works when the size is declared; streams are capped here.
        nonlocal oversized
        if int(progress.get("downloaded_bytes") or 0) > max_bytes:
            oversized = True
            raise ValueError("Song is larger than the upload limit")

    options = base_options() | {
        "progress_hooks": [limit_size],
        "concurrent_fragment_downloads": 1,
        "format": AUDIO_FORMAT,
        "outtmpl": str(directory / "audio.%(ext)s"),
        "max_filesize": max_bytes,
        "match_filter": match_filter_func(f"!is_live & duration <=? {seconds}"),
        "restrictfilenames": True,
        "overwrites": True,
    }
    try:
        with public_network_only(), YoutubeDL(options) as ydl:
            info = ydl.extract_info(resolved, download=True)
    except SoftTimeLimitExceeded:
        raise
    except Exception as error:
        if oversized:
            raise ImportFailed("FILE_TOO_LARGE") from error
        if not isinstance(error, DownloadError):
            raise ImportFailed("IMPORT_UNAVAILABLE") from error
        message = str(error).lower()
        if "does not pass filter" in message or "duration" in message:
            raise ImportFailed("DURATION_LIMIT") from error
        if "larger than max-filesize" in message:
            raise ImportFailed("FILE_TOO_LARGE") from error
        raise ImportFailed("IMPORT_UNAVAILABLE") from error
    if not info:
        raise ImportFailed("IMPORT_NOT_FOUND")
    if info.get("entries") is not None:
        entries = [entry for entry in info["entries"] if entry]
        if not entries:
            raise ImportFailed("IMPORT_NOT_FOUND")
        info = entries[0]
    files = [path for path in directory.glob("audio.*") if not path.name.endswith(".part")]
    if not files:
        # max_filesize and match_filter skip the download without raising.
        length = duration_ms(info)
        if length and length > max_duration_ms:
            raise ImportFailed("DURATION_LIMIT")
        raise ImportFailed("FILE_TOO_LARGE")
    path = files[0]
    content_type = CONTENT_TYPES.get(path.suffix.lstrip(".").lower())
    if content_type is None:
        raise ImportFailed("UNSUPPORTED_MEDIA")
    size = path.stat().st_size
    if size == 0:
        raise ImportFailed("MEDIA_INVALID")
    if size > max_bytes:
        raise ImportFailed("FILE_TOO_LARGE")
    title, artist = split_title(info)
    page = info.get("webpage_url") or info.get("original_url")
    thumbnail = info.get("thumbnail")
    return FetchedSong(
        path=path,
        content_type=content_type,
        title=title,
        artist=artist,
        duration_ms=duration_ms(info),
        page_url=page[:512] if isinstance(page, str) and is_url(page) else None,
        thumbnail_url=thumbnail if isinstance(thumbnail, str) and is_url(thumbnail) else None,
    )


def find_lyrics(
    artist: str, title: str, length_ms: int | None, client: httpx.Client | None = None
) -> str | None:
    """Synced lyrics if LRCLIB has them, plain text otherwise. Never raises."""
    own = client is None
    http = client or httpx.Client(
        timeout=8, headers={"User-Agent": USER_AGENT}, follow_redirects=True
    )
    try:
        candidates: list[dict[str, Any]] = []
        if artist and title:
            params: dict[str, str | int] = {"artist_name": artist, "track_name": title}
            if length_ms:
                params["duration"] = round(length_ms / 1000)
            response = http.get(f"{LRCLIB}/get", params=params)
            if response.status_code == 200 and isinstance(response.json(), dict):
                candidates.append(response.json())
        if not any(item.get("syncedLyrics") for item in candidates):
            response = http.get(f"{LRCLIB}/search", params={"q": f"{artist} {title}".strip()})
            if response.status_code == 200 and isinstance(response.json(), list):
                found = [item for item in response.json() if isinstance(item, dict)]
                if length_ms:
                    found = [
                        item
                        for item in found
                        if not item.get("duration")
                        or abs(float(item["duration"]) * 1000 - length_ms) <= 8000
                    ] or found
                candidates.extend(found[:5])
        for key in ("syncedLyrics", "plainLyrics"):
            for item in candidates:
                text = item.get(key)
                if isinstance(text, str) and text.strip() and not item.get("instrumental"):
                    return text
        return None
    except (httpx.HTTPError, ValueError):
        return None
    finally:
        if own:
            http.close()
