"""Gym category handler — coach-to-operator, goal-driven, lapse winback."""
from app.categories.base import CategoryHandler


class GymHandler(CategoryHandler):
    slug = "gyms"
    tone = "coach_to_operator"
    salutation_prefix = ""
    vocab_taboo = ["AMAZING DEAL", "BIG SAVINGS", "guaranteed weight loss"]
    vocab_allowed = ["ad spend", "conversion", "retention", "churn", "trial-to-paid"]
