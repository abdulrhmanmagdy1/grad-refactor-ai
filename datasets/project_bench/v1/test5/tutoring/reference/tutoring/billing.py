"""Session prices and the monthly invoice sent to each student's guardian."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from tutoring import sessions
from tutoring.models import Package, Session

PENNY = Decimal("0.01")


def round_money(amount: Decimal) -> Decimal:
    """Round an amount to whole pence, halves away from zero."""
    return amount.quantize(PENNY, rounding=ROUND_HALF_UP)


def session_charge(session: Session, package: Package | None) -> Decimal:
    """Price of one session for the student.

    Completed sessions, late cancellations and no-shows are charged in full: the
    session's hours times its hourly rate, less the package discount when the session
    was taken from a package. Free cancellations and booked sessions cost nothing.
    """
    if session.status not in sessions.CHARGEABLE_STATUSES:
        return Decimal("0.00")
    amount = session.hours * session.rate
    if package is not None:
        amount = amount * Decimal(100 - package.discount_percent) / Decimal(100)
    return round_money(amount)


@dataclass(frozen=True)
class InvoiceLine:
    """One charged session on an invoice."""

    session_id: str
    day: date
    subject_code: str
    hours: Decimal
    status: str
    amount: Decimal


@dataclass
class Invoice:
    """A student's invoice for one calendar month."""

    student_id: str
    year: int
    month: int
    lines: list[InvoiceLine] = field(default_factory=list)

    @property
    def total(self) -> Decimal:
        """Sum of all lines."""
        return sum((line.amount for line in self.lines), Decimal("0.00"))


def monthly_invoice(book: sessions.SessionBook, student_id: str, year: int,
                    month: int) -> Invoice:
    """Invoice a student for the chargeable sessions that started in ``month`` of ``year``."""
    invoice = Invoice(student_id, year, month)
    for session in book.sessions_for(student_id):
        if (session.start.year, session.start.month) != (year, month):
            continue
        if session.status not in sessions.CHARGEABLE_STATUSES:
            continue
        invoice.lines.append(
            InvoiceLine(
                session_id=session.session_id,
                day=session.start.date(),
                subject_code=session.subject_code,
                hours=session.hours,
                status=session.status,
                amount=book.charge(session.session_id),
            )
        )
    return invoice


def format_invoice(invoice: Invoice) -> str:
    """Plain-text invoice for the guardian's email."""
    rows = [f"Invoice {invoice.year}-{invoice.month:02d} for {invoice.student_id}"]
    for line in invoice.lines:
        note = "" if line.status == "completed" else f" ({line.status.replace('_', ' ')})"
        rows.append(
            f"{line.day.isoformat()}  {line.subject_code:<12} {line.hours:>5.2f} h"
            f"  £{line.amount:>8}{note}"
        )
    rows.append(f"Total due: £{invoice.total}")
    return "\n".join(rows)
