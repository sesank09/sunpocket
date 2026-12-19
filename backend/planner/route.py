"""Dijkstra over the path graph, with step-free and closure filters."""

from __future__ import annotations

import heapq
from collections.abc import Iterable, Mapping
from typing import NamedTuple


class Route(NamedTuple):
    duration_sec: float
    nodes: tuple[str, ...]
    edges: tuple[str, ...]


def edge_allowed(edge: Mapping, step_free: bool) -> bool:
    """Closed edges never qualify; unknown access is rejected when step-free is needed."""
    return edge["open"] is True and (not step_free or edge["stepFree"] is True)


def shortest_paths(start: str, edges: Iterable[Mapping], step_free: bool) -> dict[str, Route]:
    """Shortest eligible route from ``start`` to every reachable node.

    Equal durations resolve by node sequence then edge sequence, so the result
    never depends on input order.
    """
    graph: dict[str, list[tuple[str, float, str]]] = {}
    for edge in edges:
        if not edge_allowed(edge, step_free):
            continue
        a, b, cost = edge["from"], edge["to"], edge["durationSec"]
        graph.setdefault(a, []).append((b, cost, edge["id"]))
        if edge.get("bidirectional", True):
            graph.setdefault(b, []).append((a, cost, edge["id"]))

    settled: dict[str, Route] = {}
    queue = [Route(0, (start,), ())]
    while queue:
        route = heapq.heappop(queue)
        node = route.nodes[-1]
        if node in settled:
            continue
        settled[node] = route
        for neighbour, cost, edge_id in graph.get(node, ()):
            if neighbour not in settled:
                heapq.heappush(
                    queue,
                    Route(
                        route.duration_sec + cost,
                        route.nodes + (neighbour,),
                        route.edges + (edge_id,),
                    ),
                )
    return settled
