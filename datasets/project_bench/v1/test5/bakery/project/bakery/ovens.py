"""Oven loads and the bake schedule for a production day."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from bakery.models import BakeSlot, Oven, Recipe
from bakery.recipes import batches_needed


def batches_per_load(recipe: Recipe, oven: Oven) -> int:
    """Whole batches that fit in one load of ``oven``.

    A batch is never split across two loads, so trays left over stay empty.
    """
    return oven.tray_capacity // recipe.trays_per_batch


@dataclass
class OvenTimeline:
    """The loads booked on one oven during a production day."""

    oven: Oven
    slots: list[BakeSlot] = field(default_factory=list)

    def is_free(self, start: datetime, end: datetime) -> bool:
        """True when nothing is booked between ``start`` and ``end``.

        Slots are half-open, so a load can go in at the minute the previous one
        comes out.
        """
        for slot in self.slots:
            if start <= slot.end and slot.start <= end:
                return False
        return True

    def next_free(self, earliest: datetime, minutes: int, gap_minutes: int = 0) -> datetime:
        """The first start at or after ``earliest`` with ``minutes`` of free oven time.

        ``gap_minutes`` is left after each booked load for unloading and reloading.
        """
        gap = timedelta(minutes=gap_minutes)
        candidates = [earliest] + sorted(slot.end + gap for slot in self.slots)
        for start in candidates:
            if start >= earliest and self.is_free(start, start + timedelta(minutes=minutes)):
                return start
        raise ValueError(f"no free time on {self.oven.name}")

    def book(self, product: str, batches: int, start: datetime, minutes: int) -> BakeSlot:
        """Book a load of ``batches`` batches of ``product`` starting at ``start``."""
        end = start + timedelta(minutes=minutes)
        if not self.is_free(start, end):
            raise ValueError(f"{self.oven.name} is busy at {start:%H:%M}")
        slot = BakeSlot(self.oven.name, product, batches, start, end)
        self.slots.append(slot)
        return slot


def schedule_day(
    recipes: dict[str, Recipe],
    ovens: list[Oven],
    production: dict[str, int],
    day_start: datetime,
    changeover_minutes: int = 10,
) -> list[BakeSlot]:
    """Book every load needed for ``production`` on the oven that can start it soonest.

    Products are baked in the order given. Ovens too small for a product's batch
    are skipped; a ValueError is raised when no oven can take it.
    """
    timelines = [OvenTimeline(oven) for oven in ovens]
    booked: list[BakeSlot] = []
    for product, units in production.items():
        recipe = recipes[product]
        remaining = batches_needed(recipe, units)
        while remaining > 0:
            best: OvenTimeline | None = None
            best_start = day_start
            for timeline in timelines:
                if batches_per_load(recipe, timeline.oven) > 0:
                    start = timeline.next_free(day_start, recipe.bake_minutes, changeover_minutes)
                    if best is None or start < best_start:
                        best, best_start = timeline, start
            if best is None:
                raise ValueError(f"no oven can take a batch of {product}")
            load = min(remaining, batches_per_load(recipe, best.oven))
            booked.append(best.book(product, load, best_start, recipe.bake_minutes))
            remaining -= load
    return booked
