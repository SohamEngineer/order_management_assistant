"""Allowed values for the text columns. Each one is also enforced by a CHECK constraint."""

from enum import StrEnum


class UserRole(StrEnum):
    """Allowed values for the user role column."""

    ADMIN = "ADMIN"
    CUSTOMER = "CUSTOMER"


class OrderType(StrEnum):
    """Allowed values for the order type column."""

    PICKUP = "PICKUP"
    DINE_IN = "DINE_IN"


class OrderStatus(StrEnum):
    """Allowed values for the order status column."""

    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    COMPLETED = "COMPLETED"
    PREPARING = "PREPARING"
    READY = "READY"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class CancelledBy(StrEnum):
    """Allowed values for the cancelled by column."""

    CUSTOMER = "CUSTOMER"
    ADMIN = "ADMIN"


class ChangedByRole(StrEnum):
    """Allowed values for the changed by role column."""

    CUSTOMER = "CUSTOMER"
    ADMIN = "ADMIN"
    SYSTEM = "SYSTEM"


class PaymentMethod(StrEnum):
    CASH_AT_COUNTER = "CASH_AT_COUNTER"
    SIMULATED_CARD = "SIMULATED_CARD"


class PaymentStatus(StrEnum):
    PENDING = "PENDING"
    PAID = "PAID"
    REFUNDED = "REFUNDED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"
