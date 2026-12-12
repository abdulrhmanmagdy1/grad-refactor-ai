from datetime import date, datetime, time
from decimal import Decimal

from tutoring.availability import Request, Slot
from tutoring.billing import format_invoice, monthly_invoice
from tutoring.models import Package, Tutor
from tutoring.reports import tutor_month
from tutoring.sessions import SessionBook

SLOTS = [Slot("T1", 0, time(15, 0), time(19, 0))]


def march_book():
    tutor = Tutor("T1", "Amira", {"MATH-GCSE", "PHYS-GCSE"}, Decimal("40"), 4.5)
    book = SessionBook([tutor], [Package("P1", "ST1", 5, 15, date(2026, 12, 31))])
    first = book.book(Request("ST1", "MATH-GCSE", datetime(2026, 3, 2, 16), 90), "T1", SLOTS,
                      package_id="P1")
    second = book.book(Request("ST1", "PHYS-GCSE", datetime(2026, 3, 9, 16), 60), "T1", SLOTS)
    book.book(Request("ST1", "MATH-GCSE", datetime(2026, 3, 16, 16), 60), "T1", SLOTS)
    book.finish(first.session_id)
    book.cancel(second.session_id, datetime(2026, 3, 9, 12, 0))
    return book


def test_invoice_lists_chargeable_sessions_of_the_month():
    invoice = monthly_invoice(march_book(), "ST1", 2026, 3)
    assert [line.status for line in invoice.lines] == ["completed", "late_cancelled"]
    assert [line.amount for line in invoice.lines] == [Decimal("51.00"), Decimal("40.00")]
    assert invoice.total == Decimal("91.00")


def test_invoice_text_shows_the_total():
    text = format_invoice(monthly_invoice(march_book(), "ST1", 2026, 3))
    assert text.splitlines()[0] == "Invoice 2026-03 for ST1"
    assert "(late cancelled)" in text
    assert text.endswith("Total due: £91.00")


def test_tutor_month_pays_the_tutor_share():
    summary = tutor_month(march_book(), "T1", 2026, 3)
    assert summary.sessions == 2
    assert summary.hours == Decimal("2.5")
    assert summary.billed == Decimal("91.00")
    assert summary.pay == Decimal("63.70")

