"""AWS Lambda entry point for the API Gateway HTTP API (payload format 2.0)."""

from __future__ import annotations

import base64
import json
import logging
import time

from planner import ENGINE_VERSION
from planner.engine import make_plan
from planner.model import ValidationError
from planner.store import Store

log = logging.getLogger("sunpocket")
log.setLevel(logging.INFO)

MAX_BODY_BYTES = 16 * 1024
_store: Store | None = None


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def get_store() -> Store:
    """Created on first use and kept for the life of the instance."""
    global _store
    if _store is None:
        _store = Store.from_environment()
    return _store


def _read_body(event: dict):
    body = event.get("body") or ""
    if len(body) > MAX_BODY_BYTES * 2:
        raise ApiError(413, "BODY_TOO_LARGE", "The request is too large.")
    try:
        encoded = event.get("isBase64Encoded")
        raw = base64.b64decode(body, validate=True) if encoded else body.encode()
        if len(raw) > MAX_BODY_BYTES:
            raise ApiError(413, "BODY_TOO_LARGE", "The request is too large.")
        return json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):  # Covers base64, Unicode and JSON errors.
        raise ApiError(400, "INVALID_JSON", "The request body must be valid JSON.") from None


def _require(method: str, expected: str) -> None:
    if method != expected:
        raise ApiError(405, "METHOD_NOT_ALLOWED", f"Use {expected} here.")


def _site_or_404(value: dict | None) -> dict:
    if value is None:
        raise ApiError(404, "SITE_NOT_FOUND", "That site does not exist.")
    return value


def _route(method: str, path: str, event: dict) -> dict:
    parts = [p for p in path.split("/") if p]
    if parts == ["health"]:
        _require(method, "GET")
        return {"status": "ok", "engineVersion": ENGINE_VERSION}
    if parts == ["sites"]:
        _require(method, "GET")
        keys = ("id", "name", "timezone", "modelVersion", "dataSource")
        return {"sites": [{k: site[k] for k in keys} for site in get_store().list_sites()]}
    if len(parts) == 2 and parts[0] == "sites":
        _require(method, "GET")
        return {**_site_or_404(get_store().get_site(parts[1])), "engineVersion": ENGINE_VERSION}
    if parts == ["plan"]:
        _require(method, "POST")
        store = get_store()
        return _site_or_404(make_plan(_read_body(event), store.get_site, store))
    raise ApiError(404, "NOT_FOUND", "There is nothing at this address.")


def _log_request(route: str, status: int, elapsed_ms: float, result: dict) -> None:
    """One structured line that is also a CloudWatch Embedded Metric Format record."""
    metrics = [
        {"Name": "DurationMs", "Unit": "Milliseconds"},
        {"Name": "ClientErrors", "Unit": "Count"},
        {"Name": "ServerErrors", "Unit": "Count"},
    ]
    line = {
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [{"Namespace": "SunPocket", "Dimensions": [["Route"]], "Metrics": metrics}],
        },
        "Route": route,
        "DurationMs": round(elapsed_ms, 2),
        "ClientErrors": int(400 <= status < 500),
        "ServerErrors": int(status >= 500),
        "status": status,
        "engineVersion": ENGINE_VERSION,
    }
    if "cache" in result:
        line.update(planStatus=result["status"], cache=result["cache"])
    print(json.dumps(line), flush=True)


def _error(code: str, message: str, fields: list | None = None) -> dict:
    return {"error": {"code": code, "message": message, "fields": (fields or [])[:20]}}


def lambda_handler(event: dict, _context=None) -> dict:
    began = time.perf_counter()
    http = event.get("requestContext", {}).get("http", {})
    method, path = http.get("method", "GET"), event.get("rawPath", "/")
    try:
        status, result = 200, _route(method, path, event)
    except ValidationError as error:
        status = 400
        result = _error("INVALID_REQUEST", "Some inputs are not valid.", error.problems)
    except ApiError as error:
        status, result = error.status, _error(error.code, error.message)
    except Exception:
        log.exception("unhandled_error")
        status, result = 500, _error("INTERNAL", "The planner failed. Try again.")
    first = path.strip("/").split("/")[0]
    route = first if first in ("health", "sites", "plan") else "other"
    _log_request(route, status, (time.perf_counter() - began) * 1000, result)
    return {
        "statusCode": status,
        "headers": {
            "content-type": "application/json; charset=utf-8",
            "cache-control": "no-store",
        },
        "body": json.dumps(result, allow_nan=False),
    }
