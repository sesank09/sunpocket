import { useEffect, useRef, useState } from "react";
import { ApiError, getPlan, getSite, IN_BROWSER, listSites, type FieldProblem } from "../api/client";
import type { PlanRequest, PlanResponse, Scenario, Site } from "../api/types";
import { TripForm } from "../components/TripForm";
import { toMinutes } from "../lib/time";
import { Results } from "./Results";

const GUEST_VISIT: PlanRequest = {
  siteId: "courtyard-01",
  date: "2026-12-20",
  startNode: "entry",
  earliestDeparture: "09:00",
  latestFinish: "11:00",
  durationMin: 30,
  stepFree: true,
};
const NO_CHANGES: Scenario = { closedEdges: [], buildingHeights: [] };
/** Skips most steps of a slider drag but still feels immediate. */
const SETTLE_MS = 150;

interface Question {
  request: PlanRequest;
  scenario: Scenario;
}
export interface Planned extends Question {
  plan: PlanResponse;
}
interface Failure {
  message: string;
  fields: FieldProblem[];
}

const sameVisit = (a: PlanRequest, b: PlanRequest) =>
  (Object.keys(a) as (keyof PlanRequest)[]).every((key) => a[key] === b[key]);

const describe = (error: unknown): Failure =>
  error instanceof ApiError
    ? { message: error.message, fields: error.fields }
    : { message: "Something went wrong. Try again.", fields: [] };

export function Planner() {
  const [sites, setSites] = useState<{ id: string; name: string }[]>([]);
  const [site, setSite] = useState<Site | null>(null);
  const [siteFailure, setSiteFailure] = useState<Failure | null>(null);
  const [draft, setDraft] = useState(GUEST_VISIT);
  const [question, setQuestion] = useState<Question>({ request: GUEST_VISIT, scenario: NO_CHANGES });
  const [result, setResult] = useState<Planned | null>(null);
  const [planFailure, setPlanFailure] = useState<Failure | null>(null);
  const [busy, setBusy] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [minute, setMinute] = useState(toMinutes(GUEST_VISIT.earliestDeparture));
  const [resets, setResets] = useState(0);
  const lastRequest = useRef<PlanRequest | null>(null);

  const siteId = question.request.siteId;
  useEffect(() => {
    const control = new AbortController();
    Promise.all([getSite(siteId, control.signal), listSites(control.signal)])
      .then(([nextSite, nextSites]) => {
        setSite(nextSite);
        setSites(nextSites);
        setSiteFailure(null);
      })
      .catch((error: unknown) => {
        if (!control.signal.aborted) setSiteFailure(describe(error));
      });
    return () => control.abort();
  }, [siteId, attempt]);

  useEffect(() => {
    const control = new AbortController();
    setBusy(true);
    const timer = setTimeout(() => {
      getPlan(question.request, question.scenario, control.signal)
        .then((plan) => {
          // A new visit moves the clock to the arrival; changing the courtyard leaves it alone.
          if (lastRequest.current !== question.request) {
            lastRequest.current = question.request;
            setMinute(toMinutes(plan.recommendation?.arrival ?? question.request.earliestDeparture));
          }
          setResult({ ...question, plan });
          setPlanFailure(null);
          setBusy(false);
        })
        .catch((error: unknown) => {
          if (control.signal.aborted) return;
          setPlanFailure(describe(error));
          setBusy(false);
        });
    }, SETTLE_MS);
    return () => {
      clearTimeout(timer);
      control.abort();
    };
  }, [question, attempt]);

  const reset = () => {
    setDraft(GUEST_VISIT);
    // A new object, so the clock returns to the arrival even if nothing else changed.
    setQuestion({ request: { ...GUEST_VISIT }, scenario: NO_CHANGES });
    setResets((n) => n + 1);
  };

  const failure = siteFailure ?? planFailure;
  return (
    <>
      <header className="top">
        <div>
          <h1>SunPocket</h1>
          <p>Find the sun before it moves.</p>
        </div>
        <button type="button" onClick={reset}>
          Reset demo
        </button>
      </header>
      <main>
        {failure && (
          <div className="failure" role="alert">
            <p>
              {failure.message}
              {result ? " The plan below is from your last successful request." : ""}
            </p>
            {failure.fields.length === 0 && (
              <button type="button" onClick={() => setAttempt((n) => n + 1)}>
                Try again
              </button>
            )}
          </div>
        )}
        {!site && !failure && (
          <p className="loading">
            {IN_BROWSER
              ? "Starting the planner in your browser. The first visit downloads a few megabytes…"
              : "Loading the courtyard…"}
          </p>
        )}
        {site && (
          <div className="layout">
            <TripForm
              site={site}
              sites={sites}
              draft={draft}
              changed={!sameVisit(draft, question.request)}
              problems={planFailure?.fields ?? []}
              onChange={setDraft}
              onSubmit={() => setQuestion({ ...question, request: { ...draft } })}
            />
            <div className="result" aria-busy={busy}>
              {result ? (
                <Results
                  key={resets}
                  site={site}
                  result={result}
                  scenario={question.scenario}
                  busy={busy}
                  minute={minute}
                  onMinute={setMinute}
                  onScenario={(scenario) => setQuestion({ ...question, scenario })}
                />
              ) : (
                !failure && <p className="loading">Working out the sun for every seat…</p>
              )}
            </div>
          </div>
        )}
      </main>
      {IN_BROWSER && (
        <footer>
          <p>This copy has no server. The Python planner is running inside your browser.</p>
        </footer>
      )}
    </>
  );
}
