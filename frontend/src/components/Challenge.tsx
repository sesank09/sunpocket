import type { PathEdge, PlanResponse, Route, Scenario, Site } from "../api/types";

interface Props {
  /** The unchanged model: sliders start from it and "no change" is measured against it. */
  site: Site;
  scenario: Scenario;
  plan: PlanResponse;
  busy: boolean;
  route: Route | null;
  onChange: (next: Scenario) => void;
}

const TALLEST_SLIDER_M = 40;

const accessNote = (edge: PathEdge): string =>
  edge.stepFree === true ? "" : edge.stepFree === "unknown" ? "access unknown" : "has steps";

export function Challenge({ site, scenario, plan, busy, route, onChange }: Props) {
  const best = plan.recommendation;
  const bestName = site.benches.find((b) => b.id === best?.seatId)?.name;
  const changed = scenario.closedEdges.length + scenario.buildingHeights.length > 0;
  const toggle = (id: string) =>
    onChange({
      ...scenario,
      closedEdges: scenario.closedEdges.includes(id)
        ? scenario.closedEdges.filter((e) => e !== id)
        : [...scenario.closedEdges, id],
    });
  const setHeight = (id: string, lowest: number) => {
    const original = site.buildings.find((b) => b.id === id)!;
    const others = scenario.buildingHeights.filter((h) => h.id !== id);
    const heightMax = lowest + original.heightMax - original.heightMin;
    onChange({
      ...scenario,
      buildingHeights:
        lowest === original.heightMin ? others : [...others, { id, heightMin: lowest, heightMax }],
    });
  };

  return (
    <section className="challenge">
      <div className="challenge-head">
        <h2>Change the courtyard</h2>
        {changed && (
          <button type="button" onClick={() => onChange({ closedEdges: [], buildingHeights: [] })}>
            Undo changes
          </button>
        )}
      </div>
      <p>Close a path or change a building and the plan updates. Only you see these changes.</p>
      <p className="plan-now">
        {busy
          ? "Updating the plan…"
          : best
            ? `Plan now: leave at ${best.departure}, ${bestName} from ${best.arrival} to ${best.finish}, ${best.route.travelMin} min walk.`
            : "Plan now: no seat fits this visit."}
      </p>
      <div className="challenge-grid">
        <fieldset>
          <legend>Closed paths</legend>
          <ul className="paths">
            {site.edges.map((e) => {
              const onRoute = route?.edges.includes(e.id) ? "on your route" : "";
              const notes = [onRoute, accessNote(e)].filter(Boolean).join(", ");
              return (
                <li key={e.id}>
                  <label className="check">
                    <input
                      type="checkbox"
                      checked={scenario.closedEdges.includes(e.id)}
                      onChange={() => toggle(e.id)}
                    />
                    <span>
                      {e.name} {notes && <small className={onRoute && "on-route"}>{notes}</small>}
                    </span>
                  </label>
                </li>
              );
            })}
          </ul>
        </fieldset>
        <fieldset>
          <legend>Building heights</legend>
          {site.buildings.map((b) => {
            const now = scenario.buildingHeights.find((h) => h.id === b.id) ?? b;
            const range = `${now.heightMin} to ${now.heightMax} m`;
            return (
              <label key={b.id} className="height">
                <span>
                  {b.name} <output>{range}</output>
                </span>
                <input
                  type="range"
                  min={1}
                  max={TALLEST_SLIDER_M}
                  step={0.5}
                  value={now.heightMin}
                  aria-valuetext={range}
                  onChange={(e) => setHeight(b.id, Number(e.target.value))}
                />
              </label>
            );
          })}
        </fieldset>
      </div>
    </section>
  );
}
