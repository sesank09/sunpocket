# SunPocket

**Find the sun before it moves.**

**Try it: https://sesank09.github.io/sunpocket/**

SunPocket plans a short outdoor visit on a cold day. Given a courtyard, a starting point, the time you
have and whether you need to avoid steps, it tells you which seat will be in the sun, when to leave and
how to get there. If no seat fits, it says so and gives the reason for each one.

A weather app cannot tell you that a building will shade the bench by the time you arrive, or that the
path to it has steps.

> The demo courtyard is invented. Step-free status comes from the site data and must be checked in
> person. SunPocket does not predict cloud, warmth or comfort, and is not medical advice.

## Run it

You need Python 3.13 or later and Node 22 or later. No AWS account is needed.

```
python -m pip install -r requirements-dev.txt
python backend/local_server.py
```

In a second terminal:

```
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173.

`local_server.py` runs the same handler that Lambda runs, behind a small local web server. It is a
stand-in for API Gateway, not AWS.

## How it works

For every minute of the day, the planner finds the sun's position and checks whether any building
stands between the sun and each seat. Building heights are ranges, so each check runs twice: at the
lowest and the tallest estimate. Minutes that depend on the exact height are marked uncertain and never
recommended. It then finds the shortest allowed route to each seat and picks the seat where you can be
in the sun soonest, for as long as you asked.

The result is deterministic, and no AI model takes part in it. See
[docs/architecture.md](docs/architecture.md) for the steps, the API and the design decisions.

## AWS

API Gateway and Lambda run the planner, DynamoDB holds site models and cached shadows, CloudWatch
records logs, metrics and alarms, and Amplify hosts the frontend. Everything except Amplify is in
[infra/template.yaml](infra/template.yaml). Steps are in [infra/deployment.md](infra/deployment.md).

**Status: not deployed to AWS yet.** The template builds and passes its checks, and one command,
`python scripts/deploy.py`, deploys it.

## The live site

https://sesank09.github.io/sunpocket/ is on GitHub Pages and has no server. It runs the same handler and
planner code as Lambda, unchanged, inside the visitor's browser using Pyodide (Python compiled to
WebAssembly). It does not use AWS. The first visit downloads about 7 MB.

To update it, run `python scripts/build_browser.py --publish` after committing.

## Tests

```
python -m pytest
python scripts/smoke.py http://127.0.0.1:8787
cd frontend && npm test && npm run build
```

Results and how they were measured are in [docs/validation.md](docs/validation.md). What the project
can and cannot claim is in [docs/claims.md](docs/claims.md).

## Limits

- Buildings are plain boxes. Trees, terrain, people and cloud are not modelled.
- Only building heights are treated as uncertain, not their outlines.
- Sunlight is sampled once a minute, so windows are approximate.
- Days when the clocks change are not supported. India has none.
- There is one site, and it has not been compared with a real place.

## Layout

```
backend/    planner/ (sun, geometry, windows, routes, ranking), Lambda handler, local server, tests
frontend/   React app: api/, components/, scene/, views/
data/       the courtyard, test scenarios, a saved response
infra/      SAM template and deployment steps
docs/       architecture, claims, validation, demo script, contributions
scripts/    AWS deployment, no-server build, smoke test, fixtures, table seeding, sun position error
```

## Team

B. Thambi Aashish (lead) and Sesank Reddy Yennam, for WeMakeDevs Winter Hacks 2026.

## AI use

The team wrote the project blueprint. Claude Code, an AI coding tool, wrote the first version of the code,
tests and documents from it. See [docs/contribution-log.md](docs/contribution-log.md) for the details and
the libraries used. The planner itself uses no AI.

MIT License.
