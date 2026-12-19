import { Suspense, lazy, useMemo, useState } from "react";
import type { Scenario, Site } from "../api/types";
import { Answer } from "../components/Answer";
import { Baseline } from "../components/Baseline";
import { Challenge } from "../components/Challenge";
import { DayChart } from "../components/DayChart";
import { compass, sunAt } from "../lib/sun";
import { dayAxis, toClock } from "../lib/time";
import { PlanView } from "../scene/PlanView";
import { SceneBoundary } from "../scene/SceneBoundary";
import type { Planned } from "./Planner";

const CourtyardScene = lazy(() => import("../scene/CourtyardScene"));

interface Props {
  site: Site;
  result: Planned;
  /** The latest edits, which can be a moment ahead of the plan on screen. */
  scenario: Scenario;
  busy: boolean;
  minute: number;
  onMinute: (minute: number) => void;
  onScenario: (scenario: Scenario) => void;
}

function withScenario(site: Site, scenario: Scenario): Site {
  return {
    ...site,
    edges: site.edges.map((e) => (scenario.closedEdges.includes(e.id) ? { ...e, open: false } : e)),
    buildings: site.buildings.map((b) => ({
      ...b,
      ...scenario.buildingHeights.find((h) => h.id === b.id),
    })),
  };
}

export function Results({ site, result, scenario, busy, minute, onMinute, onScenario }: Props) {
  const [view, setView] = useState<"plan" | "3d">("plan");
  const [showShadows, setShowShadows] = useState(true);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const { plan, request } = result;

  // Draw the courtyard this plan was made for, not edits still being worked out.
  const drawnSite = useMemo(() => withScenario(site, result.scenario), [site, result.scenario]);
  const axis = dayAxis(plan.sun, request);
  const now = Math.min(Math.max(minute, axis.start), axis.end, 1439);
  const sun = sunAt(plan.sun, now, site.northOrientationDeg);
  const shown = plan.alternatives.find((p) => p.seatId === selectedId) ?? plan.recommendation;
  const scene = {
    site: drawnSite,
    plan,
    minute: now,
    sun,
    route: shown?.route ?? null,
    chosenSeatId: shown?.seatId ?? null,
    showShadows,
  };
  const overhead = <PlanView {...scene} />;

  return (
    <>
      <div role="status">
        <Answer site={site} plan={plan} request={request} />
        <p className="busy-note">{busy ? "Updating the plan…" : ""}</p>
      </div>

      <section className="scene" aria-label="Courtyard">
        <div className="scene-bar">
          <p>
            {site.dataSource === "synthetic" && <strong>Invented courtyard, not a real place. </strong>}
            {sun
              ? `At ${toClock(now)} the sun is ${Math.round(sun.elevation)}° high in the ${compass(sun.azimuth)}.`
              : `At ${toClock(now)} the sun is down.`}
          </p>
          <div className="scene-controls">
            <label className="check">
              <input type="checkbox" checked={showShadows} onChange={(e) => setShowShadows(e.target.checked)} />
              Shadows
            </label>
            <div className="switch" role="group" aria-label="View">
              <button type="button" aria-pressed={view === "plan"} onClick={() => setView("plan")}>
                Plan
              </button>
              <button type="button" aria-pressed={view === "3d"} onClick={() => setView("3d")}>
                3D
              </button>
            </div>
          </div>
        </div>
        <div className="scene-frame">
          {view === "3d" ? (
            <SceneBoundary fallback={overhead}>
              <Suspense fallback={<p className="loading">Loading the 3D view…</p>}>
                <div className="scene-3d">
                  <CourtyardScene {...scene} />
                </div>
              </Suspense>
            </SceneBoundary>
          ) : (
            overhead
          )}
        </div>
        <p className="scene-note">
          {view === "3d"
            ? "Drag to turn the view. Solid buildings show the lowest height estimate and outlines the tallest. Grey ground depends on the exact height."
            : "Shadows are drawn at seat height. Striped ground depends on the exact building height."}{" "}
          Dashed paths have steps or unknown access.
        </p>
      </section>

      <DayChart
        site={site}
        plan={plan}
        request={request}
        axis={axis}
        minute={now}
        selectedId={shown?.seatId ?? null}
        onMinute={onMinute}
        onSelect={setSelectedId}
      />
      <Baseline site={site} plan={plan} request={request} />
      <Challenge
        site={site}
        scenario={scenario}
        plan={plan}
        busy={busy}
        route={shown?.route ?? null}
        onChange={onScenario}
      />

      <section className="limits">
        <h2>What this plan assumes</h2>
        <ul>
          {site.assumptions.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
        <p className="versions">
          Site model {plan.modelVersion}, engine {plan.engineVersion}, times in {site.timezone}. Planned in{" "}
          {plan.computeMs} ms{plan.cache === "hit" ? " using saved shadows" : ""}.
        </p>
      </section>
    </>
  );
}
