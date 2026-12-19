"""Deploy the API and the website to your AWS account, then test them live.

  python scripts/deploy.py
  python scripts/deploy.py --budget-email you@example.com

Needs Python 3.14, Node 22 or later, the AWS CLI and the SAM CLI, and an AWS sign-in
("aws login"). It is safe to run again: it updates what is already there. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "frontend" / "dist"
NAME = "sunpocket"
BRANCH = "main"


def run(*command: str, cwd: Path = ROOT, env: dict | None = None) -> None:
    """Run a command with its output shown, and stop the deployment if it fails."""
    print(f"\n> {' '.join(command)}", flush=True)
    program = shutil.which(command[0])
    done = subprocess.run([program, *command[1:]], cwd=cwd, env={**os.environ, **(env or {})})
    if done.returncode:
        sys.exit(f"\nStopped: {command[0]} failed. Fix the error above and run this again.")


def aws(*command: str) -> dict:
    done = subprocess.run(
        [shutil.which("aws"), *command, "--output", "json"], capture_output=True, text=True, cwd=ROOT
    )
    if done.returncode:
        sys.exit(f"\nStopped: aws {command[0]} {command[1]} failed.\n{done.stderr.strip()}")
    return json.loads(done.stdout or "{}")


def check_tools() -> None:
    missing = [tool for tool in ("aws", "sam", "node", "npm") if not shutil.which(tool)]
    if missing:
        sys.exit(f"Install these first, then open a new terminal: {', '.join(missing)}")
    if sys.version_info[:2] != (3, 14):
        sys.exit("Run this with Python 3.14, the version the Lambda function uses.")


def share_sign_in() -> None:
    """Pass the CLI's temporary sign-in to SAM, which may not read "aws login" itself."""
    done = subprocess.run(
        [shutil.which("aws"), "configure", "export-credentials"], capture_output=True, text=True
    )
    if done.returncode:
        sys.exit('You are not signed in to AWS. Run "aws login" first.')
    keys = json.loads(done.stdout)
    os.environ["AWS_ACCESS_KEY_ID"] = keys["AccessKeyId"]
    os.environ["AWS_SECRET_ACCESS_KEY"] = keys["SecretAccessKey"]
    if keys.get("SessionToken"):
        os.environ["AWS_SESSION_TOKEN"] = keys["SessionToken"]


def website_app() -> tuple[str, str]:
    """Find or create the Amplify app. Its address is needed before the API is deployed."""
    found = [app for app in aws("amplify", "list-apps")["apps"] if app["name"] == NAME]
    app = found[0] if found else aws("amplify", "create-app", "--name", NAME)["app"]
    app_id = app["appId"]
    branches = aws("amplify", "list-branches", "--app-id", app_id)["branches"]
    if BRANCH not in [b["branchName"] for b in branches]:
        aws("amplify", "create-branch", "--app-id", app_id, "--branch-name", BRANCH)
    return app_id, f"https://{BRANCH}.{app['defaultDomain']}"


def deploy_api(origin: str, region: str, budget_email: str | None) -> str:
    run("sam", "build", "--template", "infra/template.yaml")
    settings = [f"AllowedOrigin={origin}"]
    if budget_email:
        settings.append(f"BudgetEmail={budget_email}")
    run(
        "sam", "deploy", "--stack-name", NAME, "--region", region, "--resolve-s3",
        "--capabilities", "CAPABILITY_IAM", "--no-confirm-changeset",
        "--no-fail-on-empty-changeset", "--parameter-overrides", *settings,
    )  # fmt: skip
    stack = aws("cloudformation", "describe-stacks", "--stack-name", NAME)["Stacks"][0]
    return {o["OutputKey"]: o["OutputValue"] for o in stack["Outputs"]}["ApiUrl"]


def deploy_website(app_id: str, api: str) -> None:
    run("npm", "ci", cwd=ROOT / "frontend")
    run("npm", "run", "build", cwd=ROOT / "frontend", env={"VITE_API_BASE": api})
    with tempfile.TemporaryDirectory() as folder:
        archive = Path(folder) / "site.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
            for file in sorted(p for p in DIST.rglob("*") if p.is_file()):
                bundle.write(file, file.relative_to(DIST).as_posix())
        payload = archive.read_bytes()
    target = ("--app-id", app_id, "--branch-name", BRANCH)
    job = aws("amplify", "create-deployment", *target)
    upload = urllib.request.Request(
        job["zipUploadUrl"], payload, {"content-type": "application/zip"}, method="PUT"
    )
    with urllib.request.urlopen(upload, timeout=120):
        pass
    aws("amplify", "start-deployment", *target, "--job-id", job["jobId"])
    for _ in range(60):
        status = aws("amplify", "get-job", *target, "--job-id", job["jobId"])["job"]["summary"]["status"]
        if status == "SUCCEED":
            return
        if status in ("FAILED", "CANCELLED"):
            sys.exit(f"\nStopped: Amplify reported {status}.")
        time.sleep(5)
    sys.exit("\nStopped: Amplify is still working after 5 minutes. Check it in the console.")


def check_live(origin: str, api: str) -> None:
    """The page loads, and a browser on that page would be allowed to call the API."""
    for _ in range(12):
        try:
            with urllib.request.urlopen(origin, timeout=15) as page:
                if b"SunPocket" in page.read():
                    break
        except urllib.error.URLError:
            pass
        time.sleep(5)
    else:
        sys.exit(f"\nStopped: {origin} is not showing SunPocket yet. Try it in a browser.")
    preflight = urllib.request.Request(
        f"{api}/plan",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
        method="OPTIONS",
    )
    with urllib.request.urlopen(preflight, timeout=15) as answer:
        if answer.headers.get("access-control-allow-origin") != origin:
            sys.exit("\nStopped: the API does not allow the website's address (CORS).")
    print("\nok    website loads\nok    website may call the API")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--region", default="ap-south-1")
    parser.add_argument("--budget-email", help="warn this address as spending nears 5 USD a month")
    parser.add_argument("--yes", action="store_true", help="do not ask before deploying")
    args = parser.parse_args()

    check_tools()
    os.environ["AWS_REGION"] = os.environ["AWS_DEFAULT_REGION"] = args.region
    os.environ["AWS_PAGER"] = ""
    share_sign_in()
    account = aws("sts", "get-caller-identity")["Account"]
    print(f"This creates billable resources in AWS account {account}, region {args.region}.")
    if not args.yes and input("Deploy SunPocket there? Type yes: ").strip().lower() != "yes":
        sys.exit("Nothing was deployed.")

    app_id, origin = website_app()
    api = deploy_api(origin, args.region, args.budget_email)
    deploy_website(app_id, api)
    check_live(origin, api)
    evidence = ROOT / "docs" / "evidence" / "aws-api.json"
    run(sys.executable, "scripts/smoke.py", api, "--samples", "100", "--out", str(evidence))
    print(f"\nSunPocket is live.\n  Website: {origin}\n  API:     {api}")


if __name__ == "__main__":
    main()
