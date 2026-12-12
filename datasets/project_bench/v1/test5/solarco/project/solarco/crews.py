"""Installation crews and their calendars."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

SUNDAY = 6
SEARCH_HORIZON_DAYS = 90


@dataclass(frozen=True)
class Booking:
    """A job on a crew's calendar, from ``first_day`` to ``last_day`` inclusive."""

    job_id: str
    first_day: date
    last_day: date


def overlaps(a: Booking, b: Booking) -> bool:
    """True when the two bookings share at least one day."""
    return a.first_day <= b.last_day and b.first_day <= a.first_day


def last_working_day(first_day: date, working_days: int) -> date:
    """The day a job of ``working_days`` days ends; crews do not work on Sundays."""
    if working_days < 1:
        raise ValueError("a job takes at least one working day")
    day = first_day
    remaining = working_days
    while True:
        if day.weekday() != SUNDAY:
            remaining -= 1
            if remaining == 0:
                return day
        day += timedelta(days=1)


@dataclass
class Crew:
    """An installation crew with the skills it is certified for."""

    name: str
    skills: frozenset[str]
    bookings: list[Booking] = field(default_factory=list)

    def is_free(self, candidate: Booking) -> bool:
        """True when the candidate booking clashes with nothing on the calendar."""
        return not any(overlaps(candidate, booking) for booking in self.bookings)

    def book(self, booking: Booking) -> None:
        """Put a job on the calendar, refusing double bookings."""
        if not self.is_free(booking):
            raise ValueError(f"{self.name} is busy for {booking.job_id}")
        self.bookings.append(booking)
        self.bookings.sort(key=lambda item: item.first_day)


def schedule_install(
    crews: list[Crew], job_id: str, earliest: date, working_days: int, skill: str
) -> tuple[Crew, Booking]:
    """Book the earliest possible start for a job with the first suitable crew that is free.

    Jobs never start on a Sunday. Raises LookupError when nothing is free within 90 days.
    """
    qualified = [crew for crew in crews if skill in crew.skills]
    if not qualified:
        raise LookupError(f"no crew is certified for {skill}")
    for offset in range(SEARCH_HORIZON_DAYS):
        start = earliest + timedelta(days=offset)
        if start.weekday() == SUNDAY:
            continue
        candidate = Booking(job_id, start, last_working_day(start, working_days))
        for crew in qualified:
            if crew.is_free(candidate):
                crew.book(candidate)
                return crew, candidate
    raise LookupError(f"no crew free for {job_id} within {SEARCH_HORIZON_DAYS} days")


def crew_load(crew: Crew, month_start: date, month_end: date) -> int:
    """Number of booked calendar days of a crew between two dates inclusive."""
    days = 0
    for booking in crew.bookings:
        first = max(booking.first_day, month_start)
        last = min(booking.last_day, month_end)
        if first <= last:
            days += (last - first).days + 1
    return days
