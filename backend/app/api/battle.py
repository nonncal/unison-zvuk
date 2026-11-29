"""Karaoke battle endpoints. Every change is broadcast as a room snapshot."""

import inspect
from collections.abc import Callable
from uuid import UUID

from fastapi import APIRouter, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.rooms import Database, actor_session, services
from app.contracts import models as wire
from app.db import models as dbm
from app.domain import battle

router = APIRouter(prefix="/api/v1/rooms/{room_id}/battle")


async def change(
    request: Request,
    db: AsyncSession,
    room_id: UUID,
    apply: Callable[[dbm.Room, dbm.Participant], object],
) -> wire.Snapshot:
    session = await actor_session(request, db, mutation=True)
    _, _, rooms, _ = services(request)
    room = await rooms.room(db, room_id)
    rooms.active(room)
    actor = await rooms.member(db, room, session.id)
    result = apply(room, actor)
    if inspect.isawaitable(result):
        await result
    await db.flush()
    await rooms.emit_snapshot(db, room)
    return await rooms.snapshot(db, room)


@router.post("", response_model=wire.Snapshot)
async def start(
    request: Request, db: Database, room_id: UUID, payload: wire.StartBattle
) -> wire.Snapshot:
    return await change(
        request, db, room_id, lambda room, actor: battle.start(db, room, actor, payload)
    )


@router.post("/scores", response_model=wire.Snapshot)
async def score(
    request: Request, db: Database, room_id: UUID, payload: wire.BattleTurnScore
) -> wire.Snapshot:
    return await change(
        request, db, room_id, lambda room, actor: battle.score(room, actor, payload)
    )


@router.post("/votes", response_model=wire.Snapshot)
async def vote(
    request: Request, db: Database, room_id: UUID, payload: wire.BattleVote
) -> wire.Snapshot:
    return await change(request, db, room_id, lambda room, actor: battle.vote(room, actor, payload))


@router.post("/stage", response_model=wire.Snapshot)
async def stage(
    request: Request, db: Database, room_id: UUID, payload: wire.BattleStage
) -> wire.Snapshot:
    return await change(
        request, db, room_id, lambda room, actor: battle.stage(room, actor, payload)
    )


@router.delete("", status_code=204, response_class=Response)
async def cancel(request: Request, db: Database, room_id: UUID) -> Response:
    await change(request, db, room_id, battle.cancel)
    return Response(status_code=204)
