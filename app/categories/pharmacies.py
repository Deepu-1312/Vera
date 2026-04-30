"""Pharmacy category handler — compliance-first, refills, utility-driven, trustworthy-precise."""
from app.categories.base import CategoryHandler


class PharmacyHandler(CategoryHandler):
    slug = "pharmacies"
    tone = "trustworthy_precise"
    salutation_prefix = ""
    vocab_taboo = ["cure", "guaranteed", "miracle", "AMAZING", "BIG SAVINGS"]
    vocab_allowed = ["refill", "molecule", "batch", "dosage", "compliance", "chronic-Rx"]
