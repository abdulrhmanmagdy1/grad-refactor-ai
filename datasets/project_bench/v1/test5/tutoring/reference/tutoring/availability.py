"""Weekly availability of tutors and matching tutors to a requested session."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from tutoring.models import Session, Tutor

BUSY_STATUSES = ("booked", "completed")


@dataclass(frozen=True)
class Slot:
    """A weekly window when a tutor can teach; ``weekday`` 0 is Monday."""

    tutor_id: str
    weekday: int
    start: time
    end: time

    def covers(self, start: datetime, end: datetime) -> bool:
        """Return True when the period from ``start`` to ``end`` lies inside this window."""
        if start.weekday() != self.weekday or end.date() != start.date():
            return False
        return self.start <= start.time() and end.time() <= self.end


@dataclass(frozen=True)
class Request:
    """A student's request for a session of ``minutes`` starting at ``start``."""

    student_id: str
    subject_code: str
    start: datetime
    minutes: int
    max_rate: Decimal | None = None

    @property
    def end(self) -> datetime:
        """When the requested session would finish."""
        return self.start + timedelta(minutes=self.minutes)


def overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """Return True when two half-open periods share at least one moment."""
    return a_start < b_end and b_start < a_end


def is_free(tutor_id: str, start: datetime, end: datetime, sessions: Iterable[Session]) -> bool:
    """Return True when none of the tutor's booked or completed sessions overlap the period."""
    for session in sessions:
        if session.tutor_id != tutor_id or session.status not in BUSY_STATUSES:
            continue
        if overlaps(start, end, session.start, session.end):
            return False
    return True


def has_slot(tutor_id: str, start: datetime, end: datetime, slots: Iterable[Slot]) -> bool:
    """Return True when one of the tutor's weekly slots covers the whole period."""
    return any(slot.tutor_id == tutor_id and slot.covers(start, end) for slot in slots)


def match_tutors(
    request: Request,
    tutors: Iterable[Tutor],
    slots: list[Slot],
    sessions: list[Session],
) -> list[Tutor]:
    """Return the tutors who can take the request, best match first.

    A tutor matches when they teach the subject, charge no more than the request's
    ``max_rate`` (when it has one), have a slot covering the whole session and are
    free at that time. Cheaper tutors come first; among tutors with the same hourly
    rate the better-rated tutor comes first.
    """
    candidates = []
    for tutor in tutors:
        if not tutor.teaches(request.subject_code):
            continue
        if request.max_rate is not None and tutor.hourly_rate > request.max_rate:
            continue
        if not has_slot(tutor.tutor_id, request.start, request.end, slots):
            continue
        if not is_free(tutor.tutor_id, request.start, request.end, sessions):
            continue
        candidates.append(tutor)
    return sorted(candidates, key=lambda tutor: (tutor.hourly_rate, -tutor.rating))


def open_starts(
    tutor_id: str,
    day: date,
    minutes: int,
    slots: list[Slot],
    sessions: list[Session],
    step: int = 30,
) -> list[datetime]:
    """List the times on ``day`` when the tutor could start a session of ``minutes``.

    Start times are tried every ``step`` minutes from the beginning of each slot,
    and a start is kept when the whole session fits in the slot without clashing
    with one of the tutor's booked sessions.
    """
    starts = []
    for slot in slots:
        if slot.tutor_id == tutor_id and slot.weekday == day.weekday():
            current = datetime.combine(day, slot.start)
            limit = datetime.combine(day, slot.end)
            while current + timedelta(minutes=minutes) <= limit:
                end = current + timedelta(minutes=minutes)
                clash = False
                for session in sessions:
                    if session.tutor_id == tutor_id and session.status == "booked":
                        if overlaps(current, end, session.start, session.end):
                            clash = True
                            break
                if not clash:
                    starts.append(current)
                current += timedelta(minutes=step)
    return starts
