from datetime import datetime, timedelta

import pytest

from theater.holds import HOLD_MINUTES, HoldBook
from theater.seatmap import SeatMap, parse_row

LAYOUT = ["A: 1-4 | 5-10", "B: 1-12"]
NOW = datetime(2025, 10, 3, 18, 0)


def test_parse_row_sections():
    row, sections = parse_row("C: 1-3 | 4-5 | 6")
    assert row == "C"
    assert sections == [[1, 2, 3], [4, 5], [6]]
    with pytest.raises(ValueError):
        parse_row("D: 5-2")


def test_capacity_and_labels():
    seats = SeatMap(LAYOUT)
    assert seats.capacity == 22
    assert seats.seat_labels()[:5] == ["A1", "A2", "A3", "A4", "A5"]


def test_take_is_all_or_nothing():
    seats = SeatMap(LAYOUT)
    seats.take(["A1"])
    with pytest.raises(ValueError):
        seats.take(["A2", "A1"])
    assert seats.is_free("A2")
    assert not seats.is_free("Z9")
    seats.release(["A1"])
    assert seats.free_count() == 22


def test_find_block_skips_taken_seats():
    seats = SeatMap(LAYOUT)
    seats.take(["A1", "A2", "A3", "A4", "A6"])
    assert seats.find_block(3) == ["A7", "A8", "A9"]
    assert seats.find_block(6) == ["B1", "B2", "B3", "B4", "B5", "B6"]
    assert seats.find_block(13) is None


def test_hold_lifecycle():
    seats = SeatMap(LAYOUT)
    book = HoldBook({"P1": seats})
    hold = book.place("P1", ["B3", "B4"], NOW)
    assert hold.expires_at == NOW + timedelta(minutes=HOLD_MINUTES)
    assert book.get(hold.token, NOW + timedelta(minutes=5)) is hold
    book.complete(hold.token, NOW + timedelta(minutes=5))
    assert not seats.is_free("B3")
    with pytest.raises(KeyError):
        book.get(hold.token, NOW)


def test_expired_holds_free_their_seats():
    seats = SeatMap(LAYOUT)
    book = HoldBook({"P1": seats})
    hold = book.place("P1", ["A5"], NOW)
    book.place("P1", ["A6"], NOW + timedelta(minutes=10))
    assert book.expire(NOW + timedelta(minutes=HOLD_MINUTES)) == 1
    assert seats.is_free("A5")
    assert not seats.is_free("A6")
    with pytest.raises(KeyError):
        book.get(hold.token, NOW)


def test_tokens_differ_between_holds():
    book = HoldBook({"P1": SeatMap(LAYOUT)})
    first = book.place("P1", ["B1"], NOW)
    second = book.place("P1", ["B2"], NOW)
    assert first.token != second.token
    assert len(first.token) >= 16
