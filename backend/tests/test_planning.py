import copy
import itertools
import json
import math
import random
from datetime import date
from pathlib import Path

import pytest

from planner.engine import cache_key, geometry_hash, make_plan
from planner.geometry import BLOCKED, CLEAR, NIGHT, UNCERTAIN
from planner.model import ValidationError, validate_site
from planner.rank import recommend
from planner.route import shortest_paths
from planner.windows import (
    compute_day,
    conservative_windows,
    minutes_in_status,
    to_segments,
    windows_where,
)

ROOT = Path(__file__).resolve().parents[2]


def edge(ident, a, b, cost, step_free=True, is_open=True, both=True):
    return {
        "id": ident, "from": a, "to": b, "durationSec": cost,
        "stepFree": step_free, "open": is_open, "bidirectional": both,
    }  # fmt: skip


# --- Routes ---------------------------------------------------------------


def test_short_stairs_lose_to_a_longer_step_free_route():
    edges = [edge("stairs", "a", "b", 10, False), edge("ramp1", "a", "c", 20), edge("ramp2", "c", "b", 20)]
    assert shortest_paths("a", edges, False)["b"].edges == ("stairs",)
    assert shortest_paths("a", edges, True)["b"].edges == ("ramp1", "ramp2")


def test_unknown_access_and_closed_edges_are_rejected():
    assert "b" not in shortest_paths("a", [edge("e", "a", "b", 10, "unknown")], True)
    assert "b" in shortest_paths("a", [edge("e", "a", "b", 10, "unknown")], False)
    assert "b" not in shortest_paths("a", [edge("e", "a", "b", 10, True, False)], False)


def test_one_way_edges():
    edges = [edge("e", "a", "b", 10, both=False)]
    assert "b" in shortest_paths("a", edges, True)
    assert "a" not in shortest_paths("b", edges, True)


def test_dijkstra_matches_brute_force_on_random_graphs():
    rng = random.Random(7)
    names = "abcdef"
    for _ in range(60):
        edges = [
            edge(f"e{i}", *rng.sample(names, 2), rng.randint(1, 20), rng.choice([True, False, "unknown"]),
                 rng.random() > 0.2, rng.random() > 0.3)
            for i in range(9)
        ]  # fmt: skip
        for step_free in (True, False):
            best: dict[tuple, float] = {}
            for e in edges:
                if e["open"] and (not step_free or e["stepFree"] is True):
                    pairs = [(e["from"], e["to"])] + ([(e["to"], e["from"])] if e["bidirectional"] else [])
                    for pair in pairs:
                        best[pair] = min(best.get(pair, math.inf), e["durationSec"])
            costs = {"a": 0}
            for size in range(1, len(names)):
                for tail in itertools.permutations(names[1:], size):
                    hops = zip(("a", *tail), tail)
                    cost = sum(best.get(hop, math.inf) for hop in hops)
                    if cost < costs.get(tail[-1], math.inf):
                        costs[tail[-1]] = cost
            found = shortest_paths("a", edges, step_free)
            assert {n: r.duration_sec for n, r in found.items()} == costs


# --- Windows --------------------------------------------------------------


def series(*parts):
    """('clear', 5), ('blocked', 3) -> one sample per minute."""
    flat = [status for status, count in parts for _ in range(count)]
    return to_segments((i, status, None) for i, status in enumerate(flat))


def test_windows_are_trimmed_at_both_ends():
    assert conservative_windows(series((BLOCKED, 10), (CLEAR, 21), (BLOCKED, 5))) == [(11, 29)]


def test_uncertain_minutes_split_conservative_windows():
    segments = series((CLEAR, 20), (UNCERTAIN, 5), (CLEAR, 20))
    assert conservative_windows(segments) == [(1, 18), (26, 43)]
    assert windows_where(segments, (CLEAR, UNCERTAIN)) == [(1, 43)]


def test_tiny_windows_vanish():
    assert conservative_windows(series((CLEAR, 3))) == []


def test_minutes_in_status_counts_whole_minutes():
    segments = series((BLOCKED, 10), (CLEAR, 11), (BLOCKED, 10))
    assert minutes_in_status(segments, CLEAR, 0, 30) == 10
    assert minutes_in_status(segments, CLEAR, 12, 15) == 3
    assert minutes_in_status(segments, CLEAR, 21, 30) == 0


