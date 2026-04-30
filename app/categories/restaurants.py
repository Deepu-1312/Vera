"""Restaurant category handler — time-sensitive, match-day, operator-to-operator."""
from app.categories.base import CategoryHandler


class RestaurantHandler(CategoryHandler):
    slug = "restaurants"
    tone = "operator_to_operator"
    salutation_prefix = ""
    vocab_taboo = ["AMAZING DEAL", "BIG SAVINGS"]
    vocab_allowed = ["covers", "AOV", "delivery radius", "dine-in", "BOGO"]
