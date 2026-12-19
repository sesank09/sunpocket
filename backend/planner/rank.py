"""Turn routes and windows into one recommendation, or an explained refusal."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import NamedTuple

from .geometry import CLEAR, UNCERTAIN
from .route import Route, shortest_paths
from .windows import conservative_windows, minutes_in_status, windows_where


class Candidate(NamedTuple):
    """Field order is the ranking: arrival, shorter route, longer window, then seat id."""

    arrival: int
    route_sec: float
    negative_window: int
    seat_id: str
    window: tuple[int, int]


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def travel_minutes(route: Route) -> int:
    """Whole minutes, rounded up so an arrival is never promised too early."""
    return math.ceil(route.duration_sec / 60)


def _candidates(
    seat_id: str, route: Route, windows: Sequence[tuple[int, int]], request: Mapping
) -> list[Candidate]:
    ready = request["earliest"] + travel_minutes(route)
    found = []
    for window in windows:
        arrival = max(ready, window[0])
        if arrival + request["durationMin"] <= min(window[1], request["latest"]):
            found.append(Candidate(arrival, route.duration_sec, window[0] - window[1], seat_id, window))
    return found


def _describe(candidate: Candidate, route: Route, request: Mapping) -> dict:
    return {
        "seatId": candidate.seat_id,
        "departure": hhmm(candidate.arrival - travel_minutes(route)),
        "arrival": hhmm(candidate.arrival),
        "finish": hhmm(candidate.arrival + request["durationMin"]),
        "stayMin": request["durationMin"],
        "window": {
            "start": hhmm(candidate.window[0]),
            "end": hhmm(candidate.window[1]),
            "minutes": -candidate.negative_window,
        },
        "route": describe_route(route),
    }


def describe_route(route: Route) -> dict:
    return {
        "durationSec": route.duration_sec,
        "travelMin": travel_minutes(route),
        "nodes": list(route.nodes),
        "edges": list(route.edges),
    }


def _reject(
    seat_id: str,
    route: Route | None,
    segments: Sequence[Mapping],
    request: Mapping,
    any_open_route: bool,
) -> dict:
    def because(code: str, message: str) -> dict:
        return {"seatId": seat_id, "code": code, "message": message}

    if route is None:
        if any_open_route:
            return because(
                "NO_STEP_FREE_ROUTE",
                "Every open route to this seat has steps or a path whose access is unknown.",
            )
        return because("ROUTE_UNAVAILABLE", "No open route reaches this seat.")

    ready = request["earliest"] + travel_minutes(route)
    wanted = request["durationMin"]
    if ready + wanted > request["latest"]:
        return because(
            "NOT_ENOUGH_TIME",
            f"After the walk, a {wanted}-minute stay would run past {hhmm(request['latest'])}.",
        )
    if _candidates(seat_id, route, windows_where(segments, (CLEAR, UNCERTAIN)), request):
        return because(
            "UNCERTAIN_SUN",
            "It could be sunny for long enough, but that depends on a building height that is not known exactly.",
        )
    usable = max(
        (min(end, request["latest"]) - max(start, ready) for start, end in conservative_windows(segments)),
        default=0,
    )
    if usable > 0:
        return because(
            "WINDOW_TOO_SHORT",
            f"The longest clear spell in your time is {usable} min; you asked for {wanted}.",
        )
    return because("NO_SUN_IN_TIME", "This seat has no clear sun during your available time.")


def _baseline(
    routes: Mapping[str, Route],
    benches: Sequence[Mapping],
    seats: Mapping[str, list],
    request: Mapping,
) -> dict | None:
    """What happens if you just walk to the nearest reachable seat and sit down."""
    reachable = [
        (routes[b["graphNodeId"]].duration_sec, b["id"], routes[b["graphNodeId"]])
        for b in benches
        if b["graphNodeId"] in routes
    ]
    if not reachable:
        return None
    _, seat_id, route = min(reachable)
    arrival = request["earliest"] + travel_minutes(route)
    finish = min(arrival + request["durationMin"], request["latest"])
    clear = minutes_in_status(seats[seat_id], CLEAR, arrival, finish)
    return {
        "seatId": seat_id,
        "arrival": hhmm(arrival),
        "finish": hhmm(max(arrival, finish)),
        "clearMin": clear,
        "uncertainMin": minutes_in_status(seats[seat_id], UNCERTAIN, arrival, finish),
        "satisfiesDuration": clear >= request["durationMin"],
        "route": describe_route(route),
    }


def recommend(site: Mapping, seats: Mapping[str, list], request: Mapping) -> dict:
    """Rank every seat. ``request`` holds minutes for ``earliest`` and ``latest``."""
    routes = shortest_paths(request["startNode"], site["edges"], request["stepFree"])
    any_routes = shortest_paths(request["startNode"], site["edges"], False) if request["stepFree"] else routes

    feasible: list[Candidate] = []
    rejected = []
    for bench in site["benches"]:
        node, seat_id = bench["graphNodeId"], bench["id"]
        route = routes.get(node)
        found = _candidates(seat_id, route, conservative_windows(seats[seat_id]), request) if route else []
        if found:
            feasible.append(min(found))
        else:
            rejected.append(_reject(seat_id, route, seats[seat_id], request, node in any_routes))

    node_of = {b["id"]: b["graphNodeId"] for b in site["benches"]}
    plans = [_describe(c, routes[node_of[c.seat_id]], request) for c in sorted(feasible)]
    baseline = _baseline(routes, site["benches"], seats, request)
    return {
        "status": "plan_found" if plans else "no_feasible_plan",
        "recommendation": {**plans[0], "reasons": _reasons(plans, request)} if plans else None,
        "alternatives": plans[1:],
        "rejected": sorted(rejected, key=lambda r: r["seatId"]),
        "baseline": baseline,
    }


def _reasons(plans: Sequence[Mapping], request: Mapping) -> list[str]:
    best = plans[0]
    window = best["window"]
    reasons = [
        f"Clear sun from {window['start']} to {window['end']}, even if every building is at its tallest estimate.",
        "Every path on the route is recorded as step-free."
        if request["stepFree"]
        else "Shortest open route; it may include steps.",
    ]
    if len(plans) == 1:
        reasons.append("It is the only seat that fits your time, route and length of stay.")
    elif best["arrival"] < plans[1]["arrival"]:
        reasons.append("You can be in the sun here earlier than at any other seat that fits.")
    elif best["route"]["durationSec"] < plans[1]["route"]["durationSec"]:
        reasons.append("Another seat is sunny just as early, but this walk is shorter.")
    elif window["minutes"] > plans[1]["window"]["minutes"]:
        reasons.append("It ties on arrival and walk, and wins on the length of its clear spell.")
    else:
        reasons.append("It ties with another seat on every measure; the first seat id is used.")
    return reasons
