import type { PlanRequest, PlanResponse, Site } from "../api/types";

interface Props {
  site: Site;
  plan: PlanResponse;
  request: PlanRequest;
}

export function Answer({ site, plan, request }: Props) {
  const best = plan.recommendation;
  if (!best) {
    return (
      <div className="answer">
        <h2>No seat fits this visit.</h2>
        <p>
          No seat gives {request.durationMin} minutes of clear sun between {request.earliestDeparture} and{" "}
          {request.latestFinish}
          {request.stepFree ? " on a step-free route" : ""}. Each seat’s reason is listed below.
        </p>
      </div>
    );
  }
  const seat = site.benches.find((b) => b.id === best.seatId)?.name ?? best.seatId;
  const places = best.route.nodes
    .slice(1, -1)
    .map((id) => site.nodes.find((n) => n.id === id)?.name)
    .filter(Boolean)
    .join(", ");
  return (
    <div className="answer">
      <h2>
        Leave at <b>{best.departure}</b>. Sit at the <b>{seat}</b> until <b>{best.finish}</b>.
      </h2>
      <p>
        You arrive at {best.arrival} after a {best.route.travelMin}-minute walk
        {places ? ` (${places})` : ""} and have {best.stayMin} minutes in the sun.
      </p>
      <ul>
        {best.reasons.map((reason) => (
          <li key={reason}>{reason}</li>
        ))}
      </ul>
    </div>
  );
}
