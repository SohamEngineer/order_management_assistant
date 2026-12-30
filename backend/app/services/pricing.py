from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

CENT= Decimal("0.01")

@dataclass(frozen=True)
class Totals:
    subtotal :Decimal
    tax: Decimal
    total: Decimal

def line_total(price: Decimal, quantity: int) -> Decimal:
    """Calculate the total for a line item."""
    return (price * quantity)

def calculate_totals(line_totals: Iterable[Decimal], tax_rate: Decimal) -> Totals:
    # Start with a Decimal, so an empty cart gives 0.00 and not a plain 0.
    subtotal = sum(line_totals, Decimal("0.00"))
    # Round the tax once, to whole cents: 1.0125 becomes 1.01 and 1.0150 becomes 1.02.
    tax = (subtotal * tax_rate).quantize(CENT, rounding=ROUND_HALF_UP)
    return Totals(subtotal=subtotal, tax=tax, total=subtotal + tax)