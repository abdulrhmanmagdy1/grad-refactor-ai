import json
import sqlite3
from datetime import date

import pytest

from solarco.crews import Booking, Crew, crew_load, last_working_day, schedule_install
from solarco.financing import load_rate_card, monthly_payment, payback_years
from solarco.permits import PermitStore


def make_store() -> PermitStore:
    store = PermitStore(sqlite3.connect(":memory:"))
    store.add("P-1", "J-100", "Springfield", date(2024, 5, 1))
    store.add("P-2", "J-101", "Shelbyville", date(2024, 5, 2))
    return store


def test_permit_lifecycle():
    store = make_store()
    store.advance("P-1", "submitted", date(2024, 5, 3))
    store.advance("P-1", "approved", date(2024, 5, 20))
    assert store.get("P-1").status == "approved"
    with pytest.raises(ValueError):
        store.advance("P-2", "approved", date(2024, 5, 3))
    with pytest.raises(KeyError):
        store.advance("P-9", "submitted", date(2024, 5, 3))


def test_permit_board_and_waiting_list():
    store = make_store()
    store.advance("P-2", "submitted", date(2024, 5, 2))
    assert [permit.permit_id for permit in store.listing("jurisdiction")] == ["P-2", "P-1"]
    assert [permit.permit_id for permit in store.waiting_longer_than(14, date(2024, 6, 1))] == [
        "P-2"
    ]
    assert [permit.permit_id for permit in store.in_jurisdiction("Springfield")] == ["P-1"]


def test_last_working_day_skips_sundays():
    assert last_working_day(date(2024, 6, 6), 3) == date(2024, 6, 8)
    assert last_working_day(date(2024, 6, 7), 3) == date(2024, 6, 10)


def test_schedule_install_moves_past_a_busy_crew():
    crew = Crew("Alpha", frozenset({"roof"}))
    crew.book(Booking("J-1", date(2024, 6, 3), date(2024, 6, 5)))
    _, booking = schedule_install([crew], "J-2", date(2024, 6, 4), 2, "roof")
    assert booking.first_day == date(2024, 6, 6)
    assert crew_load(crew, date(2024, 6, 1), date(2024, 6, 30)) == 5


def test_schedule_install_needs_a_qualified_crew():
    with pytest.raises(LookupError):
        schedule_install([Crew("Beta", frozenset({"roof"}))], "J-3", date(2024, 6, 3), 1, "ground")


def test_monthly_payment():
    assert monthly_payment(12_000, 0.0, 12) == 1000.0
    assert monthly_payment(20_000, 0.06, 120) == 222.04
    assert monthly_payment(0, 0.06, 120) == 0.0


def test_payback_and_rate_card(tmp_path):
    assert payback_years(14_000, 7000, 0.20) == 10.0
    card = tmp_path / "rates.json"
    card.write_text(json.dumps({"standard": 2.9, "premium": "3.4"}), encoding="utf-8")
    assert load_rate_card(card) == {"standard": 2.9, "premium": 3.4}
