import type { FormEvent } from "react";
import type { FieldProblem } from "../api/client";
import type { PlanRequest, Site } from "../api/types";

interface Props {
  site: Site;
  sites: { id: string; name: string }[];
  draft: PlanRequest;
  changed: boolean;
  problems: FieldProblem[];
  onChange: (next: PlanRequest) => void;
  onSubmit: () => void;
}

export function TripForm({ site, sites, draft, changed, problems, onChange, onSubmit }: Props) {
  const set = <K extends keyof PlanRequest>(key: K, value: PlanRequest[K]) =>
    onChange({ ...draft, [key]: value });
  const benchNodes = new Set(site.benches.map((b) => b.graphNodeId));
  const submit = (event: FormEvent) => {
    event.preventDefault();
    onSubmit();
  };
  const problem = (key: keyof PlanRequest) => {
    const found = problems.find((p) => p.path === key);
    return found ? (
      <span className="field-problem" id={`${key}-problem`}>
        This {found.message}.
      </span>
    ) : null;
  };
  const link = (key: keyof PlanRequest) =>
    problems.some((p) => p.path === key)
      ? { "aria-invalid": true, "aria-describedby": `${key}-problem` }
      : {};

  return (
    <form className="trip" onSubmit={submit}>
      <h2>Your visit</h2>
      <label>
        Courtyard
        <select value={draft.siteId} onChange={(e) => set("siteId", e.target.value)} {...link("siteId")}>
          {sites.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
        {problem("siteId")}
      </label>
      <label>
        Date
        <input
          type="date"
          required
          min="2000-01-01"
          max="2099-12-31"
          value={draft.date}
          onChange={(e) => set("date", e.target.value)}
          {...link("date")}
        />
        {problem("date")}
      </label>
      <label>
        Starting from
        <select
          value={draft.startNode}
          onChange={(e) => set("startNode", e.target.value)}
          {...link("startNode")}
        >
          {site.nodes
            .filter((n) => !benchNodes.has(n.id))
            .map((n) => (
              <option key={n.id} value={n.id}>
                {n.name}
              </option>
            ))}
        </select>
        {problem("startNode")}
      </label>
      <div className="pair">
        <label>
          Leave after
          <input
            type="time"
            required
            value={draft.earliestDeparture}
            onChange={(e) => set("earliestDeparture", e.target.value)}
            {...link("earliestDeparture")}
          />
          {problem("earliestDeparture")}
        </label>
        <label>
          Finish by
          <input
            type="time"
            required
            value={draft.latestFinish}
            onChange={(e) => set("latestFinish", e.target.value)}
            {...link("latestFinish")}
          />
          {problem("latestFinish")}
        </label>
      </div>
      <label>
        Minutes in the sun
        <input
          type="number"
          required
          min={5}
          max={240}
          step={1}
          inputMode="numeric"
          value={Number.isNaN(draft.durationMin) ? "" : draft.durationMin}
          onChange={(e) => set("durationMin", e.target.valueAsNumber)}
          {...link("durationMin")}
        />
        {problem("durationMin")}
      </label>
      <label className="check">
        <input type="checkbox" checked={draft.stepFree} onChange={(e) => set("stepFree", e.target.checked)} />
        Avoid steps
      </label>
      <button type="submit" className="primary">
        Find a seat
      </button>
      <p className="form-note" role="status">
        {changed ? "Your changes are not in the plan yet." : ""}
      </p>
    </form>
  );
}
