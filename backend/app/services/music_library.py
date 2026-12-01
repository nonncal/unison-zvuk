"""Real-world music libraries (Deezer, then iTunes) to confirm a song exists and find its art.

The AI DJ must not invent songs: every outside suggestion is looked up here and kept only
when a library has a matching recording. Imports use the same lookup for album covers.
Both APIs are public, need no key, and only receive an artist and a title.
"""

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

import httpx

USER_AGENT = "Unison/0.1 (listen-together web app)"
DEEZER = "https://api.deezer.com/search"
ITUNES = "https://itunes.apple.com/search"
# Per request, all phases together; a lookup makes at most four requests.
TIMEOUT = httpx.Timeout(3.0, connect=2.0)

CYRILLIC = dict(
    zip(
        "абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
        "a b v g d e e zh z i y k l m n o p r s t u f h ts ch sh sch  y  e yu ya".split(" "),
        strict=True,
    )
)
BRACKETS = re.compile(r"[\(\[][^)\]]*[\)\]]")
FEATURING = re.compile(r"\s(feat\.?|ft\.?|featuring|при уч\.?)\s.*$", re.IGNORECASE)


@dataclass(frozen=True)
class LibraryTrack:
    title: str
    artist: str
    album: str | None
    duration_ms: int | None
    cover_url: str | None
    source: str


def normalize(text: str) -> str:
    """Comparable form: lower case, Latin letters, no brackets, "feat." or punctuation."""
    text = FEATURING.sub("", BRACKETS.sub(" ", text.casefold()))
    text = "".join(CYRILLIC.get(char, char) for char in text)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def similar(left: str, right: str) -> float:
    a, b = normalize(left), normalize(right)
    if not a or not b:
        return 0.0
    if a == b or (min(len(a), len(b)) >= 4 and (a in b or b in a)):
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


def matches(artist: str, title: str, found_artist: str, found_title: str) -> bool:
    return similar(title, found_title) >= 0.8 and similar(artist, found_artist) >= 0.7


def as_dict(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def as_text(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def items_of(response: httpx.Response, key: str) -> list[dict[str, Any]]:
    """Result items, or nothing for any unexpected body: libraries are outside our control."""
    if response.status_code != 200:
        return []
    try:
        body = response.json()
    except ValueError:
        return []
    items = as_dict(body).get(key)
    return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []


def deezer(client: httpx.Client, artist: str, title: str) -> list[LibraryTrack]:
    query = f'artist:"{artist}" track:"{title}"'
    items = items_of(client.get(DEEZER, params={"q": query, "limit": 5}), "data")
    if not items:
        items = items_of(client.get(DEEZER, params={"q": f"{artist} {title}", "limit": 5}), "data")
    found = []
    for item in items:
        album = as_dict(item.get("album"))
        duration = item.get("duration")
        found.append(
            LibraryTrack(
                title=as_text(item.get("title")) or "",
                artist=as_text(as_dict(item.get("artist")).get("name")) or "",
                album=as_text(album.get("title")),
                duration_ms=int(duration) * 1000 if isinstance(duration, int) else None,
                cover_url=as_text(album.get("cover_xl")) or as_text(album.get("cover_big")),
                source="deezer",
            )
        )
    return found


def itunes(client: httpx.Client, artist: str, title: str) -> list[LibraryTrack]:
    params: dict[str, str | int] = {"term": f"{artist} {title}", "entity": "song", "limit": 5}
    found = []
    for item in items_of(client.get(ITUNES, params=params), "results"):
        art = as_text(item.get("artworkUrl100"))
        duration = item.get("trackTimeMillis")
        found.append(
            LibraryTrack(
                title=as_text(item.get("trackName")) or "",
                artist=as_text(item.get("artistName")) or "",
                album=as_text(item.get("collectionName")),
                duration_ms=duration if isinstance(duration, int) else None,
                cover_url=art.replace("100x100bb", "600x600bb") if art else None,
                source="itunes",
            )
        )
    return found


def lookup(artist: str, title: str, client: httpx.Client | None = None) -> LibraryTrack | None:
    """The library recording matching an artist and title, or None. Never raises."""
    if not artist.strip() or not title.strip():
        return None
    own = client is None
    http = client or httpx.Client(
        timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}, follow_redirects=True
    )
    try:
        for search in (deezer, itunes):
            for _ in range(2):  # one retry: public APIs drop the odd request
                try:
                    found = search(http, artist, title)
                except Exception:  # noqa: BLE001 - an outside API must never break us
                    continue
                for item in found:
                    if matches(artist, title, item.artist, item.title):
                        return item
                break
        return None
    finally:
        if own:
            http.close()


def download_cover(url: str, client: httpx.Client | None = None) -> bytes | None:
    """Album art from a library CDN, at most 5 MB. Never raises."""
    if not url.startswith("https://"):
        return None
    own = client is None
    http = client or httpx.Client(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT})
    try:
        with http.stream("GET", url) as response:
            if response.status_code != 200:
                return None
            data = bytearray()
            for chunk in response.iter_bytes():
                data.extend(chunk)
                if len(data) > 5 * 1024 * 1024:
                    return None
            return bytes(data)
    except httpx.HTTPError:
        return None
    finally:
        if own:
            http.close()
