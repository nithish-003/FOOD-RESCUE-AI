"""Shared account and organization role definitions."""

from enum import Enum


class UserRole(str, Enum):
    ADMIN = "admin"
    RESTAURANT = "restaurant"
    NGO = "ngo"
    VOLUNTEER = "volunteer"
    PUBLIC = "public"


class RegistrationRole(str, Enum):
    RESTAURANT = "restaurant"
    NGO = "ngo"
    VOLUNTEER = "volunteer"
    PUBLIC = "public"


class OrganizationType(str, Enum):
    RESTAURANT = "restaurant"
    NGO = "ngo"


class DonationStatus(str, Enum):
    AVAILABLE = "available"
    MATCHED = "matched"
    ACCEPTED = "accepted"
    VOLUNTEER_ASSIGNED = "volunteer_assigned"
    PICKED_UP = "picked_up"
    DELIVERED = "delivered"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class DeliveryTaskStatus(str, Enum):
    WAITING_FOR_VOLUNTEER = "waiting_for_volunteer"
    ASSIGNED = "assigned"
    PICKED_UP = "picked_up"
    DELIVERED = "delivered"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class FoodCategory(str, Enum):
    PREPARED_MEALS = "prepared_meals"
    BAKERY = "bakery"
    PRODUCE = "produce"
    DAIRY = "dairy"
    PACKAGED = "packaged"
    OTHER = "other"


class QuantityUnit(str, Enum):
    SERVINGS = "servings"
    PORTIONS = "portions"
    KG = "kg"
    G = "g"
    BOXES = "boxes"
    TRAYS = "trays"
    PACKAGES = "packages"
    LITERS = "liters"
