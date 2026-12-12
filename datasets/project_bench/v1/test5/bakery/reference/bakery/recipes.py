"""Turning ordered quantities into batches and ingredient weights."""

from __future__ import annotations

from bakery.models import Recipe


def batches_needed(recipe: Recipe, units: int) -> int:
    """Return the number of batches to bake so that ``units`` items are ready.

    A batch cannot be split, and the bakery would rather have a few spare rolls
    left on the rack than send a cafe less than it ordered.
    """
    if units <= 0:
        return 0
    return -(-units // recipe.batch_units)


def ingredient_totals(recipes: dict[str, Recipe], production: dict[str, int]) -> dict[str, float]:
    """Grams of every ingredient needed for ``production`` (product name to units)."""
    totals: dict[str, float] = {}
    for product, units in production.items():
        recipe = recipes[product]
        batches = batches_needed(recipe, units)
        for name, grams in recipe.ingredients.items():
            totals[name] = totals.get(name, 0.0) + grams * batches
    return totals


def hydration(recipe: Recipe) -> float:
    """Water as a percentage of the total flour weight, to one decimal place.

    Every ingredient whose name ends in ``flour`` counts as flour.
    """
    flour = sum(grams for name, grams in recipe.ingredients.items() if name.endswith("flour"))
    if flour == 0:
        raise ValueError(f"{recipe.product} has no flour")
    water = recipe.ingredients.get("water", 0.0)
    return round(100 * water / flour, 1)
