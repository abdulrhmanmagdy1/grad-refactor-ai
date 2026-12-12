"""Vaccination checks for dogs coming in to board."""

from __future__ import annotations

from datetime import date

from kennel import bookings
from kennel.models import Dog, Stay, VaccineRecord

REQUIRED_VACCINES = ("rabies", "distemper", "parvovirus", "kennel cough")


def latest_records(dog: Dog) -> dict[str, VaccineRecord]:
    """Return the most recent record for each vaccine, keyed by lower-case name."""
    latest: dict[str, VaccineRecord] = {}
    for record in dog.vaccines:
        key = record.vaccine.lower()
        current = latest.get(key)
        if current is None or record.given_on > current.given_on:
            latest[key] = record
    return latest


def missing_vaccines(dog: Dog, check_in: date, check_out: date) -> list[str]:
    """Return the required vaccines that do not cover the whole stay.

    A vaccine covers a stay when it was given before the check-in day and is
    still valid on the check-out day. The result keeps the order of
    ``REQUIRED_VACCINES``.
    """
    if check_out <= check_in:
        raise ValueError("check-out must be after check-in")
    latest = latest_records(dog)
    missing = []
    for name in REQUIRED_VACCINES:
        record = latest.get(name)
        if record is None or record.given_on >= check_in or record.expires_on < check_out:
            missing.append(name)
    return missing


def can_board(dog: Dog, stay: Stay) -> bool:
    """True when every required vaccine covers the stay."""
    return not missing_vaccines(dog, stay.check_in, stay.check_out)


def booster_reminders(
    book: bookings.KennelBook, today: date, horizon_days: int = 30
) -> dict[str, list[str]]:
    """Map dog id to the vaccines it must renew before an upcoming stay.

    Only stays that start within ``horizon_days`` days of ``today`` are looked at.
    """
    reminders: dict[str, list[str]] = {}
    for stay in bookings.upcoming_stays(book, today, horizon_days):
        dog = book.dogs[stay.dog_id]
        missing = missing_vaccines(dog, stay.check_in, stay.check_out)
        if missing:
            known = reminders.setdefault(stay.dog_id, [])
            known.extend([name for name in missing if name not in known])
    return reminders
