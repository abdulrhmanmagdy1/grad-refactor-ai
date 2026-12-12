"""Season subscriptions: pricing, renewals, exchanges and seat assignment."""

from __future__ import annotations

from datetime import date, datetime

from theater.models import Performance, Production, Subscription
from theater.seatmap import SeatMap

SUBSCRIBER_DISCOUNT_PERCENT = 15
CHANGES_CLOSE_HOURS = 48


def subscription_price(productions: dict[str, Production], performances: list[Performance]) -> int:
    """Price in cents of a subscription to ``performances``.

    Subscribers pay the full price of each show less SUBSCRIBER_DISCOUNT_PERCENT,
    rounded down to the cent in the subscriber's favour.
    """
    full = sum(productions[performance.production].base_price_cents for performance in performances)
    return full * (100 - SUBSCRIBER_DISCOUNT_PERCENT) // 100


def keeps_seat(subscription: Subscription, deadline: date) -> bool:
    """True when the holder keeps last season's seat.

    Seats are kept for subscribers whose renewal arrived by the renewal deadline.
    """
    if subscription.seat is None or subscription.renewed_on is None:
        return False
    return subscription.renewed_on <= deadline


def can_exchange(performance: Performance, now: datetime) -> bool:
    """Subscribers may swap out of ``performance`` until ticket changes close."""
    hours_left = (performance.curtain - now).total_seconds() / 3600
    return hours_left >= CHANGES_CLOSE_HOURS


def exchange(
    subscription: Subscription,
    old: Performance,
    new: Performance,
    seatmaps: dict[str, SeatMap],
    now: datetime,
) -> None:
    """Move the subscriber from ``old`` to ``new``, keeping their seat if it is free there."""
    if old.code not in subscription.performances:
        raise ValueError(f"{subscription.holder} is not booked for {old.code}")
    if not can_exchange(old, now):
        raise ValueError("exchanges have closed for this performance")
    if subscription.seat is None:
        raise ValueError(f"{subscription.holder} has no seat yet")
    seatmaps[new.code].take([subscription.seat])
    seatmaps[old.code].release([subscription.seat])
    subscription.performances[subscription.performances.index(old.code)] = new.code


def assign_seats(
    subscriptions: list[Subscription], seatmaps: dict[str, SeatMap], deadline: date
) -> dict[str, str]:
    """Give every subscriber one seat that is theirs at all of their performances.

    Holders who keep last season's seat are seated first, the others in the order
    their renewals arrived, each in the first seat free at all their performances.
    Returns holder to seat label; holders who cannot be seated are left out.
    """
    keepers = [sub for sub in subscriptions if keeps_seat(sub, deadline)]
    others = sorted(
        (sub for sub in subscriptions if not keeps_seat(sub, deadline)),
        key=lambda sub: sub.renewed_on or date.max,
    )
    assigned: dict[str, str] = {}
    for sub in keepers + others:
        if not sub.performances:
            continue
        candidates = seatmaps[sub.performances[0]].seat_labels()
        if sub in keepers and sub.seat is not None:
            candidates = [sub.seat] + candidates
        for label in candidates:
            free_everywhere = True
            for code in sub.performances:
                if not seatmaps[code].is_free(label):
                    free_everywhere = False
                    break
            if free_everywhere:
                for code in sub.performances:
                    seatmaps[code].take([label])
                sub.seat = label
                assigned[sub.holder] = label
                break
    return assigned


def renewal_letters(subscriptions: list[Subscription], deadline: date) -> list[str]:
    """Reminder lines for holders who have not renewed yet."""
    return [
        f"Dear {sub.holder}, renew by {deadline:%d %B} to keep seat {sub.seat}."
        if sub.seat
        else f"Dear {sub.holder}, renew by {deadline:%d %B} to join next season."
        for sub in subscriptions
        if sub.renewed_on is None
    ]
