import base64
import copy
import json
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import handler
from planner.model import ValidationError, validate_site
from planner.store import MemoryCache, Store


def call(method, path, body=None, **event):
    if body is not None and not isinstance(body, str):
        body = json.dumps(body)
    response = handler.lambda_handler(
        {"rawPath": path, "requestContext": {"http": {"method": method}}, "body": body, **event}
    )
    return response["statusCode"], json.loads(response["body"])


@pytest.fixture(autouse=True)
def fresh_store(monkeypatch, sites):
    monkeypatch.setattr(handler, "_store", Store(sites))


def test_health_and_sites():
    assert call("GET", "/health") == (200, {"status": "ok", "engineVersion": "1.0.0"})
    status, body = call("GET", "/sites")
    assert status == 200 and [s["id"] for s in body["sites"]] == ["courtyard-01"]
    status, site = call("GET", "/sites/courtyard-01")
    assert status == 200
    assert site["dataSource"] == "synthetic" and site["assumptions"] and site["benches"]


def test_plan_then_replan_then_reset(base_request):
    status, first = call("POST", "/plan", base_request)
    assert status == 200 and first["cache"] == "miss"
    closed = {**base_request, "scenario": {"closedEdges": ["garden-ramp"]}}
    status, changed = call("POST", "/plan", closed)
    assert status == 200 and changed["scenarioApplied"] is True
    assert changed["cache"] == "hit", "a closure does not change sunlight"
    assert changed["recommendation"]["route"] != first["recommendation"]["route"]
    _, reset = call("POST", "/plan", base_request)
    assert reset["recommendation"] == first["recommendation"]
    assert reset["scenarioApplied"] is False


def test_height_change_gets_its_own_cache_entry(base_request):
    _, before = call("POST", "/plan", base_request)
    heights = [{"id": "east-wing", "heightMin": 20, "heightMax": 22}]
    _, after = call("POST", "/plan", {**base_request, "scenario": {"buildingHeights": heights}})
    assert after["cache"] == "miss" and after["geometryHash"] != before["geometryHash"]
    assert after["recommendation"]["window"]["start"] > before["recommendation"]["window"]["start"]


@pytest.mark.parametrize(
    ("change", "path"),
    [
        ({"date": "2026-02-30"}, "date"),
        ({"date": "20-12-2026"}, "date"),
        ({"date": "1890-01-01"}, "date"),
        ({"date": None}, "date"),
        ({"earliestDeparture": "24:00"}, "earliestDeparture"),
        ({"earliestDeparture": "9:00"}, "earliestDeparture"),
        ({"latestFinish": "09:00"}, "latestFinish"),
        ({"durationMin": 0}, "durationMin"),
        ({"durationMin": 30.5}, "durationMin"),
        ({"durationMin": True}, "durationMin"),
        ({"durationMin": "30"}, "durationMin"),
        ({"durationMin": 10**30}, "durationMin"),
        ({"stepFree": "yes"}, "stepFree"),
        ({"startNode": "nowhere"}, "startNode"),
        ({"startNode": ["entry"]}, "startNode"),
        ({"siteId": "../etc"}, "siteId"),
        ({"surprise": 1}, "body"),
        ({"scenario": []}, "scenario"),
        ({"scenario": {"closedEdges": ["nope"]}}, "scenario.closedEdges[0]"),
        ({"scenario": {"closedEdges": [{}]}}, "scenario.closedEdges[0]"),
        ({"scenario": {"closedEdges": "garden-ramp"}}, "scenario.closedEdges"),
        ({"scenario": {"buildingHeights": [{"id": "nope", "heightMin": 1, "heightMax": 2}]}}, "scenario.buildingHeights[0].id"),
        ({"scenario": {"buildingHeights": [{"id": "library", "heightMin": 3, "heightMax": 2}]}}, "scenario.buildingHeights[0].heightMin"),
        ({"scenario": {"buildingHeights": [{"id": "library", "heightMin": 1, "heightMax": 9999}]}}, "scenario.buildingHeights[0].heightMax"),
    ],
)  # fmt: skip
def test_bad_inputs_get_a_clear_400(base_request, change, path):
    status, body = call("POST", "/plan", {**base_request, **change})
    assert status == 400 and body["error"]["code"] == "INVALID_REQUEST"
    assert path in [f["path"] for f in body["error"]["fields"]]


@pytest.mark.parametrize("missing", ["siteId", "date", "startNode", "earliestDeparture", "latestFinish", "durationMin", "stepFree"])  # fmt: skip
def test_missing_fields_get_a_400(base_request, missing):
    del base_request[missing]
    status, body = call("POST", "/plan", base_request)
    assert status == 400 and [f["path"] for f in body["error"]["fields"]] == [missing]


@pytest.mark.parametrize("body", ["", "{", "[" * 10000, "\ud800"])
def test_unreadable_bodies(body):
    assert call("POST", "/plan", body)[0] == 400


@pytest.mark.parametrize("body", ["null", "[]", '"x"', "NaN"])
def test_json_that_is_not_an_object(body):
    status, result = call("POST", "/plan", body)
    assert status == 400 and result["error"]["code"] == "INVALID_REQUEST"


def test_base64_bodies_and_size_limit(base_request):
    encoded = base64.b64encode(json.dumps(base_request).encode()).decode()
    assert call("POST", "/plan", encoded, isBase64Encoded=True)[0] == 200
    assert call("POST", "/plan", "%%%", isBase64Encoded=True)[0] == 400
    assert call("POST", "/plan", " " * 17000)[0] == 413
    assert call("POST", "/plan", " " * 99999)[0] == 413


