from typing import Any
from uuid import uuid4

import pytest

from app.config import Settings
from app.services.analytics import Analytics, is_test_title, user_agent_family


@pytest.mark.parametrize(
    ("agent", "family"),
    [
        (
            "Mozilla/5.0 (Linux; Android 14) Chrome/124 Mobile Safari/537.36 Telegram-Android/10",
            "telegram",
        ),
        ("Mozilla/5.0 (Linux; Android 13) Chrome/120 VKAndroidApp/7.3", "vk"),
        ("Mozilla/5.0 (iPhone) AppleWebKit Mobile/15E148 WhatsApp/2.24", "whatsapp"),
        ("Mozilla/5.0 (iPhone) Mobile/15E148 Instagram 320.0", "instagram"),
        ("Mozilla/5.0 (Windows NT 10.0) Chrome/124 Safari/537.36 Edg/124", "edge"),
        ("Mozilla/5.0 (Windows NT 10.0) Chrome/124 Safari/537.36 YaBrowser/24", "yandex"),
        ("Mozilla/5.0 (Windows NT 10.0) Chrome/124 Safari/537.36 OPR/110", "opera"),
        ("Mozilla/5.0 (Linux) SamsungBrowser/24 Chrome/117 Safari/537.36", "samsung"),
        ("Mozilla/5.0 (Windows NT 10.0; rv:125.0) Gecko/20100101 Firefox/125.0", "firefox"),
        ("Mozilla/5.0 (X11; Linux) AppleWebKit Chrome/124 Safari/537.36", "chrome"),
        ("Mozilla/5.0 (Macintosh) AppleWebKit/605 Version/17 Safari/605.1.15", "safari"),
        ("curl/8.0", "other"),
        (None, "other"),
    ],
)
def test_user_agent_family_never_returns_raw_agent(agent: str | None, family: str) -> None:
    assert user_agent_family(agent) == family


def test_test_rooms_are_marked_case_insensitively() -> None:
    assert is_test_title("[test] smoke") and is_test_title("[TeSt]x") and is_test_title(" [Test] a")
    assert not is_test_title("Test room") and not is_test_title(None)
    assert not is_test_title("a [test]")


class BrokenSessions:
    def begin(self) -> Any:
        raise ConnectionError("database is down")


async def test_failed_write_is_swallowed(settings: Settings) -> None:
    analytics = Analytics(BrokenSessions(), settings)  # type: ignore[arg-type]
    await analytics.record("room_created", uuid4(), title="x")
    await analytics.purge()
