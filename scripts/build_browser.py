"""Build a website that needs no server: the same Python planner runs in the visitor's browser.

  python scripts/build_browser.py            build into frontend/dist-browser
  python scripts/build_browser.py --publish  also push that folder to the gh-pages branch

Run "npm ci" in frontend first. The planner code is copied as it is, not rewritten. Python itself
comes from Pyodide. This is not the AWS deployment; scripts/deploy.py does that.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import tzdata

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
OUT = FRONTEND / "dist-browser"
PYODIDE = FRONTEND / "node_modules" / "pyodide"
RUNTIME = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")


def build() -> None:
    npm = shutil.which("npm") or sys.exit("Install Node 22 or later first.")
    subprocess.run(
        [npm, "run", "build", "--", "--base", "./", "--outDir", OUT.name, "--emptyOutDir"],
        cwd=FRONTEND,
        env={**os.environ, "VITE_PLANNER": "browser"},
        check=True,
    )
    target = OUT / "py"
    target.mkdir()
    for name in RUNTIME:
        shutil.copy(PYODIDE / name, target / name)
    zones = Path(tzdata.__file__).parent
    sources = {ROOT / "backend/handler.py": "backend/handler.py"}
    sources |= {p: f"backend/planner/{p.name}" for p in (ROOT / "backend/planner").glob("*.py")}
    sources |= {ROOT / "data/demo-courtyard.json": "data/demo-courtyard.json"}
    sources |= {
        p: f"backend/tzdata/{p.relative_to(zones).as_posix()}"
        for p in zones.rglob("*")
        if p.is_file() and p.suffix != ".pyc"
    }
    with zipfile.ZipFile(target / "planner.zip", "w", zipfile.ZIP_DEFLATED) as bundle:
        for source, name in sorted(sources.items(), key=lambda item: item[1]):
            bundle.write(source, name)
    (OUT / ".nojekyll").touch()  # GitHub Pages should serve the files as they are.
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"Built {OUT} ({size / 1e6:.1f} MB)")


def publish(message: str | None) -> None:
    """Add the folder as a new commit on gh-pages without touching this checkout."""

    def git(*args: str, **env: str) -> str:
        done = subprocess.run(
            ["git", "-c", "core.autocrlf=false", *args],
            cwd=ROOT,
            env={**os.environ, **env},
            capture_output=True,
            text=True,
        )
        if done.returncode:
            sys.exit(f"git {args[0]} failed.\n{done.stderr.strip()}")
        return done.stdout.strip()

    if git("status", "--porcelain"):
        sys.exit("Commit your changes first, so the published site matches a commit.")
    parent = []
    if git("ls-remote", "--heads", "origin", "gh-pages"):
        git("fetch", "origin", "gh-pages")
        parent = ["-p", git("rev-parse", "FETCH_HEAD")]
    with tempfile.TemporaryDirectory() as folder:
        index = {"GIT_INDEX_FILE": str(Path(folder) / "index")}
        git("--work-tree", str(OUT), "add", "--all", "--force", str(OUT), **index)
        tree = git("write-tree", **index)
    text = message or f"Publish the website from {git('rev-parse', '--short', 'HEAD')}"
    commit = git("commit-tree", tree, *parent, "-m", text)
    git("push", "origin", f"{commit}:refs/heads/gh-pages")
    print(f"Published {commit[:7]} to gh-pages")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--message", help="commit message for gh-pages")
    args = parser.parse_args()
    build()
    if args.publish:
        publish(args.message)
