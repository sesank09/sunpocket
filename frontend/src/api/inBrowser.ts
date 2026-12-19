import type { Call, Reply } from "./planner.worker";

/** Built by scripts/build_browser.py, next to index.html. */
const FILES = new URL("py/", document.baseURI).href;

const waiting = new Map<number, { resolve: (r: Response) => void; reject: (e: Error) => void }>();
let worker: Worker | null = null;
let nextId = 0;

/** Drops the worker, so that "Try again" starts Python afresh. */
function giveUp(): void {
  worker?.terminate();
  worker = null;
  const pending = [...waiting.values()];
  waiting.clear();
  for (const { reject } of pending) reject(new Error("The in-browser planner stopped."));
}

function running(): Worker {
  if (worker) return worker;
  worker = new Worker(new URL("./planner.worker.ts", import.meta.url), { type: "module" });
  worker.onerror = giveUp;
  worker.onmessage = ({ data }: MessageEvent<Reply>) => {
    if ("failed" in data) return giveUp();
    waiting.get(data.id)?.resolve(new Response(data.body, { status: data.status }));
    waiting.delete(data.id);
  };
  return worker;
}

/** Same shape as fetch, but answered by the Python planner inside this browser. */
export function callInBrowser(path: string, init: RequestInit): Promise<Response> {
  return new Promise((resolve, reject) => {
    const id = nextId++;
    const signal = init.signal;
    signal?.addEventListener("abort", () => {
      waiting.delete(id);
      reject(signal.reason);
    });
    waiting.set(id, { resolve, reject });
    const call: Call = { id, files: FILES, method: init.method ?? "GET", path, body: String(init.body ?? "") };
    running().postMessage(call);
  });
}