def test_unknown_addresses_and_methods(base_request):
    assert call("GET", "/nope")[0] == 404
    assert call("GET", "/sites/nope")[0] == 404
    assert call("GET", "/plan")[0] == 405
    assert call("POST", "/plan", {**base_request, "siteId": "nope"})[0] == 404


def test_client_values_are_not_echoed(base_request):
    _, body = call("POST", "/plan", {**base_request, "siteId": "<secret>", "token-abc": 1})
    assert "secret" not in json.dumps(body) and "token-abc" not in json.dumps(body)


def test_unexpected_failures_stay_private(monkeypatch, base_request):
    def explode(*_):
        raise RuntimeError("internal detail")

    monkeypatch.setattr(handler, "make_plan", explode)
    status, body = call("POST", "/plan", base_request)
    assert status == 500 and "internal detail" not in json.dumps(body)


def test_request_log_is_structured_and_holds_no_inputs(capsys, base_request):
    call("POST", "/plan", base_request)
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert line["Route"] == "plan" and line["ServerErrors"] == 0 and line["cache"] == "miss"
    assert line["_aws"]["CloudWatchMetrics"][0]["Namespace"] == "SunPocket"
    assert "entry" not in json.dumps(line)


# --- Site validation ------------------------------------------------------


def broken(site, edit):
    changed = copy.deepcopy(site)
    edit(changed)
    return changed


@pytest.mark.parametrize(
    "edit",
    [
        lambda s: s.update(timezone="Mars/Base"),
        lambda s: s.update(latitude=91),
        lambda s: s.update(latitude=float("nan")),
        lambda s: s.update(dataSource="guess"),
        lambda s: s.update(buildings=s["buildings"] * 10),
        lambda s: s.update(benches=[]),
        lambda s: s.update(nodes="x"),
        lambda s: s["buildings"][0].update(xMin=99),
        lambda s: s["buildings"][0].update(heightMin=99),
        lambda s: s["buildings"][1].update(id=s["buildings"][0]["id"]),
        lambda s: s["benches"][0].update(graphNodeId="nope"),
        lambda s: s["benches"][0].update(x=20, y=-8),
        lambda s: s["edges"][0].update(stepFree="maybe"),
        lambda s: s["edges"][0].update(to="nope"),
        lambda s: s["edges"][0].update(durationSec=0),
        lambda s: s["edges"][0].pop("open"),
    ],
)
def test_broken_site_models_are_refused(site, edit):
    with pytest.raises(ValidationError):
        validate_site(broken(site, edit))


# --- Storage --------------------------------------------------------------


class FakeTable:
    def __init__(self):
        self.items = {}

    def get_item(self, Key):
        item = self.items.get((Key["pk"], Key["sk"]))
        return {"Item": item} if item else {}

    def put_item(self, Item):
        self.items[Item["pk"], Item["sk"]] = Item

    def query(self, **_):
        return {"Items": [v for (pk, _), v in self.items.items() if pk == "SITE"]}


class BrokenTable:
    def __getattr__(self, _):
        raise ConnectionError("table is down")


def test_cache_is_shared_through_the_table(monkeypatch, sites, base_request):
    table = FakeTable()
    monkeypatch.setattr(handler, "_store", Store(sites, table))
    assert call("POST", "/plan", base_request)[1]["cache"] == "miss"
    monkeypatch.setattr(handler, "_store", Store(sites, table))  # A cold instance.
    assert call("POST", "/plan", base_request)[1]["cache"] == "hit"
    for item in table.items.values():
        item["expiresAt"] = int(time.time()) - 1
    monkeypatch.setattr(handler, "_store", Store(sites, table))
    assert call("POST", "/plan", base_request)[1]["cache"] == "miss", "expired rows are ignored"


def test_stored_site_wins_and_bad_rows_fall_back(sites, site):
    table = FakeTable()
    newer = {**site, "modelVersion": "2.0.0"}
    table.put_item(Item={"pk": "SITE", "sk": site["id"], "body": json.dumps(newer)})
    store = Store(sites, table)
    assert store.get_site(site["id"])["modelVersion"] == "2.0.0"
    assert [s["modelVersion"] for s in store.list_sites()] == ["2.0.0"]
    table.put_item(Item={"pk": "SITE", "sk": site["id"], "body": "{}"})
    assert store.get_site(site["id"]) == site
    assert store.list_sites() == [site]


def test_plans_survive_a_table_outage(monkeypatch, sites, base_request):
    monkeypatch.setattr(handler, "_store", Store(sites, BrokenTable()))
    assert call("POST", "/plan", base_request)[0] == 200
    assert call("GET", "/sites")[0] == 200


def test_memory_cache_is_bounded():
    cache = MemoryCache(2)
    for key in "abc":
        cache.put(key, {"k": key})
    assert cache.get("a") is None and cache.get("c") == {"k": "c"}


# --- The local development server ----------------------------------------


def test_local_server_round_trip(base_request):
    from local_server import Handler

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        request = urllib.request.Request(f"{url}/plan", json.dumps(base_request).encode())
        with urllib.request.urlopen(request, timeout=10) as response:
            assert json.load(response)["recommendation"]["seatId"] == "neem-bench"
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(f"{url}/nope", timeout=10)
        assert error.value.code == 404
    finally:
        server.shutdown()
        server.server_close()
