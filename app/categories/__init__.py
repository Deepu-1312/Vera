"""
Category handler registry.

Maps category slug → handler instance. Import this to get the right
handler for any category context.
"""
from app.categories.base import CategoryHandler
from app.categories.dentists import DentistHandler
from app.categories.salons import SalonHandler
from app.categories.restaurants import RestaurantHandler
from app.categories.gyms import GymHandler
from app.categories.pharmacies import PharmacyHandler

_REGISTRY: dict[str, CategoryHandler] = {
    "dentists": DentistHandler(),
    "salons": SalonHandler(),
    "restaurants": RestaurantHandler(),
    "gyms": GymHandler(),
    "pharmacies": PharmacyHandler(),
}


def get_handler(slug: str) -> CategoryHandler:
    """Return the category handler for the given slug.
    Falls back to a generic base handler if slug is unknown."""
    return _REGISTRY.get(slug, CategoryHandler())
