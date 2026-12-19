"""Ray against axis-aligned box tests, and the three-way shadow classification."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping

CLEAR = "clear"
UNCERTAIN = "uncertain"
BLOCKED = "blocked"
NIGHT = "night"

Vec3 = tuple[float, float, float]


def ray_hits_box(origin: Vec3, direction: Vec3, lower: Vec3, upper: Vec3) -> bool:
    """Slab test. Touching a face or edge counts as a hit, which is the cautious reading."""
    near, far = 0.0, math.inf
    for o, d, lo, hi in zip(origin, direction, lower, upper):
        if abs(d) < 1e-12:
            if o < lo or o > hi:
                return False
            continue
        t1, t2 = (lo - o) / d, (hi - o) / d
        if t1 > t2:
            t1, t2 = t2, t1
        near, far = max(near, t1), min(far, t2)
        if near > far:
            return False
    return True


def classify(origin: Vec3, sunward: Vec3, buildings: Iterable[Mapping]) -> tuple[str, str | None]:
    """Shadow state of a point, plus the id of the building responsible.

    Blocked: in shadow even at some building's minimum height.
    Uncertain: in shadow only if a building is taller than its minimum.
    Clear: in sun even with every building at its maximum height.
    """
    if sunward[2] <= 0.0:
        return NIGHT, None
    uncertain_by = None
    for b in buildings:
        lower = (b["xMin"], b["yMin"], 0.0)
        if not ray_hits_box(origin, sunward, lower, (b["xMax"], b["yMax"], b["heightMax"])):
            continue
        if ray_hits_box(origin, sunward, lower, (b["xMax"], b["yMax"], b["heightMin"])):
            return BLOCKED, b["id"]
        uncertain_by = uncertain_by or b["id"]
    return (UNCERTAIN, uncertain_by) if uncertain_by else (CLEAR, None)
