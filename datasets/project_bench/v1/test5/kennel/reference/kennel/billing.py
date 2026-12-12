"""Invoices for boarding stays and extra services."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from kennel.bookings import KennelBook
from kennel.models import Dog, Run, Stay

NIGHTLY_RATE = {
    "small": Decimal("32.00"),
    "medium": Decimal("38.00"),
    "large": Decimal("45.00"),
}
MEDICATION_FEE_PER_NIGHT = Decimal("4.50")
VAT_RATE = Decimal("0.20")
CENT = Decimal("0.01")


def money(amount: Decimal) -> Decimal:
    """Round to whole cents, halves away from zero."""
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class InvoiceLine:
    """A priced line on an invoice."""

    description: str
    quantity: int
    unit_price: Decimal

    @property
    def amount(self) -> Decimal:
        """Quantity times unit price, in whole cents."""
        return money(self.unit_price * self.quantity)


@dataclass
class Invoice:
    """An invoice to one owner."""

    invoice_no: str
    owner_id: str
    lines: list[InvoiceLine]

    def add_line(self, line: InvoiceLine) -> None:
        """Append a line to this invoice."""
        self.lines.append(line)

    @property
    def subtotal(self) -> Decimal:
        """Sum of the line amounts before VAT."""
        return sum((line.amount for line in self.lines), Decimal("0.00"))

    @property
    def vat(self) -> Decimal:
        """VAT on the subtotal."""
        return money(self.subtotal * VAT_RATE)

    @property
    def total(self) -> Decimal:
        """Amount due, VAT included."""
        return self.subtotal + self.vat


def new_invoice(
    invoice_no: str, owner_id: str, lines: list[InvoiceLine] | None = None
) -> Invoice:
    """Start an invoice for ``owner_id``, optionally with some lines already on it."""
    return Invoice(invoice_no, owner_id, list(lines) if lines else [])


def stay_lines(stay: Stay, run: Run, dog: Dog) -> list[InvoiceLine]:
    """Boarding nights at the run's rate, plus a handling fee per night on medication."""
    rate = NIGHTLY_RATE[run.size]
    lines = [InvoiceLine(f"Boarding {dog.name} ({run.size} run)", stay.nights, rate)]
    if dog.medications:
        fee = MEDICATION_FEE_PER_NIGHT
        lines.append(InvoiceLine(f"Medication handling for {dog.name}", stay.nights, fee))
    return lines


def invoice_for_owner(book: KennelBook, owner_id: str, invoice_no: str) -> Invoice:
    """Invoice every stay on the book for the owner's dogs, earliest stay first."""
    invoice = new_invoice(invoice_no, owner_id)
    stays = [stay for stay in book.stays if book.dogs[stay.dog_id].owner_id == owner_id]
    for stay in sorted(stays, key=lambda s: (s.check_in, s.stay_id)):
        for line in stay_lines(stay, book.runs[stay.run_id], book.dogs[stay.dog_id]):
            invoice.add_line(line)
    return invoice


def render_invoice(invoice: Invoice, owner_name: str) -> str:
    """Plain-text invoice for printing or e-mail."""
    out = [f"Invoice {invoice.invoice_no}", f"To: {owner_name}", ""]
    for line in invoice.lines:
        out.append(
            f"{line.description:<40} {line.quantity:>3} x {line.unit_price:>7} {line.amount:>9}"
        )
    subtotal = sum((line.amount for line in invoice.lines), Decimal("0.00"))
    vat = money(subtotal * VAT_RATE)
    out.append("")
    out.append(f"{'Subtotal':<55} {subtotal:>9}")
    out.append(f"{'VAT':<55} {vat:>9}")
    out.append(f"{'Total':<55} {subtotal + vat:>9}")
    return "\n".join(out)


def render_estimate(lines: list[InvoiceLine], owner_name: str) -> str:
    """Plain-text price estimate given to an owner before a stay is booked."""
    out = ["Estimate", f"For: {owner_name}", ""]
    for line in lines:
        out.append(
            f"{line.description:<40} {line.quantity:>3} x {line.unit_price:>7} {line.amount:>9}"
        )
    subtotal = sum((line.amount for line in lines), Decimal("0.00"))
    vat = money(subtotal * VAT_RATE)
    out.append("")
    out.append(f"{'Subtotal':<55} {subtotal:>9}")
    out.append(f"{'VAT':<55} {vat:>9}")
    out.append(f"{'Total':<55} {subtotal + vat:>9}")
    out.append("Prices are valid for 14 days.")
    return "\n".join(out)
