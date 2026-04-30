"""
State management — in-memory stores with optional disk persistence.

Three stores:
  1. ContextStore  — (scope, context_id) → {version, payload}
  2. ConversationStore — conversation_id → Conversation (turn history)
  3. Module-level detection helpers (auto-reply, hostile, intent, not-interested)
"""
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# Detection regexes (ported from original state.py)
# ═══════════════════════════════════════════════════════════════════════════════

WA_AUTO_REPLY_PHRASES = [
    "thank you for contacting", "thanks for contacting",
    "we will get back", "will respond shortly",
    "team will respond", "team tak pahuncha",
    "automated assistant", "automated reply", "auto-reply",
    "this is an automated", "out of office",
    "currently unavailable", "sujhaav hamari team",
    "jaankari ke liye bahut",
]

INTENT_AFFIRMATIVE_PHRASES = [
    "yes lets do it", "lets do it", "let's do it", "let me know",
    "yes please", "yes, please", "go ahead", "please proceed",
    "ok proceed", "okay proceed", "sounds good", "ok do it",
    "i want to", "i would like to", "main chahta hoon", "mujhe chahiye",
    "mujhe karna hai", "hum karenge", "main karunga",
    "sure", "ok", "okay", "haan", "ji haan", "haanji",
    "yes", "yep", "yeah", "yup", "absolutely", "definitely",
    "bilkul", "zaroor", "kar do", "kar dijiye",
    "please share", "share kar do", "send it", "bhej do",
    "draft kar do", "draft it", "draft karo",
    "i am interested", "interested", "join karna hai", "judna hai",
    "join karega", "judrna hai",
]

HOSTILE_PHRASES = [
    "stop messaging", "stop spamming", "stop sending", "stop calling",
    "do not message", "don't message", "dont message",
    "useless", "spam", "harassment", "bothering me",
    "f off", "fuck off", "shut up", "leave me alone",
    "unsubscribe", "remove me", "block me",
    "band karo", "rok do", "mat bhejo",
    "kya bakwas", "bakwas hai",
]

NOT_INTERESTED_PHRASES = [
    "not interested", "no thanks", "no thank you", "not now",
    "maybe later", "later", "another time", "no need",
    "nahi chahiye", "abhi nahi", "interested nahi hoon",
    "no",
]


def _norm(text: str) -> str:
    """Normalize for comparison: lowercase, strip punctuation, collapse whitespace."""
    t = re.sub(r"[^\w\s]", " ", text.lower())
    return re.sub(r"\s+", " ", t).strip()


def is_auto_reply(message: str, prior_inbound: list[str]) -> bool:
    """True if the message is likely an auto-reply (canned phrase or 3rd+ verbatim repeat)."""
    msg_norm = _norm(message)
    if not msg_norm:
        return False
    for phrase in WA_AUTO_REPLY_PHRASES:
        if phrase in msg_norm:
            return True
    same_count = sum(1 for prior in prior_inbound if _norm(prior) == msg_norm)
    if same_count >= 2:
        return True
    return False


def is_affirmative_intent(message: str) -> bool:
    """True if merchant gave clear affirmative commitment."""
    msg_norm = _norm(message)
    if not msg_norm:
        return False
    if msg_norm in {"yes", "ok", "okay", "haan", "ji haan", "sure", "yep",
                    "yeah", "bilkul", "zaroor"}:
        return True
    return any(p in msg_norm for p in INTENT_AFFIRMATIVE_PHRASES)


def is_hostile(message: str) -> bool:
    """True if merchant message is hostile/abusive."""
    msg_norm = _norm(message)
    if not msg_norm:
        return False
    return any(p in msg_norm for p in HOSTILE_PHRASES)


def is_not_interested(message: str) -> bool:
    """Soft-rejection — merchant declined politely."""
    msg_norm = _norm(message)
    if not msg_norm:
        return False
    if msg_norm in {"no", "nope", "na", "nahi"}:
        return True
    return any(p in msg_norm for p in NOT_INTERESTED_PHRASES)


# ═══════════════════════════════════════════════════════════════════════════════
# Conversation tracking
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class TurnRecord:
    role: str           # "vera" | "merchant" | "customer"
    body: str
    ts: float = field(default_factory=time.time)