def test_day_is_local_not_utc(site):
    """The sun is up at 09:00 in New Delhi, which is 03:30 UTC, and down at local midnight."""
    day = compute_day(site, date(2026, 12, 20))
    minutes = day["sun"]["minutes"]
    assert minutes == list(range(minutes[0], minutes[-1] + 1))
    assert 7 * 60 <= minutes[0] <= 7 * 60 + 20
    assert 17 * 60 + 15 <= minutes[-1] <= 17 * 60 + 40
    for segments in day["seats"].values():
        assert segments[0]["start"] == 0 and segments[-1]["end"] == 1439
        assert segments[0]["status"] == segments[-1]["status"] == NIGHT
        for before, after in zip(segments, segments[1:]):
            assert after["start"] == before["end"] + 1


def test_clock_change_days_are_refused(sites, site, base_request):
    london = {**site, "timezone": "Europe/London"}
    for day in ("2026-03-29", "2026-10-25"):
        with pytest.raises(ValidationError, match="clocks change"):
            make_plan({**base_request, "date": day}, {site["id"]: london}.get)
    assert make_plan({**base_request, "date": "2026-03-30"}, {site["id"]: london}.get)


# --- Ranking --------------------------------------------------------------


def tiny_site(*benches):
    return {
        "benches": [{"id": i, "graphNodeId": i} for i, _ in benches],
        "edges": [edge(f"to-{i}", "start", i, cost) for i, cost in benches],
    }


def ask(site, seats, **changes):
    request = {"startNode": "start", "earliest": 0, "latest": 100, "durationMin": 10, "stepFree": True}
    return recommend(site, seats, {**request, **changes})


def test_tie_breaks_in_order():
    sun = series((CLEAR, 100))
    longer = ask(tiny_site(("a", 50), ("b", 40)), {"a": sun, "b": sun})
    assert longer["recommendation"]["seatId"] == "b", "same arrival minute, shorter walk"
    short = series((CLEAR, 60), (BLOCKED, 40))
    window = ask(tiny_site(("a", 40), ("b", 40)), {"a": short, "b": sun})
    assert window["recommendation"]["seatId"] == "b", "same walk, longer window"
    same = ask(tiny_site(("b", 40), ("a", 40)), {"a": sun, "b": sun})
    assert same["recommendation"]["seatId"] == "a", "full tie, lowest id"


def test_stay_must_fit_before_the_window_and_the_deadline():
    # Samples 0-13 are clear, so the buffered window is minutes 1-12.
    seats = {"a": series((CLEAR, 14), (BLOCKED, 100))}
    site = tiny_site(("a", 60))
    plan = ask(site, seats)["recommendation"]
    assert (plan["departure"], plan["arrival"], plan["finish"]) == ("00:00", "00:01", "00:11")
    assert ask(site, seats, durationMin=11)["status"] == "plan_found"
    assert ask(site, seats, durationMin=12)["rejected"][0]["code"] == "WINDOW_TOO_SHORT"
    assert ask(site, seats, latest=11)["status"] == "plan_found"
    assert ask(site, seats, latest=10)["rejected"][0]["code"] == "NOT_ENOUGH_TIME"


def test_travel_rounds_up():
    plan = ask(tiny_site(("a", 61)), {"a": series((CLEAR, 100))})["recommendation"]
    assert plan["arrival"] == "00:02" and plan["route"]["travelMin"] == 2


def test_uncertain_only_seat_is_never_recommended():
    result = ask(tiny_site(("a", 60)), {"a": series((UNCERTAIN, 100))})
    assert result["status"] == "no_feasible_plan" and result["recommendation"] is None
    assert result["rejected"][0]["code"] == "UNCERTAIN_SUN"


# --- The whole engine on the demo site ------------------------------------


def test_saved_scenarios(scenarios, sites):
    untouched = copy.deepcopy(sites)
    for case in scenarios["scenarios"]:
        result = make_plan({**scenarios["baseRequest"], **case["changes"]}, sites.get)
        expect, plan = case["expect"], result["recommendation"]
        assert result["status"] == expect["status"], case["name"]
        if plan:
            assert plan["seatId"] == expect["seatId"], case["name"]
            assert plan["arrival"] == expect["arrival"], case["name"]
            assert plan["route"]["edges"] == expect["edges"], case["name"]
        else:
            assert len(result["rejected"]) == 6, case["name"]
    assert sites == untouched, "a scenario changed the shared site"


def test_every_seat_is_accounted_for_once(sites, base_request):
    result = make_plan(base_request, sites.get)
    ids = [result["recommendation"]["seatId"]]
    ids += [p["seatId"] for p in result["alternatives"]] + [r["seatId"] for r in result["rejected"]]
    assert sorted(ids) == sorted(b["id"] for b in sites["courtyard-01"]["benches"])


