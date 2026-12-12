"""Shipment manifests: what is on board, its value and the trailer setpoint."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

from coldchain.products import product_class

log = logging.getLogger(__name__)

SETPOINT_LIMITS = {
    "frozen": (-60.0, -18.0),
    "chilled": (0.0, 5.0),
    "pharma": (2.0, 8.0),
    "produce": (4.0, 12.0),
}


class ManifestError(ValueError):
    """Raised for a manifest that is incomplete or inconsistent."""


@dataclass(frozen=True)
class ManifestItem:
    """A line of the manifest: ``quantity`` units worth ``unit_value`` euros each."""

    sku: str
    description: str
    product_class: str
    quantity: int
    unit_value: Decimal


@dataclass
class Manifest:
    """A shipment, the sensors in its trailer and the goods it carries."""

    shipment_id: str
    shipper: str
    consignee: str
    setpoint_c: float
    sensor_ids: list[str]
    items: list[ManifestItem] = field(default_factory=list)

    def classes(self) -> set[str]:
        """Product classes on board."""
        return {item.product_class for item in self.items}

    def value_of(self, class_name: str) -> Decimal:
        """Total value of the goods of one product class."""
        return sum(
            (item.unit_value * item.quantity for item in self.items
             if item.product_class == class_name),
            Decimal("0.00"),
        )


def parse_item(data: dict) -> ManifestItem:
    """Build a manifest line from its JSON form."""
    try:
        item = ManifestItem(
            sku=str(data["sku"]),
            description=str(data.get("description", "")),
            product_class=product_class(str(data["class"])).name,
            quantity=int(data["quantity"]),
            unit_value=Decimal(str(data["unit_value"])),
        )
    except (KeyError, TypeError, InvalidOperation) as exc:
        raise ManifestError(f"bad manifest line {data!r}") from exc
    if item.quantity <= 0 or item.unit_value < 0:
        raise ManifestError(f"quantity and value must be positive in {data!r}")
    return item


def parse_manifest(data: dict) -> Manifest:
    """Build a manifest from the JSON a shipper submits."""
    try:
        manifest = Manifest(
            shipment_id=str(data["shipment_id"]),
            shipper=str(data["shipper"]),
            consignee=str(data["consignee"]),
            setpoint_c=float(data["setpoint_c"]),
            sensor_ids=[str(sensor) for sensor in data["sensors"]],
        )
    except (KeyError, TypeError) as exc:
        raise ManifestError("manifest is missing a required field") from exc
    manifest.items = [parse_item(line) for line in data.get("items", [])]
    if not manifest.items:
        raise ManifestError(f"manifest {manifest.shipment_id} has no items")
    if not manifest.sensor_ids:
        raise ManifestError(f"manifest {manifest.shipment_id} lists no sensors")
    return manifest


def check_setpoint(manifest: Manifest) -> list[str]:
    """Problems with the trailer setpoint, which must suit every class on board."""
    problems = []
    for name in sorted(manifest.classes()):
        low, high = SETPOINT_LIMITS[name]
        if not low <= manifest.setpoint_c <= high:
            problems.append(
                f"setpoint {manifest.setpoint_c} °C is outside the {name} range {low} to {high} °C"
            )
    return problems


def load_manifest(path: Path) -> Manifest:
    """Read a manifest JSON file; any failure is logged with the file name and re-raised."""
    try:
        return parse_manifest(json.loads(path.read_text(encoding="utf-8")))
    except Exception:
        log.exception("could not load manifest %s", path.name)
        raise
