"""
API routes — thin layer. Validate via Pydantic, call core, return.

Endpoints:
  GET  /v1/healthz
  GET  /v1/metadata
  POST /v1/context
  POST /v1/tick
  POST /v1/reply
  POST /v1/teardown
"""
import time
from datetime import datetime
from typing import Optional

from fastapi import APIRouter

from app.api.schemas import (
    ContextBody, TickBody, ReplyBody,
)
from app.config import (
    TEAM_NAME, TEAM_MEMBERS, CONTACT_EMAIL, BOT_VERSION, SUBMITTED_AT,
    VALID_SCOPES,
)
from app.core import compose as composer
from app.state.store import ContextStore, ConversationStore

# Stores — initialized by main.py lifespan, or lazily on first use (for TestClient)
context_store: Optional[ContextStore] = None
conv_store: Optional[ConversationStore] = None
recent_contacts: dict[str, float] = {}
START_TS = time.time()

router = APIRouter(prefix="/v1")


def _ensure_stores():
    """Lazy init for TestClient compatibility (lifespan may not have run)."""
    global context_store, conv_store
    if context_store is None:
        context_store = ContextStore()
    if conv_store is None:
        conv_store = ConversationStore()


def init_stores(ctx: ContextStore, convs: ConversationStore):
    """Called by main.py to inject the shared store instances."""
    global context_store, conv_store
    context_store = ctx
    conv_store = convs


# ── /v1/healthz ──────────────────────────────────────────────────────────────

@router.get("/healthz")
async def healthz():
    _ensure_stores()
    return {
        "status": "ok",
        "uptime_seconds": int(time.time() - START_TS),
        "contexts_loaded": context_store.count_by_scope() if context_store else {},
    }


# ── /v1/metadata ─────────────────────────────────────────────────────────────

@router.get("/metadata")
async def metadata():
    return {
        "team_name": TEAM_NAME,
        "team_members": TEAM_MEMBERS,
        "model": "rule-based-templates-v2",
        "approach": (
            "Rule-based decision engine with template slot-filling: "
            "trigger prioritization (urgency desc, internal-before-external, "
            "per-merchant dedupe, recent-contact demotion), per-family "
            "template dispatch across 8 trigger families, category-specific "
            "voice/taboo validation, deterministic suppression keys, "
            "multi-turn reply state machine (auto-reply detection / "
            "intent transitions / hostile exits)."
        ),
        "contact_email": CONTACT_EMAIL,
        "version": BOT_VERSION,
        "submitted_at": SUBMITTED_AT,
    }


# ── /v1/context ──────────────────────────────────────────────────────────────

@router.post("/context")
async def push_context(body: ContextBody):
    _ensure_stores()
    if body.scope not in VALID_SCOPES:
        return {"accepted": False, "reason": "invalid_scope",
                "details": f"scope must be one of {sorted(VALID_SCOPES)}"}

    accepted = context_store.put(body.scope, body.context_id, body.version, body.payload)

    if not accepted:
        cur_ver = context_store.get_version(body.scope, body.context_id)
        return {"accepted": False, "reason": "stale_version",
                "current_version": cur_ver}

    return {
        "accepted": True,
        "ack_id": f"ack_{body.context_id}_v{body.version}",
        "stored_at": datetime.utcnow().isoformat() + "Z",
    }


# ── /v1/tick ─────────────────────────────────────────────────────────────────

def _get_payload(scope: str, cid: str) -> Optional[dict]:
    return context_store.get(scope, cid) if context_store else None


def _resolve_category(merchant: dict) -> Optional[dict]:
    slug = merchant.get("category_slug")
    return _get_payload("category", slug) if slug else None


@router.post("/tick")
async def tick(body: TickBody):
    _ensure_stores()
    items = []
    for trg_id in (body.available_triggers or []):
        trg = _get_payload("trigger", trg_id)
        if not trg:
            continue
        merchant_id = trg.get("merchant_id")
        if not merchant_id:
            continue
        merchant = _get_payload("merchant", merchant_id)
        if not merchant:
            continue
        category = _resolve_category(merchant)
        if not category:
            continue

        customer = None
        if trg.get("scope") == "customer":
            cid = trg.get("customer_id")
            if cid:
                customer = _get_payload("customer", cid)

        conv_id = f"conv_{merchant_id}_{trg_id}"
        items.append({
            "category": category,
            "merchant": merchant,
            "trigger": trg,
            "customer": customer,
            "conversation_id": conv_id,
        })

    if not items:
        return {"actions": []}

    actions = composer.compose_many(items, recent_contacts=recent_contacts)

    # Record outbound + update recent_contacts
    now_ts = time.time()
    for a in actions:
        conv_store.record_outbound(
            conv_id=a["conversation_id"],
            body=a.get("body", ""),
            merchant_id=a.get("merchant_id"),
            customer_id=a.get("customer_id"),
        )
        mid = a.get("merchant_id")
        if mid:
            recent_contacts[mid] = now_ts

    return {"actions": actions}


# ── /v1/reply ────────────────────────────────────────────────────────────────

@router.post("/reply")
async def reply(body: ReplyBody):
    _ensure_stores()
    conv = conv_store.record_inbound(body.conversation_id, body.message,
                                     from_role=body.from_role)
    if body.merchant_id and not conv.merchant_id:
        conv.merchant_id = body.merchant_id
    if body.customer_id and not conv.customer_id:
        conv.customer_id = body.customer_id

    if conv.ended:
        return {"action": "end",
                "rationale": f"Conversation previously ended ({conv.ended_reason})."}

    merchant_ctx = _get_payload("merchant", conv.merchant_id) if conv.merchant_id else None
    category_ctx = _resolve_category(merchant_ctx) if merchant_ctx else None
    customer_ctx = _get_payload("customer", conv.customer_id) if conv.customer_id else None

    result = composer.reply_for(conv, body.message, merchant_ctx, category_ctx, customer_ctx)

    if result.get("action") == "send":
        conv_store.record_outbound(body.conversation_id, result.get("body", ""))
    elif result.get("action") == "end":
        conv_store.end(body.conversation_id, result.get("rationale", ""))

    return result


# ── /v1/teardown ─────────────────────────────────────────────────────────────

@router.post("/teardown")
async def teardown():
    _ensure_stores()
    context_store.clear()
    conv_store.reset()
    recent_contacts.clear()
    composer.reset_dedupe()
    return {"wiped": True}
