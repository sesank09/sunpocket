import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pytest

from planner.geometry import BLOCKED, CLEAR, NIGHT, UNCERTAIN, classify, ray_hits_box
from planner.solar import sun_position, sunward_vector

REFERENCE = json.loads((Path(__file__).parent / "fixtures/solar_reference.json").read_text("utf-8"))


def angle_gap(a, b):
    return abs((a - b + 180) % 360 - 180)


def test_matches_independent_reference_positions():
    """Compared with the NREL SPA algorithm, which shares no code with ours."""
    checked = 0
    for case in REFERENCE["cases"]:
        if case["elevation"] <= 0.5:
            continue
        sun = sun_position(datetime.fromisoformat(case["utc"]), case["latitude"], case["longitude"])
        assert abs(sun.elevation - case["elevation"]) < 0.05, case
        # Azimuth is ill-defined near the zenith, so compare the distance on the sky.
        sky_gap = angle_gap(sun.azimuth, case["azimuth"]) * math.cos(math.radians(case["elevation"]))
        assert sky_gap < 0.05, case
        checked += 1
    assert checked > 80


def test_sun_below_horizon_agrees_with_reference():
    for case in REFERENCE["cases"]:
        if case["elevation"] < -1:
            sun = sun_position(datetime.fromisoformat(case["utc"]), case["latitude"], case["longitude"])
            assert sun.elevation < 0, case


def test_naive_datetime_is_refused():
    with pytest.raises(ValueError):
        sun_position(datetime(2026, 12, 20, 9), 28.6, 77.2)


@pytest.mark.parametrize(
    ("azimuth", "elevation", "expected"),
    [(0, 0, (0, 1, 0)), (90, 0, (1, 0, 0)), (180, 0, (0, -1, 0)), (270, 0, (-1, 0, 0)), (45, 90, (0, 0, 1))],
)
def test_sunward_vector_axes(azimuth, elevation, expected):
    assert sunward_vector(azimuth, elevation) == pytest.approx(expected, abs=1e-12)


def test_site_orientation_rotates_the_sun():
    # Local +y points true east, so an eastern sun lies straight along +y.
    assert sunward_vector(90, 0, north_orientation=90) == pytest.approx((0, 1, 0), abs=1e-12)


def building(height_min, height_max=None, ident="b", y=(-1.0, 0.0)):
    return {
        "id": ident, "xMin": -50, "xMax": 50, "yMin": y[0], "yMax": y[1],
        "heightMin": height_min, "heightMax": height_max or height_min,
    }  # fmt: skip


SOUTH_30 = sunward_vector(180, 30)


def test_ten_metre_wall_casts_the_analytic_shadow():
    """10 m at 30 degrees gives 10 / tan(30) = 17.32 m, measured from the sunward edge."""
    length = 10 / math.tan(math.radians(30))
    assert length == pytest.approx(17.32, abs=0.005)
    thin = [building(10, y=(-1e-6, 0.0))]
    assert classify((0, length - 0.01, 0), SOUTH_30, thin)[0] == BLOCKED
    assert classify((0, length + 0.01, 0), SOUTH_30, thin)[0] == CLEAR


def test_raised_seat_shortens_the_shadow():
    reach = (10 - 0.8) / math.tan(math.radians(30))
    thin = [building(10, y=(-1e-6, 0.0))]
    assert classify((0, reach - 0.01, 0.8), SOUTH_30, thin)[0] == BLOCKED
    assert classify((0, reach + 0.01, 0.8), SOUTH_30, thin)[0] == CLEAR


def test_ray_misses_and_boundaries():
    box = ((0, 0, 0), (2, 2, 2))
    assert ray_hits_box((-1, 1, 1), (1, 0, 0), *box)
    assert not ray_hits_box((3, 1, 1), (1, 0, 0), *box), "box is behind the ray"
    assert not ray_hits_box((-1, 3, 1), (1, 0, 0), *box), "parallel ray outside the slab"
    assert ray_hits_box((-1, 2, 1), (1, 0, 0), *box), "grazing a face counts as blocked"
    assert ray_hits_box((1, 1, 1), (0, 0, 1), *box), "origin inside"


def test_uncertainty_envelope():
    point = (0, 10 / math.tan(math.radians(30)), 0)
    assert classify(point, SOUTH_30, [building(8, 12)]) == (UNCERTAIN, "b")
    assert classify(point, SOUTH_30, [building(11, 12)]) == (BLOCKED, "b")
    assert classify(point, SOUTH_30, [building(5, 9)]) == (CLEAR, None)


def test_certain_block_wins_over_uncertain_one():
    point = (0, 17, 0)
    maybe, sure = building(8, 12, "maybe"), building(20, 20, "sure")
    assert classify(point, SOUTH_30, [maybe, sure]) == (BLOCKED, "sure")


def test_no_sun_below_the_horizon():
    assert classify((0, 0, 0), sunward_vector(90, -0.1), []) == (NIGHT, None)


def test_result_is_in_utc_regardless_of_input_zone():
    from zoneinfo import ZoneInfo

    utc = datetime(2026, 12, 20, 3, 30, tzinfo=timezone.utc)
    ist = utc.astimezone(ZoneInfo("Asia/Kolkata"))
    assert (ist.hour, ist.minute) == (9, 0)
    assert sun_position(utc, 28.6, 77.2) == sun_position(ist, 28.6, 77.2)
