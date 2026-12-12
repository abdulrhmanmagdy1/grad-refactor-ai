"""Invoices for delivered orders, cafe statements and the invoice archive."""

from __future__ import annotations

import hashlib
import math
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from bakery.models import Cafe, Invoice, InvoiceLine, StandingOrder

VAT_RATE = Decimal("0.10")
FREE_DELIVERY_KM = 5.0
DELIVERY_CENTS_PER_KM = 45


def delivery_fee_cents(cafe: Cafe) -> int:
    """Delivery charge for one drop.

    Free within FREE_DELIVERY_KM of the bakery in a straight line, then
    DELIVERY_CENTS_PER_KM for every started kilometre beyond.
    """
    extra = math.hypot(cafe.x_km, cafe.y_km) - FREE_DELIVERY_KM
    if extra <= 0:
        return 0
    return math.ceil(extra) * DELIVERY_CENTS_PER_KM


def next_invoice_number(previous: str | None, year: int) -> str:
    """The number after ``previous``; numbers look like ``INV-2025-0042`` and restart each year."""
    if previous is None:
        return f"INV-{year}-0001"
    _, prev_year, counter = previous.split("-")
    if int(prev_year) != year:
        return f"INV-{year}-0001"
    return f"INV-{year}-{int(counter) + 1:04d}"


def build_invoice(number: str, cafe: Cafe, delivered: list[StandingOrder], issued: date) -> Invoice:
    """An invoice for what was delivered to ``cafe``, due after its payment terms."""
    lines = [
        InvoiceLine(order.product, order.quantity, order.unit_price_cents)
        for order in delivered
        if order.cafe == cafe.code
    ]
    return Invoice(
        number=number,
        cafe=cafe.code,
        issued=issued,
        due=issued + timedelta(days=cafe.payment_terms_days),
        lines=lines,
        delivery_fee_cents=delivery_fee_cents(cafe),
    )


def invoice_totals(invoice: Invoice) -> tuple[int, int, int]:
    """Net, VAT and gross in cents.

    VAT is charged on the goods and the delivery fee and rounded half up to the cent.
    """
    net = sum(line.net_cents for line in invoice.lines) + invoice.delivery_fee_cents
    vat = int((Decimal(net) * VAT_RATE).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return net, vat, net + vat


def money(cents: int) -> str:
    """Cents as a money amount such as ``1,234.50``."""
    sign = "-" if cents < 0 else ""
    whole, part = divmod(abs(cents), 100)
    return f"{sign}{whole:,}.{part:02d}"


def render_invoice(invoice: Invoice, cafe: Cafe) -> str:
    """The plain-text invoice that is e-mailed to the cafe and archived."""
    rows = [f"Invoice {invoice.number}", f"To: {cafe.name}", f"Issued {invoice.issued:%d %b %Y}"]
    rows.extend(f"{line.quantity:>5} x {line.product:<20} {money(line.net_cents):>10}" for line in invoice.lines)
    if invoice.delivery_fee_cents:
        rows.append(f"{'Delivery':<28} {money(invoice.delivery_fee_cents):>10}")
    net = sum(line.net_cents for line in invoice.lines) + invoice.delivery_fee_cents
    vat = int((Decimal(net) * VAT_RATE).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    gross = net + vat
    rows.append(f"{'Net':<28} {money(net):>10}")
    rows.append(f"{'VAT':<28} {money(vat):>10}")
    rows.append(f"{'Total':<28} {money(gross):>10}")
    rows.append(f"Please pay by {invoice.due:%d %b %Y}")
    return "\n".join(rows) + "\n"


def statement(invoices: list[Invoice], cafe: str, as_of: date) -> tuple[list[str], int]:
    """A cafe's open invoices, oldest first, and the balance it owes in cents.

    Invoices past their due date on ``as_of`` are marked ``OVERDUE``.
    """
    rows: list[str] = []
    balance = 0
    for invoice in sorted(invoices, key=lambda item: item.issued):
        if invoice.cafe != cafe:
            continue
        owed = invoice_totals(invoice)[2] - invoice.paid_cents
        if owed <= 0:
            continue
        flag = " OVERDUE" if invoice.due < as_of else ""
        rows.append(f"{invoice.number} {money(owed)}{flag}")
        balance += owed
    return rows, balance


def fingerprint(text: str) -> str:
    """Short content hash used to skip re-sending an invoice e-mail that has not changed."""
    return hashlib.md5(text.encode("utf-8"), usedforsecurity=False).hexdigest()[:12]


def archive_invoice(archive_dir: Path, invoice: Invoice, text: str) -> Path:
    """Write the rendered invoice to ``<archive_dir>/<number>.txt`` and return the path."""
    archive_dir.mkdir(parents=True, exist_ok=True)
    path = archive_dir / f"{invoice.number}.txt"
    path.write_text(text, encoding="utf-8")
    return path


def open_archived_invoice(archive_dir: Path, filename: str) -> str:
    """The text of an archived invoice, for the download link in the cafe portal.

    ``filename`` is taken from the link the cafe clicked, for example
    ``INV-2025-0042.txt``.
    """
    root = archive_dir.resolve()
    path = (root / filename).resolve()
    if path.parent != root:
        raise ValueError("invoice not found in the archive")
    if path.suffix != ".txt":
        raise ValueError("only invoice text files can be downloaded")
    return path.read_text(encoding="utf-8")
