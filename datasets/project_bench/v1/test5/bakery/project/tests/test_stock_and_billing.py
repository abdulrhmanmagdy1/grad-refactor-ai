from datetime import date

import pytest

from bakery.delivery import crates_for, order_stops, plan_runs, route_length
from bakery.invoices import (
    archive_invoice,
    build_invoice,
    delivery_fee_cents,
    invoice_totals,
    money,
    next_invoice_number,
    render_invoice,
    statement,
)
from bakery.models import Cafe, Recipe, StandingOrder
from bakery.stock import IngredientStock, Lot

ROLLS = Recipe("roll", 60, {"bread flour": 3000.0, "water": 1950.0}, 18, 2)
NEAR = Cafe("BEAN", "Bean There", 3.0, 4.0)
FAR = Cafe("LOFT", "The Loft", 6.0, 8.0, payment_terms_days=30)


def test_oldest_lot_is_used_first():
    shelf = IngredientStock()
    shelf.receive(Lot("bread flour", 25000.0, date(2025, 4, 30)))
    shelf.receive(Lot("bread flour", 10000.0, date(2025, 4, 1)))
    shelf.consume("bread flour", 12000.0, date(2025, 3, 3))
    assert shelf.on_hand("bread flour", date(2025, 4, 2)) == 23000.0


def test_consume_refuses_more_than_usable():
    shelf = IngredientStock()
    shelf.receive(Lot("butter", 5000.0, date(2025, 3, 1)))
    with pytest.raises(ValueError):
        shelf.consume("butter", 1000.0, date(2025, 3, 2))
    assert [lot.grams for lot in shelf.discard_expired(date(2025, 3, 2))] == [5000.0]


def test_shortfall_for_orders():
    shelf = IngredientStock()
    shelf.receive(Lot("bread flour", 4000.0, date(2025, 3, 31)))
    standing = [StandingOrder("BEAN", "roll", 120, frozenset({0}), 45)]
    missing = shelf.shortfall_for_orders(standing, {"roll": ROLLS}, date(2025, 3, 3))
    assert missing == {"bread flour": 2000.0, "water": 3900.0}


def test_delivery_fee_starts_beyond_the_free_radius():
    assert delivery_fee_cents(NEAR) == 0
    assert delivery_fee_cents(FAR) == 5 * 45


def test_invoice_numbers():
    assert next_invoice_number(None, 2025) == "INV-2025-0001"
    assert next_invoice_number("INV-2025-0041", 2025) == "INV-2025-0042"
    assert next_invoice_number("INV-2024-0311", 2025) == "INV-2025-0001"


def test_invoice_totals_and_text():
    delivered = [
        StandingOrder("LOFT", "roll", 120, frozenset({0}), 45),
        StandingOrder("BEAN", "roll", 60, frozenset({0}), 45),
    ]
    invoice = build_invoice("INV-2025-0007", FAR, delivered, date(2025, 3, 3))
    assert invoice.due == date(2025, 4, 2)
    assert invoice_totals(invoice) == (5625, 563, 6188)
    text = render_invoice(invoice, FAR)
    assert "Total" in text and money(6188) in text


def test_statement_marks_overdue(tmp_path):
    invoice = build_invoice("INV-2025-0001", NEAR, [StandingOrder("BEAN", "roll", 60, frozenset({0}), 45)], date(2025, 1, 6))
    rows, balance = statement([invoice], "BEAN", date(2025, 2, 1))
    assert balance == 2970
    assert rows == ["INV-2025-0001 29.70 OVERDUE"]
    assert archive_invoice(tmp_path, invoice, "x").name == "INV-2025-0001.txt"


def test_routes():
    assert [cafe.code for cafe in order_stops([FAR, NEAR])] == ["BEAN", "LOFT"]
    assert route_length([NEAR, FAR]) == 20.0
    runs = plan_runs({"BEAN": NEAR, "LOFT": FAR}, {"BEAN": 6, "LOFT": 5}, [("V1", 8), ("V2", 8)])
    assert [(run.van, run.stops) for run in runs] == [("V1", ["BEAN"]), ("V2", ["LOFT"])]
    assert crates_for([StandingOrder("BEAN", "roll", 61, frozenset({0}), 45)], {"roll": 30}) == 3
