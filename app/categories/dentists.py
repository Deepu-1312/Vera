"""Dentist category handler — clinical, recall-driven, trust-based."""
from app.categories.base import CategoryHandler


class DentistHandler(CategoryHandler):
    slug = "dentists"
    tone = "peer_clinical"
    salutation_prefix = "Dr. "
    vocab_taboo = ["cure", "guaranteed", "100% safe", "AMAZING", "BIG SAVINGS"]
    vocab_allowed = ["fluoride varnish", "caries", "recall", "cleaning", "whitening"]
