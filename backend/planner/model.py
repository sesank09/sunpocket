"""Validation for site models and plan requests. Nothing unvalidated reaches the maths."""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Mapping
from datetime import date
from functools import lru_cache
from zoneinfo import available_timezones

MAX_BUILDINGS = 30
MAX_BENCHES = 30
MAX_NODES = 120
MAX_EDGES = 250
MAX_HEIGHT_M = 500.0
MAX_COORD_M = 5000.0
MAX_EDGE_SEC = 7200
MIN_STAY_MIN = 5
MAX_STAY_MIN = 240
MIN_YEAR, MAX_YEAR = 2000, 2099

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_TIME = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])")

_SITE_FIELDS = {
    "id", "name", "latitude", "longitude", "timezone", "northOrientationDeg", "modelVersion",
    "dataSource", "assumptions", "bounds", "buildings", "benches", "nodes", "edges",
}  # fmt: skip
_BUILDING_FIELDS = {"id", "name", "xMin", "xMax", "yMin", "yMax", "heightMin", "heightMax"}
_EDGE_FIELDS = {
    "id", "name", "from", "to", "durationSec", "stepFree", "open", "bidirectional",
}  # fmt: skip
_REQUEST_FIELDS = {
    "siteId", "date", "startNode", "earliestDeparture", "latestFinish", "durationMin",
    "stepFree", "scenario",
}  # fmt: skip


class ValidationError(ValueError):
    """Carries a list of {path, message} problems that are safe to show a client."""

    def __init__(self, problems: list[dict]):
        super().__init__("; ".join(f"{p['path']}: {p['message']}" for p in problems))
        self.problems = problems


class _Check:
    """Collects every problem, so a client sees them all at once."""

    def __init__(self) -> None:
        self.problems: list[dict] = []

    def fail(self, path: str, message: str) -> None:
        self.problems.append({"path": path, "message": message})

    def finish(self) -> None:
        if self.problems:
            raise ValidationError(self.problems)

    def obj(self, value, path: str, allowed: set[str]) -> dict:
        if not isinstance(value, Mapping):
            self.fail(path, "must be an object")
            return {}
        if any(key not in allowed for key in value):
            self.fail(path, f"has an unknown field; allowed: {', '.join(sorted(allowed))}")
        return dict(value)

    def rows(self, value, path: str, cap: int, least: int = 0) -> list:
        if not isinstance(value, list):
            self.fail(path, "must be a list")
            return []
        if not least <= len(value) <= cap:
            self.fail(path, f"must have {least} to {cap} items")
            return []
        return value

    def number(self, parent: Mapping, key: str, path: str, low: float, high: float):
        value = parent.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            self.fail(path, "must be a number")
            return None
        if not low <= value <= high:  # Also false for NaN.
            self.fail(path, f"must be between {low:g} and {high:g}")
            return None
        return value

    def boolean(self, parent: Mapping, key: str, path: str, default=None):
        value = parent.get(key, default)
        if not isinstance(value, bool):
            self.fail(path, "must be true or false")
            return None
        return value

    def text(self, parent: Mapping, key: str, path: str, cap: int = 120) -> None:
        value = parent.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > cap:
            self.fail(path, f"must be text of 1 to {cap} characters")

    def ident(self, value, path: str):
        if not isinstance(value, str) or not _ID.fullmatch(value):
            self.fail(path, "must be a valid id")
            return None
        return value

    def clock(self, parent: Mapping, key: str):
        value = parent.get(key)
        match = _TIME.fullmatch(value) if isinstance(value, str) else None
        if not match:
            self.fail(key, "must be a 24-hour time such as 09:00")
            return None
        return int(match[1]) * 60 + int(match[2])

    def point(self, row: Mapping, path: str) -> None:
        for axis in ("x", "y"):
            self.number(row, axis, f"{path}.{axis}", -MAX_COORD_M, MAX_COORD_M)

    def box(self, row: Mapping, path: str) -> None:
        for low_key, high_key in (("xMin", "xMax"), ("yMin", "yMax")):
            low = self.number(row, low_key, f"{path}.{low_key}", -MAX_COORD_M, MAX_COORD_M)
            high = self.number(row, high_key, f"{path}.{high_key}", -MAX_COORD_M, MAX_COORD_M)
            if low is not None and high is not None and low >= high:
                self.fail(f"{path}.{low_key}", f"must be less than {high_key}")

    def heights(self, row: Mapping, path: str) -> None:
        low = self.number(row, "heightMin", f"{path}.heightMin", 0, MAX_HEIGHT_M)
        high = self.number(row, "heightMax", f"{path}.heightMax", 0, MAX_HEIGHT_M)
        if low is not None and high is not None and low > high:
            self.fail(f"{path}.heightMin", "must not be more than heightMax")

    def unique(self, rows: list[dict], path: str) -> set[str]:
        seen: set[str] = set()
        for i, row in enumerate(rows):
            ident = self.ident(row.get("id"), f"{path}[{i}].id")
            if ident in seen:
                self.fail(f"{path}[{i}].id", "is used more than once")
            elif ident:
                seen.add(ident)
        return seen

    def known(self, value, ids: set[str], path: str, what: str) -> None:
        if not isinstance(value, str) or value not in ids:
            self.fail(path, f"is not a known {what}")


