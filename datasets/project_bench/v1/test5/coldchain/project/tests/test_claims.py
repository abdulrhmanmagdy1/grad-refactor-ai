import json
from datetime import UTC, date, datetime, timedelta

from coldchain.claims import build_claim_report, claim_summary, write_claim_report
from coldchain.handovers import CustodyChain, Handover
from coldchain.manifests import parse_manifest
from coldchain.readings import Reading

START = datetime(2026, 5, 4, 6, 0, tzinfo=UTC)


def manifest():
    return parse_manifest({
        "shipment_id": "SH-2026-0412",
        "shipper": "Nordfisk AS",
        "consignee": "Halle Markt GmbH",
        "setpoint_c": 4.0,
        "sensors": ["TRL-7"],
        "items": [
            {"sku": "SAL-10", "class": "chilled", "quantity": 40, "unit_value": "82.50"},
            {"sku": "INS-3", "class": "pharma", "quantity": 12, "unit_value": "310.00"},
        ],
    })


def chain():
    custody = CustodyChain("SH-2026-0412")
    custody.record(Handover("SH-2026-0412", "Nordfisk AS", "Baltic Reefer",
                            START - timedelta(minutes=10), "K. Berg", 3.8))
    custody.record(Handover("SH-2026-0412", "Baltic Reefer", "Elbe Kuehltransporte",
                            START + timedelta(hours=5, minutes=10), "M. Vogt", 9.1))
    return custody


def readings():
    values = [4.0, 4.5, 9.5, 10.0, 11.0, 9.0, 4.0, 4.2]
    other_sensor = [Reading("TRL-9", START + timedelta(hours=1), 30.0)]
    return [Reading("TRL-7", START + timedelta(minutes=30 * i), value)
            for i, value in enumerate(values)] + other_sensor


def test_report_charges_damage_to_the_carrier_holding_the_load():
    report = build_claim_report(manifest(), readings(), chain(), date(2026, 5, 6))
    assert [row["class"] for row in report["excursions"]] == ["chilled", "pharma"]
    assert {row["carrier"] for row in report["excursions"]} == {"Baltic Reefer"}
    assert report["excursions"][0]["minutes"] == 120.0
    assert report["value_at_risk"] == "7020.00"
    assert report["by_carrier"] == {"Baltic Reefer": "7020.00"}


def test_report_lists_failed_dock_probes():
    report = build_claim_report(manifest(), readings(), chain(), date(2026, 5, 6))
    assert [(row["to"], row["class"]) for row in report["probe_failures"]] == [
        ("Elbe Kuehltransporte", "chilled"), ("Elbe Kuehltransporte", "pharma")
    ]


def test_report_is_saved_per_shipment(tmp_path):
    report = build_claim_report(manifest(), readings(), chain(), date(2026, 5, 6))
    path = write_claim_report(report, tmp_path)
    assert path == tmp_path / "SH-2026-0412" / "claim.json"
    assert json.loads(path.read_text(encoding="utf-8"))["value_at_risk"] == "7020.00"


def test_summary_mentions_value_and_carriers():
    report = build_claim_report(manifest(), readings(), chain(), date(2026, 5, 6))
    assert claim_summary(report) == (
        "Shipment SH-2026-0412: 2 excursion(s) in 2 product class(es); value at risk "
        "€7020.00 (Baltic Reefer €7020.00)."
    )
