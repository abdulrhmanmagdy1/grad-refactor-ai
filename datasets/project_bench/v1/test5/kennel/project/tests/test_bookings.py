from datetime import date

import pytest

from helpers import make_book, make_dog

from kennel.bookings import BookingError, run_size_for, upcoming_stays
from kennel.models import VaccineRecord
from kennel.vaccines import booster_reminders, missing_vaccines


def test_run_size_follows_weight():
    assert run_size_for(4.0) == "small"
    assert run_size_for(10.0) == "medium"
    assert run_size_for(30.0) == "large"


def test_book_picks_smallest_fitting_run():
    book = make_book()
    book.add_dog(make_dog("D1", weight=18.0))
    stay = book.book("D1", date(2026, 7, 1), date(2026, 7, 4))
    assert stay.run_id == "R2"
    assert stay.nights == 3


def test_full_run_moves_next_dog_up_a_size():
    book = make_book()
    book.add_dog(make_dog("D1"))
    book.add_dog(make_dog("D2"))
    book.book("D1", date(2026, 7, 1), date(2026, 7, 5))
    second = book.book("D2", date(2026, 7, 3), date(2026, 7, 6))
    assert second.run_id == "R2"


def test_back_to_back_stays_share_a_run():
    book = make_book()
    book.add_dog(make_dog("D1"))
    book.add_dog(make_dog("D2"))
    book.book("D1", date(2026, 7, 1), date(2026, 7, 5))
    second = book.book("D2", date(2026, 7, 5), date(2026, 7, 8))
    assert second.run_id == "R1"


def test_unvaccinated_dog_is_refused():
    book = make_book()
    book.add_dog(make_dog("D1", vaccines=[]))
    with pytest.raises(BookingError, match="rabies"):
        book.book("D1", date(2026, 7, 1), date(2026, 7, 3))


def test_missing_vaccines_lists_absent_ones_in_order():
    dog = make_dog(
        vaccines=[VaccineRecord("Distemper", date(2026, 1, 1), date(2028, 1, 1))]
    )
    assert missing_vaccines(dog, date(2026, 5, 1), date(2026, 5, 3)) == [
        "rabies",
        "parvovirus",
        "kennel cough",
    ]


def test_cancel_owner_stays_keeps_other_owners():
    book = make_book()
    book.add_dog(make_dog("D1", owner_id="O1"))
    book.add_dog(make_dog("D2", owner_id="O2", weight=30.0))
    book.book("D1", date(2026, 8, 1), date(2026, 8, 3))
    book.book("D2", date(2026, 8, 1), date(2026, 8, 3))
    removed = book.cancel_owner_stays("O1", date(2026, 7, 20))
    assert [s.dog_id for s in removed] == ["D1"]
    assert [s.dog_id for s in book.stays] == ["D2"]


def test_upcoming_stays_within_horizon():
    book = make_book()
    book.add_dog(make_dog("D1"))
    book.book("D1", date(2026, 7, 10), date(2026, 7, 12))
    book.book("D1", date(2026, 9, 10), date(2026, 9, 12))
    found = upcoming_stays(book, date(2026, 7, 1), 30)
    assert [s.check_in for s in found] == [date(2026, 7, 10)]


def test_no_reminders_when_vaccines_are_current():
    book = make_book()
    book.add_dog(make_dog("D1"))
    book.book("D1", date(2026, 7, 10), date(2026, 7, 12))
    assert booster_reminders(book, date(2026, 7, 1)) == {}