@lru_cache(maxsize=1)
def _timezones() -> frozenset[str]:
    return frozenset(available_timezones())


def validate_site(raw) -> dict:
    """Check a complete site model and return a private copy."""
    c = _Check()
    site = c.obj(raw, "site", _SITE_FIELDS)
    c.ident(site.get("id"), "id")
    c.text(site, "name", "name")
    c.text(site, "modelVersion", "modelVersion", 32)
    c.number(site, "latitude", "latitude", -90, 90)
    c.number(site, "longitude", "longitude", -180, 180)
    c.number(site, "northOrientationDeg", "northOrientationDeg", -360, 360)
    if not isinstance(site.get("timezone"), str) or site["timezone"] not in _timezones():
        c.fail("timezone", "must be an IANA timezone")
    if site.get("dataSource") not in ("synthetic", "measured"):
        c.fail("dataSource", "must be synthetic or measured")
    for i, note in enumerate(c.rows(site.get("assumptions"), "assumptions", 20, 1)):
        c.text({"note": note}, "note", f"assumptions[{i}]", 300)
    c.box(c.obj(site.get("bounds"), "bounds", {"xMin", "xMax", "yMin", "yMax"}), "bounds")

    def table(key: str, cap: int, least: int, fields: set[str]) -> list[dict]:
        rows = []
        for i, raw_row in enumerate(c.rows(site.get(key), key, cap, least)):
            row = c.obj(raw_row, f"{key}[{i}]", fields)
            c.text(row, "name", f"{key}[{i}].name")
            rows.append(row)
        return rows

    buildings = table("buildings", MAX_BUILDINGS, 0, _BUILDING_FIELDS)
    for i, row in enumerate(buildings):
        c.box(row, f"buildings[{i}]")
        c.heights(row, f"buildings[{i}]")
    c.unique(buildings, "buildings")

    nodes = table("nodes", MAX_NODES, 1, {"id", "name", "x", "y"})
    for i, row in enumerate(nodes):
        c.point(row, f"nodes[{i}]")
    node_ids = c.unique(nodes, "nodes")

    benches = table("benches", MAX_BENCHES, 1, {"id", "name", "x", "y", "seatZ", "graphNodeId"})
    for i, row in enumerate(benches):
        path = f"benches[{i}]"
        c.point(row, path)
        c.number(row, "seatZ", f"{path}.seatZ", 0, 100)
        c.known(row.get("graphNodeId"), node_ids, f"{path}.graphNodeId", "node")
    c.unique(benches, "benches")

    edges = table("edges", MAX_EDGES, 0, _EDGE_FIELDS)
    for i, row in enumerate(edges):
        path = f"edges[{i}]"
        c.known(row.get("from"), node_ids, f"{path}.from", "node")
        c.known(row.get("to"), node_ids, f"{path}.to", "node")
        c.number(row, "durationSec", f"{path}.durationSec", 1, MAX_EDGE_SEC)
        if not (isinstance(row.get("stepFree"), bool) or row.get("stepFree") == "unknown"):
            c.fail(f"{path}.stepFree", "must be true, false or unknown")
        c.boolean(row, "open", f"{path}.open")
        c.boolean(row, "bidirectional", f"{path}.bidirectional", True)
    c.unique(edges, "edges")
    c.finish()

    for i, bench in enumerate(benches):
        if any(
            b["xMin"] <= bench["x"] <= b["xMax"]
            and b["yMin"] <= bench["y"] <= b["yMax"]
            and bench["seatZ"] <= b["heightMax"]
            for b in buildings
        ):
            c.fail(f"benches[{i}]", "is inside a building")
    c.finish()
    return copy.deepcopy(site)


