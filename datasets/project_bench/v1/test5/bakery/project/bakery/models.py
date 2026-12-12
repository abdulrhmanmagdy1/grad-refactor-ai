"""Plain data types shared by the bakery modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True)
class Recipe:
    """How to make one standard batch of a product.

    ``ingredients`` maps an ingredient name to grams per batch, ``batch_units`` is
    the number of finished items one batch yields and ``trays_per_batch`` is the
    number of oven trays the batch fills.
    """

    product: str
    batch_units: int
    ingredients: dict[str, float]
    bake_minutes: int
    trays_per_batch: int = 1


@dataclass(frozen=True)
class Oven:
    """A deck or rack oven; ``tray_capacity`` is the number of trays one load holds."""

    name: str
    tray_capacity: int


@dataclass(frozen=True)
class BakeSlot:
    """One oven load, booked from ``start`` up to, but not including, ``end``."""

    oven: str
    product: str
    batches: int
    start: datetime
    end: datetime


@dataclass(frozen=True)
class Cafe:
    """A wholesale customer. Coordinates are kilometres east and north of the bakery."""

    code: str
    name: str
    x_km: float
    y_km: float
    payment_terms_days: int = 14


@dataclass
class StandingOrder:
    """A cafe's repeating order for one product on fixed weekdays (0 is Monday)."""

    cafe: str
    product: str
    quantity: int
    weekdays: frozenset[int]
    unit_price_cents: int
    paused_until: date | None = None

    def due_on(self, day: date) -> bool:
        """True when the order is baked and delivered on ``day``.

        A paused order resumes on the day after ``paused_until``.
        """
        if self.paused_until is not None and day <= self.paused_until:
            return False
        return day.weekday() in self.weekdays


@dataclass(frozen=True)
class InvoiceLine:
    """One product on an invoice."""

    product: str
    quantity: int
    unit_price_cents: int

    @property
    def net_cents(self) -> int:
        """Price of the line before VAT."""
        return self.quantity * self.unit_price_cents


@dataclass
class Invoice:
    """An invoice for one cafe's deliveries."""

    number: str
    cafe: str
    issued: date
    due: date
    lines: list[InvoiceLine] = field(default_factory=list)
    delivery_fee_cents: int = 0
    paid_cents: int = 0
