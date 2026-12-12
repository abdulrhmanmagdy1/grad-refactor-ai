"""Finding temperature excursions in sensor readings."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from coldchain.products import ProductClass, deviation, in_range
from coldchain.readings import Reading


@dataclass(frozen=True)
class Excursion:
    """A period when one sensor stayed outside a product class's range.

    ``peak_c`` is the reading farthest outside the range during the period.
    """

    sensor_id: str
    product_class: str
    start: datetime
    end: datetime
    peak_c: float

    @property
    def minutes(self) -> float:
        """Length of the excursion in minutes."""
        return (self.end - self.start).total_seconds() / 60


def by_sensor(readings: Iterable[Reading]) -> dict[str, list[Reading]]:
    """Group readings per sensor, each group in time order."""
    groups: dict[str, list[Reading]] = defaultdict(list)
    for reading in readings:
        groups[reading.sensor_id].append(reading)
    return {sensor: sorted(group, key=lambda r: r.taken_at) for sensor, group in groups.items()}


def scan_sensor(sensor_id: str, series: list[Reading], product: ProductClass) -> list[Excursion]:
    """All out-of-range periods in one sensor's time-ordered readings.

    A period starts at the first reading outside the range and ends at the next
    reading back inside it. A period still open at the last reading ends at that
    last reading.
    """
    periods = []
    start: datetime | None = None
    peak = 0.0
    for reading in series:
        if not in_range(reading.celsius, product):
            if start is None:
                start, peak = reading.taken_at, reading.celsius
            elif deviation(reading.celsius, product) > deviation(peak, product):
                peak = reading.celsius
        elif start is not None:
            periods.append(Excursion(sensor_id, product.name, start, reading.taken_at, peak))
            start = None
    if start is not None:
        periods.append(Excursion(sensor_id, product.name, start, series[-1].taken_at, peak))
    return periods


def find_excursions(readings: Iterable[Reading], product: ProductClass) -> list[Excursion]:
    """Excursions that lasted longer than the class's allowance, by start time."""
    found = [
        period
        for sensor_id, series in by_sensor(readings).items()
        for period in scan_sensor(sensor_id, series, product)
        if period.minutes > product.allowance_minutes
    ]
    return sorted(found, key=lambda excursion: (excursion.start, excursion.sensor_id))


def time_out_of_range(readings: Iterable[Reading], product: ProductClass) -> float:
    """Total minutes each sensor spent out of range, summed over all sensors."""
    total = 0.0
    for sensor_id, series in by_sensor(readings).items():
        total += sum(period.minutes for period in scan_sensor(sensor_id, series, product))
    return total
