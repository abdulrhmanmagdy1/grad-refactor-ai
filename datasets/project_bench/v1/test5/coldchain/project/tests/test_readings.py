from datetime import UTC, datetime

import pytest

from coldchain.readings import ReadingError, file_checksum, ingest, ingest_file, parse_line


def test_parse_line_converts_to_utc_and_celsius():
    reading = parse_line("TRL-7, 2026-05-04T10:15:00+02:00, 41.0, F")
    assert reading.sensor_id == "TRL-7"
    assert reading.taken_at == datetime(2026, 5, 4, 8, 15, tzinfo=UTC)
    assert reading.celsius == 5.0


@pytest.mark.parametrize("line", [
    "TRL-7,2026-05-04T10:15:00+02:00,4.0",
    "TRL-7,2026-05-04T10:15:00,4.0,C",
    "TRL-7,yesterday,4.0,C",
    "TRL-7,2026-05-04T10:15:00+02:00,4.0,K",
])
def test_parse_line_rejects_bad_lines(line):
    with pytest.raises(ReadingError):
        parse_line(line)


def test_ingest_skips_comments_and_resent_readings():
    lines = [
        "# logger 18, firmware 2.4",
        "VIS-1,2026-05-04T08:10:00+00:00,3.5,C",
        "VIS-1,2026-05-04T08:00:00+00:00,3.1,C",
        "",
        "VIS-1,2026-05-04T08:10:00+00:00,3.5,C",
    ]
    readings = ingest(lines, set())
    assert [reading.celsius for reading in readings] == [3.1, 3.5]


def test_ingest_file_reads_an_upload(tmp_path):
    upload = tmp_path / "logger.csv"
    upload.write_text("VIS-2,2026-05-04T08:00:00+00:00,-19.5,C\n", encoding="utf-8")
    assert [reading.celsius for reading in ingest_file(upload)] == [-19.5]


def test_checksum_matches_for_identical_uploads(tmp_path):
    first, second = tmp_path / "a.csv", tmp_path / "b.csv"
    first.write_bytes(b"VIS-3,2026-05-04T08:00:00+00:00,4.0,C\n")
    second.write_bytes(b"VIS-3,2026-05-04T08:00:00+00:00,4.0,C\n")
    assert file_checksum(first) == file_checksum(second)
