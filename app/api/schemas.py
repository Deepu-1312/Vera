"""
Pydantic models for all API request / response payloads.

Strict validation — rejects malformed input before any business logic runs.
"""
from typing import Any, Optional
from pydantic import BaseModel, Field


# ── /v1/context ──────────────────────────────────────────────────────────────

class ContextBody(BaseModel):
    scope: str                            # "category" | "merchant" | "customer" | "trigger"
    context_id: str
    version: int
    payload: dict[str, Any]
    delivered_at: Optional[str] = None


# ── /v1/tick ─────────────────────────────────────────────────────────────────

class TickBody(BaseModel):
    now: str
    available_triggers: list[str] = Field(default_factory=list)


class TickAction(BaseModel):
    conversation_id: str
    merchant_id: str
    customer_id: Optional[str] = None
    send_as: str                          # "vera" | "merchant_on_behalf"
    trigger_id: str
    template_name: str
    template_params: list[str] = Field(default_factory=list)
    body: str
    cta: str                              # "open_ended" | "call_action" | "question" | "binary_yes_stop"
    suppression_key: str
    rationale: str


class TickResponse(BaseModel):
    actions: list[TickAction] = Field(default_factory=list)


# ── /v1/reply ────────────────────────────────────────────────────────────────

class ReplyBody(BaseModel):
    conversation_id: str
    merchant_id: Optional[str] = None
    customer_id: Optional[str] = None
    from_role: str
    message: str
    received_at: Optional[str] = None
    turn_number: Optional[int] = None


# ── /v1/healthz ──────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    uptime_seconds: int
    contexts_loaded: dict[str, int]


# ── /v1/metadata ─────────────────────────────────────────────────────────────

class MetadataResponse(BaseModel):
    team_name: str
    team_members: list[str]
    model: str
    approach: str
    contact_email: str
    version: str
    submitted_at: str
