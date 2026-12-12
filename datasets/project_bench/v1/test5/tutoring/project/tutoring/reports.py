"""Monthly figures for the agency office: what each tutor taught and earned."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from tutoring.sessions import CHARGEABLE_STATUSES, SessionBook

TUTOR_SHARE_PERCENT = 70


@dataclass(frozen=True)
class TutorMonth:
    """What a tutor taught and earned in one calendar month."""

    tutor_id: str
    sessions: int
    hours: Decimal
    billed: Decimal
    pay: Decimal


def tutor_month(book: SessionBook, tutor_id: str, year: int, month: int) -> TutorMonth:
    """Summarise a tutor's chargeable sessions in a calendar month.

    ``billed`` is what students were charged for those sessions; the tutor is paid
    ``TUTOR_SHARE_PERCENT`` percent of it.
    """
    count = 0
    hours = Decimal(0)
    billed = Decimal("0.00")
    for session in book.sessions:
        if session.tutor_id != tutor_id or session.status not in CHARGEABLE_STATUSES:
            continue
        if (session.start.year, session.start.month) != (year, month):
            continue
        package = book.package(session.package_id) if session.package_id else None
        amount = session.hours * session.rate
        if package is not None:
            amount = amount * Decimal(100 - package.discount_percent) / Decimal(100)
        billed += amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        hours += session.hours
        count += 1
    pay = (billed * TUTOR_SHARE_PERCENT / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return TutorMonth(tutor_id, count, hours, billed, pay)

