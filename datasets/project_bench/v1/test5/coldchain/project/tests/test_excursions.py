from datetime import UTC, datetime, timedelta

from coldchain.excursions import find_excursions, time_out_of_range
from coldchain.products import PRODUCT_CLASSES
from coldchain.readings import Reading

START = datetime(2026, 5, 4, 6, 0, tzinfo=UTC)


def series(sensor, values, step=15):
    return [Reading(sensor, START + timedelta(minutes=i * step), value)
            for i, value in enumerate(values)]


def test_long_excursion_is_reported_with_its_peak():
    readings = series("S1", [3.0, 6.5, 9.0, 7.0, 6.0, 5.5, 4.0])
    found = find_excursions(readings, PRODUCT_CLASSES["chilled"])
    assert len(found) == 1
    assert found[0].start == START + timedelta(minutes=15)
    assert found[0].minutes == 75
    assert found[0].peak_c == 9.0


def test_short_excursion_is_within_the_allowance():
    readings = series("S1", [3.0, 6.5, 7.0, 4.0])
    assert find_excursions(readings, PRODUCT_CLASSES["chilled"]) == []


def test_range_ends_are_allowed():
    readings = series("S1", [2.0, 8.0, 8.0, 2.0, 2.0], step=30)
    assert find_excursions(readings, PRODUCT_CLASSES["pharma"]) == []


def test_sensors_are_scanned_separately():
    readings = series("S1", [-20.0, -10.0, -12.0, -15.0, -20.0]) + series("S2", [-21.0] * 4)
    found = find_excursions(readings, PRODUCT_CLASSES["frozen"])
    assert [excursion.sensor_id for excursion in found] == ["S1"]
    assert found[0].minutes == 45


def test_time_out_of_range_adds_short_periods_too():
    readings = series("S1", [3.0, 6.5, 4.0, 7.0, 4.0])
    assert time_out_of_range(readings, PRODUCT_CLASSES["chilled"]) == 30
