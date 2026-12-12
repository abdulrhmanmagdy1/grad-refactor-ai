import json
import logging
from datetime import UTC, date, datetime, timedelta

import pytest

from coldchain.claims import build_claim_report, write_claim_report
from coldchain.excursions import find_excursions, time_out_of_range
from coldchain.handovers import CustodyChain, Handover
from coldchain.manifests import load_manifest, parse_manifest
from coldchain.products import PRODUCT_CLASSES
from coldchain.readings import Reading, file_checksum, ingest

START = datetime(2026, 6, 1, 4, 0, tzinfo=UTC)


def _series(sensor, values, step=15):
    return [Reading(sensor, START + timedelta(minutes=i * step), value)
            for i, value in enumerate(values)]


def _manifest(shipment_id="SH-2026-0601"):
    return parse_manifest({
        "shipment_id": shipment_id,
        "shipper": "Kraków Mleko",
        "consignee": "Wien Frisch",
        "setpoint_c": -20.0,
        "sensors": ["HID-T1"],
        "items": [{"sku": "ICE-1", "class": "frozen", "quantity": 100, "unit_value": "4.20"}],
    })


def _handover(at, giver, receiver):
    return Handover("SH-2026-0601", giver, receiver, at, "clerk")


def test_B1_each_upload_is_deduplicated_on_its_own():
    lines = [
        "HID-B1,2026-06-01T04:00:00+00:00,-19.0,C",
        "HID-B1,2026-06-01T04:15:00+00:00,-18.5,C",
    ]
    assert len(ingest(lines)) == 2
    assert len(ingest(lines)) == 2


def test_B2_excursion_still_open_at_the_last_reading_is_reported():
    readings = _series("HID-B2", [-20.0, -21.0, -14.0, -12.0, -11.0, -10.5])
    found = find_excursions(readings, PRODUCT_CLASSES["frozen"])
    assert len(found) == 1
    assert found[0].start == START + timedelta(minutes=30)
    assert found[0].end == START + timedelta(minutes=75)
    assert found[0].peak_c == -10.5


def test_B2_open_period_counts_in_time_out_of_range():
    readings = _series("HID-B2", [3.0, 6.0, 4.0, 7.0, 7.5])
    assert time_out_of_range(readings, PRODUCT_CLASSES["chilled"]) == 30


def test_B3_reading_at_the_handover_moment_belongs_to_the_receiver():
    chain = CustodyChain("SH-2026-0601")
    chain.record(_handover(START, "Kraków Mleko", "Vistula Cold"))
    chain.record(_handover(START + timedelta(hours=6), "Vistula Cold", "Donau Reefer"))
    assert chain.custodian_at(START) == "Vistula Cold"
    assert chain.custodian_at(START + timedelta(hours=6)) == "Donau Reefer"


def test_S1_claim_report_stays_inside_the_reports_folder(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    report = {"shipment_id": "../outside", "value_at_risk": "0.00"}
    try:
        written = write_claim_report(report, reports)
    except ValueError:
        written = None
    assert not (tmp_path / "outside").exists()
    if written is not None:
        assert written.resolve().is_relative_to(reports.resolve())


def test_keep_ingest_can_share_seen_across_uploads():
    seen = set()
    first = ingest(["HID-K1,2026-06-01T04:00:00+00:00,-19.0,C"], seen)
    second = ingest(["HID-K1,2026-06-01T04:00:00+00:00,-19.0,C",
                     "HID-K1,2026-06-01T04:15:00+00:00,-19.2,C"], seen)
    assert len(first) == 1
    assert [reading.celsius for reading in second] == [-19.2]


def test_keep_closed_excursions_and_allowance():
    readings = _series("HID-K2", [-20.0, -15.0, -16.0, -17.0, -19.0, -20.0, -10.0, -19.0])
    found = find_excursions(readings, PRODUCT_CLASSES["frozen"])
    assert [(e.start, e.minutes) for e in found] == [(START + timedelta(minutes=15), 45.0)]


def test_keep_custodian_between_and_before_handovers():
    chain = CustodyChain("SH-2026-0601")
    chain.record(_handover(START + timedelta(hours=6), "Vistula Cold", "Donau Reefer"))
    chain.record(_handover(START, "Kraków Mleko", "Vistula Cold"))
    assert chain.custodian_at(START - timedelta(seconds=1)) is None
    assert chain.custodian_at(START + timedelta(hours=5, minutes=59)) == "Vistula Cold"
    assert chain.custodian_at(START + timedelta(hours=9)) == "Donau Reefer"


def test_keep_checksum_tells_files_apart(tmp_path):
    first, second, third = tmp_path / "a.csv", tmp_path / "b.csv", tmp_path / "c.csv"
    first.write_bytes(b"HID,2026-06-01T04:00:00+00:00,-19.0,C\n" * 5000)
    second.write_bytes(b"HID,2026-06-01T04:00:00+00:00,-19.0,C\n" * 5000)
    third.write_bytes(b"HID,2026-06-01T04:00:00+00:00,-19.1,C\n" * 5000)
    assert file_checksum(first) == file_checksum(second)
    assert file_checksum(first) != file_checksum(third)
    assert len(file_checksum(first)) == 32


def test_keep_load_manifest_logs_and_reraises(tmp_path, caplog):
    broken = tmp_path / "SH-broken.json"
    broken.write_text("{not json", encoding="utf-8")
    with caplog.at_level(logging.ERROR), pytest.raises(json.JSONDecodeError):
        load_manifest(broken)
    assert "SH-broken.json" in caplog.text
    missing = tmp_path / "SH-missing.json"
    with pytest.raises(FileNotFoundError):
        load_manifest(missing)


def test_keep_claim_report_written_for_a_normal_id(tmp_path):
    readings = _series("HID-T1", [-20.0, -12.0, -11.0, -12.0, -13.0, -20.0])
    chain = CustodyChain("SH-2026-0601")
    chain.record(_handover(START - timedelta(hours=1), "Kraków Mleko", "Vistula Cold"))
    report = build_claim_report(_manifest(), readings, chain, date(2026, 6, 2))
    assert report["by_carrier"] == {"Vistula Cold": "420.00"}
    path = write_claim_report(report, tmp_path)
    assert path == tmp_path / "SH-2026-0601" / "claim.json"
    assert json.loads(path.read_text(encoding="utf-8"))["shipment_id"] == "SH-2026-0601"
