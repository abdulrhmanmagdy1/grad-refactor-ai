"""Shared builders for the kennel tests."""

from __future__ import annotations

from datetime import date

from kennel.bookings import KennelBook
from kennel.models import Dog, Medication, Owner, Run, VaccineRecord


def full_vaccines(given: date, expires: date) -> list[VaccineRecord]:
    return [
        VaccineRecord(name, given, expires)
        for name in ("Rabies", "Distemper", "Parvovirus", "Kennel cough")
    ]


def make_dog(dog_id: str = "D1", owner_id: str = "O1", weight: float = 8.0, **extra) -> Dog:
    extra.setdefault("vaccines", full_vaccines(date(2025, 1, 10), date(2027, 1, 10)))
    return Dog(dog_id, f"Dog {dog_id}", owner_id, weight, **extra)


def make_book() -> KennelBook:
    book = KennelBook()
    book.add_owner(Owner("O1", "Ana Ruiz", "555-0101"))
    book.add_owner(Owner("O2", "Ben Cole", "555-0102"))
    book.add_run(Run("R1", "small"))
    book.add_run(Run("R2", "medium"))
    book.add_run(Run("R3", "large", max_dogs=2))
    return book


PILL = Medication("Carprofen", "25 mg", (8, 20), with_food=True)
