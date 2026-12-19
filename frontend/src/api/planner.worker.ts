/** Runs the Lambda handler (backend/handler.py) in the visitor's browser, off the page's thread. */
import type { PyodideInterface } from "pyodide";

export interface Call {
  id: number;
  files: string;
  method: string;
  path: string;
  body: string;
}
export type Reply = { id: number; status: number; body: string } | { id: number; failed: true };

const START = `
import json, os, sys
sys.path.insert(0, "/app/backend")
os.environ["SUNPOCKET_DATA_DIR"] = "/app/data"
from handler import lambda_handler

def call(method, path, body):
    event = {"rawPath": path, "requestContext": {"http": {"method": method}}, "body": body}
    result = lambda_handler(event)
    return json.dumps([result["statusCode"], result["body"]])
call
`;

type Handler = (method: string, path: string, body: string) => string;
let handler: Promise<Handler> | null = null;

async function start(files: string): Promise<Handler> {
  const [{ loadPyodide }, archive] = await Promise.all([
    import(/* @vite-ignore */ `${files}pyodide.mjs`),
    fetch(`${files}planner.zip`).then((r) => {
      if (!r.ok) throw new Error(`planner.zip: ${r.status}`);
      return r.arrayBuffer();
    }),
  ]);
  const python: PyodideInterface = await loadPyodide({ indexURL: files, stdout: () => {} });
  python.unpackArchive(archive, "zip", { extractDir: "/app" });
  return python.runPython(START) as Handler;
}

self.onmessage = async ({ data }: MessageEvent<Call>) => {
  let reply: Reply;
  try {
    handler ??= start(data.files);
    const [status, body] = JSON.parse((await handler)(data.method, data.path, data.body));
    reply = { id: data.id, status, body };
  } catch (error) {
    console.error(error);
    reply = { id: data.id, failed: true };
  }
  self.postMessage(reply);
};
