"""Insurance valuations of objects and the premiums for covering them on loan."""

from __future__ import annotations

from datetime import date

DAYS_PER_YEAR = 365
REVALUATION_YEARS = 5


def insurance_premium(value: float, rate_per_mille: float, days: int) -> float:
    """Premium for insuring ``value`` over ``days`` days, rounded to cents.

    ``rate_per_mille`` is the annual rate per thousand of insured value, as underwriters
    quote it; the premium is prorated over a 365-day year.
    """
    if days <= 0:
        raise ValueError("cover must last at least one day")
    annual = value * rate_per_mille / 1000
    return round(annual * days / DAYS_PER_YEAR, 2)


def nail_to_nail_value(object_values: list[float], transit_uplift: float = 0.1) -> float:
    """Sum insured for a loan, raised by ``transit_uplift`` to cover packing and transport."""
    if transit_uplift < 0:
        raise ValueError("the transit uplift cannot be negative")
    return round(sum(object_values) * (1 + transit_uplift), 2)


def indexed_value(value: float, index_then: float, index_now: float) -> float:
    """Bring an old valuation up to date with an art-market price index."""
    if index_then <= 0:
        raise ValueError("the price index must be positive")
    return round(value * index_now / index_then, 2)


def convert(amount: float, rate_to_eur: float) -> float:
    """Convert a valuation in another currency to euros."""
    if rate_to_eur <= 0:
        raise ValueError("an exchange rate must be positive")
    return round(amount * rate_to_eur, 2)


def revaluation_due(last_valued: date, today: date) -> bool:
    """Valuations are renewed every five years, on or after the anniversary."""
    try:
        anniversary = last_valued.replace(year=last_valued.year + REVALUATION_YEARS)
    except ValueError:
        anniversary = date(last_valued.year + REVALUATION_YEARS, 3, 1)
    return today >= anniversary
