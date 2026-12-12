import sqlite3
from datetime import date, datetime
from decimal import Decimal

import pytest

from printshop.catalog import JobSpec
from printshop.delivery import boxes_needed, build_slip, copies_per_box, copy_weight_kg
from printshop.orders import Order, OrderBook


def make_order(order_id="P-1", customer="Hill & Co", status="received", **spec_args):
    spec_args.setdefault("paper_code", "silk-130")
    spec_args.setdefault("copies", 500)
    created = datetime(2026, 3, int(order_id.split("-")[1]), 9, 30)
    return Order(order_id, customer, "orders@hill.example", JobSpec(**spec_args), status, created)


@pytest.fixture
def book():
    conn = sqlite3.connect(":memory:")
    yield OrderBook(conn)
    conn.close()


def test_add_and_get_round_trip(book):
    order = make_order(finishing=("crease", "trim"), duplex=True, pages=2)
    book.add(order)
    assert book.get("P-1") == order


def test_missing_order_raises_key_error(book):
    with pytest.raises(KeyError):
        book.get("P-9")


def test_orders_for_customer_oldest_first(book):
    book.add(make_order("P-3"))
    book.add(make_order("P-1"))
    book.add(make_order("P-2", customer="Lane Studio"))
    assert [o.order_id for o in book.for_customer("Hill & Co")] == ["P-1", "P-3"]


def test_listing_sorted_by_customer(book):
    book.add(make_order("P-1", customer="Zed Print Buyers"))
    book.add(make_order("P-2", customer="Acme"))
    assert [o.customer for o in book.listing("customer")] == ["Acme", "Zed Print Buyers"]


def test_advance_walks_through_statuses(book):
    book.add(make_order(status="finishing"))
    assert book.advance("P-1") == "ready"
    assert book.get("P-1").status == "ready"


def test_copy_weight_and_box_capacity():
    weight = copy_weight_kg(JobSpec("silk-130", copies=1, pages=8, duplex=True, up=4))
    assert weight == Decimal("0.01872")
    assert copies_per_box(weight) == 641


def test_boxes_for_small_and_exact_runs():
    assert boxes_needed(40, 100) == 1
    assert boxes_needed(300, 100) == 3


def test_slip_for_small_courier_order():
    order = make_order(status="ready", copies=200, pages=8, duplex=True, up=4,
                       finishing=("staple",))
    slip = build_slip(order, "DN-7", "12 Mill Lane, Leeds, ls1 4ab", date(2026, 3, 9))
    assert (slip.boxes, slip.last_box, slip.method) == (1, 200, "courier")
    assert "LS1 4AB" in slip.text.splitlines()
    assert slip.weight_kg == Decimal("3.7")


def test_slip_refused_before_order_is_ready():
    with pytest.raises(ValueError):
        build_slip(make_order(status="printing"), "DN-8", "1 High St, York", date(2026, 3, 9))
