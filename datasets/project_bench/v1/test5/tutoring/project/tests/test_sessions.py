from datetime import date, datetime, time
from decimal import Decimal

import pytest

from tutoring.availability import Request, Slot
from tutoring.models import Package, Tutor
from tutoring.sessions import BookingError, SessionBook

SLOTS = [Slot("T1", 0, time(15, 0), time(19, 0))]


def make_book():
    tutor = Tutor("T1", "Amira", {"MATH-GCSE"}, Decimal("40"), 4.5)
    package = Package("P1", "ST1", 10, 10, date(2026, 6, 30))
    return SessionBook([tutor], [package])


def request(hour=16):
    return Request("ST1", "MATH-GCSE", datetime(2026, 3, 2, hour, 0), 60)


def test_booking_takes_a_session_from_the_package():
    book = make_book()
    session = book.book(request(), "T1", SLOTS, package_id="P1")
    assert session.rate == Decimal("40")
    assert book.package("P1").remaining == 9


def test_booking_outside_availability_is_refused():
    with pytest.raises(BookingError):
        make_book().book(request(hour=19), "T1", SLOTS)


def test_double_booking_is_refused():
    book = make_book()
    book.book(request(), "T1", SLOTS)
    with pytest.raises(BookingError):
        book.book(request(), "T1", SLOTS)


def test_cancelling_two_hours_before_is_late():
    book = make_book()
    session = book.book(request(), "T1", SLOTS, package_id="P1")
    book.cancel(session.session_id, datetime(2026, 3, 2, 14, 0))
    assert session.status == "late_cancelled"
    assert book.package("P1").remaining == 9
    assert book.charge(session.session_id) == Decimal("36.00")


def test_no_show_is_charged_at_full_rate():
    book = make_book()
    session = book.book(request(), "T1", SLOTS)
    book.finish(session.session_id, attended=False)
    assert session.status == "no_show"
    assert book.charge(session.session_id) == Decimal("40.00")
