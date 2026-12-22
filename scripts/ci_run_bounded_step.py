"""Start one approved PR test command under the Linux hard-limit supervisor."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

from ci_main_reviewed_suite import TARGETS, automatic_main_profile, check_limits, planned_args
from ci_verify_pr_identity import load_approved_manifest


LIMIT_FLAGS = {
    "seconds": "--seconds",
    "memory_bytes": "--memory-bytes",
    "pids": "--pids",
    "cpu_quota_us": "--cpu-quota-us",
    "cpu_period_us": "--cpu-period-us",
}
# P0 follows the reference test step, which leaves this report behind.
GENERATED = {"quality-p0": ("junit.xml", "coverage.json", "coverage.xml")}


def launcher_args(profile: str, args: list[str], manifest: dict) -> list[str]:
    """Bind the command and every limit to the authenticated manifest."""
    approved = manifest["profiles"][profile]
    if not isinstance(approved, dict) or args != approved.get("python_args") or not args:
        raise ValueError("command differs from approved profile")
    if approved.get("python_minor") != f"{sys.version_info.major}.{sys.version_info.minor}":
        raise ValueError("Python version differs from approved profile")
    limits = approved.get("limits")
    if not isinstance(limits, dict) or limits.keys() != LIMIT_FLAGS.keys():
        raise ValueError("profile must specify every supported limit")
    result: list[str] = []
    for name, flag in LIMIT_FLAGS.items():
        value = limits[name]
        if type(value) is not int or value <= 0:
            raise ValueError(f"invalid approved limit: {name}")
        result.extend((flag, str(value)))
    return [*result, "--", sys.executable, *args]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("python_args", nargs=argparse.REMAINDER)
    parsed = parser.parse_args()
    try:
        if sys.platform != "linux" or os.environ.get("GITHUB_ACTIONS") != "true":
            raise ValueError("bounded PR test steps require a Linux GitHub runner")
        args = parsed.python_args
        if args[:1] != ["--"]:
            raise ValueError("separate the approved Python arguments with --")
        root = Path.cwd()
        manifest = load_approved_manifest(root, allowed_untracked=GENERATED.get(parsed.profile, ()))
        env = {key: value for key, value in os.environ.items() if not key.startswith(("QF_MANIFEST_", "QF_APPROVED_"))}
        if automatic_main_profile(parsed.profile, manifest):
            approved = manifest["profiles"][parsed.profile]
            if parsed.profile == "quality-reference" and "release_partitions" in approved:
                if manifest["run_attempt"] != 1 or args[1:] != approved.get("python_args"):
                    raise ValueError("release reference requires the signed command and a first attempt")
                from ci_main_release_reference import run_reference

                return run_reference(root, args[1:], approved, env)
            if "release_scratch_bytes" in approved or (
                parsed.profile == "docs-packaging" and "release_partitions" in approved
            ):
                if manifest["run_attempt"] != 1 or args[1:] != approved.get("python_args"):
                    raise ValueError("release CI requires the signed command and a first attempt")
                from ci_main_release_reference import run_ancillary

                return run_ancillary(root, parsed.profile, args[1:], approved, env)
        command = launcher_args(parsed.profile, args[1:], manifest)
        if automatic_main_profile(parsed.profile, manifest):
            plan = manifest["profiles"][parsed.profile]
            check_limits(parsed.profile, plan["limits"])
            if parsed.profile in TARGETS:
                guarded = planned_args(root, parsed.profile, args[1:], plan)
                command = command[:command.index("--") + 2] + guarded
        env = {key: value for key, value in os.environ.items() if not key.startswith(("QF_MANIFEST_", "QF_APPROVED_"))}
        launcher = root / "scripts/ci_linux_bounded_step.py"
        return subprocess.run([sys.executable, "-B", str(launcher), *command], env=env, check=False).returncode
    except (KeyError, OSError, TypeError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Bounded CI step refused: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
