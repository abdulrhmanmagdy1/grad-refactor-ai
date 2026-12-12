import logging
import sqlite3
from datetime import date, datetime
from decimal import Decimal

import pytest

from printshop.catalog import FINISHINGS, JobSpec
from printshop.delivery import boxes_needed, build_slip
from printshop.orders import Order, OrderBook
from printshop.quotes import build_quote, finishing_lines, press_sheets
from printshop.scheduling import PressSchedule, PrintJob, queue_order
from printshop.stock import sheets_for

OPENS = datetime(2026, 5, 4, 8, 0)


def line_named(quote, name):
    return next(line for line in quote.lines if line.description == name)


# B1 -----------------------------------------------------------------------


def test_B1_per_sheet_finishing_charged_on_every_press_sheet():
    spec = JobSpec("silk-130", copies=100, pages=8, duplex=True, finishing=("gloss-lam",))
    quote = build_quote(spec, "Q-10", "Hill & Co", date(2026, 5, 4))
    lam = line_named(quote, "Gloss lamination per sheet")
    assert lam.quantity == press_sheets(spec) == 412
    assert lam.amount == Decimal("74.16")


def test_B1_finishing_lines_use_the_sheet_count():
    lines = finishing_lines(FINISHINGS["crease"], copies=50, sheets=260)
    assert [(line.quantity, line.amount) for line in lines] == [
        (1, Decimal("8.00")),
        (260, Decimal("10.40")),
    ]


def test_keep_per_copy_finishing_charged_per_copy():
    spec = JobSpec("bond-90", copies=120, pages=40, duplex=True, finishing=("perfect",))
    quote = build_quote(spec, "Q-11", "Hill & Co", date(2026, 5, 4))
    binding = line_named(quote, "Perfect binding per copy")
    assert binding.quantity == 120
    assert binding.amount == Decimal("168.00")


def test_keep_quote_and_stock_sheet_counts_agree():
    for copies, pages, duplex, up in [(1, 1, False, 1), (999, 7, True, 3), (5000, 2, False, 8)]:
        spec = JobSpec("silk-300", copies=copies, pages=pages, duplex=duplex, up=up)
        assert press_sheets(spec) == sheets_for(spec)


# B2 -----------------------------------------------------------------------


def make_job(job_id, minutes, due_hour, rush=False):
    return PrintJob(job_id, f"P-{job_id}", minutes, datetime(2026, 5, 4, due_hour), rush)


def test_B2_rush_jobs_go_to_press_first():
    jobs = [make_job("J1", 30, 10), make_job("J2", 30, 17, rush=True), make_job("J3", 30, 9)]
    assert [job.job_id for job in queue_order(jobs)] == ["J2", "J3", "J1"]


def test_B2_rush_job_gets_the_first_slot():
    schedule = PressSchedule(["Konica"], OPENS)
    schedule.schedule([make_job("J1", 60, 12), make_job("J2", 20, 15, rush=True)])
    rush = next(job for job in schedule.jobs if job.job_id == "J2")
    assert rush.start == OPENS


def test_keep_rush_jobs_among_themselves_by_due_time():
    jobs = [make_job("J5", 30, 16, rush=True), make_job("J4", 30, 11, rush=True)]
    assert [job.job_id for job in queue_order(jobs)] == ["J4", "J5"]


def test_keep_ordinary_queue_by_due_then_id():
    jobs = [make_job("J9", 30, 14), make_job("J8", 30, 14), make_job("J7", 30, 13)]
    assert [job.job_id for job in queue_order(jobs)] == ["J7", "J8", "J9"]


# B3 -----------------------------------------------------------------------


def ready_order(copies):
    spec = JobSpec("silk-130", copies=copies, pages=8, duplex=True, up=4)
    return Order("P-40", "Hill & Co", "a@b.example", spec, "ready", datetime(2026, 5, 1))


def test_B3_part_filled_box_counts():
    assert boxes_needed(250, 100) == 3
    assert boxes_needed(101, 100) == 2


def test_B3_slip_packs_the_remainder_in_an_extra_box():
    slip = build_slip(ready_order(1000), "DN-40", "1 Dock Rd, Hull, HU1 1AA", date(2026, 5, 4))
    assert (slip.boxes, slip.per_box, slip.last_box) == (2, 641, 359)


def test_keep_exact_and_small_runs_box_counts():
    assert boxes_needed(300, 100) == 3
    assert boxes_needed(1, 100) == 1
    slip = build_slip(ready_order(641), "DN-41", "1 Dock Rd, Hull, HU1 1AA", date(2026, 5, 4))
    assert (slip.boxes, slip.last_box) == (1, 641)


# S1 -----------------------------------------------------------------------


def order_for(order_id, customer, day):
    spec = JobSpec("bond-90", copies=100)
    return Order(order_id, customer, "x@y.example", spec, "received", datetime(2026, 5, day))


@pytest.fixture
def book():
    conn = sqlite3.connect(":memory:")
    orders = OrderBook(conn)
    orders.add(order_for("P-1", "Lane Studio", 1))
    orders.add(order_for("P-2", "O'Brien Print", 2))
    orders.add(order_for("P-3", "Hill & Co", 3))
    yield orders
    conn.close()


def test_S1_customer_name_with_quote_is_found(book):
    assert [o.order_id for o in book.for_customer("O'Brien Print")] == ["P-2"]


def test_S1_customer_name_cannot_widen_the_query(book):
    assert book.for_customer("nobody' OR '1'='1") == []


def test_keep_plain_customer_lookup(book):
    assert [o.order_id for o in book.for_customer("Hill & Co")] == ["P-3"]


# Decoys -------------------------------------------------------------------


def test_keep_listing_only_sorts_by_known_columns(book):
    with pytest.raises(ValueError):
        book.listing("created; DROP TABLE orders")
    assert [o.order_id for o in book.listing("created", descending=True)] == ["P-3", "P-2", "P-1"]


def test_keep_failed_advance_is_logged_reraised_and_rolled_back(book, caplog):
    for _ in range(5):
        book.advance("P-1")
    assert book.get("P-1").status == "delivered"
    with caplog.at_level(logging.ERROR, logger="printshop.orders"):
        with pytest.raises(ValueError):
            book.advance("P-1")
    assert "P-1" in caplog.text
    assert book.get("P-1").status == "delivered"
    with pytest.raises(KeyError):
        book.advance("P-404")
