import type { PlanRequest, PlanResponse, Scenario, Site } from "./types";

const BASE = (import.meta.env.VITE_API_BASE || "/api").replace(/\/+$/, "");
/** True in the build made by scripts/build_browser.py, which has no server. */
export const IN_BROWSER = import.meta.env.VITE_PLANNER === "browser";
// The in-browser planner downloads Python before its first answer.
const TIMEOUT_MS = IN_BROWSER ? 90_000 : 12_000;

const request = async (path: string, init: RequestInit): Promise<Response> =>
  IN_BROWSER ? (await import("./inBrowser")).callInBrowser(path, init) : fetch(BASE + path, init);

export interface FieldProblem {
  path: string;
  message: string;
}

export class ApiError extends Error {
  readonly fields: FieldProblem[];

  constructor(message: string, fields: FieldProblem[] = []) {
    super(message);
    this.fields = fields;
  }
}

async function send<T>(path: string, signal: AbortSignal, body?: unknown): Promise<T> {
  const timeout = AbortSignal.timeout(TIMEOUT_MS);
  let response: Response;
  let data: unknown;
  try {
    response = await request(path, {
      signal: AbortSignal.any([signal, timeout]),
      ...(body === undefined
        ? {}
        : {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify(body),
          }),
    });
    data = await response.json();
  } catch (error) {
    if (signal.aborted) throw error;
    throw new ApiError(
      timeout.aborted
        ? "The planner took too long to answer. Try again."
        : "The planner could not be reached. Check your connection, then try again.",
    );
  }
  if (!response.ok) {
    const problem = (data as { error?: { message?: string; fields?: FieldProblem[] } } | null)?.error;
    throw new ApiError(problem?.message ?? "The planner could not answer. Try again.", problem?.fields);
  }
  return data as T;
}

export const getSite = (id: string, signal: AbortSignal) =>
  send<Site>(`/sites/${encodeURIComponent(id)}`, signal);

export const listSites = (signal: AbortSignal) =>
  send<{ sites: { id: string; name: string }[] }>("/sites", signal).then((r) => r.sites);

export const getPlan = (request: PlanRequest, scenario: Scenario, signal: AbortSignal) =>
  send<PlanResponse>("/plan", signal, { ...request, scenario });
