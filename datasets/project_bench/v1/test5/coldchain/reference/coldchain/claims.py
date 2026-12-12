"""Claim reports sent to insurers and carriers after a damaged shipment."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from coldchain.excursions import find_excursions
from coldchain.handovers import CustodyChain
from coldchain.manifests import Manifest
from coldchain.products import in_range, product_class
from coldchain.readings import Reading

UNASSIGNED = "unassigned"


def build_claim_report(manifest: Manifest, readings: list[Reading], chain: CustodyChain,
                       raised_on: date) -> dict:
    """Build the claim report of a shipment as a JSON-ready dict.

    Only readings of the manifest's own sensors count. For every product class on
    board, the excursions longer than the class allowance are listed, each with the
    carrier that held the shipment when it began (``unassigned`` before the first
    handover). A class with at least one excursion puts its whole manifest value at
    risk, and that value is charged to the carrier of its first excursion. Handovers
    whose dock probe was outside the range of a class on board are listed as well.
    """
    sensors = set(manifest.sensor_ids)
    relevant = [reading for reading in readings if reading.sensor_id in sensors]
    classes = sorted(manifest.classes())
    excursion_rows = []
    damaged = []
    by_carrier: dict[str, Decimal] = {}
    for class_name in classes:
        product = product_class(class_name)
        excursions = find_excursions(relevant, product)
        if not excursions:
            continue
        for excursion in excursions:
            carrier = chain.custodian_at(excursion.start) or UNASSIGNED
            excursion_rows.append({
                "class": class_name,
                "sensor": excursion.sensor_id,
                "start": excursion.start.isoformat(),
                "end": excursion.end.isoformat(),
                "minutes": round(excursion.minutes, 1),
                "peak_c": excursion.peak_c,
                "carrier": carrier,
            })
        value = manifest.value_of(class_name)
        first_carrier = chain.custodian_at(excursions[0].start) or UNASSIGNED
        by_carrier[first_carrier] = by_carrier.get(first_carrier, Decimal("0.00")) + value
        damaged.append({"class": class_name, "value": str(value), "carrier": first_carrier})
    probe_rows = []
    for handover in chain.handovers:
        if handover.probe_c is None:
            continue
        for class_name in classes:
            if not in_range(handover.probe_c, product_class(class_name)):
                probe_rows.append({
                    "at": handover.at.isoformat(),
                    "from": handover.from_carrier,
                    "to": handover.to_carrier,
                    "class": class_name,
                    "probe_c": handover.probe_c,
                })
    total = sum(by_carrier.values(), Decimal("0.00"))
    return {
        "shipment_id": manifest.shipment_id,
        "raised_on": raised_on.isoformat(),
        "shipper": manifest.shipper,
        "consignee": manifest.consignee,
        "excursions": excursion_rows,
        "damaged_classes": damaged,
        "probe_failures": probe_rows,
        "value_at_risk": str(total),
        "by_carrier": {carrier: str(value) for carrier, value in sorted(by_carrier.items())},
    }


def write_claim_report(report: dict, reports_dir: Path) -> Path:
    """Save a claim report as ``<reports_dir>/<shipment_id>/claim.json`` and return the path.

    Shipment ids come from the manifests that shippers submit.
    """
    root = reports_dir.resolve()
    folder = (reports_dir / report["shipment_id"]).resolve()
    if folder == root or not folder.is_relative_to(root):
        raise ValueError(f"invalid shipment id {report['shipment_id']!r}")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "claim.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def claim_summary(report: dict) -> str:
    """One-paragraph summary for the email that goes with the report."""
    if not report["excursions"]:
        return f"Shipment {report['shipment_id']}: no excursion beyond the allowed limits."
    carriers = ", ".join(f"{name} €{value}" for name, value in report["by_carrier"].items())
    return (
        f"Shipment {report['shipment_id']}: {len(report['excursions'])} excursion(s) in "
        f"{len(report['damaged_classes'])} product class(es); value at risk "
        f"€{report['value_at_risk']} ({carriers})."
    )
