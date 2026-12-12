"""Ingredient stock on the shelf, kept as dated lots, and purchase planning."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from bakery import orders
from bakery import recipes as recipe_math
from bakery.models import Recipe, StandingOrder


@dataclass
class Lot:
    """A delivery of one ingredient, usable up to and including ``best_before``."""

    ingredient: str
    grams: float
    best_before: date


class IngredientStock:
    """Ingredient lots on the shelf. The lots that go off first are used first."""

    def __init__(self) -> None:
        self._lots: list[Lot] = []

    def receive(self, lot: Lot) -> None:
        """Put a delivered lot on the shelf."""
        if lot.grams <= 0:
            raise ValueError("a delivered lot must have a positive weight")
        self._lots.append(lot)
        self._lots.sort(key=lambda item: item.best_before)

    def on_hand(self, ingredient: str, day: date) -> float:
        """Grams of ``ingredient`` that are still usable on ``day``."""
        return sum(
            lot.grams
            for lot in self._lots
            if lot.ingredient == ingredient and lot.best_before >= day
        )

    def discard_expired(self, day: date) -> list[Lot]:
        """Take every lot past its best-before date off the shelf and return them."""
        expired = [lot for lot in self._lots if lot.best_before < day]
        self._lots = [lot for lot in self._lots if lot.best_before >= day]
        return expired

    def consume(self, ingredient: str, grams: float, day: date) -> None:
        """Use ``grams`` of ``ingredient`` on ``day``, oldest usable lots first.

        Raises ValueError and changes nothing when there is not enough.
        """
        if grams > self.on_hand(ingredient, day):
            raise ValueError(f"not enough {ingredient} for {grams:.0f} g")
        remaining = grams
        for lot in self._lots:
            if remaining <= 0:
                break
            if lot.ingredient != ingredient or lot.best_before < day:
                continue
            taken = min(lot.grams, remaining)
            lot.grams -= taken
            remaining -= taken
        self._lots = [lot for lot in self._lots if lot.grams > 0]

    def shortfall(self, needs: dict[str, float], day: date) -> dict[str, float]:
        """Grams missing for each ingredient in ``needs``; covered ones are left out."""
        missing: dict[str, float] = {}
        for ingredient, grams in needs.items():
            gap = grams - self.on_hand(ingredient, day)
            if gap > 0:
                missing[ingredient] = gap
        return missing

    def shortfall_for_orders(
        self, standing: list[StandingOrder], recipes: dict[str, Recipe], day: date
    ) -> dict[str, float]:
        """Shortfall for everything the standing orders due on ``day`` need."""
        production = orders.production_for(standing, day)
        return self.shortfall(recipe_math.ingredient_totals(recipes, production), day)


def purchase_order(
    shortfall: dict[str, float],
    pack_grams: dict[str, float],
    on_order: dict[str, int] | None = None,
) -> dict[str, int]:
    """Packs of each ingredient to buy so that ``shortfall`` is covered.

    Suppliers sell whole packs of ``pack_grams`` grams. ``on_order`` holds packs
    already ordered this week; the result is that order with the new packs added.
    """
    result = dict(on_order or {})
    for ingredient, grams in shortfall.items():
        packs = math.ceil(grams / pack_grams[ingredient])
        result[ingredient] = result.get(ingredient, 0) + packs
    return result
