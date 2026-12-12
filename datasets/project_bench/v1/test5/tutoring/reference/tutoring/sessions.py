"""Booking, cancelling and completing tutoring sessions."""

from __future__ import annotations

import itertools
from collections.abc import Iterable
from datetime import date, datetime
from decimal import Decimal

from tutoring import billing
from tutoring.availability import Request, Slot, has_slot, is_free
from tutoring.models import Package, Session, Tutor

LATE_CANCEL_HOURS = 24
CHARGEABLE_STATUSES = ("completed", "late_cancelled", "no_show")


class BookingError(Exception):
    """Raised when a session cannot be booked or changed."""


class SessionBook:
    """Every session of the agency, with the tutors and packages they depend on."""

    def __init__(self, tutors: Iterable[Tutor], packages: Iterable[Package] = ()) -> None:
        self._tutors = {tutor.tutor_id: tutor for tutor in tutors}
        self._packages = {package.package_id: package for package in packages}
        self._sessions: dict[str, Session] = {}
        self._ids = itertools.count(1)

    @property
    def sessions(self) -> list[Session]:
        """All sessions in booking order."""
        return list(self._sessions.values())

    def add_package(self, package: Package) -> None:
        """Register a package bought by a student."""
        self._packages[package.package_id] = package

    def package(self, package_id: str) -> Package:
        """Return a registered package."""
        try:
            return self._packages[package_id]
        except KeyError:
            raise BookingError(f"unknown package {package_id}") from None

    def get(self, session_id: str) -> Session:
        """Return a session by id."""
        try:
            return self._sessions[session_id]
        except KeyError:
            raise BookingError(f"unknown session {session_id}") from None

    def sessions_for(self, student_id: str) -> list[Session]:
        """The student's sessions, earliest first."""
        found = [s for s in self._sessions.values() if s.student_id == student_id]
        return sorted(found, key=lambda session: session.start)

    def book(self, request: Request, tutor_id: str, slots: list[Slot],
             package_id: str | None = None) -> Session:
        """Book the requested session with a tutor at the tutor's hourly rate.

        When ``package_id`` is given the package must belong to the student and be
        usable on the day of the session; one session is taken from it.
        """
        tutor = self._tutors.get(tutor_id)
        if tutor is None or not tutor.teaches(request.subject_code):
            raise BookingError(f"{tutor_id} does not teach {request.subject_code}")
        if not has_slot(tutor_id, request.start, request.end, slots):
            raise BookingError("the session is outside the tutor's availability")
        if not is_free(tutor_id, request.start, request.end, self.sessions):
            raise BookingError("the tutor already has a session at that time")
        if package_id is not None:
            self._usable_package(package_id, request.student_id, request.start.date()).consume()
        session = Session(f"S{next(self._ids):05d}", tutor_id, request.student_id,
                          request.subject_code, request.start, request.minutes,
                          tutor.hourly_rate, package_id=package_id)
        self._sessions[session.session_id] = session
        return session

    def _usable_package(self, package_id: str, student_id: str, day: date) -> Package:
        package = self.package(package_id)
        if package.student_id != student_id:
            raise BookingError(f"package {package_id} belongs to another student")
        if not package.usable_on(day):
            raise BookingError(f"package {package_id} cannot be used on {day}")
        return package

    def cancel(self, session_id: str, at: datetime) -> Session:
        """Cancel a booked session at time ``at``.

        A cancellation made less than ``LATE_CANCEL_HOURS`` hours before the start is
        late: the session stays chargeable and a package session is not given back.
        An earlier cancellation is free and returns the package session.
        """
        session = self.get(session_id)
        if session.status != "booked":
            raise BookingError(f"session {session_id} is {session.status}")
        notice_hours = (session.start - at).total_seconds() / 3600
        if notice_hours < LATE_CANCEL_HOURS:
            session.status = "late_cancelled"
        else:
            session.status = "cancelled"
            if session.package_id is not None:
                self.package(session.package_id).give_back()
        return session

    def finish(self, session_id: str, attended: bool = True) -> Session:
        """Mark a booked session as completed, or as a no-show when the student missed it."""
        session = self.get(session_id)
        if session.status != "booked":
            raise BookingError(f"session {session_id} is {session.status}")
        session.status = "completed" if attended else "no_show"
        return session

    def charge(self, session_id: str) -> Decimal:
        """What the student pays for one session."""
        session = self.get(session_id)
        package = self.package(session.package_id) if session.package_id else None
        return billing.session_charge(session, package)

    def purge_cancelled(self, before: datetime) -> int:
        """Forget free cancellations of sessions that started before ``before``."""
        removed = 0
        for session_id, session in list(self._sessions.items()):
            if session.status == "cancelled" and session.start < before:
                del self._sessions[session_id]
                removed += 1
        return removed
