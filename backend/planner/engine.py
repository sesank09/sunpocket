"""The one entry point the API calls: request in, explained plan out."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable, Mapping
from datetime import date

from . import ENGINE_VERSION
from .model import ValidationError, apply_scenario, canonical_json, validate_request
from .rank import hhmm, recommend
from .windows import (
    BUFFER_MINUTES,
    SAMPLE_MINUTES,
    UnsupportedDay,
    compute_day,
    conservative_windows,
)

_BOX_KEYS = ("xMin", "xMax", "yMin", "yMax", "heightMin", "heightMax")


def geometry_hash(site: Mapping) -> str:
    """Hash only what changes sunlight, so closures and preferences share a cache entry."""
    shape = {
        "latitude": float(site["latitude"]),
        "longitude": float(site["longitude"]),
        "north": float(site["northOrientationDeg"]),
        # Kept in order: the first building hit is the one named as the cause.
        "buildings": [[b["id"], *(float(b[key]) for key in _BOX_KEYS)] for b in site["buildings"]],
        "benches": sorted(
            [b["id"], float(b["x"]), float(b["y"]), float(b["seatZ"])] for b in site["benches"]
        ),
    }
    return hashlib.sha256(canonical_json(shape).encode()).hexdigest()


def cache_key(site: Mapping, day: date) -> str:
    return "|".join(
        (
            site["id"],
            day.isoformat(),
            site["timezone"],
            f"{SAMPLE_MINUTES}m",
            ENGINE_VERSION,
            geometry_hash(site),
        )
    )


def make_plan(raw, get_site: Callable[[str], Mapping | None], cache=None) -> dict | None:
    """Validate, compute and rank. Returns None when the site does not exist."""
    began = time.perf_counter()
    request = validate_request(raw)
    base = get_site(request["siteId"])
    if base is None:
        return None
    site = apply_scenario(base, request)

    key = cache_key(site, request["date"])
    day = cache.get(key) if cache else None
    hit = day is not None
    if day is None:
        try:
            day = compute_day(site, request["date"])
        except UnsupportedDay as error:
            raise ValidationError([{"path": "date", "message": str(error)}]) from None
        if cache:
            cache.put(key, day)

    scenario = request["scenario"]
    return {
        **recommend(site, day["seats"], request),
        "siteId": site["id"],
        "date": request["date"].isoformat(),
        "timezone": site["timezone"],
        "dataSource": site["dataSource"],
        "modelVersion": site["modelVersion"],
        "engineVersion": ENGINE_VERSION,
        "geometryHash": geometry_hash(site)[:16],
        "scenarioApplied": bool(scenario["closedEdges"] or scenario["buildingHeights"]),
        "sampling": {"intervalMin": SAMPLE_MINUTES, "bufferMin": BUFFER_MINUTES},
        "sun": day["sun"],
        "seats": [
            {
                "seatId": bench["id"],
                "segments": day["seats"][bench["id"]],
                "windows": [
                    {"start": hhmm(a), "end": hhmm(b), "minutes": b - a}
                    for a, b in conservative_windows(day["seats"][bench["id"]])
                ],
            }
            for bench in site["benches"]
        ],
        "cache": "hit" if hit else "miss",
        "computeMs": round((time.perf_counter() - began) * 1000, 2),
    }
