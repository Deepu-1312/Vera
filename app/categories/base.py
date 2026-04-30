"""
Base category handler — shared interface for all verticals.

Each category handler provides:
  - tone, vocab rules
  - post-composition validation
  - optional template overrides
"""
from typing import Optional


class CategoryHandler:
    """Base handler. Subclass per vertical for category-specific behavior."""

    slug: str = "generic"
    tone: str = "professional"
    salutation_prefix: str = ""
    vocab_taboo: list[str] = []
    vocab_allowed: list[str] = []

    def validate_body(self, body: str, category: dict) -> list[str]:
        """Check body against category rules. Returns list of problems (empty = OK)."""
        problems = []
        body_l = body.lower()

        # Check taboo vocabulary from category context
        taboos = (category.get("voice", {}) or {}).get("vocab_taboo", []) or []
        all_taboos = list(set(taboos + self.vocab_taboo))
        for t in all_taboos:
            if isinstance(t, str) and t.lower() in body_l:
                problems.append(f"Taboo term '{t}' used")

        return problems

    def get_send_as(self, trigger: dict) -> str:
        """Determine send_as based on trigger scope."""
        if trigger.get("scope") == "customer":
            return "merchant_on_behalf"
        return "vera"

    def get_template_name(self, trigger: dict) -> str:
        kind = trigger.get("kind", "generic")
        return f"vera_{kind}_v1"
