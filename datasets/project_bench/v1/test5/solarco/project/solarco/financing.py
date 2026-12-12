"""Customer quotes: system price, tax credit, loan payments and payback."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

FEDERAL_CREDIT_RATE = 0.30


@dataclass(frozen=True)
class LoanOffer:
    """A financing product from one of our lending partners."""

    lender: str
    apr: float
    term_months: int
    down_payment: float = 0.0


@dataclass(frozen=True)
class Quote:
    """What the customer signs."""

    gross_price: float
    tax_credit: float
    net_price: float
    financed: float
    monthly_payment: float
    payback_years: float


def load_rate_card(path: Path) -> dict[str, float]:
    """Read the price-per-watt rate card maintained by sales."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.exception("could not read the rate card %s", path)
        raise
    return {str(key): float(value) for key, value in data.items()}


def monthly_payment(principal: float, annual_rate: float, months: int) -> float:
    """Level monthly payment of an amortizing loan, rounded to cents."""
    if months <= 0:
        raise ValueError("a loan needs at least one month")
    if principal <= 0:
        return 0.0
    if annual_rate == 0:
        return round(principal / months, 2)
    rate = annual_rate / 12
    return round(principal * rate / (1 - (1 + rate) ** -months), 2)


def _yearly_output_kwh(system_kw: float, peak_sun_hours: float) -> float:
    return system_kw * peak_sun_hours * 365 * 0.86


def payback_years(net_price: float, yearly_kwh: float, price_per_kwh: float) -> float:
    """Years of avoided electricity bills needed to recover the net price."""
    savings = yearly_kwh * price_per_kwh
    if savings <= 0:
        return float("inf")
    return round(net_price / savings, 1)


def build_quote(
    system_kw: float,
    price_per_watt: float,
    offer: LoanOffer,
    peak_sun_hours: float,
    price_per_kwh: float,
) -> Quote:
    """Price a system and finance it; the tax credit is 30% of the gross price."""
    gross = round(system_kw * 1000 * price_per_watt, 2)
    credit = round(gross * FEDERAL_CREDIT_RATE, 2)
    net = round(gross - credit, 2)
    financed = max(0.0, round(gross - offer.down_payment, 2))
    payment = monthly_payment(financed, offer.term_months, offer.apr)
    yearly_kwh = _yearly_output_kwh(system_kw, peak_sun_hours)
    return Quote(gross, credit, net, financed, payment, payback_years(net, yearly_kwh, price_per_kwh))
