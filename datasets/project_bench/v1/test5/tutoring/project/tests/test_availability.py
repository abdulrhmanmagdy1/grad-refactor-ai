from datetime import date, datetime, time
from decimal import Decimal

from tutoring.availability import Request, Slot, match_tutors, open_starts
from tutoring.models import Session, Tutor

MONDAY = date(2026, 3, 2)


def tutors():
    return [
        Tutor("T1", "Amira", {"MATH-GCSE", "PHYS-GCSE"}, Decimal("40"), 4.5),
        Tutor("T2", "Ben", {"MATH-GCSE"}, Decimal("30"), 4.0),
        Tutor("T3", "Chloe", {"CHEM-ALEVEL"}, Decimal("35"), 5.0),
    ]


def slots():
    return [
        Slot("T1", 0, time(15, 0), time(19, 0)),
        Slot("T2", 0, time(16, 0), time(18, 0)),
        Slot("T3", 0, time(15, 0), time(19, 0)),
    ]


def test_slot_covers_a_session_ending_with_the_slot():
    slot = Slot("T1", 0, time(15, 0), time(19, 0))
    assert slot.covers(datetime(2026, 3, 2, 18, 0), datetime(2026, 3, 2, 19, 0))
    assert not slot.covers(datetime(2026, 3, 2, 18, 30), datetime(2026, 3, 2, 19, 30))
    assert not slot.covers(datetime(2026, 3, 3, 16, 0), datetime(2026, 3, 3, 17, 0))


def test_match_filters_by_subject_and_sorts_by_rate():
    request = Request("ST1", "MATH-GCSE", datetime(2026, 3, 2, 16, 0), 60)
    found = match_tutors(request, tutors(), slots(), [])
    assert [tutor.tutor_id for tutor in found] == ["T2", "T1"]


def test_match_respects_max_rate_and_bookings():
    request = Request("ST1", "MATH-GCSE", datetime(2026, 3, 2, 16, 0), 60, Decimal("35"))
    busy = Session("S1", "T2", "ST9", "MATH-GCSE", datetime(2026, 3, 2, 16, 30), 60,
                   Decimal("30"))
    assert match_tutors(request, tutors(), slots(), [busy]) == []


def test_open_starts_skip_booked_time():
    booked = Session("S1", "T2", "ST9", "MATH-GCSE", datetime(2026, 3, 2, 16, 30), 60,
                     Decimal("30"))
    starts = open_starts("T2", MONDAY, 30, slots(), [booked])
    assert [start.time() for start in starts] == [time(16, 0), time(17, 30)]
