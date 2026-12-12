"""Standing orders from cafes: what to bake each day and what to buy each week."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from bakery import recipes as recipe_math
from bakery import stock
from bakery.models import Recipe, StandingOrder


def production_for(standing: list[StandingOrder], day: date) -> dict[str, int]:
    """Units of each product due on ``day`` across all cafes."""
    totals: dict[str, int] = defaultdict(int)
    for order in standing:
        if order.due_on(day):
            totals[order.product] += order.quantity
    return dict(totals)


def find_order(standing: list[StandingOrder], cafe: str, product: str) -> StandingOrder:
    """The standing order of ``cafe`` for ``product``; KeyError when there is none."""
    for order in standing:
        if order.cafe == cafe and order.product == product:
            return order
    raise KeyError(f"{cafe} has no standing order for {product}")


def change_quantity(
    standing: list[StandingOrder], cafe: str, product: str, quantity: int
) -> StandingOrder:
    """Set a cafe's standing quantity for ``product``; zero cancels the order."""
    if quantity < 0:
        raise ValueError("quantity cannot be negative")
    order = find_order(standing, cafe, product)
    if quantity == 0:
        standing.remove(order)
    else:
        order.quantity = quantity
    return order


def weekly_purchase(
    standing: list[StandingOrder],
    recipes: dict[str, Recipe],
    inventory: stock.IngredientStock,
    week_start: date,
    pack_grams: dict[str, float],
) -> dict[str, int]:
    """Packs to buy so that every order due in the seven days from ``week_start`` can be baked.

    Stock is counted as it stands on ``week_start``.
    """
    needs: dict[str, float] = defaultdict(float)
    for offset in range(7):
        day = week_start + timedelta(days=offset)
        production = production_for(standing, day)
        for name, grams in recipe_math.ingredient_totals(recipes, production).items():
            needs[name] += grams
    return stock.purchase_order(inventory.shortfall(dict(needs), week_start), pack_grams)
