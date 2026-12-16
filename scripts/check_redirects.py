"""Fail when a page that was ever published has neither a file nor a redirect.

Every .mdx or .md file deleted or renamed in git history must still resolve: either the
file exists again, or docs.json has a redirect whose source is its URL. Every redirect
must also point to a page that exists. Needs full git history (fetch-depth: 0 in CI).
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {"README.md", "LICENSE.md", "AGENTS.md"}


def route(path: str) -> str:
    stem = path.rsplit(".", 1)[0]
    if stem == "index":
        return "/"
    if stem.endswith("/index"):
        stem = stem[: -len("/index")]
    return "/" + stem


def git_paths(*args: str) -> set[str]:
    out = subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout
    return {line for line in out.splitlines() if line.endswith((".mdx", ".md")) and line not in SKIP}


def main() -> int:
    present = git_paths("ls-files")
    deleted = git_paths("log", "--no-renames", "--diff-filter=D", "--name-only", "--format=")
    live_routes = {route(p) for p in present}
    redirects = json.loads((ROOT / "docs.json").read_text()).get("redirects", [])
    sources = {r["source"].rstrip("/") or "/" for r in redirects}

    errors = []
    for path in sorted(deleted - present):
        url = route(path)
        # Mintlify sends the site root to the first page in the navigation.
        if url == "/" or url in live_routes or url in sources:
            continue
        errors.append(f"{url} was removed ({path}) and has no redirect in docs.json")

    for r in redirects:
        destination = r["destination"].split("#", 1)[0].rstrip("/") or "/"
        if destination.startswith("http") or destination == "/":
            continue
        if destination not in live_routes:
            errors.append(f"redirect {r['source']} points to {r['destination']}, which isn't a page")

    for error in errors:
        print(error)
    if errors:
        print(f"\n{len(errors)} problem(s). Add a redirect to docs.json for each removed page.")
        return 1
    print(f"OK: {len(deleted - present)} removed pages all redirect, {len(redirects)} redirects all resolve.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
