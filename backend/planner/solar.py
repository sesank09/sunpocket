"""Solar position from the NOAA Solar Calculator equations (after Meeus).

Azimuth is degrees clockwise from true north. Elevation is degrees above the
horizon, corrected for standard atmospheric refraction.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import NamedTuple


class SunPosition(NamedTuple):
    azimuth: float
    elevation: float


def _refraction_deg(elevation: float) -> float:
    """NOAA's piecewise approximation of atmospheric refraction, in degrees."""
    if elevation > 85.0:
        return 0.0
    tangent = math.tan(math.radians(elevation))
    if elevation > 5.0:
        arcsec = 58.1 / tangent - 0.07 / tangent**3 + 0.000086 / tangent**5
    elif elevation > -0.575:
        arcsec = 1735.0 + elevation * (
            -518.2 + elevation * (103.4 + elevation * (-12.79 + elevation * 0.711))
        )
    else:
        arcsec = -20.772 / tangent
    return arcsec / 3600.0


def sun_position(when: datetime, latitude: float, longitude: float) -> SunPosition:
    """Sun position for a timezone-aware instant."""
    if when.tzinfo is None:
        raise ValueError("sun_position needs a timezone-aware datetime")
    utc = when.astimezone(timezone.utc)
    julian_day = utc.timestamp() / 86400.0 + 2440587.5
    t = (julian_day - 2451545.0) / 36525.0

    mean_long = (280.46646 + t * (36000.76983 + t * 0.0003032)) % 360.0
    mean_anom = math.radians(357.52911 + t * (35999.05029 - 0.0001537 * t))
    eccentricity = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    centre = (
        math.sin(mean_anom) * (1.914602 - t * (0.004817 + 0.000014 * t))
        + math.sin(2 * mean_anom) * (0.019993 - 0.000101 * t)
        + math.sin(3 * mean_anom) * 0.000289
    )
    omega = math.radians(125.04 - 1934.136 * t)
    apparent_long = math.radians(mean_long + centre - 0.00569 - 0.00478 * math.sin(omega))
    mean_obliquity = 23.0 + (26.0 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60.0) / 60.0
    obliquity = math.radians(mean_obliquity + 0.00256 * math.cos(omega))
    declination = math.asin(math.sin(obliquity) * math.sin(apparent_long))

    y = math.tan(obliquity / 2.0) ** 2
    long_rad = math.radians(mean_long)
    equation_of_time = 4.0 * math.degrees(
        y * math.sin(2 * long_rad)
        - 2 * eccentricity * math.sin(mean_anom)
        + 4 * eccentricity * y * math.sin(mean_anom) * math.cos(2 * long_rad)
        - 0.5 * y * y * math.sin(4 * long_rad)
        - 1.25 * eccentricity**2 * math.sin(2 * mean_anom)
    )

    utc_minutes = utc.hour * 60 + utc.minute + (utc.second + utc.microsecond / 1e6) / 60.0
    true_solar_minutes = (utc_minutes + equation_of_time + 4.0 * longitude) % 1440.0
    hour_angle = math.radians(true_solar_minutes / 4.0 - 180.0)

    lat = math.radians(latitude)
    # East, north and up components of the sunward unit vector.
    east = -math.cos(declination) * math.sin(hour_angle)
    north = math.sin(declination) * math.cos(lat) - math.cos(declination) * math.cos(hour_angle) * math.sin(
        lat
    )
    up = math.sin(lat) * math.sin(declination) + math.cos(lat) * math.cos(declination) * math.cos(hour_angle)
    elevation = math.degrees(math.asin(max(-1.0, min(1.0, up))))
    azimuth = math.degrees(math.atan2(east, north)) % 360.0
    return SunPosition(azimuth, elevation + _refraction_deg(elevation))


def sunward_vector(
    azimuth: float, elevation: float, north_orientation: float = 0.0
) -> tuple[float, float, float]:
    """Unit vector towards the sun in the site's local x/y/z axes.

    ``north_orientation`` is the true azimuth of the site's local +y axis, so 0
    means +y is true north and +x is east.
    """
    a = math.radians(azimuth - north_orientation)
    e = math.radians(elevation)
    return (math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), math.sin(e))
