from datetime import date, datetime, timedelta

import pytest

from theater.boxoffice import DrawerCount, Ledger, night_summary, reconcile, refund
from theater.models import Performance, Production, Sale, Subscription, Volunteer
from theater.seatmap import SeatMap
from theater.subscriptions import assign_seats, exchange, renewal_letters, subscription_price
from theater.ushers import build_rota, call_sheet, ushers_required

CURTAIN = datetime(2025, 11, 14, 19, 30)
FRI = Performance("TEMP-FRI", "TEMP", CURTAIN)
SAT = Performance("TEMP-SAT", "TEMP", CURTAIN + timedelta(days=1))
GUYS = Performance("GUYS-FRI", "GUYS", CURTAIN + timedelta(days=21))
PRODUCTIONS = {"TEMP": Production("TEMP", "The Tempest", 2400), "GUYS": Production("GUYS", "Guys and Dolls", 3000)}


def sale(seat, price, method, refunded=False):
    return Sale("TEMP-FRI", seat, price, method, CURTAIN - timedelta(days=3), refunded)


def test_ledger_round_trip_and_sorting():
    ledger = Ledger()
    ledger.record(sale("B2", 2400, "card"))
    ledger.record(sale("A1", 1800, "cash"))
    assert [s.seat for s in ledger.sales_for("TEMP-FRI", "seat")] == ["A1", "B2"]
    assert [s.price_cents for s in ledger.sales_for("TEMP-FRI", "price_cents")] == [1800, 2400]
    with pytest.raises(ValueError):
        ledger.sales_for("TEMP-FRI", "seat; DROP TABLE sales")


def test_refund_frees_the_seat_before_the_cutoff():
    ledger = Ledger()
    seats = SeatMap(["A: 1-10"])
    seats.take(["A3"])
    ledger.record(sale("A3", 2400, "card"))
    refunded = refund(ledger, seats, FRI, "A3", CURTAIN - timedelta(days=3))
    assert refunded.refunded and seats.is_free("A3")
    with pytest.raises(ValueError):
        refund(ledger, seats, FRI, "A3", CURTAIN - timedelta(hours=5))


def test_reconcile_without_refunds():
    sales = [sale("A1", 2400, "cash"), sale("A2", 2400, "card"), sale("A3", 1800, "cash")]
    assert reconcile(sales, [], DrawerCount(10000, 14200)) == 0
    assert reconcile(sales, [], DrawerCount(10000, 14000)) == -200


def test_night_summary_ignores_refunds():
    sales = [sale("A1", 2400, "cash"), sale("A2", 2400, "card", refunded=True), sale("A3", 1800, "card")]
    assert night_summary(sales) == {"tickets": 2, "cash": 2400, "card": 1800}


def test_subscription_price_discount():
    assert subscription_price(PRODUCTIONS, [FRI, GUYS]) == 4590


def test_exchange_moves_the_seat():
    seatmaps = {code: SeatMap(["A: 1-10"]) for code in ("TEMP-FRI", "TEMP-SAT")}
    sub = Subscription("Ada", ["TEMP-FRI"], seat="A4")
    seatmaps["TEMP-FRI"].take(["A4"])
    exchange(sub, FRI, SAT, seatmaps, CURTAIN - timedelta(days=4))
    assert sub.performances == ["TEMP-SAT"]
    assert seatmaps["TEMP-FRI"].is_free("A4") and not seatmaps["TEMP-SAT"].is_free("A4")


def test_assign_seats_keeps_early_renewals_and_fills_the_rest():
    seatmaps = {code: SeatMap(["A: 1-3 | 4-6"]) for code in ("TEMP-FRI", "GUYS-FRI")}
    seatmaps["GUYS-FRI"].take(["A1"])
    subs = [
        Subscription("Bo", ["TEMP-FRI", "GUYS-FRI"], renewed_on=date(2025, 6, 2)),
        Subscription("Ada", ["TEMP-FRI", "GUYS-FRI"], seat="A5", renewed_on=date(2025, 6, 20)),
        Subscription("Cy", ["TEMP-FRI"], seat="A2", renewed_on=date(2025, 8, 1)),
    ]
    assigned = assign_seats(subs, seatmaps, date(2025, 7, 1))
    assert assigned == {"Ada": "A5", "Bo": "A2", "Cy": "A1"}


def test_renewal_letters():
    subs = [Subscription("Ada", [], seat="C7"), Subscription("Bo", [], renewed_on=date(2025, 6, 1)), Subscription("Cy", [])]
    letters = renewal_letters(subs, date(2025, 7, 1))
    assert letters == [
        "Dear Ada, renew by 01 July to keep seat C7.",
        "Dear Cy, renew by 01 July to join next season.",
    ]


def test_ushers_required():
    assert ushers_required(0) == 2
    assert ushers_required(121) == 3
    assert ushers_required(240) == 4


def test_rota_prefers_fewest_shifts():
    volunteers = [
        Volunteer("Ann", "555-0101", {"P1", "P2"}, shifts_this_season=4),
        Volunteer("Ben", "555-0102", {"P1"}),
        Volunteer("Cal", "555-0103", {"P1", "P2"}),
    ]
    rota = build_rota(volunteers, {"P1": 2, "P2": 1}, seed=3)
    assert sorted(rota["P1"]) == ["Ben", "Cal"]
    assert rota["P2"] == ["Cal"]
    assert call_sheet(rota, volunteers)[1] == "P2: Cal (555-0103)"
    with pytest.raises(ValueError):
        build_rota(volunteers, {"P2": 3}, seed=3)
