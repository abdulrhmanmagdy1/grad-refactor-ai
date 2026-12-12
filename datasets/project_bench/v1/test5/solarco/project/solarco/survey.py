"""Site surveys: what the surveyor measured on the roof and in the electrical room."""

from __future__ import annotations

from dataclasses import dataclass, field

FIRE_SETBACK_M = 0.9


@dataclass(frozen=True)
class RoofPlane:
    """One flat face of the roof."""

    name: str
    azimuth_deg: float
    tilt_deg: float
    length_m: float
    width_m: float
    shading_pct: float


@dataclass
class SiteSurvey:
    """Everything recorded during a site visit."""

    job_id: str
    planes: list[RoofPlane]
    roof_age_years: int
    main_panel_amps: int
    annual_usage_kwh: float


@dataclass
class SiteAssessment:
    """The surveyor's verdict, used by the designer to size the system."""

    job_id: str
    usable_area_m2: float
    good_planes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    needs_reroof: bool = False
    needs_panel_upgrade: bool = False


def usable_area(plane: RoofPlane) -> float:
    """Area left after the fire-code setback along every edge of the plane."""
    length = plane.length_m - 2 * FIRE_SETBACK_M
    width = plane.width_m - 2 * FIRE_SETBACK_M
    if length <= 0 or width <= 0:
        return 0.0
    return round(length * width, 2)


def orientation_factor(azimuth_deg: float, tilt_deg: float) -> float:
    """Share of the ideal yield a plane gets; due south at 30 degrees scores 1.0."""
    off_south = abs((azimuth_deg % 360) - 180)
    azimuth_loss = off_south / 180 * 0.4
    tilt_loss = abs(tilt_deg - 30) / 60 * 0.15
    return round(max(0.0, 1.0 - azimuth_loss - tilt_loss), 3)


def assess_site(survey: SiteSurvey) -> SiteAssessment:
    """Decide which roof planes are worth using and what work the house needs first.

    A plane is used when its orientation factor is at least 0.75 and shading is below 25%.
    Roofs 20 years or older need re-roofing first; main panels under 200 A need an upgrade.
    """
    assessment = SiteAssessment(survey.job_id, 0.0)
    if not survey.planes:
        assessment.warnings.append("no roof planes recorded")
        return assessment
    total_area = 0.0
    for plane in survey.planes:
        factor = orientation_factor(plane.azimuth_deg, plane.tilt_deg)
        area = usable_area(plane)
        if area == 0:
            assessment.warnings.append(f"{plane.name}: too small after setbacks")
            continue
        if plane.tilt_deg > 60:
            assessment.warnings.append(f"{plane.name}: too steep for the standard racking")
            continue
        if factor < 0.75:
            assessment.warnings.append(f"{plane.name}: poor orientation ({factor})")
            continue
        if plane.shading_pct >= 25:
            assessment.warnings.append(f"{plane.name}: shaded {plane.shading_pct:.0f}%")
            continue
        if plane.shading_pct >= 10:
            assessment.warnings.append(f"{plane.name}: consider optimizers for partial shade")
        assessment.good_planes.append(plane.name)
        total_area += area
    assessment.usable_area_m2 = round(total_area, 2)
    if not assessment.good_planes:
        assessment.warnings.append("no usable roof plane")
    if survey.roof_age_years >= 20:
        assessment.needs_reroof = True
        assessment.warnings.append(f"roof is {survey.roof_age_years} years old")
    elif survey.roof_age_years >= 15:
        assessment.warnings.append("roof will need replacing within the system's life")
    if survey.main_panel_amps < 100:
        assessment.needs_panel_upgrade = True
        assessment.warnings.append("main panel far too small, service upgrade required")
    elif survey.main_panel_amps < 200:
        assessment.needs_panel_upgrade = True
        assessment.warnings.append(f"main panel {survey.main_panel_amps} A, upgrade to 200 A")
    if survey.annual_usage_kwh <= 0:
        assessment.warnings.append("no usage history, size from the bill estimate")
    elif survey.annual_usage_kwh < 3000:
        assessment.warnings.append("low usage, check the customer still wants a full system")
    if assessment.needs_reroof and assessment.needs_panel_upgrade:
        assessment.warnings.append("two pre-install jobs, quote them before the system")
    return assessment
