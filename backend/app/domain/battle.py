"""Karaoke battle kept in the room's playlist document, so every write holds the room lock.

Singers take turns on verses of a song with synced lyrics. Each singer's browser scores
their own turns from the microphone (voice on the lyric lines and steady pitch); the room
then votes. The final total is the average singing score plus 20 points per vote.
"""

import json
from copy import deepcopy
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts import models as wire
from app.db import models as dbm
from app.domain.errors import DomainError
from app.domain.playlist import editor, ready_track
from app.domain.rooms import milliseconds

VERSE_GAP_MS = 3_500
VERSE_MAX_LINES = 4
MAX_TURNS = 40
VOTE_POINTS = 20


def verses(lines: list[dict[str, Any]], duration_ms: int) -> list[tuple[int, int]]:
    """Group synced lines into verses: split on long pauses or every few lines."""
    sung = [line for line in lines if str(line.get("text", "")).strip()]
    gaps = sorted(int(b["t"]) - int(a["t"]) for a, b in zip(sung, sung[1:], strict=False))
    # A pause counts as a verse break when it is clearly longer than this song's usual gap.
    threshold = max(VERSE_GAP_MS, int(1.8 * gaps[len(gaps) // 2])) if gaps else VERSE_GAP_MS
    groups: list[list[dict[str, Any]]] = []
    for line in sung:
        if (
            not groups
            or len(groups[-1]) >= VERSE_MAX_LINES
            or int(line["t"]) - int(groups[-1][-1]["t"]) >= threshold
        ):
            groups.append([])
        groups[-1].append(line)
    if len(groups) > MAX_TURNS:
        size = -(-len(sung) // MAX_TURNS)
        groups = [sung[i : i + size] for i in range(0, len(sung), size)]
    starts = [int(group[0]["t"]) for group in groups]
    return [
        (start, starts[i + 1] if i + 1 < len(starts) else duration_ms)
        for i, start in enumerate(starts)
        if start < duration_ms
    ]


def current(room: dbm.Room) -> dict[str, Any]:
    battle = (room.playlist or {}).get("battle")
    if not battle:
        raise DomainError("BATTLE_NOT_FOUND", "Баттл не запущен", 404)
    return deepcopy(battle)


def save(room: dbm.Room, battle: dict[str, Any] | None) -> None:
    playlist = deepcopy(room.playlist or {})
    if battle is None:
        playlist.pop("battle", None)
    else:
        stored = wire.Battle.model_validate(public(battle)).model_dump(mode="json", by_alias=True)
        # Who voted for whom stays on the server; the room sees only counts and voter ids.
        stored["votes"] = dict(battle.get("votes", {}))
        playlist["battle"] = stored
    room.playlist = playlist


def tally(battle: dict[str, Any]) -> None:
    for singer in battle["singers"]:
        sid = singer["participantId"]
        scores = [
            t["score"]
            for t in battle["turns"]
            if t["singerId"] == sid and t.get("score") is not None
        ]
        own_turns = sum(t["singerId"] == sid for t in battle["turns"])
        # Unsung turns count as zero, so skipping a verse does not raise the average.
        singer["turnsScored"] = len(scores)
        singer["singingScore"] = round(sum(scores) / own_turns) if own_turns else 0
        singer["votes"] = sum(v == sid for v in battle.get("votes", {}).values())
        singer["total"] = singer["singingScore"] + VOTE_POINTS * singer["votes"]
    battle["voterIds"] = list(battle.get("votes", {}).keys())


def public(battle: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in battle.items() if k != "votes"}


async def start(
    db: AsyncSession, room: dbm.Room, actor: dbm.Participant, payload: wire.StartBattle
) -> None:
    editor(room, actor)
    existing = (room.playlist or {}).get("battle")
    if existing and existing.get("status") != "finished":
        raise DomainError("BATTLE_IN_PROGRESS", "Сначала завершите текущий баттл", 409)
    if not 2 <= len(payload.singer_ids) <= 4:
        raise DomainError("VALIDATION_ERROR", "В баттле поют от двух до четырёх человек", 422)
    if len(set(payload.singer_ids)) != len(payload.singer_ids):
        raise DomainError("VALIDATION_ERROR", "Участник указан дважды", 422)
    track = await ready_track(db, room, payload.track_id)
    document = json.loads(track.lyrics) if track.lyrics else None
    if not document or document.get("kind") != "synced":
        raise DomainError(
            "BATTLE_NEEDS_LYRICS", "Для баттла нужна песня с текстом, идущим в такт", 409
        )
    assert track.duration_ms is not None
    blocks = verses(document.get("lines") or [], track.duration_ms)
    if len(blocks) < 2:
        raise DomainError("BATTLE_NEEDS_LYRICS", "В тексте слишком мало куплетов", 409)
    members = {
        p.id: p
        for p in (
            await db.scalars(
                select(dbm.Participant).where(
                    dbm.Participant.room_id == room.id,
                    dbm.Participant.id.in_(payload.singer_ids),
                    dbm.Participant.left_at.is_(None),
                )
            )
        ).all()
    }
    if len(members) != len(payload.singer_ids):
        raise DomainError("NOT_FOUND", "Кого-то из певцов нет в комнате", 404)
    singers = [members[sid] for sid in payload.singer_ids]
    battle: dict[str, Any] = {
        "id": str(uuid4()),
        "status": "singing",
        "trackId": str(track.id),
        "singers": [{"participantId": str(p.id), "displayName": p.display_name} for p in singers],
        "turns": [
            {"singerId": str(singers[i % len(singers)].id), "startMs": a, "endMs": b}
            for i, (a, b) in enumerate(blocks)
        ],
        "votes": {},
        "startedAt": milliseconds(datetime.now(UTC)),
    }
    tally(battle)
    save(room, battle)


def score(room: dbm.Room, actor: dbm.Participant, payload: wire.BattleTurnScore) -> None:
    battle = current(room)
    # Scores may arrive while voting: the last verse is scored when the host moves on.
    if battle["status"] == "finished":
        raise DomainError("BATTLE_STAGE", "Баттл уже завершён", 409)
    if payload.turn_index >= len(battle["turns"]):
        raise DomainError("NOT_FOUND", "Такого куплета нет", 404)
    turn = battle["turns"][payload.turn_index]
    if turn["singerId"] != str(actor.id):
        raise DomainError("FORBIDDEN", "Это куплет другого певца", 403)
    if turn.get("score") is not None:
        raise DomainError("BATTLE_ALREADY_SCORED", "Куплет уже оценён", 409)
    turn["score"] = payload.score
    tally(battle)
    save(room, battle)


def vote(room: dbm.Room, actor: dbm.Participant, payload: wire.BattleVote) -> None:
    battle = current(room)
    if battle["status"] != "voting":
        raise DomainError("BATTLE_STAGE", "Голосование ещё не началось", 409)
    if str(payload.singer_id) not in {s["participantId"] for s in battle["singers"]}:
        raise DomainError("NOT_FOUND", "Такого певца нет", 404)
    if payload.singer_id == actor.id:
        raise DomainError("FORBIDDEN", "За себя голосовать нельзя", 403)
    battle.setdefault("votes", {})[str(actor.id)] = str(payload.singer_id)
    tally(battle)
    save(room, battle)


def stage(room: dbm.Room, actor: dbm.Participant, payload: wire.BattleStage) -> None:
    editor(room, actor)
    battle = current(room)
    order = ["singing", "voting", "finished"]
    if order.index(payload.stage) <= order.index(battle["status"]):
        raise DomainError("BATTLE_STAGE", "Баттл уже на этом этапе", 409)
    battle["status"] = payload.stage
    tally(battle)
    if payload.stage == "finished":
        ranked = sorted(
            battle["singers"], key=lambda s: (s["total"], s["singingScore"]), reverse=True
        )
        tie = len(ranked) > 1 and (ranked[0]["total"], ranked[0]["singingScore"]) == (
            ranked[1]["total"],
            ranked[1]["singingScore"],
        )
        battle["winnerId"] = None if tie else ranked[0]["participantId"]
    save(room, battle)


def cancel(room: dbm.Room, actor: dbm.Participant) -> None:
    editor(room, actor)
    current(room)
    save(room, None)
