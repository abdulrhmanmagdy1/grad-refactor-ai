"""The booking book: owners, dogs, kennel runs and the stays booked in them."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import count
from typing import Iterator

from kennel import vaccines
from kennel.models import Dog, Owner, Run, Stay

SMALL_DOG_MAX_KG = 10.0
MEDIUM_DOG_MAX_KG = 25.0
SIZE_ORDER = {"small": 0, "medium": 1, "large": 2}


class BookingError(Exception):
    """Raised when a stay cannot be booked."""


def run_size_for(weight_kg: float) -> str:
    """Return the smallest run size that fits a dog of this weight."""
    if weight_kg < SMALL_DOG_MAX_KG:
        return "small"
    if weight_kg < MEDIUM_DOG_MAX_KG:
        return "medium"
    return "large"


@dataclass
class KennelBook:
    """Everything the front desk keeps track of."""

    owners: dict[str, Owner] = field(default_factory=dict)
    dogs: dict[str, Dog] = field(default_factory=dict)
    runs: dict[str, Run] = field(default_factory=dict)
    stays: list[Stay] = field(default_factory=list)
    _numbers: Iterator[int] = field(default_factory=lambda: count(1), repr=False)

    def add_owner(self, owner: Owner) -> None:
        """Register an owner."""
        self.owners[owner.owner_id] = owner

    def add_dog(self, dog: Dog) -> None:
        """Register a dog; its owner must already be registered."""
        if dog.owner_id not in self.owners:
            raise BookingError(f"unknown owner {dog.owner_id!r}")
        self.dogs[dog.dog_id] = dog

    def add_run(self, run: Run) -> None:
        """Add a kennel run."""
        if run.size not in SIZE_ORDER:
            raise BookingError(f"unknown run size {run.size!r}")
        self.runs[run.run_id] = run

    def dogs_in_run(self, run_id: str, start: date, end: date) -> int:
        """Number of stays in the run that share a night with ``[start, end)``."""
        return sum(
            1 for stay in self.stays if stay.run_id == run_id and stay.overlaps(start, end)
        )

    def free_runs(self, dog: Dog, start: date, end: date) -> list[Run]:
        """Runs big enough for the dog with room on every night, smallest first."""
        needed = SIZE_ORDER[run_size_for(dog.weight_kg)]
        fitting = [
            run
            for run in self.runs.values()
            if SIZE_ORDER[run.size] >= needed
            and self.dogs_in_run(run.run_id, start, end) < run.max_dogs
        ]
        return sorted(fitting, key=lambda run: (SIZE_ORDER[run.size], run.run_id))

    def book(self, dog_id: str, check_in: date, check_out: date) -> Stay:
        """Book the dog into the smallest free run that fits it."""
        if check_out <= check_in:
            raise BookingError("check-out must be after check-in")
        dog = self.dogs.get(dog_id)
        if dog is None:
            raise BookingError(f"unknown dog {dog_id!r}")
        missing = vaccines.missing_vaccines(dog, check_in, check_out)
        if missing:
            raise BookingError(f"{dog.name} is missing: {', '.join(missing)}")
        runs = self.free_runs(dog, check_in, check_out)
        if not runs:
            raise BookingError("no free run for these dates")
        stay = Stay(f"S{next(self._numbers):04d}", dog_id, runs[0].run_id, check_in, check_out)
        self.stays.append(stay)
        return stay

    def cancel_owner_stays(self, owner_id: str, today: date) -> list[Stay]:
        """Take every stay of the owner's dogs that has not started yet off the book.

        Stays that started on or before ``today`` are kept. Returns the removed stays.
        """
        removed = []
        for stay in list(self.stays):
            if self.dogs[stay.dog_id].owner_id == owner_id and stay.check_in > today:
                self.stays.remove(stay)
                removed.append(stay)
        return removed

    def residents(self, day: date) -> dict[str, list[Dog]]:
        """Dogs sleeping at the kennel on the night of ``day``, grouped by run id."""
        by_run: dict[str, list[Dog]] = {}
        for stay in self.stays:
            if stay.in_residence(day):
                by_run.setdefault(stay.run_id, []).append(self.dogs[stay.dog_id])
        return by_run


def upcoming_stays(book: KennelBook, today: date, horizon_days: int) -> list[Stay]:
    """Stays that start between ``today`` and ``today + horizon_days``, earliest first."""
    last = today + timedelta(days=horizon_days)
    upcoming = [stay for stay in book.stays if today <= stay.check_in <= last]
    return sorted(upcoming, key=lambda stay: (stay.check_in, stay.stay_id))