def validate_request(raw) -> dict:
    """Check everything that does not need the site. Times become minutes after midnight."""
    c = _Check()
    body = c.obj(raw, "body", _REQUEST_FIELDS)
    site_id = c.ident(body.get("siteId"), "siteId")
    start = c.ident(body.get("startNode"), "startNode")

    day = None
    text = body.get("date")
    if isinstance(text, str) and _DATE.fullmatch(text):
        try:
            day = date.fromisoformat(text)
        except ValueError:
            pass
    if day is None:
        c.fail("date", "must be a real date such as 2026-12-20")
    elif not MIN_YEAR <= day.year <= MAX_YEAR:
        c.fail("date", f"must be between {MIN_YEAR} and {MAX_YEAR}")

    earliest, latest = c.clock(body, "earliestDeparture"), c.clock(body, "latestFinish")
    if earliest is not None and latest is not None and earliest >= latest:
        c.fail("latestFinish", "must be later than the earliest departure, on the same day")
    duration = c.number(body, "durationMin", "durationMin", MIN_STAY_MIN, MAX_STAY_MIN)
    if duration is not None and duration != int(duration):
        c.fail("durationMin", "must be a whole number of minutes")
    step_free = c.boolean(body, "stepFree", "stepFree")
    scenario = _scenario(c, body.get("scenario"))
    c.finish()
    return {
        "siteId": site_id,
        "date": day,
        "startNode": start,
        "earliest": earliest,
        "latest": latest,
        "durationMin": int(duration),
        "stepFree": step_free,
        "scenario": scenario,
    }


def _scenario(c: _Check, raw) -> dict:
    if raw is None:
        return {"closedEdges": [], "buildingHeights": []}
    body = c.obj(raw, "scenario", {"closedEdges", "buildingHeights"})
    closed = c.rows(body.get("closedEdges", []), "scenario.closedEdges", MAX_EDGES)
    for i, edge_id in enumerate(closed):
        c.ident(edge_id, f"scenario.closedEdges[{i}]")
    path = "scenario.buildingHeights"
    heights = []
    for i, row in enumerate(c.rows(body.get("buildingHeights", []), path, MAX_BUILDINGS)):
        change = c.obj(row, f"{path}[{i}]", {"id", "heightMin", "heightMax"})
        c.heights(change, f"{path}[{i}]")
        heights.append(change)
    c.unique(heights, path)
    return {"closedEdges": closed, "buildingHeights": heights}


def apply_scenario(site: Mapping, request: Mapping) -> dict:
    """Return a changed copy of the site. The shared model is never modified."""
    c = _Check()
    c.known(request["startNode"], {n["id"] for n in site["nodes"]}, "startNode", "place")
    changed = copy.deepcopy(dict(site))
    edges = {e["id"]: e for e in changed["edges"]}
    buildings = {b["id"]: b for b in changed["buildings"]}
    for i, edge_id in enumerate(request["scenario"]["closedEdges"]):
        if edge_id in edges:
            edges[edge_id]["open"] = False
        else:
            c.fail(f"scenario.closedEdges[{i}]", "is not a known path")
    for i, change in enumerate(request["scenario"]["buildingHeights"]):
        if change["id"] in buildings:
            buildings[change["id"]].update(change)
        else:
            c.fail(f"scenario.buildingHeights[{i}].id", "is not a known building")
    c.finish()
    # Re-check the whole model: a taller building may now cover a raised seat.
    return validate_site(changed)


def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
