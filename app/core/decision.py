"""
Decision engine — picks WHICH signal drives the message.

Takes a list of trigger items and returns a filtered, prioritized,
deduplicated list ready for composition. No I/O, no LLM calls.
"""
import time
from datetime import datetime
from typing import Optional

from app.core import determinism
from app.config import (
    MAX_ACTIONS_PER_TICK,
    RECENT_CONTACT_COOLDOWN_H,
    RECENT_CONTACT_URGENCY_BYPASS,
    HIGH_URGENCY_THRESHOLD,
    LOW_URGENCY_THRESHOLD,
)


def pick_signals(
    items: list[dict],
    recent_contacts: Optional[dict[str, float]] = None,
) -> list[dict]:
    """
    Filter and prioritize trigger items for composition.

    Each item dict has keys: category, merchant, trigger, customer, conversation_id

    Returns: filtered and sorted list of items ready for compose().
    """
    now_ts = time.time()
    recent_contacts = recent_contacts or {}
    pending: list[dict] = []

    for item in items:
        trg = item["trigger"]
        merchant = item["merchant"]
        sup = trg.get("suppression_key", "")
        trg_id = trg.get("id", "?")

        # 1. Skip already-sent
        if sup and determinism.has_been_sent(sup):
            continue

        # 2. Skip expired
        exp = trg.get("expires_at")
        if exp:
            try:
                exp_ts = datetime.fromisoformat(exp.replace("Z", "+00:00")).timestamp()
                if exp_ts < now_ts:
                    continue
            except Exception:
                pass

        # 3. Demote if recently contacted (unless urgent)
        merchant_id = merchant.get("merchant_id", "")
        urgency = trg.get("urgency", 1)
        last_contact = recent_contacts.get(merchant_id)
        if last_contact and urgency < RECENT_CONTACT_URGENCY_BYPASS:
            if (now_ts - last_contact) / 3600.0 < RECENT_CONTACT_COOLDOWN_H:
                continue

        pending.append(item)

    if not pending:
        return []

    # 4. Sort by urgency desc, source, trigger_id
    pending.sort(key=lambda it: determinism.sort_key(it["trigger"]))

    # 5. Per-merchant: keep only highest-priority trigger
    seen: set[str] = set()
    deduped: list[dict] = []
    for item in pending:
        mid = item["merchant"].get("merchant_id", "")
        if mid in seen:
            continue
        seen.add(mid)
        deduped.append(item)

    # 6. If high-urgency exists, drop low-urgency noise
    has_high = any((it["trigger"].get("urgency") or 1) >= HIGH_URGENCY_THRESHOLD for it in deduped)
    if has_high:
        deduped = [it for it in deduped if (it["trigger"].get("urgency") or 1) >= LOW_URGENCY_THRESHOLD]

    # 7. Cap total
    return deduped[:MAX_ACTIONS_PER_TICK]
