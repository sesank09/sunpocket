(function(){let e=null;async function t(e){let[{loadPyodide:t},n]=await Promise.all([import(
/* @vite-ignore */
`${e}pyodide.mjs`),fetch(`${e}planner.zip`).then(e=>{if(!e.ok)throw Error(`planner.zip: ${e.status}`);return e.arrayBuffer()})]),r=await t({indexURL:e,stdout:()=>{}});return r.unpackArchive(n,`zip`,{extractDir:`/app`}),r.runPython(`
import json, os, sys
sys.path.insert(0, "/app/backend")
os.environ["SUNPOCKET_DATA_DIR"] = "/app/data"
from handler import lambda_handler

def call(method, path, body):
    event = {"rawPath": path, "requestContext": {"http": {"method": method}}, "body": body}
    result = lambda_handler(event)
    return json.dumps([result["statusCode"], result["body"]])
call
`)}self.onmessage=async({data:n})=>{let r;try{e??=t(n.files);let[i,a]=JSON.parse((await e)(n.method,n.path,n.body));r={id:n.id,status:i,body:a}}catch(e){console.error(e),r={id:n.id,failed:!0}}self.postMessage(r)}})();