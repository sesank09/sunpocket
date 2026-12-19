"""Report the largest difference between our sun positions and the saved NREL reference."""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from planner.solar import sun_position  # noqa: E402

reference = json.loads((ROOT / "backend/tests/fixtures/solar_reference.json").read_text("utf-8"))
elevation_gaps, azimuth_gaps, sky_gaps = [], [], []
for case in reference["cases"]:
    if case["elevation"] <= 0.5:
        continue
    sun = sun_position(datetime.fromisoformat(case["utc"]), case["latitude"], case["longitude"])
    azimuth = abs((sun.azimuth - case["azimuth"] + 180) % 360 - 180)
    elevation_gaps.append(abs(sun.elevation - case["elevation"]))
    azimuth_gaps.append(azimuth)
    sky_gaps.append(azimuth * math.cos(math.radians(case["elevation"])))

print(f"reference: {reference['source']}")
print(f"positions with the sun up: {len(sky_gaps)} of {len(reference['cases'])}")
print(f"largest elevation difference: {max(elevation_gaps):.4f} degrees")
print(f"largest azimuth difference: {max(azimuth_gaps):.4f} degrees")
print(f"largest azimuth difference measured on the sky: {max(sky_gaps):.4f} degrees")
