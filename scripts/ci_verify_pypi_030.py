"""Verify the frozen PyPI artifacts and the required tagged-source CI evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

REPOSITORY = "emptiesvoid-cloud/QF_solver"
SOURCE = "bb0c93f0f8ba02aa2c92a756b57afb13b644912f"
PACKAGES = {
    "qf_solver-0.3.0-py3-none-any.whl": (2218976, "bb8252db17b391ab690f6eacf19fd9a34b9ef1991ae63f755a47955048a9407f"),
    "qf_solver-0.3.0.tar.gz": (1777124, "df9d678d0cf6a3b8df8ae1c95d7bde067ef472c4fd3c31d856db728e6bf1d45d"),
}
REQUIRED_STEPS = {
    "Full engineering campaign": {"Full MITC4 benchmarks", "Engineering profile"},
    "Documentation evidence / ubuntu-latest": {
        "Controlled meshed benchmarks", "Regenerate controlled documentation evidence", "Documentation Markdown and PDF checks"
    },
    "WP14 recovered evidence / targeted checks": {"Run the nine previously failing evidence checks"},
}


def verify_engineering(run_id: int, run: dict, job_listing: dict) -> None:
    if (
        run_id <= 0 or run.get("id") != run_id or run.get("head_sha") != SOURCE
        or run.get("head_branch") != "main" or run.get("path", "").split("@", 1)[0] != ".github/workflows/quality.yml"
        or run.get("repository", {}).get("full_name") != REPOSITORY
        or run.get("event") != "workflow_dispatch" or run.get("run_attempt") != 1
        or run.get("status") != "completed" or run.get("conclusion") != "success"
    ):
        raise ValueError("engineering run must succeed on the exact accepted source")
    jobs = job_listing["jobs"]
    if job_listing["total_count"] != len(jobs):
        raise ValueError("engineering job listing is incomplete")
    for name, required in REQUIRED_STEPS.items():
        matches = [job for job in jobs if job["name"] == name]
        if len(matches) != 1:
            raise ValueError(f"expected exactly one engineering job: {name}")
        job = matches[0]
        if (
            job.get("run_id") != run_id or job.get("run_attempt") != 1 or job.get("head_sha") != SOURCE
            or job.get("status") != "completed" or job.get("conclusion") != "success"
        ):
            raise ValueError(f"engineering job did not succeed on the tagged source: {name}")
        executed = {step["name"] for step in job["steps"] if step.get("conclusion") == "success"}
        if not required <= executed:
            raise ValueError(f"engineering job has missing or unexecuted required steps: {name}")


def verify_packages(dist: Path) -> None:
    paths = {path.name: path for path in dist.iterdir()}
    if set(paths) != set(PACKAGES):
        raise ValueError("PyPI upload directory must contain exactly the accepted wheel and sdist")
    for name, (size, digest) in PACKAGES.items():
        path = paths[name]
        if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
            raise ValueError(f"unexpected file type or size: {name}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"unexpected package bytes: {name}")


def require_version_absent() -> None:
    url = "https://pypi.org/pypi/qf-solver/0.3.0/json"
    try:
        with urllib.request.urlopen(url, timeout=15):
            raise ValueError("qf-solver 0.3.0 is already present on PyPI")
    except urllib.error.HTTPError as error:
        if error.code != 404 or error.geturl() != url:
            raise ValueError("could not establish absence of 0.3.0 on PyPI") from error


def api(path: str) -> dict:
    raw = subprocess.check_output(["gh", "api", f"repos/{REPOSITORY}/{path}"], encoding="utf-8")
    return json.loads(raw)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--engineering-run", type=int)
    mode.add_argument("--publish-directory", type=Path)
    args = parser.parse_args()
    try:
        if args.engineering_run is not None:
            run = args.engineering_run
            if run <= 0:
                raise ValueError("a positive engineering run ID is required")
            verify_engineering(run, api(f"actions/runs/{run}"), api(f"actions/runs/{run}/jobs?per_page=100"))
        else:
            verify_packages(args.publish_directory)
            require_version_absent()
    except (KeyError, OSError, TypeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"PyPI 0.3.0 precondition failed: {error}\n")
    print("Selected PyPI 0.3.0 precondition verified.")


if __name__ == "__main__":
    main()