def test_plans_are_honoured_by_the_minute_series(sites, base_request):
    """Property check: every promised stay is clear at every sample, on many inputs."""
    checked = 0
    cache: dict = {}

    class Cache:
        get = staticmethod(cache.get)
        put = staticmethod(cache.__setitem__)

    for day, start, stay, step_free in itertools.product(
        ("2026-12-20", "2026-06-21"), ("06:30", "09:00", "12:10", "15:00"), (5, 30, 120), (True, False)
    ):
        ask_for = {
            **base_request, "date": day, "earliestDeparture": start, "latestFinish": "18:30",
            "durationMin": stay, "stepFree": step_free,
        }  # fmt: skip
        result = make_plan(ask_for, sites.get, Cache)
        segments = {s["seatId"]: s["segments"] for s in result["seats"]}
        edges = {e["id"]: e for e in sites["courtyard-01"]["edges"]}
        for plan in filter(None, [result["recommendation"], *result["alternatives"]]):
            a, b, leave = (
                int(plan[k][:2]) * 60 + int(plan[k][3:]) for k in ("arrival", "finish", "departure")
            )
            assert b - a == stay and plan["finish"] <= "18:30" and plan["departure"] >= start
            assert (a - leave) * 60 >= plan["route"]["durationSec"]
            covering = [s for s in segments[plan["seatId"]] if s["start"] <= b and s["end"] >= a]
            assert {s["status"] for s in covering} == {CLEAR}
            assert not step_free or all(edges[e]["stepFree"] is True for e in plan["route"]["edges"])
            checked += 1
    assert checked > 50


def test_baseline_uses_the_same_inputs(sites, base_request):
    baseline = make_plan(base_request, sites.get)["baseline"]
    assert baseline["seatId"] == "gate-bench"
    assert baseline["clearMin"] == 0 and baseline["satisfiesDuration"] is False


def test_same_input_gives_the_same_answer(sites, base_request):
    first, second = (make_plan(base_request, sites.get) for _ in range(2))
    first.pop("computeMs"), second.pop("computeMs")
    assert first == second


def test_cache_key_tracks_geometry_but_not_closures(site):
    day = date(2026, 12, 20)
    closed, taller = copy.deepcopy(site), copy.deepcopy(site)
    closed["edges"][0]["open"] = False
    taller["buildings"][0]["heightMax"] += 1
    assert cache_key(closed, day) == cache_key(site, day)
    assert geometry_hash(taller) != geometry_hash(site)
    assert cache_key(site, day) != cache_key(site, date(2026, 12, 21))


def test_saved_sample_response_is_current(sites, base_request):
    saved = json.loads((ROOT / "data/sample-plan-response.json").read_text("utf-8"))
    fresh = json.loads(json.dumps(make_plan(base_request, sites.get)))
    fresh["computeMs"] = saved["computeMs"]
    assert fresh == saved, "run: python scripts/make_fixtures.py sample"


# --- The demo model itself ------------------------------------------------


def test_demo_paths_are_physically_plausible(site):
    """No path crosses a building, and walking times match the stated 0.5 m/s pace."""
    nodes = {n["id"]: n for n in site["nodes"]}
    for e in site["edges"]:
        a, b = nodes[e["from"]], nodes[e["to"]]
        length = math.dist((a["x"], a["y"]), (b["x"], b["y"]))
        assert e["durationSec"] == pytest.approx(length / 0.5, abs=0.51), e["id"]
        for step in range(201):
            x = a["x"] + (b["x"] - a["x"]) * step / 200
            y = a["y"] + (b["y"] - a["y"]) * step / 200
            for box in site["buildings"]:
                inside = box["xMin"] <= x <= box["xMax"] and box["yMin"] <= y <= box["yMax"]
                assert not inside, (e["id"], box["id"])


def test_benches_sit_on_their_path_nodes(site):
    nodes = {n["id"]: (n["x"], n["y"]) for n in site["nodes"]}
    assert all(nodes[b["graphNodeId"]] == (b["x"], b["y"]) for b in site["benches"])


def test_demo_fixture_meets_the_brief(site):
    assert 3 <= len(site["buildings"]) <= 6 and 4 <= len(site["benches"]) <= 6
    assert {e["stepFree"] for e in site["edges"]} == {True, False, "unknown"}
    assert site["dataSource"] == "synthetic"
    assert validate_site(site) == site
