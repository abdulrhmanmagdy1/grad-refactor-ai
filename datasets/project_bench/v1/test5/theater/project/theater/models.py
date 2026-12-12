"""Data types for productions, performances, sales and the people involved."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True)
class Production:
    """A show in the season; ``base_price_cents`` is the full single-ticket price."""

    code: str
    title: str
    base_price_cents: int


@dataclass(frozen=True)
class Performance:
    """One showing of a production; ``curtain`` is when it starts."""

    code: str
    production: str
    curtain: datetime


@dataclass
class Sale:
    """A ticket sold at the box office or online. ``method`` is ``cash`` or ``card``."""

    performance: str
    seat: str
    price_cents: int
    method: str
    sold_at: datetime
    refunded: bool = False


@dataclass
class Volunteer:
    """A volunteer usher and the performances they said they can work."""

    name: str
    phone: str
    available: set[str] = field(default_factory=set)
    shifts_this_season: int = 0


@dataclass
class Subscription:
    """A season subscription: one seat kept for a set of performances.

    ``seat`` is the seat the holder had last season, or None for a new subscriber.
    """

    holder: str
    performances: list[str]
    seat: str | None = None
    renewed_on: date | None = None
    paid_cents: int = 0
