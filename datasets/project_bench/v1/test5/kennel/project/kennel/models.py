"""Plain records for owners, dogs, kennel runs and stays."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Owner:
    """A dog owner and how to reach them."""

    owner_id: str
    name: str
    phone: str
    email: str = ""


@dataclass(frozen=True)
class VaccineRecord:
    """One vaccination. It is valid up to and including ``expires_on``."""

    vaccine: str
    given_on: date
    expires_on: date


@dataclass(frozen=True)
class Medication:
    """A medicine given at fixed hours of the day (24-hour clock)."""

    name: str
    dose: str
    hours: tuple[int, ...]
    with_food: bool = False


@dataclass
class Dog:
    """A dog registered with the kennel."""

    dog_id: str
    name: str
    owner_id: str
    weight_kg: float
    diet: str = "standard"
    meals_per_day: int = 2
    vaccines: list[VaccineRecord] = field(default_factory=list)
    medications: list[Medication] = field(default_factory=list)


@dataclass(frozen=True)
class Run:
    """A kennel run. ``size`` is "small", "medium" or "large"."""

    run_id: str
    size: str
    max_dogs: int = 1


@dataclass
class Stay:
    """A booked stay.

    The dog sleeps the nights from ``check_in`` up to the night before
    ``check_out``; it leaves on the morning of ``check_out``.
    """

    stay_id: str
    dog_id: str
    run_id: str
    check_in: date
    check_out: date

    @property
    def nights(self) -> int:
        """Number of nights the dog sleeps at the kennel."""
        return (self.check_out - self.check_in).days

    def overlaps(self, start: date, end: date) -> bool:
        """True when the stay shares at least one night with ``[start, end)``."""
        return self.check_in < end and start < self.check_out

    def in_residence(self, day: date) -> bool:
        """True when the dog sleeps at the kennel on the night of ``day``."""
        return self.check_in <= day < self.check_out
