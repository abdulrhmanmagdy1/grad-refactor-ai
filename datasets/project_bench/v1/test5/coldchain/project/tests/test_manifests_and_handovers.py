import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from coldchain.handovers import CustodyChain, Handover
from coldchain.manifests import ManifestError, check_setpoint, load_manifest, parse_manifest


def manifest_data(setpoint=4.0):
    return {
        "shipment_id": "SH-2026-0412",
        "shipper": "Nordfisk AS",
        "consignee": "Halle Markt GmbH",
        "setpoint_c": setpoint,
        "sensors": ["TRL-7"],
        "items": [
            {"sku": "SAL-10", "description": "Salmon fillet 10 kg", "class": "chilled",
             "quantity": 40, "unit_value": "82.50"},
            {"sku": "INS-3", "description": "Insulin pens", "class": "pharma",
             "quantity": 12, "unit_value": "310.00"},
        ],
    }


def test_manifest_values_per_class():
    manifest = parse_manifest(manifest_data())
    assert manifest.classes() == {"chilled", "pharma"}
    assert manifest.value_of("chilled") == Decimal("3300.00")
    assert manifest.value_of("pharma") == Decimal("3720.00")


def test_setpoint_must_suit_every_class():
    assert check_setpoint(parse_manifest(manifest_data(4.0))) == []
    problems = check_setpoint(parse_manifest(manifest_data(7.0)))
    assert problems == ["setpoint 7.0 °C is outside the chilled range 0.0 to 5.0 °C"]


def test_unknown_class_is_rejected():
    data = manifest_data()
    data["items"][0]["class"] = "tepid"
    with pytest.raises(ValueError):
        parse_manifest(data)


def test_manifest_without_items_is_rejected():
    data = manifest_data()
    data["items"] = []
    with pytest.raises(ManifestError):
        parse_manifest(data)


def test_load_manifest_from_disk(tmp_path):
    path = tmp_path / "SH-2026-0412.json"
    path.write_text(json.dumps(manifest_data()), encoding="utf-8")
    assert load_manifest(path).shipper == "Nordfisk AS"


def handover(hour, giver, receiver, probe=None):
    return Handover("SH-2026-0412", giver, receiver, datetime(2026, 5, 4, hour, tzinfo=UTC),
                    "dock clerk", probe)


def test_custodian_between_handovers_recorded_out_of_order():
    chain = CustodyChain("SH-2026-0412")
    chain.record(handover(14, "Baltic Reefer", "Elbe Kuehltransporte"))
    chain.record(handover(6, "Nordfisk AS", "Baltic Reefer"))
    assert chain.custodian_at(datetime(2026, 5, 4, 5, tzinfo=UTC)) is None
    assert chain.custodian_at(datetime(2026, 5, 4, 9, 30, tzinfo=UTC)) == "Baltic Reefer"
    assert chain.custodian_at(datetime(2026, 5, 4, 20, tzinfo=UTC)) == "Elbe Kuehltransporte"


def test_gaps_in_the_chain_are_listed():
    chain = CustodyChain("SH-2026-0412")
    chain.record(handover(6, "Nordfisk AS", "Baltic Reefer"))
    chain.record(handover(14, "Fjord Freight", "Elbe Kuehltransporte"))
    assert [(a.to_carrier, b.from_carrier) for a, b in chain.gaps()] == [
        ("Baltic Reefer", "Fjord Freight")
    ]


def test_handover_of_another_shipment_is_refused():
    with pytest.raises(ValueError):
        CustodyChain("SH-OTHER").record(handover(6, "Nordfisk AS", "Baltic Reefer"))
