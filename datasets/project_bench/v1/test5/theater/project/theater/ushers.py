"""Volunteer ushers: how many each performance needs and who works when."""

from __future__ import annotations

import math
import random

from theater.models import Volunteer

SEATS_PER_USHER = 60
MIN_USHERS = 2


def ushers_required(sold: int) -> int:
    """One usher for every SEATS_PER_USHER tickets sold, rounded up, never fewer than MIN_USHERS."""
    if sold < 0:
        raise ValueError("sold cannot be negative")
    return max(MIN_USHERS, math.ceil(sold / SEATS_PER_USHER))


def build_rota(volunteers: list[Volunteer], needs: dict[str, int], seed: int) -> dict[str, list[str]]:
    """Choose the ushers for each performance in ``needs`` (performance code to ushers).

    Volunteers with the fewest shifts this season go first. Ties are settled by a
    shuffle seeded with ``seed`` so the house manager can rebuild the same rota.
    Each chosen volunteer's shift count goes up by one. ValueError when too few
    volunteers are available for a performance.
    """
    pool = list(volunteers)
    random.Random(seed).shuffle(pool)
    rota: dict[str, list[str]] = {}
    for performance in sorted(needs):
        free = sorted(
            (volunteer for volunteer in pool if performance in volunteer.available),
            key=lambda volunteer: volunteer.shifts_this_season,
        )
        wanted = needs[performance]
        if len(free) < wanted:
            raise ValueError(f"only {len(free)} ushers free for {performance}, {wanted} needed")
        for volunteer in free[:wanted]:
            volunteer.shifts_this_season += 1
        rota[performance] = [volunteer.name for volunteer in free[:wanted]]
    return rota


def call_sheet(rota: dict[str, list[str]], volunteers: list[Volunteer]) -> list[str]:
    """One line per performance listing its ushers with their phone numbers."""
    phones = {volunteer.name: volunteer.phone for volunteer in volunteers}
    return [
        f"{performance}: " + ", ".join(f"{name} ({phones[name]})" for name in names)
        for performance, names in sorted(rota.items())
    ]