@dataclass
class Conversation:
    conversation_id: str
    merchant_id: Optional[str] = None
    customer_id: Optional[str] = None
    turns: list[TurnRecord] = field(default_factory=list)
    ended: bool = False
    ended_reason: Optional[str] = None
    consecutive_no_reply: int = 0


class ConversationStore:
    """In-memory conversation store. Single-worker uvicorn makes this safe."""

    def __init__(self):
        self._convos: dict[str, Conversation] = {}

    def get(self, conv_id: str) -> Conversation:
        if conv_id not in self._convos:
            self._convos[conv_id] = Conversation(conversation_id=conv_id)
        return self._convos[conv_id]

    def record_outbound(self, conv_id: str, body: str,
                        merchant_id: Optional[str] = None,
                        customer_id: Optional[str] = None):
        c = self.get(conv_id)
        if merchant_id and not c.merchant_id:
            c.merchant_id = merchant_id
        if customer_id and not c.customer_id:
            c.customer_id = customer_id
        c.turns.append(TurnRecord(role="vera", body=body))
        c.consecutive_no_reply += 1

    def record_inbound(self, conv_id: str, body: str,
                       from_role: str = "merchant") -> Conversation:
        c = self.get(conv_id)
        c.turns.append(TurnRecord(role=from_role, body=body))
        c.consecutive_no_reply = 0
        return c

    def end(self, conv_id: str, reason: str):
        c = self.get(conv_id)
        c.ended = True
        c.ended_reason = reason

    def is_ended(self, conv_id: str) -> bool:
        return conv_id in self._convos and self._convos[conv_id].ended

    def reset(self):
        self._convos.clear()


# ═══════════════════════════════════════════════════════════════════════════════
# Context store (with disk persistence)
# ═══════════════════════════════════════════════════════════════════════════════

class ContextStore:
    """
    In-memory context store: (scope, context_id) → {version: int, payload: dict}

    Optional disk persistence survives uvicorn worker restarts within
    the same deployment session.
    """

    def __init__(self, persist_path: Optional[Path] = None):
        self._contexts: dict[tuple[str, str], dict] = {}
        self._persist_path = persist_path

    def get(self, scope: str, context_id: str) -> Optional[dict]:
        entry = self._contexts.get((scope, context_id))
        return entry["payload"] if entry else None

    def get_version(self, scope: str, context_id: str) -> Optional[int]:
        entry = self._contexts.get((scope, context_id))
        return entry["version"] if entry else None

    def put(self, scope: str, context_id: str, version: int, payload: dict) -> bool:
        """
        Store context. Returns True if accepted (new or higher version).
        Returns False if stale (current version >= incoming version).
        """
        key = (scope, context_id)
        cur = self._contexts.get(key)
        if cur and cur["version"] >= version:
            return False
        self._contexts[key] = {"version": version, "payload": payload}
        self._persist()
        return True

    def count_by_scope(self) -> dict[str, int]:
        counts: dict[str, int] = {"category": 0, "merchant": 0, "customer": 0, "trigger": 0}
        for (scope, _), _ in self._contexts.items():
            if scope in counts:
                counts[scope] += 1
        return counts

    def all_keys(self) -> list[tuple[str, str]]:
        return list(self._contexts.keys())

    def clear(self):
        self._contexts.clear()
        if self._persist_path and self._persist_path.exists():
            try:
                self._persist_path.unlink()
            except Exception:
                pass

    def _persist(self):
        if not self._persist_path:
            return
        try:
            serial = {f"{scope}::{cid}": v for (scope, cid), v in self._contexts.items()}
            self._persist_path.write_text(json.dumps(serial), encoding="utf-8")
        except Exception as e:
            print(f"[persist] write failed: {e}")

    def restore(self):
        if not self._persist_path or not self._persist_path.exists():
            return
        try:
            serial = json.loads(self._persist_path.read_text(encoding="utf-8"))
            for k, v in serial.items():
                scope, _, cid = k.partition("::")
                if scope and cid:
                    self._contexts[(scope, cid)] = v
            if self._contexts:
                print(f"[persist] restored {len(self._contexts)} contexts from disk")
        except Exception as e:
            print(f"[persist] restore failed (continuing fresh): {e}")
