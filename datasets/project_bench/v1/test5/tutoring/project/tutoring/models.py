"""Core records of the agency: subjects, tutors, students, packages and sessions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal


@dataclass(frozen=True)
class Subject:
    """A subject the agency teaches, for example ``MATH-GCSE``."""

    code: str
    name: str
    level: str


@dataclass
class Tutor:
    """A tutor, the subject codes they teach, their hourly rate and their rating (0 to 5)."""

    tutor_id: str
    name: str
    subjects: set[str]
    hourly_rate: Decimal
    rating: float = 0.0

    def teaches(self, subject_code: str) -> bool:
        """Return True when the tutor teaches the subject."""
        return subject_code in self.subjects


@dataclass
class Package:
    """A prepaid bundle of sessions with a percentage discount on the tutor's rate.

    A package can be used on any day up to and including ``expires_on``.
    """

    package_id: str
    student_id: str
    size: int
    discount_percent: int
    expires_on: date
    used: int = 0

    @property
    def remaining(self) -> int:
        """Sessions still available in the package."""
        return self.size - self.used

    def usable_on(self, day: date) -> bool:
        """Return True when a session on ``day`` can be taken from this package."""
        return self.remaining > 0 and day <= self.expires_on

    def consume(self) -> None:
        """Take one session from the package."""
        if self.remaining <= 0:
            raise ValueError(f"package {self.package_id} has no sessions left")
        self.used += 1

    def give_back(self) -> None:
        """Return one session to the package after a free cancellation."""
        if self.used > 0:
            self.used -= 1


@dataclass
class Session:
    """One lesson between a tutor and a student, charged at ``rate`` per hour.

    ``status`` is one of ``booked``, ``completed``, ``cancelled`` (free),
    ``late_cancelled`` or ``no_show``.
    """

    session_id: str
    tutor_id: str
    student_id: str
    subject_code: str
    start: datetime
    minutes: int
    rate: Decimal
    status: str = "booked"
    package_id: str | None = None

    @property
    def end(self) -> datetime:
        """When the session finishes."""
        return self.start + timedelta(minutes=self.minutes)

    @property
    def hours(self) -> Decimal:
        """Length of the session in hours."""
        return Decimal(self.minutes) / Decimal(60)
