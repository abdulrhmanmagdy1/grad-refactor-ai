from datetime import date

import pytest

from museum.accessions import Register, parse_accession
from museum.condition import (
    add_damage,
    examinations_due,
    has_worsened,
    latest_report,
    needs_conservation,
    new_report,
)


def make_register() -> Register:
    register = Register()
    register.accession("1987.42", "River at dusk", "oil", (80, 60), 120_000)
    register.accession("2003.7.1", "Tea bowl", "ceramic", (12, 9), 8_000)
    return register


def test_parse_accession_drops_leading_zeros():
    assert str(parse_accession(" 1987.042 ")) == "1987.42"
    assert str(parse_accession("2003.7.01")) == "2003.7.1"


def test_parse_accession_rejects_garbage():
    with pytest.raises(ValueError):
        parse_accession("87-42")


def test_register_refuses_a_number_twice():
    register = make_register()
    with pytest.raises(ValueError):
        register.accession("1987.042", "Copy", "oil", (10, 10), 1)


def test_next_lot():
    register = make_register()
    assert register.next_lot(1987) == 43
    assert register.next_lot(2024) == 1


def test_deaccession_needs_a_report():
    register = make_register()
    with pytest.raises(ValueError):
        register.deaccession("1987.42", [])
    report = new_report("1987.42", date(2024, 3, 1), "poor", "J. Okafor", ["flaking"])
    register.deaccession("1987.42", [report])
    assert [str(obj.accession) for obj in register.in_collection()] == ["2003.7.1"]


def test_latest_report_and_trend():
    old = new_report("1987.42", date(2020, 5, 1), "good", "A. Berg", ["loose frame"])
    new = new_report("1987.42", date(2024, 5, 1), "Poor", "A. Berg", ["flaking"])
    assert latest_report([new, old], "1987.042") is new
    assert has_worsened(old, new)
    assert needs_conservation(new)


def test_add_damage_rejects_empty_note():
    report = new_report("1987.42", date(2024, 5, 1), "fair", "A. Berg", ["scratch"])
    add_damage(report, " small tear ")
    assert report.damages == ["scratch", "small tear"]
    with pytest.raises(ValueError):
        add_damage(report, "  ")


def test_examinations_due():
    report = new_report("1987.42", date(2023, 1, 10), "good", "A. Berg", ["none"])
    due = examinations_due([report], ["1987.42", "2003.7.1"], date(2024, 1, 10))
    assert due == ["2003.7.1"]
