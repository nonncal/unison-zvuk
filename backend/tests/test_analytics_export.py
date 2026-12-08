from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from scripts.analytics_export import Event, funnel

T0 = datetime(2026, 1, 1, tzinfo=UTC)


def event(
    name: str,
    room: UUID,
    participant: UUID | None,
    minutes: int = 0,
    user: UUID | None = None,
    **props: Any,
) -> Event:
    return Event(T0 + timedelta(minutes=minutes), name, room, participant, user, props)


def synced_room(host: UUID, guest: UUID, at: int, user: UUID | None = None) -> list[Event]:
    room = uuid4()
    return [
        event("room_created", room, host, at, user),
        event("invite_opened", room, None, at + 1),
        event("join_success", room, guest, at + 2, waited_in_lobby=False),
        event("playback_started", room, host, at + 3, revision=2, ms_since_command=900),
        event("playback_started", room, guest, at + 4, revision=2, ms_since_command=1200),
    ]


def test_funnel_counts_each_step_and_ignores_unmatched_rooms() -> None:
    host, guest = uuid4(), uuid4()
    events = synced_room(host, guest, 0)
    lonely = uuid4()
    events += [event("room_created", lonely, host, 10), event("invite_opened", lonely, None, 11)]
    mismatched = uuid4()
    events += [
        event("room_created", mismatched, host, 20),
        event("join_success", mismatched, guest, 21),
        event("playback_started", mismatched, host, 22, revision=1),
        event("playback_started", mismatched, guest, 23, revision=2),
    ]
    events += [
        event("join_failed", lonely, None, 12, code="ROOM_FULL"),
        event("invite_opened", uuid4(), None),
    ]
    result = funnel(events)
    assert (result.rooms_created, result.invite_opened) == (3, 2)
    assert (result.guest_joined, result.pair_synced) == (2, 1)
    assert result.join_failed == {"ROOM_FULL": 1}


def test_repeat_counts_hosts_with_two_synced_rooms_inside_the_window() -> None:
    user = uuid4()
    day = 24 * 60
    events = synced_room(uuid4(), uuid4(), 0, user) + synced_room(uuid4(), uuid4(), 3 * day, user)
    events += synced_room(uuid4(), uuid4(), 0, uuid4()) + synced_room(
        uuid4(), uuid4(), 30 * day, uuid4()
    )
    host = uuid4()
    events += synced_room(host, uuid4(), 0) + synced_room(host, uuid4(), 5 * day)
    result = funnel(events, repeat_days=14)
    assert result.hosts_with_synced_room == 4
    assert result.repeat_hosts == 2
    assert funnel(events, repeat_days=2).repeat_hosts == 0


def test_two_starts_by_one_participant_are_not_a_pair() -> None:
    room, host = uuid4(), uuid4()
    events = [
        event("room_created", room, host),
        event("playback_started", room, host, 1, revision=1),
        event("playback_started", room, host, 2, revision=1),
    ]
    assert funnel(events).pair_synced == 0
