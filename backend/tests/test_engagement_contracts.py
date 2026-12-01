import pytest
from pydantic import ValidationError

from app.contracts import models as wire
from app.contracts.ws import event_adapter


def test_chat_text_is_trimmed_and_single_line() -> None:
    assert wire.SendChat.model_validate({"text": "  привет  "}).text == "привет"
    for bad in ("", "   ", "a\nb", "x" * 501):
        with pytest.raises(ValidationError):
            wire.SendChat.model_validate({"text": bad})


def test_rating_is_one_to_five_whole_stars() -> None:
    assert wire.SetRating.model_validate({"stars": 5}).stars == 5
    for bad in (0, 6, 4.5, "3", True):
        with pytest.raises(ValidationError):
            wire.SetRating.model_validate({"stars": bad})


def test_chat_and_rating_events_validate() -> None:
    base = {
        "v": 1,
        "eventId": "00000000-0000-4000-8000-000000000001",
        "serverTimeMs": 1,
        "playbackRevision": 0,
    }
    chat = event_adapter.validate_python(
        {
            **base,
            "type": "chat.message",
            "payload": {
                "id": "00000000-0000-4000-8000-000000000002",
                "participantId": "00000000-0000-4000-8000-000000000003",
                "displayName": "Аня",
                "text": "Привет",
                "createdAt": 1700000000000,
            },
        },
        by_alias=True,
        by_name=False,
    )
    assert chat.type == "chat.message"
    rating = event_adapter.validate_python(
        {
            **base,
            "type": "rating.updated",
            "payload": {
                "trackId": "00000000-0000-4000-8000-000000000004",
                "total": 9,
                "count": 2,
            },
        },
        by_alias=True,
        by_name=False,
    )
    assert rating.type == "rating.updated"
