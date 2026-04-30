"""
Determinism helpers — suppression keys, sorting tiebreakers, dedup tracking.

All hash-based and ordering logic lives here so bugs are easy to find.
This module has NO I/O, NO randomness, NO clock reads.
"""
import hashlib
from typing import Optional


# In-memory set of suppression keys already acted on (per process lifetime).
_sent_keys: set[str] = set()


def suppression_key(merchant_id: str, signal: str, date_bucket: str) -> str:
    """
    Build a deterministic suppression key.
    Format: merchant_id:signal:date_bucket
    """
    return f"{merchant_id}:{signal}:{date_bucket}"


def has_been_sent(key: str) -> bool:
    """Check if this suppression key was already sent this session."""
    return key in _sent_keys


def mark_sent(key: str) -> None:
    """Record that this suppression key has been sent."""
    _sent_keys.add(key)


def reset() -> None:
    """Clear all suppression tracking (used by /v1/teardown)."""
    _sent_keys.clear()


def sort_key(trigger: dict) -> tuple:
    """
    Deterministic sort key for trigger ordering.

    Priority: urgency DESC, then source (internal before external),
    then trigger id ASC (stable tiebreaker).
    """
    urgency = trigger.get("urgency", 1)
    source_rank = 0 if trigger.get("source") == "internal" else 1
    trigger_id = trigger.get("id", "")
    return (-urgency, source_rank, trigger_id)


def content_hash(text: str) -> str:
    """SHA-256 hash of text content for dedup checks."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
