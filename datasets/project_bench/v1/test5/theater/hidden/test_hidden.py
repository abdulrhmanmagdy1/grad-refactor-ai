import random
from datetime import date, datetime, timedelta

from theater import holds
from theater.boxoffice import DrawerCount, Ledger, can_refund, reconcile
from theater.models import Performance, Sale, Subscription, Volunteer
from theater.seatmap import SeatMap
from theater.subscriptions import assign_seats, can_exchange, keeps_seat
from theater.ushers import build_rota

CURTAIN = datetime(2025, 11, 14, 19, 30)
FRI = Performance("TEMP-FRI", "TEMP", CURTAIN)


def sale(seat, price, method):
    return Sale("TEMP-FRI", seat, price, method, CURTAIN - timedelta(days=2))


def test_B1_block_does_not_span_an_aisle():
    seats = SeatMap(["A: 1-4 | 5-8", "B: 1-8"])
    seats.take(["A1", "A2"])
    assert seats.find_block(3) == ["A5", "A6", "A7"]


def test_B1_block_wider_than_any_section_is_not_found():
    seats = SeatMap(["A: 1-4 | 5-8"])
    assert seats.find_block(5) is None
    assert seats.find_block(4) == ["A1", "A2", "A3", "A4"]


def test_B2_cash_refunds_leave_the_drawer():
    sales = [sale("A1", 2400, "cash"), sale("A2", 2400, "cash"), sale("A3", 2400, "card")]
    refunds = [sale("A2", 2400, "cash"), sale("A3", 2400, "card")]
    assert reconcile(sales, refunds, DrawerCount(10000, 12400)) == 0
    assert reconcile(sales, refunds, DrawerCount(10000, 12000)) == -400


def test_B3_renewal_on_the_deadline_keeps_the_seat():
    sub = Subscription("Ada", ["TEMP-FRI"], seat="C7", renewed_on=date(2025, 7, 1))
    assert keeps_seat(sub, date(2025, 7, 1))


def test_B3_deadline_day_renewal_is_seated_first():
    seatmaps = {"TEMP-FRI": SeatMap(["C: 1-8"])}
    subs = [
        Subscription("Bo", ["TEMP-FRI"], renewed_on=date(2025, 5, 1)),
        Subscription("Ada", ["TEMP-FRI"], seat="C1", renewed_on=date(2025, 7, 1)),
    ]
    assert assign_seats(subs, seatmaps, date(2025, 7, 1)) == {"Ada": "C1", "Bo": "C2"}


def test_S1_tokens_do_not_follow_the_global_random_seed():
    random.seed(1234)
    first = holds.new_token()
    random.seed(1234)
    second = holds.new_token()
    assert first != second


def test_S1_hold_tokens_are_unguessable_after_reseeding():
    random.seed(99)
    book_a = holds.HoldBook({"P": SeatMap(["A: 1-4"])})
    token_a = book_a.place("P", ["A1"], CURTAIN).token
    random.seed(99)
    book_b = holds.HoldBook({"P": SeatMap(["A: 1-4"])})
    token_b = book_b.place("P", ["A1"], CURTAIN).token
    assert token_a != token_b
    assert len(token_a) >= 16


def test_keep_ledger_sorts_by_every_allowed_column():
    ledger = Ledger()
    ledger.record(Sale("P", "B1", 1800, "card", CURTAIN - timedelta(days=1)))
    ledger.record(Sale("P", "A9", 2400, "cash", CURTAIN - timedelta(days=5)))
    assert [s.seat for s in ledger.sales_for("P")] == ["A9", "B1"]
    assert [s.seat for s in ledger.sales_for("P", "method")] == ["B1", "A9"]
    assert ledger.sales_for("Q", "seat") == []
    try:
        ledger.sales_for("P", "price_cents DESC")
    except ValueError:
        pass
    else:
        raise AssertionError("an unknown sort column was accepted")


def test_keep_rota_is_reproducible_from_its_seed():
    def team():
        return [Volunteer(name, "555", {"P1", "P2"}) for name in ("Ann", "Ben", "Cal", "Dee", "Eve")]

    assert build_rota(team(), {"P1": 2, "P2": 2}, seed=11) == build_rota(team(), {"P1": 2, "P2": 2}, seed=11)
    rota = build_rota(team(), {"P1": 2, "P2": 2}, seed=11)
    assert not set(rota["P1"]) & set(rota["P2"])


def test_keep_changes_close_exactly_48_hours_before_curtain():
    assert can_refund(FRI, CURTAIN - timedelta(hours=48))
    assert not can_refund(FRI, CURTAIN - timedelta(hours=47, minutes=59))
    assert can_exchange(FRI, CURTAIN - timedelta(hours=48))
    assert not can_exchange(FRI, CURTAIN - timedelta(hours=47, minutes=59))


def test_keep_reconcile_without_refunds():
    sales = [sale("A1", 2400, "cash"), sale("A2", 1800, "card")]
    assert reconcile(sales, [], DrawerCount(5000, 7400)) == 0
