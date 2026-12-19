"""Regenerate the saved test inputs. Run from the repository root.

python scripts/make_fixtures.py solar    reference sun positions from pvlib (needs pvlib)
python scripts/make_fixtures.py sample   saved /plan response used by the frontend tests
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

PLACES = {
    "New Delhi": (28.6139, 77.2090),
    "Bengaluru": (12.9716, 77.5946),
    "Reykjavik": (64.1466, -21.9426),
    "Sydney": (-33.8688, 151.2093),
    "Quito": (-0.1807, -78.4678),
}
DAYS = ("2026-03-20", "2026-06-21", "2026-09-23", "2026-12-20")


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {path.relative_to(ROOT)}")


def solar() -> None:
    import pandas
    import pvlib

    cases = []
    for place, (lat, lon) in PLACES.items():
        times = [
            datetime.fromisoformat(day).replace(tzinfo=timezone.utc) + timedelta(hours=h, minutes=17)
            for day in DAYS
            for h in range(0, 24, 2)
        ]
        table = pvlib.solarposition.get_solarposition(
            pandas.DatetimeIndex(times), lat, lon, method="nrel_numpy"
        )
        for when, (_, row) in zip(times, table.iterrows()):
            cases.append(
                {
                    "place": place,
                    "latitude": lat,
                    "longitude": lon,
                    "utc": when.isoformat(),
                    "azimuth": round(float(row["azimuth"]), 4),
                    "elevation": round(float(row["apparent_elevation"]), 4),
                }
            )
    write(
        ROOT / "backend/tests/fixtures/solar_reference.json",
        {"source": f"pvlib {pvlib.__version__}, NREL SPA (nrel_numpy)", "cases": cases},
    )


def sample() -> None:
    from planner.engine import make_plan
    from planner.store import load_bundled

    fixtures = json.loads((ROOT / "data/scenario-fixtures.json").read_text("utf-8"))
    plan = make_plan(fixtures["baseRequest"], load_bundled().get)
    plan["computeMs"] = 0  # A timing would change on every run.
    write(ROOT / "data/sample-plan-response.json", plan)


if __name__ == "__main__":
    jobs = {"solar": solar, "sample": sample}
    if len(sys.argv) != 2 or sys.argv[1] not in jobs:
        sys.exit(__doc__)
    jobs[sys.argv[1]]()
