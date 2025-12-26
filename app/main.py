import logging
import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Request, APIRouter
from langchain_core.messages import HumanMessage

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.settings import settings
from app.db.session import AsyncSessionLocal, engine
from app.db.models import Base, User
from app.db.seed import seed_demo

from app.agent.graph import build_graph
from app.agent.checkpointer import checkpointer, ensure_checkpointer_setup

from app.api import ChatRequest, ChatResponse
from app.auth import get_current_user
from app.auth_routes import router as auth_router
from app.ratelimit import limiter
log = logging.getLogger("hotel-agent")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL, logging.INFO))

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        await seed_demo(session)

    ensure_checkpointer_setup()
    yield


app = FastAPI(title="Hotel Reservation Agent", lifespan=lifespan)

app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.include_router(auth_router)

graph = build_graph().compile(checkpointer=checkpointer)


@app.post("/chat", response_model=ChatResponse)
@limiter.limit(settings.RATE_LIMIT_CHAT)
async def chat(
    req: ChatRequest,
    request: Request,
    user: User = Depends(get_current_user),
) -> ChatResponse:
    config = {"configurable": {"thread_id": req.thread_id}}

    try:
        # Resume
        if req.resume is not None:
            approved = bool(req.resume.get("approved", False))
            out = await graph.ainvoke({"_resume_decision": approved}, config=config)
        else:
            # Normal message (delta)
            out = await graph.ainvoke(
                {"user_id": user.username, "messages": [HumanMessage(content=req.message)]},
                config=config,
            )

        if out.get("_awaiting_confirmation"):
            return ChatResponse(
                thread_id=req.thread_id,
                reply="I need confirmation before proceeding.",
                interrupted=True,
                interrupt_payload=out["_awaiting_confirmation"],
            )

        last_msg = out["messages"][-1] if out.get("messages") else None
        return ChatResponse(thread_id=req.thread_id, reply=getattr(last_msg, "content", "") if last_msg else "")

    except Exception as e:
        # Full traceback in response for debugging (local dev only)
        tb = traceback.format_exc()
        raise HTTPException(status_code=500, detail=tb)
    

