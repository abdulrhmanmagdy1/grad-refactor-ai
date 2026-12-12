"""Price quotes for print jobs."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from printshop import catalog
from printshop.catalog import Finishing, JobSpec

CLICK_PRICE = {True: Decimal("0.065"), False: Decimal("0.012")}
VAT_RATE = Decimal("0.20")
QUOTE_VALID_DAYS = 30
CENT = Decimal("0.01")


def money(amount: Decimal) -> Decimal:
    """Round to whole cents, halves away from zero."""
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def press_sheets(spec: JobSpec) -> int:
    """Press sheets to load for the job, overs for make-ready and spoilage included.

    One copy takes ``pages`` sheets, or half of that rounded up when duplex; copies
    are imposed ``up`` to a press sheet; the overs are 3% of that, at least 10 sheets.
    """
    sheets_per_copy = math.ceil(spec.pages / 2) if spec.duplex else spec.pages
    net = math.ceil(spec.copies * sheets_per_copy / spec.up)
    return net + max(10, math.ceil(net * 3 / 100))


@dataclass(frozen=True)
class QuoteLine:
    """A priced line on a quote."""

    description: str
    quantity: int
    unit_price: Decimal

    @property
    def amount(self) -> Decimal:
        """Quantity times unit price, in whole cents."""
        return money(self.unit_price * self.quantity)


@dataclass
class Quote:
    """A price quote given to a customer."""

    quote_no: str
    customer: str
    issued: date
    lines: list[QuoteLine]

    @property
    def subtotal(self) -> Decimal:
        """Sum of the line amounts before VAT."""
        return sum((line.amount for line in self.lines), Decimal("0.00"))

    @property
    def total(self) -> Decimal:
        """Amount due with VAT."""
        return self.subtotal + money(self.subtotal * VAT_RATE)

    @property
    def valid_until(self) -> date:
        """Last day on which the customer can accept the quote."""
        return self.issued + timedelta(days=QUOTE_VALID_DAYS)

    def is_valid(self, on: date) -> bool:
        """True when the quote can still be accepted on ``on``."""
        return self.issued <= on <= self.valid_until


def finishing_lines(option: Finishing, copies: int, sheets: int) -> list[QuoteLine]:
    """Quote lines for one finishing option.

    ``copies`` is the number of finished copies and ``sheets`` the number of press
    sheets the job is printed on.
    """
    if copies < 1 or sheets < 1:
        raise ValueError("a job needs at least one copy and one sheet")
    lines = []
    if option.setup_fee:
        lines.append(QuoteLine(f"{option.name} set-up", 1, option.setup_fee))
    if option.per_sheet:
        lines.append(QuoteLine(f"{option.name} per sheet", copies, option.per_sheet))
    if option.per_copy:
        lines.append(QuoteLine(f"{option.name} per copy", copies, option.per_copy))
    return lines


def build_quote(spec: JobSpec, quote_no: str, customer: str, issued: date) -> Quote:
    """Price a job: paper, printing per impression, then each finishing option."""
    catalog.validate_spec(spec)
    paper = catalog.paper(spec.paper_code)
    sheets = press_sheets(spec)
    impressions = sheets * (2 if spec.duplex else 1)
    process = "Colour printing" if spec.colour else "Mono printing"
    lines = [
        QuoteLine(f"{paper.name} ({paper.size})", sheets, paper.price_per_sheet),
        QuoteLine(process, impressions, CLICK_PRICE[spec.colour]),
    ]
    for code in spec.finishing:
        lines.extend(finishing_lines(catalog.finishing(code), spec.copies, sheets))
    return Quote(quote_no, customer, issued, lines)
