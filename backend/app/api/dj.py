from uuid import UUID

from fastapi import APIRouter, Request

from app.api.rooms import actor_session, services
from app.contracts import models as wire
from app.services import dj
from app.services.groq import Groq, unavailable
from app.services.runtime import Runtime

router = APIRouter(prefix="/api/v1/rooms", tags=["dj"])


@router.post("/{room_id}/dj", response_model=wire.DJResult)
async def suggest(request: Request, room_id: UUID, payload: wire.DJRequest) -> wire.DJResult:
    resources, _, rooms, limiter = services(request)
    groq: Groq | None = request.app.state.groq
    async with resources.sessions.begin() as db:
        session = await actor_session(request, db, mutation=True, lock=False)
        room = await rooms.room(db, room_id, lock=False)
        await rooms.member(db, room, session.id)
        rooms.active(room)
        if groq is None:
            raise unavailable()
        await limiter.check("dj:session", str(session.id), 3)
        await limiter.check("dj:room", str(room_id), 6)
        runtime: Runtime | None = getattr(request.app.state, "runtime", None)
        reactions = runtime.manager.reaction_counts(room_id) if runtime else {}
        context = await dj.load_context(db, room, session.user_id, payload.message, reactions)
    return await dj.suggest(groq, context)
