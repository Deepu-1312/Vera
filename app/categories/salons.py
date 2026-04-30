"""Salon category handler — warm-practical, occasion-driven, bridal/festive."""
from app.categories.base import CategoryHandler


class SalonHandler(CategoryHandler):
    slug = "salons"
    tone = "warm_practical"
    salutation_prefix = ""
    vocab_taboo = ["AMAZING DEAL", "BIG SAVINGS", "guaranteed results"]
    vocab_allowed = ["bridal", "hair spa", "balayage", "keratin", "facial"]
