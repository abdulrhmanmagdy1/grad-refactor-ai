import json
import logging
import sqlite3
from datetime import date

import pytest

from solarco.crews import Booking, Crew, overlaps, schedule_install
from solarco.financing import LoanOffer, build_quote, load_rate_card
from solarco.permits import PermitStore
from solarco.sizing import annual_production, panels_needed


def make_store() -> PermitStore:
    store = PermitStore(sqlite3.connect(":memory:"))
    store.add("P-1", "J-100", "Springfield", date(2024, 5, 1))
    store.add("P-2", "J-101", "Coeur d'Alene", date(2024, 5, 2))
    return store


def test_B1_panels_needed_covers_the_target():
    count = panels_needed(5000, 400, 5)
    assert count == 8
    assert annual_production(count, 400, 5) >= 5000


def test_B2_quote_payment_uses_rate_and_term():
    offer = LoanOffer("SunBank", apr=0.06, term_months=120, down_payment=1600)
    quote = build_quote(7.2, 3.0, offer, 5.0, 0.20)
    assert quote.financed == 20_000
    assert quote.monthly_payment == 222.04


def test_B3_booking_that_starts_earlier_still_clashes():
    assert overlaps(
        Booking("new", date(2024, 6, 3), date(2024, 6, 5)),
        Booking("old", date(2024, 6, 5), date(2024, 6, 8)),
    )
    crew = Crew("Alpha", frozenset({"roof"}))
    crew.book(Booking("J-1", date(2024, 6, 5), date(2024, 6, 8)))
    _, booking = schedule_install([crew], "J-2", date(2024, 6, 3), 3, "roof")
    assert booking.first_day == date(2024, 6, 10)


def test_S1_jurisdiction_is_not_spliced_into_sql():
    store = make_store()
    assert store.in_jurisdiction("x' OR '1'='1") == []
    assert [permit.permit_id for permit in store.in_jurisdiction("Coeur d'Alene")] == ["P-2"]


def test_keep_jurisdiction_lookup():
    store = make_store()
    assert [permit.permit_id for permit in store.in_jurisdiction("Springfield")] == ["P-1"]
    assert store.in_jurisdiction("Ogdenville") == []


def test_keep_listing_only_sorts_by_known_columns():
    store = make_store()
    with pytest.raises(ValueError):
        store.listing("status; DROP TABLE permits")
    assert [permit.permit_id for permit in store.listing("jurisdiction")] == ["P-2", "P-1"]
    assert store.get("P-1") is not None


def test_keep_rate_card_errors_are_logged_and_raised(tmp_path, caplog):
    card = tmp_path / "rates.json"
    card.write_text("{not json", encoding="utf-8")
    with caplog.at_level(logging.ERROR), pytest.raises(json.JSONDecodeError):
        load_rate_card(card)
    assert "rate card" in caplog.text


def test_keep_separate_bookings_do_not_clash():
    first = Booking("a", date(2024, 6, 3), date(2024, 6, 5))
    later = Booking("b", date(2024, 6, 6), date(2024, 6, 8))
    assert not overlaps(first, later)
    assert not overlaps(later, first)
    assert overlaps(first, first)


def test_keep_no_target_needs_no_panels():
    assert panels_needed(0, 400, 5) == 0


def test_keep_quote_prices_and_credit():
    offer = LoanOffer("SunBank", apr=0.05, term_months=100, down_payment=21_600)
    quote = build_quote(7.2, 3.0, offer, 5.0, 0.20)
    assert (quote.gross_price, quote.tax_credit, quote.net_price) == (21_600, 6_480, 15_120)
    assert quote.financed == 0
    assert quote.monthly_payment == 0.0
