"""Dump product analytics events to CSV and print the pilot funnel.

    cd backend
    UNISON_ENV_FILE=../../unison-runtime/local.env uv run python -m scripts.analytics_export \
        --out events.csv --days 30 --repeat-days 14

Rooms whose title starts with "[test]" (case-insensitive) are excluded unless --include-test.
The CSV holds ids, timestamps, event names and allowlisted props: no names, e-mails or IPs.
user_id is pseudonymous (it maps to an account), so treat the file as personal data.
"""

import argparse
import asyncio
import csv
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

if __package__ in (None, ""):  # allow `python scripts/analytics_export.py`
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

from app.config import load_settings  # noqa: E402
from app.db.models import AnalyticsEvent  # noqa: E402

COLUMNS = (
    "id",
    "created_at",
    "name",
    "room_id",
    "participant_id",
    "user_id",
    "props",
    "is_test",
    "build",
)


@dataclass(frozen=True)
class Event:
    created_at: datetime
    name: str
    room_id: UUID
    participant_id: UUID | None
    user_id: UUID | None
    props: dict[str, Any]


@dataclass(frozen=True)
class Funnel:
    rooms_created: int
    invite_opened: int
    guest_joined: int
    pair_synced: int
    repeat_hosts: int
    hosts_with_synced_room: int
    join_failed: dict[str, int]
    upload_ok: int
    upload_failed: int


def synced_rooms(events: list[Event]) -> dict[UUID, datetime]:
    """Rooms where two participants started the same revision; value is when the pair formed."""
    starts: dict[tuple[UUID, Any], dict[UUID, datetime]] = defaultdict(dict)
    for event in events:
        if event.name == "playback_started" and event.participant_id is not None:
            key = (event.room_id, event.props.get("revision"))
            first = starts[key].get(event.participant_id)
            if first is None or event.created_at < first:
                starts[key][event.participant_id] = event.created_at
    result: dict[UUID, datetime] = {}
    for (room_id, _), participants in starts.items():
        if len(participants) >= 2:
            formed = sorted(participants.values())[1]
            if room_id not in result or formed < result[room_id]:
                result[room_id] = formed
    return result


def funnel(events: list[Event], repeat_days: int = 14) -> Funnel:
    created = {e.room_id: e for e in events if e.name == "room_created"}
    # Only rooms that entered the funnel count; stray events of unknown rooms are ignored.
    scoped = [e for e in events if e.room_id in created]
    opened = {e.room_id for e in scoped if e.name == "invite_opened"}
    guests = {
        e.room_id
        for e in scoped
        if e.name == "join_success" and e.participant_id != created[e.room_id].participant_id
    }
    synced = synced_rooms(scoped)
    by_host: dict[Any, list[datetime]] = defaultdict(list)
    for room_id, formed in synced.items():
        host = created[room_id]
        key = host.user_id or host.participant_id
        if key is not None:
            by_host[key].append(formed)
    window = timedelta(days=repeat_days)
    repeat = sum(
        1
        for times in by_host.values()
        if any(b - a <= window for a, b in zip(sorted(times), sorted(times)[1:], strict=False))
    )
    failures: dict[str, int] = defaultdict(int)
    for e in scoped:
        if e.name == "join_failed":
            failures[str(e.props.get("code"))] += 1
    uploads = [e for e in scoped if e.name == "upload_result"]
    return Funnel(
        rooms_created=len(created),
        invite_opened=len(opened),
        guest_joined=len(guests),
        pair_synced=len(synced),
        repeat_hosts=repeat,
        hosts_with_synced_room=len(by_host),
        join_failed=dict(sorted(failures.items())),
        upload_ok=sum(1 for e in uploads if e.props.get("ok")),
        upload_failed=sum(1 for e in uploads if not e.props.get("ok")),
    )


def render(result: Funnel, repeat_days: int) -> str:
    def step(label: str, count: int, base: int) -> str:
        share = f"{count / base:6.1%}" if base else "     -"
        return f"{label:<46}{count:>6}  {share}"

    lines = [
        step("rooms created", result.rooms_created, result.rooms_created),
        step("  invite opened", result.invite_opened, result.rooms_created),
        step("  guest joined (join_success)", result.guest_joined, result.rooms_created),
        step(
            "  pair synced (2 playback_started, same rev)", result.pair_synced, result.rooms_created
        ),
        step(
            f"hosts with >=2 synced rooms within {repeat_days} d",
            result.repeat_hosts,
            result.hosts_with_synced_room,
        ),
        f"(hosts with a synced room: {result.hosts_with_synced_room})",
        f"uploads ok / failed: {result.upload_ok} / {result.upload_failed}",
        f"join_failed by code: {json.dumps(result.join_failed, ensure_ascii=False)}",
    ]
    return "\n".join(lines)


async def fetch(days: int | None, include_test: bool) -> list[AnalyticsEvent]:
    engine = create_async_engine(load_settings().database_url)
    try:
        statement = select(AnalyticsEvent).order_by(AnalyticsEvent.created_at)
        if not include_test:
            statement = statement.where(AnalyticsEvent.is_test.is_(False))
        if days is not None:
            statement = statement.where(
                AnalyticsEvent.created_at >= datetime.now(UTC) - timedelta(days=days)
            )
        async with async_sessionmaker(engine, expire_on_commit=False)() as db:
            return list((await db.scalars(statement)).all())
    finally:
        await engine.dispose()


def write_csv(path: Path, rows: list[AnalyticsEvent]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        for row in rows:
            writer.writerow(
                [
                    row.id,
                    row.created_at.isoformat(),
                    row.name,
                    row.room_id,
                    row.participant_id or "",
                    row.user_id or "",
                    json.dumps(row.props, ensure_ascii=False, sort_keys=True),
                    str(row.is_test).lower(),
                    row.build or "",
                ]
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--out", type=Path, default=Path("analytics-events.csv"))
    parser.add_argument("--days", type=int, default=None, help="only the last N days")
    parser.add_argument("--repeat-days", type=int, default=14, help="window for the repeat metric")
    parser.add_argument("--include-test", action="store_true", help="keep [test] rooms")
    args = parser.parse_args()
    rows = asyncio.run(fetch(args.days, args.include_test))
    write_csv(args.out, rows)
    events = [
        Event(r.created_at, r.name, r.room_id, r.participant_id, r.user_id, r.props) for r in rows
    ]
    print(f"{len(rows)} events written to {args.out}")
    print(render(funnel(events, args.repeat_days), args.repeat_days))


if __name__ == "__main__":
    main()
