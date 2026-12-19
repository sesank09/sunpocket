import type { PlanRequest, PlanResponse, Site } from "../api/types";

interface Props {
  site: Site;
  plan: PlanResponse;
  request: PlanRequest;
}

/** The same request, answered by simply walking to the nearest seat. */
export function Baseline({ site, plan, request }: Props) {
  const near = plan.baseline;
  const best = plan.recommendation;
  const name = (id: string) => site.benches.find((b) => b.id === id)?.name ?? id;
  return (
    <section className="baseline">
      <h2>Compared with the nearest seat</h2>
      {near ? (
        <table>
          <thead>
            <tr>
              <td />
              <th scope="col">Nearest seat</th>
              <th scope="col">SunPocket</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Seat</th>
              <td>{name(near.seatId)}</td>
              <td>{best ? name(best.seatId) : "None"}</td>
            </tr>
            <tr>
              <th scope="row">Stay</th>
              <td>
                {near.arrival} to {near.finish}
              </td>
              <td>{best ? `${best.arrival} to ${best.finish}` : "None"}</td>
            </tr>
            <tr className="figure">
              <th scope="row">Clear sun</th>
              <td>{near.clearMin} min</td>
              <td>{best ? `${best.stayMin} min` : "None"}</td>
            </tr>
            <tr>
              <th scope="row">Gives the {request.durationMin} min you asked for</th>
              <td>{near.satisfiesDuration ? "Yes" : "No"}</td>
              <td>{best ? "Yes" : "No"}</td>
            </tr>
          </tbody>
        </table>
      ) : (
        <p>No seat can be reached from this starting point, so there is nothing to compare.</p>
      )}
    </section>
  );
}
