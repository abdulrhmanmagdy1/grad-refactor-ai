"""Sizing a system: how many panels and which inverter."""

from __future__ import annotations

from dataclasses import dataclass

SYSTEM_LOSSES = 0.14
MIN_DC_AC_RATIO = 1.0
MAX_DC_AC_RATIO = 1.3


@dataclass(frozen=True)
class Inverter:
    """A string inverter from the catalogue."""

    model: str
    ac_kw: float
    price: float


def annual_production(
    panel_count: int, panel_watts: float, peak_sun_hours: float, losses: float = SYSTEM_LOSSES
) -> float:
    """Estimated yearly output in kWh after wiring, soiling and inverter losses."""
    if not 0 <= losses < 1:
        raise ValueError("losses must be a fraction between 0 and 1")
    return panel_count * panel_watts / 1000 * peak_sun_hours * 365 * (1 - losses)


def panels_needed(annual_kwh_target: float, panel_watts: float, peak_sun_hours: float) -> int:
    """Smallest number of panels whose estimated yearly output covers the target."""
    if annual_kwh_target <= 0:
        return 0
    per_panel = annual_production(1, panel_watts, peak_sun_hours)
    return int(-(-annual_kwh_target // per_panel))


def dc_ac_ratio(panel_count: int, panel_watts: float, inverter: Inverter) -> float:
    """Ratio of array DC power to inverter AC rating."""
    return panel_count * panel_watts / 1000 / inverter.ac_kw


def pick_inverter(panel_count: int, panel_watts: float, catalogue: list[Inverter]) -> Inverter:
    """Cheapest inverter that keeps the DC/AC ratio between 1.0 and 1.3 inclusive."""
    suitable = [
        inverter
        for inverter in catalogue
        if MIN_DC_AC_RATIO <= dc_ac_ratio(panel_count, panel_watts, inverter) <= MAX_DC_AC_RATIO
    ]
    if not suitable:
        raise LookupError(f"no inverter suits {panel_count} x {panel_watts} W")
    return min(suitable, key=lambda inverter: (inverter.price, inverter.ac_kw))


def max_panels_on_roof(usable_area_m2: float, panel_area_m2: float) -> int:
    """How many whole panels fit on the usable roof area."""
    if panel_area_m2 <= 0:
        raise ValueError("panel area must be positive")
    return int(usable_area_m2 // panel_area_m2)


def system_kw(panel_count: int, panel_watts: float) -> float:
    """Nameplate DC size of the array in kW."""
    return round(panel_count * panel_watts / 1000, 2)
