from datetime import date

import pytest

from museum.loans import LoanBook
from museum.valuation import convert, indexed_value, nail_to_nail_value, revaluation_due


def make_book() -> LoanBook:
    book = LoanBook()
    book.open_loan(
        "L-1", "Rijksmuseum", ["1987.042"], (date(2024, 3, 1), date(2024, 6, 30)), 120_000
    )
    return book


def test_loan_duration_counts_both_ends():
    loan = make_book().loans[0]
    assert loan.duration_days() == 122


def test_object_is_out_during_the_loan():
    book = make_book()
    assert book.lent_on("1987.42", date(2024, 4, 15)).loan_id == "L-1"
    assert book.lent_on("1987.42", date(2024, 2, 1)) is None


def test_double_booking_is_refused():
    book = make_book()
    with pytest.raises(ValueError):
        book.open_loan("L-2", "Prado", ["1987.42"], (date(2024, 6, 1), date(2024, 9, 1)), 1)


def test_overdue_and_archive():
    book = make_book()
    assert [loan.loan_id for loan in book.overdue(date(2024, 7, 2))] == ["L-1"]
    book.mark_returned("L-1")
    assert book.overdue(date(2024, 7, 2)) == []
    assert [loan.loan_id for loan in book.archive_returned()] == ["L-1"]
    assert book.loans == []


def test_valuation_helpers():
    assert nail_to_nail_value([100_000, 20_000]) == 132_000
    assert indexed_value(10_000, 80, 100) == 12_500
    assert convert(1_000, 0.92) == 920
    assert revaluation_due(date(2019, 6, 1), date(2024, 6, 1))
    assert not revaluation_due(date(2020, 6, 1), date(2024, 6, 1))
