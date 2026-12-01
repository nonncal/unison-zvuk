import json
from collections.abc import Iterator, Mapping
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from app.config import Settings
from app.contracts.models import DJRequest
from app.db import models as dbm
from app.domain.errors import DomainError
from app.services.dj import ModelReply, build_context, suggest, validate_suggestions
from app.services.groq import Groq


@pytest.fixture
def config(settings: Settings) -> Iterator[Settings]:
    yield settings.model_copy(update={"groq_api_key": SecretStr("mock-provider-key")})


def room_track(track_id: str) -> dict[str, str | None]:
    return {
        "kind": "roomTrack",
        "track_id": track_id,
        "title": None,
        "artist": None,
        "reason": "Подойдёт по настроению",
    }


def response(finish_reason: str = "stop", extra: bool = False) -> httpx.Response:
    item = room_track(str(uuid4()))
    if extra:
        item["url"] = "https://example.com"
    content = json.dumps({"reply": "Вот что можно включить.", "suggestions": [item]})
    return httpx.Response(
        200, json={"choices": [{"finish_reason": finish_reason, "message": {"content": content}}]}
    )


def test_context_contains_only_bounded_music_metadata() -> None:
    track = dbm.Track(
        id=uuid4(),
        title="Ада ada@example.com " + "x" * 200,
        artist="Исполнитель",
        lyrics="Эта строка не покидает Unison",
        duration_ms=180_000,
    )
    absent = uuid4()
    room = dbm.Room(playlist={"trackIds": [str(absent), str(track.id)]})
    old_song = dbm.ListeningHistory(title="Недавно слушали", artist="Квартет", duration_ms=32_000)
    context = build_context(
        room,
        track.id,
        [track],
        [track.id, absent],
        [old_song],
        "Спокойнее https://example.com " + "x" * 600,
        {"❤️": 2},
    )
    assert context.current is not None and context.current.duration_ms == 180_000
    assert "ada@example.com" not in context.current.title and len(context.current.title) == 80
    assert "lyrics" not in repr(context) and "Эта строка" not in repr(context)
    assert context.queue == [f"Исполнитель — {context.current.title}"]
    assert context.recent == [context.current]
    assert "https://" not in context.message and len(context.message) == 500
    assert context.listening_history[0].title == "Недавно слушали"
    assert context.reactions == {"❤️": 2}


def test_message_accepts_multiline_text() -> None:
    prompt = DJRequest.model_validate({"message": "Потише\nи спокойнее"})
    assert prompt.message == "Потише и спокойнее"


def test_unknown_and_duplicate_ids_are_dropped() -> None:
    track = dbm.Track(id=uuid4(), title="Элегия", artist="Квартет", duration_ms=60_000)
    context = build_context(dbm.Room(), None, [track], [], [], "", {})
    item = room_track(str(track.id))
    reply = ModelReply.model_validate(
        {
            "reply": "Начнём с элегии.",
            "suggestions": [room_track(str(uuid4())), item, item],
        }
    )
    result = validate_suggestions(reply, context)
    assert len(result.suggestions) == 1
    assert result.suggestions[0].title == "Элегия"
    with pytest.raises(DomainError, match="DJ_BAD_RESPONSE"):
        validate_suggestions(reply, build_context(dbm.Room(), None, [], [], [], "", {}))


