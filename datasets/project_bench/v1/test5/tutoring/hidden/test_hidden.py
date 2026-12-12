import random
import sqlite3
from datetime import date, datetime, time
from decimal import Decimal

import pytest

from tutoring.availability import Request, Slot, match_tutors
from tutoring.billing import monthly_invoice
from tutoring.models import Package, Tutor
from tutoring.notes import Note, NoteStore
from tutoring.sessions import SessionBook

MONDAY_SLOTS = [Slot("T1", 0, time(15, 0), time(19, 0))]


def _book():
    tutor = Tutor("T1", "Amira", {"MATH-GCSE"}, Decimal("40"), 4.5)
    return SessionBook([tutor], [Package("P1", "ST1", 10, 0, date(2027, 6, 30))])


def _request(day, minutes=60):
    return Request("ST1", "MATH-GCSE", datetime.combine(day, time(16, 0)), minutes)


def test_B1_invoice_ignores_the_same_month_of_another_year():
    book = _book()
    old = book.book(_request(date(2025, 3, 3)), "T1", MONDAY_SLOTS)
    new = book.book(_request(date(2026, 3, 2)), "T1", MONDAY_SLOTS)
    book.finish(old.session_id)
    book.finish(new.session_id)
    invoice = monthly_invoice(book, "ST1", 2026, 3)
    assert [line.session_id for line in invoice.lines] == [new.session_id]
    assert invoice.total == Decimal("40.00")


def test_B2_cancelling_days_ahead_is_free_and_returns_the_package_session():
    book = _book()
    session = book.book(_request(date(2026, 3, 9)), "T1", MONDAY_SLOTS, package_id="P1")
    book.cancel(session.session_id, datetime(2026, 3, 6, 15, 0))
    assert session.status == "cancelled"
    assert book.package("P1").remaining == 10
    assert book.charge(session.session_id) == Decimal("0.00")


def test_B2_cancelling_exactly_a_day_ahead_is_free():
    book = _book()
    session = book.book(_request(date(2026, 3, 9)), "T1", MONDAY_SLOTS)
    book.cancel(session.session_id, datetime(2026, 3, 8, 16, 0))
    assert session.status == "cancelled"


def test_B3_same_rate_prefers_the_better_rated_tutor():
    tutors = [
        Tutor("T1", "Amira", {"MATH-GCSE"}, Decimal("40"), 3.9),
        Tutor("T2", "Ben", {"MATH-GCSE"}, Decimal("40"), 4.8),
        Tutor("T3", "Chloe", {"MATH-GCSE"}, Decimal("35"), 4.1),
    ]
    slots = [Slot(t, 0, time(15, 0), time(19, 0)) for t in ("T1", "T2", "T3")]
    found = match_tutors(_request(date(2026, 3, 2)), tutors, slots, [])
    assert [tutor.tutor_id for tutor in found] == ["T3", "T2", "T1"]


def test_S1_share_tokens_cannot_be_reproduced_from_the_random_seed():
    first, second = NoteStore(sqlite3.connect(":memory:")), NoteStore(sqlite3.connect(":memory:"))
    random.seed(2026)
    token_a = first.create_share_link("ST1", date(2026, 4, 1))
    random.seed(2026)
    token_b = second.create_share_link("ST1", date(2026, 4, 1))
    assert token_a != token_b


def test_keep_share_tokens_are_long_and_distinct():
    store = NoteStore(sqlite3.connect(":memory:"))
    tokens = {store.create_share_link("ST1", date(2026, 4, 1)) for _ in range(20)}
    assert len(tokens) == 20
    assert all(len(token) >= 20 for token in tokens)


def test_keep_share_link_expires_after_its_day():
    store = NoteStore(sqlite3.connect(":memory:"))
    store.add(Note("ST1", "T1", "MATH-GCSE", date(2026, 3, 2), "Good start.", 6))
    token = store.create_share_link("ST1", date(2026, 4, 1))
    assert store.notes_for_token(token, date(2026, 4, 1))[0].body == "Good start."
    with pytest.raises(LookupError):
        store.notes_for_token(token, date(2026, 4, 2))
    with pytest.raises(LookupError):
        store.notes_for_token("not-a-token", date(2026, 3, 1))


def test_keep_notes_for_several_students_are_grouped():
    store = NoteStore(sqlite3.connect(":memory:"))
    store.add(Note("ST1", "T1", "MATH-GCSE", date(2026, 3, 2), "a"))
    store.add(Note("ST2", "T1", "MATH-GCSE", date(2026, 3, 3), "b"))
    store.add(Note("ST1", "T1", "MATH-GCSE", date(2026, 3, 4), "c"))
    store.add(Note("ST3", "T1", "MATH-GCSE", date(2026, 3, 4), "d"))
    grouped = store.for_students(["ST1", "ST2", "ST9"])
    assert {k: [n.body for n in v] for k, v in grouped.items()} == {"ST1": ["c", "a"],
                                                                     "ST2": ["b"]}
    assert store.for_students(["x') OR 1=1 --"]) == {}
    assert store.for_students([]) == {}


def test_keep_purge_forgets_only_old_free_cancellations():
    book = _book()
    old = book.book(_request(date(2026, 3, 2)), "T1", MONDAY_SLOTS)
    kept = book.book(_request(date(2026, 3, 9)), "T1", MONDAY_SLOTS)
    late = book.book(_request(date(2026, 3, 16)), "T1", MONDAY_SLOTS)
    newer = book.book(_request(date(2026, 3, 23)), "T1", MONDAY_SLOTS)
    old.status = "cancelled"
    late.status = "late_cancelled"
    newer.status = "cancelled"
    assert book.purge_cancelled(datetime(2026, 3, 20)) == 1
    assert [s.session_id for s in book.sessions] == [kept.session_id, late.session_id,
                                                     newer.session_id]


def test_keep_late_cancellation_keeps_the_package_session():
    book = _book()
    session = book.book(_request(date(2026, 3, 9)), "T1", MONDAY_SLOTS, package_id="P1")
    book.cancel(session.session_id, datetime(2026, 3, 9, 10, 0))
    assert session.status == "late_cancelled"
    assert book.package("P1").remaining == 9
    assert book.charge(session.session_id) == Decimal("40.00")


def test_keep_invoice_for_a_month_in_one_year():
    book = _book()
    first = book.book(_request(date(2026, 3, 2), 90), "T1", MONDAY_SLOTS, package_id="P1")
    second = book.book(_request(date(2026, 3, 30)), "T1", MONDAY_SLOTS)
    book.book(_request(date(2026, 4, 6)), "T1", MONDAY_SLOTS)
    book.finish(first.session_id)
    book.finish(second.session_id, attended=False)
    invoice = monthly_invoice(book, "ST1", 2026, 3)
    assert [line.amount for line in invoice.lines] == [Decimal("60.00"), Decimal("40.00")]
    assert invoice.total == Decimal("100.00")


def test_keep_cheaper_tutor_comes_first():
    tutors = [
        Tutor("T1", "Amira", {"MATH-GCSE"}, Decimal("45"), 5.0),
        Tutor("T2", "Ben", {"MATH-GCSE"}, Decimal("30"), 3.0),
    ]
    slots = [Slot(t, 0, time(15, 0), time(19, 0)) for t in ("T1", "T2")]
    found = match_tutors(_request(date(2026, 3, 2)), tutors, slots, [])
    assert [tutor.tutor_id for tutor in found] == ["T2", "T1"]
