from datetime import date
from decimal import Decimal

from helpers import PILL, make_book, make_dog

from kennel.billing import (
    Invoice,
    InvoiceLine,
    invoice_for_owner,
    money,
    render_estimate,
    render_invoice,
    stay_lines,
)


def test_money_rounds_half_up():
    assert money(Decimal("1.005")) == Decimal("1.01")
    assert money(Decimal("2.344")) == Decimal("2.34")


def test_stay_lines_charge_medication_per_night():
    book = make_book()
    dog = make_dog("D1", weight=30.0, medications=[PILL])
    book.add_dog(dog)
    stay = book.book("D1", date(2026, 7, 1), date(2026, 7, 4))
    lines = stay_lines(stay, book.runs[stay.run_id], dog)
    assert [line.amount for line in lines] == [Decimal("135.00"), Decimal("13.50")]


def test_owner_invoice_totals():
    book = make_book()
    book.add_dog(make_dog("D1"))
    book.add_dog(make_dog("D2", owner_id="O2"))
    book.book("D1", date(2026, 7, 1), date(2026, 7, 3))
    book.book("D2", date(2026, 7, 5), date(2026, 7, 6))
    invoice = invoice_for_owner(book, "O1", "INV-1")
    assert invoice.subtotal == Decimal("64.00")
    assert invoice.vat == Decimal("12.80")
    assert invoice.total == Decimal("76.80")


def test_rendered_invoice_shows_total():
    invoice = Invoice("INV-7", "O1", [InvoiceLine("Boarding Rex (small run)", 2, Decimal("32.00"))])
    text = render_invoice(invoice, "Ana Ruiz")
    assert text.splitlines()[0] == "Invoice INV-7"
    assert text.splitlines()[-1].endswith("76.80")


def test_estimate_mentions_validity():
    lines = [InvoiceLine("Boarding Rex (large run)", 1, Decimal("45.00"))]
    text = render_estimate(lines, "Ben Cole")
    assert "54.00" in text
    assert text.endswith("Prices are valid for 14 days.")
