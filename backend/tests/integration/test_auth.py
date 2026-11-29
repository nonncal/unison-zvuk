import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.db import models as dbm
from tests.integration.test_rooms import clients as clients
from tests.integration.test_rooms import create

pytestmark = pytest.mark.integration
CREDENTIALS = {"email": "person@example.com", "password": "moonlight-42"}


async def test_registration_links_existing_room_without_breaking_guest_entry(
    clients: list[AsyncClient], database: AsyncEngine
) -> None:
    host, guest, old_cookie, _ = clients
    room_id, token = await create(host)
    old_cookie.cookies.clear()
    old_cookie.cookies.set("unison_session", host.cookies["unison_session"])
    assert (await host.get("/api/v1/auth/me")).json() == {"user": None}
    missing_csrf = await host.post(
        "/api/v1/auth/register",
        json={**CREDENTIALS, "displayName": "Анна Иванова"},
        headers={"X-CSRF-Token": "invalid"},
    )
    assert missing_csrf.status_code == 403
    response = await host.post(
        "/api/v1/auth/register",
        json={**CREDENTIALS, "email": "Person@Example.com", "displayName": "Анна Иванова"},
    )
    assert response.status_code == 201, response.text
    auth = response.json()
    host.headers["X-CSRF-Token"] = auth["csrfToken"]
    assert auth["user"]["email"] == CREDENTIALS["email"] and auth["user"]["initials"] == "АИ"
    assert old_cookie.cookies["unison_session"] != host.cookies["unison_session"]
    assert (await old_cookie.get(f"/api/v1/rooms/{room_id}")).status_code == 401
    assert (await host.get("/api/v1/auth/me")).json() == {"user": auth["user"]}

    joined = await guest.post(
        f"/api/v1/rooms/{room_id}/entry", json={"inviteToken": token, "displayName": "Гость"}
    )
    assert joined.status_code == 200 and joined.json()["status"] == "admitted"
    participants = joined.json()["membership"]["snapshot"]["participants"]
    assert {item["displayName"] for item in participants} == {"Анна Иванова", "Гость"}
    assert CREDENTIALS["email"] not in joined.text
    async with async_sessionmaker(database)() as db:
        user = await db.scalar(select(dbm.User))
        assert user is not None and user.password_hash.startswith("$argon2id$")
        assert CREDENTIALS["password"] not in user.password_hash
        session = await db.scalar(select(dbm.Session).where(dbm.Session.user_id == user.id))
        participant = await db.scalar(select(dbm.Participant).where(dbm.Participant.role == "host"))
        assert session and participant and participant.user_id == user.id
        assert participant.session_id == session.id


async def test_login_logout_resume_and_delete_account(clients: list[AsyncClient]) -> None:
    host, another_browser, stale, outsider = clients
    room_id, _ = await create(host)
    response = await host.post(
        "/api/v1/auth/register", json={**CREDENTIALS, "displayName": "Анна Иванова"}
    )
    assert response.status_code == 201
    host.headers["X-CSRF-Token"] = response.json()["csrfToken"]
    for credentials in [
        {**CREDENTIALS, "password": "incorrect-password"},
        {**CREDENTIALS, "email": "missing@example.com"},
    ]:
        denied = await another_browser.post("/api/v1/auth/login", json=credentials)
        assert denied.status_code == 401
        assert denied.json()["error"]["message"] == "Неверный email или пароль"
    stale.cookies.clear()
    stale.cookies.set("unison_session", host.cookies["unison_session"])
    assert (await host.post("/api/v1/auth/logout")).status_code == 204
    assert (await stale.get("/api/v1/auth/me")).json() == {"user": None}
    assert (await stale.get(f"/api/v1/rooms/{room_id}")).status_code == 401

    response = await another_browser.post("/api/v1/auth/login", json=CREDENTIALS)
    assert response.status_code == 200
    another_browser.headers["X-CSRF-Token"] = response.json()["csrfToken"]
    rooms = await another_browser.get("/api/v1/rooms")
    assert [item["id"] for item in rooms.json()["items"]] == [room_id]
    result = await another_browser.post(f"/api/v1/rooms/{room_id}/resume", json={})
    assert result.status_code == 200 and result.json()["role"] == "host"
    assert (await outsider.get("/api/v1/auth/history")).status_code == 403
    assert (await another_browser.get("/api/v1/auth/history")).json() == {"items": []}
    assert (
        await another_browser.request(
            "DELETE",
            "/api/v1/auth/me",
            json={
                "password": CREDENTIALS["password"],
            },
        )
    ).status_code == 204
    assert (await another_browser.get("/api/v1/auth/me")).json() == {"user": None}
    assert (await outsider.post("/api/v1/auth/login", json=CREDENTIALS)).status_code == 401


async def test_dj_is_unavailable_without_key_and_requires_membership(
    clients: list[AsyncClient],
) -> None:
    host, outsider, *_ = clients
    room_id, _ = await create(host)
    assert (await outsider.post(f"/api/v1/rooms/{room_id}/dj", json={})).status_code == 403
    reply = await host.post(f"/api/v1/rooms/{room_id}/dj", json={})
    assert reply.status_code == 503 and reply.json()["error"]["code"] == "DJ_UNAVAILABLE"
