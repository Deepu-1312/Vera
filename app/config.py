"""
Global configuration constants for Vera Bot.

All identity strings, environment variable look-ups, and shared constants
live here so nothing is scattered across modules.
"""
import os
from pathlib import Path

# ── Identity ────────────────────────────────────────────────────────────────
TEAM_NAME = os.environ.get("TEAM_NAME", "GrowthGenie")
TEAM_MEMBERS = [
    s.strip()
    for s in os.environ.get("TEAM_MEMBERS", "Deepika Chintamreddy").split(",")
    if s.strip()
]
CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "deepikachintamreddy447@gmail.com")
BOT_VERSION = "2.0.0"
SUBMITTED_AT = "2026-04-30T00:00:00Z"

# ── Persistence ─────────────────────────────────────────────────────────────
PERSIST_DIR = Path(os.environ.get("VERA_PERSIST_DIR", "/tmp/vera-state"))
PERSIST_DIR.mkdir(parents=True, exist_ok=True)
CONTEXTS_FILE = PERSIST_DIR / "contexts.json"

# ── Valid scopes for /v1/context ─────────────────────────────────────────────
VALID_SCOPES = {"category", "merchant", "customer", "trigger"}

# ── Composer tuning ─────────────────────────────────────────────────────────
MAX_ACTIONS_PER_TICK = 5          # Cap outbound messages per tick
RECENT_CONTACT_COOLDOWN_H = 4    # Hours before we re-message a merchant (low urgency)
RECENT_CONTACT_URGENCY_BYPASS = 4 # Urgency >= this bypasses cooldown
HIGH_URGENCY_THRESHOLD = 3       # Urgency >= this is considered "high"
LOW_URGENCY_THRESHOLD = 2        # Urgency < this gets dropped when high-urgency exists

# ── Optional LLM (not in critical path) ─────────────────────────────────────
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-preview-04-17")
