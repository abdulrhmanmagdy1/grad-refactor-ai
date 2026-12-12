import pytest

from solarco.sizing import (
    Inverter,
    annual_production,
    dc_ac_ratio,
    max_panels_on_roof,
    pick_inverter,
    system_kw,
)
from solarco.survey import RoofPlane, SiteSurvey, assess_site, orientation_factor, usable_area


def test_usable_area_applies_setbacks():
    plane = RoofPlane("south", 180, 30, 10.0, 6.0, 0)
    assert usable_area(plane) == round(8.2 * 4.2, 2)
    assert usable_area(RoofPlane("dormer", 180, 30, 1.5, 3.0, 0)) == 0.0


def test_orientation_factor():
    assert orientation_factor(180, 30) == 1.0
    assert orientation_factor(90, 30) == 0.8
    assert orientation_factor(0, 30) == 0.6


def test_assess_site_picks_good_planes_and_flags_work():
    survey = SiteSurvey(
        "J-100",
        [
            RoofPlane("south", 180, 30, 10.0, 6.0, 5),
            RoofPlane("north", 0, 30, 10.0, 6.0, 0),
            RoofPlane("west", 250, 25, 8.0, 5.0, 15),
        ],
        roof_age_years=22,
        main_panel_amps=150,
        annual_usage_kwh=9000,
    )
    assessment = assess_site(survey)
    assert assessment.good_planes == ["south", "west"]
    assert assessment.usable_area_m2 == round(8.2 * 4.2 + 6.2 * 3.2, 2)
    assert assessment.needs_reroof and assessment.needs_panel_upgrade
    assert any("optimizers" in warning for warning in assessment.warnings)


def test_assess_site_without_planes():
    assessment = assess_site(SiteSurvey("J-1", [], 5, 200, 8000))
    assert assessment.warnings == ["no roof planes recorded"]


def test_annual_production():
    assert annual_production(10, 400, 5) == pytest.approx(10 * 0.4 * 5 * 365 * 0.86)
    with pytest.raises(ValueError):
        annual_production(10, 400, 5, losses=1.2)


def test_pick_inverter_keeps_ratio_in_range():
    catalogue = [
        Inverter("SX-5", 5.0, 1100),
        Inverter("SX-6", 6.0, 1250),
        Inverter("SX-8", 8.0, 1500),
    ]
    assert pick_inverter(18, 400, catalogue).model == "SX-6"
    assert dc_ac_ratio(18, 400, catalogue[1]) == pytest.approx(1.2)
    with pytest.raises(LookupError):
        pick_inverter(40, 400, catalogue)


def test_roof_capacity_and_size():
    assert max_panels_on_roof(34.4, 1.9) == 18
    assert system_kw(18, 400) == 7.2
