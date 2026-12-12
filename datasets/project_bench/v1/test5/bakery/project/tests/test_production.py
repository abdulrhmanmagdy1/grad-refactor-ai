from datetime import date, datetime

import pytest

from bakery.models import Oven, Recipe, StandingOrder
from bakery.orders import change_quantity, find_order, production_for
from bakery.ovens import OvenTimeline, batches_per_load, schedule_day
from bakery.recipes import batches_needed, hydration, ingredient_totals

ROLLS = Recipe("roll", 60, {"bread flour": 3000.0, "water": 1950.0, "salt": 60.0}, 18, 2)
LOAF = Recipe("sourdough", 12, {"bread flour": 6000.0, "rye flour": 600.0, "water": 4950.0}, 40, 3)
RECIPES = {"roll": ROLLS, "sourdough": LOAF}
MONDAY = date(2025, 3, 3)


def test_batches_for_exact_multiples():
    assert batches_needed(ROLLS, 120) == 2
    assert batches_needed(LOAF, 12) == 1
    assert batches_needed(ROLLS, 0) == 0


def test_ingredient_totals_add_up_across_products():
    totals = ingredient_totals(RECIPES, {"roll": 60, "sourdough": 24})
    assert totals["bread flour"] == 3000.0 + 12000.0
    assert totals["rye flour"] == 1200.0
    assert totals["salt"] == 60.0


def test_hydration_counts_every_flour():
    assert hydration(ROLLS) == 65.0
    assert hydration(LOAF) == 75.0


def test_production_skips_paused_and_other_days():
    standing = [
        StandingOrder("BEAN", "roll", 60, frozenset({0, 2}), 45),
        StandingOrder("LOFT", "roll", 60, frozenset({0}), 45, paused_until=MONDAY),
        StandingOrder("LOFT", "sourdough", 12, frozenset({0, 1}), 520),
    ]
    assert production_for(standing, MONDAY) == {"roll": 60, "sourdough": 12}
    assert production_for(standing, date(2025, 3, 10)) == {"roll": 120, "sourdough": 12}


def test_change_quantity_and_cancel():
    standing = [StandingOrder("BEAN", "roll", 60, frozenset({0}), 45)]
    change_quantity(standing, "BEAN", "roll", 120)
    assert find_order(standing, "BEAN", "roll").quantity == 120
    change_quantity(standing, "BEAN", "roll", 0)
    assert standing == []
    with pytest.raises(KeyError):
        find_order(standing, "BEAN", "roll")


def test_batches_per_load():
    assert batches_per_load(ROLLS, Oven("deck", 8)) == 4
    assert batches_per_load(LOAF, Oven("rack", 2)) == 0


def test_booking_overlap_is_refused():
    timeline = OvenTimeline(Oven("deck", 8))
    timeline.book("roll", 2, datetime(2025, 3, 3, 4, 0), 18)
    with pytest.raises(ValueError):
        timeline.book("roll", 1, datetime(2025, 3, 3, 4, 10), 18)


def test_schedule_uses_both_ovens():
    ovens = [Oven("deck", 8), Oven("rack", 6)]
    start = datetime(2025, 3, 3, 4, 0)
    slots = schedule_day(RECIPES, ovens, {"roll": 600}, start)
    assert sum(slot.batches for slot in slots) == 10
    assert {slot.oven for slot in slots} == {"deck", "rack"}
    deck = sorted(slot.start for slot in slots if slot.oven == "deck")
    assert deck[1] == datetime(2025, 3, 3, 4, 28)


def test_schedule_refuses_a_product_no_oven_can_take():
    with pytest.raises(ValueError):
        schedule_day(RECIPES, [Oven("small", 2)], {"sourdough": 12}, datetime(2025, 3, 3, 4, 0))
