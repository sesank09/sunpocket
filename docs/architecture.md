# Architecture

```
Browser (React, SVG plan, optional three.js view)      Amplify Hosting
   |  GET /sites/{id}, POST /plan
   v
API Gateway HTTP API                                   CORS, throttling
   v
Lambda: handler.py -> planner/                         validation, sun, shadows, routes, ranking
   |            \
   v             v
DynamoDB       CloudWatch
site models,   one JSON line per request, metrics, alarms
day cache
```

| Service | Its job here |
| --- | --- |
| Amplify Hosting | Serves the built frontend |
| API Gateway | Routes four endpoints, allows one browser origin, throttles |
| Lambda | Runs the whole planner. No state between requests except a warm cache |
| DynamoDB | Stores site models and one computed day per site, date and geometry, for 7 days |
| CloudWatch | Logs, duration and error metrics, two alarms |

The [GitHub Pages site](https://sesank09.github.io/sunpocket/) replaces everything below the browser
with a web worker. The worker calls the same `handler.py` through Pyodide, with the bundled site model and
an in-memory cache. `scripts/build_browser.py` builds it.

## How a plan is made

1. `model.py` validates the request and the site. It applies any scenario to a copy.
2. `solar.py` finds the sun's position for each minute of the local day (NOAA equations).
3. `geometry.py` casts a ray from each seat towards the sun and tests it against every building twice:
   at its lowest and tallest plausible height. Blocked at the lowest is shade, clear at the tallest is
   sun, anything else is uncertain.
4. `windows.py` joins clear minutes into windows and trims one minute from each end.
5. `route.py` runs Dijkstra over open paths. With "avoid steps" on, only paths recorded as step-free
   qualify; unknown access does not.
6. `rank.py` keeps each seat's earliest stay that fits, then sorts by arrival, walking time, length of
   the clear window, and seat id. Every other seat gets a reason.

The same input always gives the same plan. No AI model is involved in a decision.

## API

| Route | Returns |
| --- | --- |
| `GET /health` | Status and engine version |
| `GET /sites` | Available site models |
| `GET /sites/{id}` | Geometry, paths, seats, assumptions and data source |
| `POST /plan` | Recommendation or `no_feasible_plan`, alternatives, rejections, nearest-seat baseline, and the sun and shade of every seat for the day |

```json
{
  "siteId": "courtyard-01", "date": "2026-12-20", "startNode": "entry",
  "earliestDeparture": "09:00", "latestFinish": "11:00", "durationMin": 30, "stepFree": true,
  "scenario": {
    "closedEdges": ["garden-ramp"],
    "buildingHeights": [{ "id": "east-wing", "heightMin": 20, "heightMax": 22 }]
  }
}
```

`scenario` is optional and affects only that request. Errors look like
`{"error": {"code", "message", "fields": [{"path", "message"}]}}` with status 400, 404, 405, 413 or 500.

## Decisions worth knowing

- **One source for site data.** `data/` is packaged as a Lambda layer, so there is no second copy.
- **Cache key** is site, date, timezone, sampling interval, engine version and a hash of the geometry.
  Closures and preferences are not in it, because they do not move shadows.
- **The cache can fail.** Any DynamoDB error is logged and the plan is computed from the bundled model.
- **Shadows on screen are calculated separately** from the planner's ray test, using the planner's sun
  positions. A frontend test checks that both agree for every seat and daylight minute.
- **Clock-change days are refused.** A 23 or 25 hour day would make "minutes since midnight" ambiguous.
  This does not affect India.
