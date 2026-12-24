#!/usr/bin/env python3
"""Decide whether a completed main `tests.yml` run qualifies a release tag.

    python scripts/ci/release_gate.py JOBS.json

JOBS.json is the GitHub API response for the run's jobs
(`repos/{repo}/actions/runs/{id}/jobs`). Every job must have succeeded or been skipped, except
macOS jobs: GitHub's hosted macOS runners are sometimes unavailable ("The job was not acquired by
Runner of type hosted"), so a macOS job's result is recorded but never blocks the release. Prints
one line per macOS job that did not succeed, for the build provenance, and exits 1 when any other
job did not pass.
"""

import json
import re
import sys

OPTIONAL = re.compile(r"\bmac ?os\b", re.IGNORECASE)
PASSING = {"success", "skipped"}


def verdict(jobs: list[dict]) -> tuple[list[str], list[str]]:
    """Return (blocking, optional_not_passed) job descriptions."""
    blocking, optional = [], []
    for job in jobs:
        name, status, conclusion = job.get("name", ""), job.get("status"), job.get("conclusion")
        if status == "completed" and conclusion in PASSING:
            continue
        line = f"{name}: {conclusion or status}"
        (optional if OPTIONAL.search(name) else blocking).append(line)
    return blocking, optional


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as fh:
        jobs = json.load(fh).get("jobs", [])
    if not jobs:
        print("release gate: the tests run has no jobs", file=sys.stderr)
        return 1
    blocking, optional = verdict(jobs)
    for line in optional:
        print(f"optional (not required): {line}")
    if blocking:
        for line in blocking:
            print(f"release gate: required job did not pass: {line}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
