"""Delivery runs: packing the day's drops into crates and vans, and ordering the stops."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from bakery.models import Cafe, StandingOrder

BAKERY = (0.0, 0.0)


@dataclass
class Run:
    """One van's trip: the cafes in visiting order and the crates on board."""

    van: str
    capacity: int
    stops: list[str] = field(default_factory=list)
    crates: int = 0

    def has_room(self, crates: int) -> bool:
        """True when ``crates`` more crates fit in the van."""
        return self.crates + crates <= self.capacity


def crates_for(orders: list[StandingOrder], units_per_crate: dict[str, int]) -> int:
    """Crates needed for ``orders``; each product is packed in its own crates."""
    return sum(math.ceil(order.quantity / units_per_crate[order.product]) for order in orders)


def order_stops(cafes: list[Cafe]) -> list[Cafe]:
    """Visit order from the bakery: always drive to the nearest cafe not yet visited.

    Ties go to the lower cafe code so the route is the same every day.
    """
    position = BAKERY
    left = list(cafes)
    route: list[Cafe] = []
    while left:
        nearest = min(left, key=lambda cafe: (math.dist(position, (cafe.x_km, cafe.y_km)), cafe.code))
        route.append(nearest)
        left.remove(nearest)
        position = (nearest.x_km, nearest.y_km)
    return route


def route_length(stops: list[Cafe]) -> float:
    """Kilometres from the bakery through every stop in order and back, to 0.1 km."""
    points = [BAKERY] + [(cafe.x_km, cafe.y_km) for cafe in stops] + [BAKERY]
    return round(sum(math.dist(a, b) for a, b in zip(points, points[1:])), 1)


def plan_runs(
    cafes: dict[str, Cafe], drops: dict[str, int], vans: list[tuple[str, int]]
) -> list[Run]:
    """Split the day's drops across the vans.

    ``drops`` maps a cafe code to its crates and ``vans`` lists (name, crate capacity)
    in the order the vans leave. Cafes are taken in nearest-neighbour order and the
    next van starts when a drop would not fit. ValueError when the vans run out.
    """
    route = order_stops([cafes[code] for code in drops])
    runs: list[Run] = []
    available = list(vans)
    current: Run | None = None
    for cafe in route:
        crates = drops[cafe.code]
        if current is None or not current.has_room(crates):
            if not available:
                raise ValueError("not enough vans for today's drops")
            name, capacity = available.pop(0)
            if crates > capacity:
                raise ValueError(f"{cafe.code} needs {crates} crates, more than van {name} holds")
            current = Run(name, capacity)
            runs.append(current)
        current.stops.append(cafe.code)
        current.crates += crates
    return runs
