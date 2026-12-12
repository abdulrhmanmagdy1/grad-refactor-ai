"""Product classes and the temperature range each one must be kept in."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProductClass:
    """A class of goods with its allowed range in °C (both ends included).

    ``allowance_minutes`` is how long the goods may spend outside the range in one
    go before the load counts as damaged.
    """

    name: str
    min_c: float
    max_c: float
    allowance_minutes: int
    description: str


PRODUCT_CLASSES = {
    "frozen": ProductClass("frozen", -60.0, -18.0, 30, "Frozen food and ice cream"),
    "chilled": ProductClass("chilled", 0.0, 5.0, 60, "Fresh meat, fish and dairy"),
    "pharma": ProductClass("pharma", 2.0, 8.0, 15, "Vaccines and medicines"),
    "produce": ProductClass("produce", 4.0, 12.0, 120, "Fruit and vegetables"),
}


def product_class(name: str) -> ProductClass:
    """Return a product class by name; ValueError for an unknown one."""
    try:
        return PRODUCT_CLASSES[name]
    except KeyError:
        raise ValueError(f"unknown product class {name!r}") from None


def in_range(celsius: float, product: ProductClass) -> bool:
    """Return True when a temperature is inside the class's range."""
    return product.min_c <= celsius <= product.max_c


def deviation(celsius: float, product: ProductClass) -> float:
    """How many degrees a temperature lies outside the class's range (0 inside it)."""
    return max(product.min_c - celsius, celsius - product.max_c, 0.0)
