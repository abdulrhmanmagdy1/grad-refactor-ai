from datetime import date
from decimal import Decimal

import pytest

from printshop.catalog import JobSpec, validate_spec
from printshop.quotes import build_quote, press_sheets
from printshop.stock import PaperStock, StockError, sheets_for


def test_press_sheets_include_minimum_overs():
    spec = JobSpec("silk-130", copies=100, pages=4, duplex=True, up=2)
    assert press_sheets(spec) == 100 + 10


def test_press_sheets_overs_scale_with_big_runs():
    spec = JobSpec("bond-90", copies=2000, pages=3)
    assert press_sheets(spec) == 6000 + 180


def test_stock_and_quote_agree_on_sheets():
    spec = JobSpec("silk-300", copies=333, pages=5, duplex=True, up=4)
    assert sheets_for(spec) == press_sheets(spec)


def test_quote_prices_paper_printing_and_binding():
    spec = JobSpec("bond-90", copies=50, pages=1, colour=False, finishing=("staple",))
    quote = build_quote(spec, "Q-1", "Hill & Co", date(2026, 3, 2))
    assert [line.amount for line in quote.lines] == [
        Decimal("1.20"),
        Decimal("0.72"),
        Decimal("10.00"),
        Decimal("3.00"),
    ]
    assert quote.total == Decimal("17.90")


def test_quote_validity_window():
    quote = build_quote(JobSpec("bond-90", copies=10), "Q-2", "Hill & Co", date(2026, 3, 2))
    assert quote.is_valid(date(2026, 4, 1))
    assert not quote.is_valid(date(2026, 4, 2))


def test_unknown_finishing_is_rejected():
    with pytest.raises(ValueError):
        validate_spec(JobSpec("bond-90", copies=10, finishing=("foil",)))


def test_reserve_and_consume_paper():
    stock = PaperStock({"silk-130": 1000})
    taken = stock.reserve("J1", JobSpec("silk-130", copies=400, up=2))
    assert taken == 210
    assert stock.available("silk-130") == 790
    stock.consume("J1")
    assert stock.on_hand["silk-130"] == 790
    assert stock.available("silk-130") == 790


def test_cannot_reserve_more_than_is_free():
    stock = PaperStock({"silk-130": 300})
    stock.reserve("J1", JobSpec("silk-130", copies=200))
    with pytest.raises(StockError):
        stock.reserve("J2", JobSpec("silk-130", copies=100))
    stock.release("J1")
    stock.reserve("J2", JobSpec("silk-130", copies=100))


def test_reorder_list_reports_shortfall():
    stock = PaperStock({"bond-90": 500, "silk-130": 5000})
    stock.receive("bond-90", 100)
    assert stock.reorder_list({"bond-90": 1000, "silk-130": 2000}) == [("bond-90", 400)]
