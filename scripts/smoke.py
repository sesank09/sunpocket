"""Check a running API end to end and measure latency. Standard library only.

  python scripts/smoke.py http://127.0.0.1:8787 --samples 100

Every request is sequential, so the latency is what one guest would see. Uncached
requests each use a different building height, so the shadows are really computed.
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = json.loads((ROOT / "data/scenario-fixtures.json").read_text("utf-8"))
BASE = FIXTURES["baseRequest"]


def send(url: str, body=None) -> tuple[int, dict]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data, {"content-type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def check(label: str, passed: bool) -> None:
    if not passed:
        raise SystemExit(f"FAIL  {label}")
    print(f"ok    {label}")


def latency(api: str, samples: int, cached: bool) -> dict:
    if cached:
        send(f"{api}/plan", BASE)  # The uncached run may have pushed this entry out.
    times = []
    for i in range(samples):
        body = dict(BASE)
        if not cached:
            # A new height every time, and every run, misses the cache.
            height = round(9 + (time.time_ns() % 10**9) / 10**9 + i * 1e-6, 9)
            change = {"id": "library", "heightMin": height, "heightMax": height + 1}
            body["scenario"] = {"buildingHeights": [change]}
        began = time.perf_counter()
        status, result = send(f"{api}/plan", body)
        times.append((time.perf_counter() - began) * 1000)
        expected = "hit" if cached else "miss"
        if status != 200 or result["cache"] != expected:
            raise SystemExit(f"FAIL  latency sample {i}: {status} {result.get('cache')}")
    cuts = statistics.quantiles(times, n=100, method="inclusive")
    return {"samples": samples, "p50Ms": round(cuts[49], 1), "p95Ms": round(cuts[94], 1)}


def commit() -> str:
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()

    head = git("rev-parse", "--short", "HEAD")
    if not head or head == "HEAD":
        return "uncommitted"
    return f"{head} with local changes" if git("status", "--porcelain") else head


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("api")
    parser.add_argument("--samples", type=int, default=0, help="latency samples, at least 20")
    parser.add_argument("--out", type=Path, help="write the evidence as JSON")
    args = parser.parse_args()
    api = args.api.rstrip("/")

    status, health = send(f"{api}/health")
    check("GET /health", status == 200 and health["status"] == "ok")
    status, sites = send(f"{api}/sites")
    check("GET /sites", status == 200 and BASE["siteId"] in [s["id"] for s in sites["sites"]])
    check("GET /sites/{id}", send(f"{api}/sites/{BASE['siteId']}")[0] == 200)
    outcomes = []
    for case in FIXTURES["scenarios"]:
        status, result = send(f"{api}/plan", {**BASE, **case["changes"]})
        plan, expect = result.get("recommendation"), case["expect"]
        passed = status == 200 and result["status"] == expect["status"]
        if passed and plan:
            passed = (plan["seatId"], plan["arrival"], plan["route"]["edges"]) == (
                expect["seatId"],
                expect["arrival"],
                expect["edges"],
            )
        check(f"plan: {case['name']}", passed)
        outcomes.append({"name": case["name"], "status": result["status"], "recommendation": plan})
    check("bad input gives 400", send(f"{api}/plan", {**BASE, "durationMin": -1})[0] == 400)
    check("unknown address gives 404", send(f"{api}/nope")[0] == 404)

    evidence = {
        "recordedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "target": "local development server" if "127.0.0.1" in api or "localhost" in api else api,
        "commit": commit(),
        "engineVersion": health["engineVersion"],
        "client": f"Python {platform.python_version()} on {platform.system()} {platform.machine()}",
        "baseRequest": BASE,
        "scenarios": outcomes,
    }
    if args.samples:
        samples = max(20, args.samples)
        evidence["latency"] = {
            "uncached": latency(api, samples, cached=False),
            "cached": latency(api, samples, cached=True),
        }
        print(json.dumps(evidence["latency"], indent=2))
    if args.out:
        args.out.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