@pytest.mark.parametrize(("finish_reason", "extra"), [("length", False), ("stop", True)])
async def test_groq_rejects_truncated_or_extra_fields(
    config: Settings, finish_reason: str, extra: bool
) -> None:
    def provider(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.groq.com"
        payload = json.loads(request.content)
        assert payload["response_format"]["json_schema"]["strict"] is True
        assert payload["response_format"]["json_schema"]["schema"]["additionalProperties"] is False
        return response(finish_reason, extra)

    async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
        with pytest.raises(DomainError, match="DJ_BAD_RESPONSE"):
            await Groq(config, client).complete("system", "{}", ModelReply)


async def test_groq_retries_rate_limit_and_validates_result(config: Settings) -> None:
    track = dbm.Track(id=uuid4(), title="Прелюдия", artist="И. С. Бах", duration_ms=120_000)
    context = build_context(dbm.Room(), None, [track], [], [], "спокойнее", {})
    attempts = 0

    def provider(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        assert "спокойнее" in json.loads(request.content)["messages"][1]["content"]
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        content = json.dumps(
            {"reply": "Поставим прелюдию.", "suggestions": [room_track(str(track.id))]}
        )
        return httpx.Response(
            200, json={"choices": [{"finish_reason": "stop", "message": {"content": content}}]}
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
        result = await suggest(Groq(config, client), context)
    assert attempts == 2 and result.suggestions[0].title == "Прелюдия"


async def test_groq_absent_key_never_calls_network(settings: Settings) -> None:
    def provider(request: httpx.Request) -> httpx.Response:
        pytest.fail("Groq must not be called without a key")

    async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
        with pytest.raises(DomainError, match="DJ_UNAVAILABLE"):
            await Groq(settings, client).complete("system", "{}", ModelReply)


def reply_with(*items: Mapping[str, object]) -> ModelReply:
    return ModelReply.model_validate({"reply": "Вот что дальше", "suggestions": list(items)})


def test_source_limits_where_songs_come_from() -> None:
    track = dbm.Track(id=uuid4(), title="Песня", artist="Группа", duration_ms=1000)
    room_item = {
        "kind": "roomTrack",
        "track_id": str(track.id),
        "title": None,
        "artist": None,
        "reason": "в комнате",
    }
    web_item = {
        "kind": "external",
        "track_id": None,
        "title": "Кукушка",
        "artist": "Кино",
        "reason": "из сети",
    }
    only_room = build_context(dbm.Room(), None, [track], [], [], "", {}, "room")
    assert [
        s.kind for s in validate_suggestions(reply_with(room_item, web_item), only_room).suggestions
    ] == ["roomTrack"]
    web = build_context(dbm.Room(), None, [track], [], [], "", {}, "youtube")
    assert web.catalog == []
    assert [
        s.kind for s in validate_suggestions(reply_with(room_item, web_item), web).suggestions
    ] == ["external"]


def test_songs_already_suggested_are_not_repeated() -> None:
    context = build_context(dbm.Room(), None, [], [], [], "", {}, "mix", ["кино — Кукушка"])
    fresh = {
        "kind": "external",
        "track_id": None,
        "title": "Звезда",
        "artist": "Кино",
        "reason": "новое",
    }
    again = {
        "kind": "external",
        "track_id": None,
        "title": "Кукушка",
        "artist": "Кино",
        "reason": "повтор",
    }
    result = validate_suggestions(reply_with(again, fresh), context)
    assert [s.title for s in result.suggestions] == ["Звезда"]
    assert context.already_suggested == ["кино — Кукушка"]


def test_artist_repeated_in_title_is_removed() -> None:
    context = build_context(dbm.Room(), None, [], [], [], "", {}, "youtube")
    item = {
        "kind": "external",
        "track_id": None,
        "title": "Звери – До скорой встречи",
        "artist": "Звери",
        "reason": "бодро",
    }
    assert validate_suggestions(reply_with(item), context).suggestions[0].title == (
        "До скорой встречи"
    )


def test_room_source_falls_back_to_fresh_library_tracks() -> None:
    played = dbm.Track(id=uuid4(), title="Старая", artist="Группа", duration_ms=1000)
    fresh = dbm.Track(id=uuid4(), title="Новая", artist="Группа", duration_ms=1000)
    context = build_context(
        dbm.Room(), None, [played, fresh], [], [], "", {}, "room", ["Группа — Старая"]
    )
    outside = {
        "kind": "external",
        "track_id": None,
        "title": "Чужая",
        "artist": "Кто-то",
        "reason": "не из подборки",
    }
    result = validate_suggestions(reply_with(outside), context)
    assert [item.title for item in result.suggestions] == ["Новая"]


def test_room_source_says_when_the_whole_library_is_queued() -> None:
    track = dbm.Track(id=uuid4(), title="Песня", artist="Группа", duration_ms=1000)
    room = dbm.Room(playlist={"trackIds": [str(track.id)]})
    context = build_context(room, None, [track], [], [], "", {}, "room")
    outside = {
        "kind": "external",
        "track_id": None,
        "title": "Чужая",
        "artist": "Кто-то",
        "reason": "не из подборки",
    }
    with pytest.raises(DomainError) as error:
        validate_suggestions(reply_with(outside), context)
    assert error.value.code == "DJ_LIBRARY_EXHAUSTED"


def test_outside_songs_no_library_knows_are_dropped() -> None:
    from app.services.music_library import LibraryTrack

    context = build_context(dbm.Room(), None, [], [], [], "", {}, "youtube")
    real = {
        "kind": "external",
        "track_id": None,
        "title": "Медведица",
        "artist": "Мумий Тролль",
        "reason": "есть",
    }
    fake = {
        "kind": "external",
        "track_id": None,
        "title": "Adagio in G minor",
        "artist": "Томас Лоу",
        "reason": "выдумано",
    }
    library = {
        ("Мумий Тролль", "Медведица"): LibraryTrack(
            "Медведица", "Mumiy Troll", "Морская", 200_000, "https://cdn/x.jpg", "deezer"
        ),
        ("Томас Лоу", "Adagio in G minor"): None,
    }
    result = validate_suggestions(reply_with(real, fake), context, library)
    assert len(result.suggestions) == 1
    kept = result.suggestions[0]
    assert kept.kind == "external"
    # Names stay as the model wrote them; the library adds the cover.
    assert (kept.artist, kept.title, kept.cover_url) == (
        "Мумий Тролль",
        "Медведица",
        "https://cdn/x.jpg",
    )


async def test_library_lookups_run_in_parallel_within_a_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import time

    from app.services import dj

    def slow(artist: str, title: str) -> None:
        time.sleep(0.3 if artist != "медленный" else 3)

    monkeypatch.setattr(dj, "lookup", slow)
    started = time.monotonic()
    found = await dj.confirm([("a", "1"), ("b", "2"), ("медленный", "3")], budget=1)
    assert time.monotonic() - started < 1.5
    assert found == {("a", "1"): None, ("b", "2"): None, ("медленный", "3"): None}


def test_names_compare_across_alphabets() -> None:
    from app.services.music_library import matches, normalize

    assert normalize("Кино") == normalize("Kino")
    assert matches("Мумий Тролль", "Медведица", "Mumiy Troll", "Медведица")
    assert matches("Звери", "До скорой встречи", "Звери", "До скорой встречи!")
    assert not matches("Томас Лоу", "Adagio in G minor", "Tomaso Albinoni", "Adagio in G Minor")


def test_more_than_five_confirmed_songs_are_trimmed() -> None:
    from app.services.music_library import LibraryTrack

    context = build_context(dbm.Room(), None, [], [], [], "", {}, "soundcloud")
    items = [
        {
            "kind": "external",
            "track_id": None,
            "title": f"Песня {i}",
            "artist": f"Группа {i}",
            "reason": "есть",
        }
        for i in range(8)
    ]
    library = {
        (f"Группа {i}", f"Песня {i}"): LibraryTrack(
            f"Песня {i}", f"Группа {i}", None, None, None, "deezer"
        )
        for i in range(8)
    }
    assert len(validate_suggestions(reply_with(*items), context, library).suggestions) == 5


async def test_groq_retries_when_the_model_breaks_the_schema(config: Settings) -> None:
    calls = 0
    good = json.dumps(
        {
            "reply": "Вот",
            "suggestions": [
                {
                    "kind": "external",
                    "track_id": None,
                    "title": "Кукушка",
                    "artist": "Кино",
                    "reason": "есть",
                }
            ],
        }
    )

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(400, json={"error": {"code": "json_validate_failed"}})
        return httpx.Response(
            200,
            json={"choices": [{"finish_reason": "stop", "message": {"content": good}}]},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        reply = await Groq(config, client).complete("s", "c", ModelReply)
    assert calls == 2 and reply.suggestions[0].title == "Кукушка"


@pytest.mark.parametrize(
    "body",
    [
        [1, 2],
        {"data": "x"},
        {"data": [{"title": "Кукушка", "artist": "Кино", "album": "x"}]},
        {"data": [{"title": 5, "artist": {"name": ["Кино"]}, "album": {"cover_xl": 5}}]},
        {"results": [{"trackName": None, "artworkUrl100": 7}]},
    ],
)
def test_odd_library_bodies_never_raise(body: object) -> None:
    from app.services.music_library import lookup

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=body)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert lookup("Кино", "Кукушка", client) is None


def test_library_cover_must_be_text() -> None:
    from app.services.music_library import lookup

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "title": "Кукушка",
                        "artist": {"name": "Кино"},
                        "album": {"cover_xl": 5, "cover_big": "https://cdn/c.jpg"},
                    }
                ]
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        found = lookup("Кино", "Кукушка", client)
    assert found is not None and found.cover_url == "https://cdn/c.jpg"
