from typing import Any
from uuid import UUID, uuid4

import pytest

from app.contracts import models as wire
from app.db import models as dbm
from app.domain import battle
from app.domain.errors import DomainError
from app.domain.rooms import public_battle

A, B, C = uuid4(), uuid4(), uuid4()


def lines(*times: int) -> list[dict[str, Any]]:
    return [{"t": t, "text": f"line {t}"} for t in times]


def test_verses_split_on_pauses_and_line_count() -> None:
    blocks = battle.verses(lines(0, 1000, 2000, 3000, 4000, 20_000, 21_000), 60_000)
    assert blocks == [(0, 4000), (4000, 20_000), (20_000, 60_000)]


def test_slow_songs_are_not_cut_into_single_lines() -> None:
    # Every line is 6 s apart: the usual gap, so verses still hold four lines.
    blocks = battle.verses(lines(*range(0, 48_000, 6000)), 60_000)
    assert blocks == [(0, 24_000), (24_000, 60_000)]


def test_verses_ignore_blank_lines_and_cap_turns() -> None:
    assert battle.verses([{"t": 0, "text": " "}, *lines(5000, 9000)], 10_000) == [(5000, 10_000)]
    many = battle.verses(lines(*range(0, 600_000, 5000)), 900_000)
    assert 2 <= len(many) <= battle.MAX_TURNS


def room_with(battle_doc: dict[str, Any] | None = None) -> dbm.Room:
    room = dbm.Room(id=uuid4(), playlist={"trackIds": []}, host_participant_id=A)
    if battle_doc is not None:
        battle.save(room, battle_doc)
    return room


def actor(pid: UUID, can_edit: bool = False) -> dbm.Participant:
    return dbm.Participant(id=pid, display_name="x", can_edit=can_edit)


def doc(status: str = "singing") -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": str(uuid4()),
        "status": status,
        "trackId": str(uuid4()),
        "singers": [
            {"participantId": str(A), "displayName": "Аня"},
            {"participantId": str(B), "displayName": "Боря"},
        ],
        "turns": [
            {"singerId": str(A), "startMs": 0, "endMs": 10_000},
            {"singerId": str(B), "startMs": 10_000, "endMs": 20_000},
            {"singerId": str(A), "startMs": 20_000, "endMs": 30_000},
        ],
        "votes": {},
        "startedAt": 1,
    }
    battle.tally(data)
    return data


def stored(room: dbm.Room) -> dict[str, Any]:
    return dict(room.playlist["battle"])


def test_singers_score_only_their_own_unscored_turns() -> None:
    room = room_with(doc())
    battle.score(room, actor(A), wire.BattleTurnScore.model_validate({"turnIndex": 0, "score": 80}))
    with pytest.raises(DomainError) as error:
        battle.score(
            room, actor(A), wire.BattleTurnScore.model_validate({"turnIndex": 0, "score": 100})
        )
    assert error.value.code == "BATTLE_ALREADY_SCORED"
    with pytest.raises(DomainError) as error:
        battle.score(
            room, actor(A), wire.BattleTurnScore.model_validate({"turnIndex": 1, "score": 100})
        )
    assert error.value.code == "FORBIDDEN"
    singer = stored(room)["singers"][0]
    # One of two turns sung: the skipped verse counts as zero.
    assert (singer["singingScore"], singer["turnsScored"]) == (40, 1)


def test_votes_are_private_counted_and_not_for_yourself() -> None:
    room = room_with(doc("voting"))
    battle.vote(room, actor(C), wire.BattleVote.model_validate({"singerId": str(A)}))
    battle.vote(
        room, actor(C), wire.BattleVote.model_validate({"singerId": str(B)})
    )  # a listener may change their mind
    battle.vote(room, actor(A), wire.BattleVote.model_validate({"singerId": str(B)}))
    with pytest.raises(DomainError):
        battle.vote(room, actor(B), wire.BattleVote.model_validate({"singerId": str(B)}))
    visible = public_battle(room)
    assert visible is not None and "votes" not in visible
    assert sorted(visible["voterIds"]) == sorted([str(A), str(C)])
    assert [s["votes"] for s in visible["singers"]] == [0, 2]
    wire.Battle.model_validate(visible)


def test_votes_wait_for_the_voting_stage() -> None:
    room = room_with(doc("singing"))
    with pytest.raises(DomainError) as error:
        battle.vote(room, actor(C), wire.BattleVote.model_validate({"singerId": str(A)}))
    assert error.value.code == "BATTLE_STAGE"


def test_finish_picks_the_highest_total_or_a_tie() -> None:
    data = doc("voting")
    data["turns"][0]["score"] = 90
    data["turns"][2]["score"] = 90
    data["turns"][1]["score"] = 50
    data["votes"] = {str(C): str(B)}
    room = room_with(data)
    battle.stage(room, actor(A), wire.BattleStage.model_validate({"stage": "finished"}))
    result = stored(room)
    assert [s["total"] for s in result["singers"]] == [90, 70]
    assert result["winnerId"] == str(A)

    tie = doc("voting")
    room = room_with(tie)
    battle.stage(room, actor(A), wire.BattleStage.model_validate({"stage": "finished"}))
    assert stored(room)["winnerId"] is None


def test_only_editors_move_stages_and_stages_go_forward() -> None:
    room = room_with(doc())
    with pytest.raises(DomainError) as error:
        battle.stage(room, actor(C), wire.BattleStage.model_validate({"stage": "voting"}))
    assert error.value.code == "FORBIDDEN"
    battle.stage(
        room, actor(C, can_edit=True), wire.BattleStage.model_validate({"stage": "voting"})
    )
    with pytest.raises(DomainError):
        battle.stage(room, actor(A), wire.BattleStage.model_validate({"stage": "voting"}))


def test_cancel_removes_the_battle_and_keeps_the_playlist() -> None:
    room = room_with(doc())
    battle.cancel(room, actor(A))
    assert room.playlist == {"trackIds": []}
    with pytest.raises(DomainError) as error:
        battle.cancel(room, actor(A))
    assert error.value.code == "BATTLE_NOT_FOUND"


def test_the_last_verse_can_be_scored_after_voting_opens_but_not_after_the_end() -> None:
    room = room_with(doc("voting"))
    battle.score(room, actor(B), wire.BattleTurnScore.model_validate({"turnIndex": 1, "score": 70}))
    assert stored(room)["singers"][1]["singingScore"] == 70
    battle.stage(room, actor(A), wire.BattleStage.model_validate({"stage": "finished"}))
    with pytest.raises(DomainError) as error:
        battle.score(
            room, actor(A), wire.BattleTurnScore.model_validate({"turnIndex": 0, "score": 70})
        )
    assert error.value.code == "BATTLE_STAGE"


def test_many_votes_over_time_still_fit() -> None:
    room = room_with(doc("voting"))
    for _ in range(15):
        battle.vote(room, actor(uuid4()), wire.BattleVote.model_validate({"singerId": str(A)}))
    assert stored(room)["singers"][0]["votes"] == 15
