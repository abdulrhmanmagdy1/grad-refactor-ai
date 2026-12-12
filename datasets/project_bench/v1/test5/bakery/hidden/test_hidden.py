from datetime import date, datetime

import pytest

from bakery import invoices, orders, stock
from bakery.models import Cafe, Oven, Recipe, StandingOrder
from bakery.ovens import OvenTimeline, batches_per_load, schedule_day
from bakery.recipes import batches_needed, ingredient_totals

ROLLS = Recipe("roll", 60, {"bread flour": 3000.0, "water": 1950.0}, 18, 2)
CROISSANT = Recipe("croissant", 48, {"pastry flour": 4000.0, "butter": 2200.0}, 22, 3)


def test_B1_partial_batch_is_rounded_up():
    assert batches_needed(ROLLS, 130) == 3
    assert batches_needed(ROLLS, 1) == 1
    assert batches_needed(ROLLS, 180) == 3


def test_B1_ingredients_cover_the_whole_order():
    totals = ingredient_totals({"roll": ROLLS}, {"roll": 90})
    assert totals["bread flour"] == 6000.0


def test_B2_purchase_orders_do_not_leak_between_calls():
    first = stock.purchase_order({"butter": 4500.0}, {"butter": 2500.0, "bread flour": 25000.0})
    assert first == {"butter": 2}
    second = stock.purchase_order({"bread flour": 30000.0}, {"butter": 2500.0, "bread flour": 25000.0})
    assert second == {"bread flour": 2}


def test_B2_weekly_purchase_twice_gives_the_same_answer():
    standing = [StandingOrder("BEAN", "roll", 60, frozenset({0, 1, 2, 3, 4}), 45)]
    shelf = stock.IngredientStock()
    packs = {"bread flour": 25000.0, "water": 1_000_000.0}
    once = orders.weekly_purchase(standing, {"roll": ROLLS}, shelf, date(2025, 3, 3), packs)
    twice = orders.weekly_purchase(standing, {"roll": ROLLS}, shelf, date(2025, 3, 3), packs)
    assert once == twice == {"bread flour": 1, "water": 1}


def test_B3_back_to_back_loads_are_allowed():
    timeline = OvenTimeline(Oven("deck", 8))
    timeline.book("roll", 4, datetime(2025, 3, 3, 4, 0), 18)
    assert timeline.is_free(datetime(2025, 3, 3, 4, 18), datetime(2025, 3, 3, 4, 36))
    timeline.book("roll", 4, datetime(2025, 3, 3, 4, 18), 18)
    assert timeline.is_free(datetime(2025, 3, 3, 3, 30), datetime(2025, 3, 3, 4, 0))


def test_B3_schedule_without_changeover_packs_loads():
    slots = schedule_day({"roll": ROLLS}, [Oven("deck", 8)], {"roll": 480}, datetime(2025, 3, 3, 4, 0), 0)
    assert [slot.start.minute for slot in slots] == [0, 18]


def test_S1_portal_cannot_read_outside_the_archive(tmp_path):
    archive = tmp_path / "archive"
    archive.mkdir()
    (tmp_path / "payroll.txt").write_text("salaries", encoding="utf-8")
    with pytest.raises((ValueError, OSError)):
        invoices.open_archived_invoice(archive, "../payroll.txt")
    with pytest.raises((ValueError, OSError)):
        invoices.open_archived_invoice(archive, str(tmp_path / "payroll.txt"))


def test_keep_portal_serves_archived_invoices(tmp_path):
    invoice = invoices.build_invoice("INV-2025-0003", Cafe("BEAN", "Bean There", 1.0, 1.0), [], date(2025, 3, 3))
    invoices.archive_invoice(tmp_path, invoice, "hello\n")
    assert invoices.open_archived_invoice(tmp_path, "INV-2025-0003.txt") == "hello\n"
    with pytest.raises(ValueError):
        invoices.open_archived_invoice(tmp_path, "INV-2025-0003.csv")


def test_keep_a_batch_is_never_split_across_loads():
    assert batches_per_load(CROISSANT, Oven("deck", 8)) == 2
    assert batches_per_load(CROISSANT, Oven("rack", 3)) == 1


def test_keep_fingerprint_is_stable_and_content_sensitive():
    a = invoices.fingerprint("Invoice INV-2025-0001\n")
    assert a == invoices.fingerprint("Invoice INV-2025-0001\n")
    assert a != invoices.fingerprint("Invoice INV-2025-0002\n")
    assert len(a) == 12


def test_keep_purchase_order_adds_to_existing_order():
    result = stock.purchase_order({"butter": 2600.0}, {"butter": 2500.0}, {"butter": 1, "salt": 3})
    assert result == {"butter": 3, "salt": 3}


def test_keep_render_matches_totals():
    cafe = Cafe("LOFT", "The Loft", 6.0, 8.0)
    delivered = [StandingOrder("LOFT", "roll", 75, frozenset({0}), 33)]
    invoice = invoices.build_invoice("INV-2025-0009", cafe, delivered, date(2025, 3, 3))
    gross = invoices.invoice_totals(invoice)[2]
    assert invoices.money(gross) in invoices.render_invoice(invoice, cafe)
