"""
Vera Bot — FastAPI entry point.

Run: uvicorn app.main:app --host 0.0.0.0 --port 7860
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import BOT_VERSION, TEAM_NAME, CONTEXTS_FILE
from app.api.routes import router, init_stores
from app.state.store import ContextStore, ConversationStore


# ── Shared state instances ──────────────────────────────────────────────────
_context_store = ContextStore(persist_path=CONTEXTS_FILE)
_conv_store = ConversationStore()


@asynccontextmanager
async def lifespan(app: FastAPI):
    _context_store.restore()
    init_stores(_context_store, _conv_store)
    yield


app = FastAPI(title="Vera Bot", version=BOT_VERSION, lifespan=lifespan)
app.include_router(router)


@app.get("/")
async def root():
    return {
        "service": "Vera Bot — magicpin AI Challenge",
        "team": TEAM_NAME,
        "version": BOT_VERSION,
        "endpoints": ["/v1/healthz", "/v1/metadata", "/v1/context",
                      "/v1/tick", "/v1/reply", "/v1/teardown"],
    }
