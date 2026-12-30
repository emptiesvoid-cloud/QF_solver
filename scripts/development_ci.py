"""Classify the Git delta that CI will actually integrate."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"[0-9a-f]{40}")
REGULAR = {"100644", "100755"}
DOC_FILES = {
    "README.md", "CHANGELOG.md", "CITATION.cff", "CITATION_REPORTS.bib",
    "CODE_OF_CONDUCT.md", "CONTRIBUTING.md", "DEVELOPER_GUIDE.md",
    "OPEN_SOURCE_READINESS.md", "SECURITY.md", "SUPPORT.md", "prochaines_etapes.md",
}
DOC_ASSETS = {".md", ".rst", ".txt", ".bib", ".pdf", ".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp"}
PACKAGE_FILES = {"pyproject.toml", "MANIFEST.in", "LICENSE", "LICENSE-DOCS", "NOTICE", "THIRD_PARTY_LICENSES.md"}
MECHANICS = {
    "solids": ("elements/solid/", "materials/", "experimental/hencky/"),
    "structures": ("elements/shell/", "elements/beam/", "elements/discrete/", "contact/", "loads/", "post/"),
    "methods": ("core/", "mesh/", "large/", "execution/", "compatibility/", "verification/", "benchmarks/"),
}
WITNESS_INPUTS = {
    "tests/conftest.py", "tests/integration/conftest.py",
    "tests/integration/test_031_solid_witnesses.py",
}


class ScopeError(ValueError):
    """The event or file inventory cannot be admitted."""


def git(*args: str) -> bytes:
    return subprocess.run(
        ["git", "--no-replace-objects", *args], cwd=ROOT, check=True, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, timeout=90,
    ).stdout


def commit(value: str) -> str:
    if not SHA.fullmatch(value) or git("cat-file", "-t", value) != b"commit\n":
        raise ScopeError("expected an exact, available Git commit")
    return value


def delta(base: str, candidate: str) -> dict[str, set[str]]:
    """Disable rename detection to include both sides of moves across profiles."""
    raw = git("diff", "--raw", "--no-abbrev", "--no-renames", "--no-ext-diff", "-z", base, candidate, "--")
    changes = {}
    if not raw:
        return changes
    fields = raw[:-1].split(b"\0")
    for metadata, filename in zip(fields[::2], fields[1::2], strict=True):
        old, new, _, _, status = metadata.decode("ascii").removeprefix(":").split()
        path = filename.decode("utf-8")
        modes = {old, new} - {"000000"}
        if status not in {"A", "D", "M"} or not modes <= REGULAR:
            raise ScopeError(f"unsupported Git object or type change: {path!r}")
        changes[path] = modes
    return changes


def classify(path: str) -> set[str]:
    profiles = set()
    if path in DOC_FILES or (
        path.startswith("docs/") and PurePosixPath(path).suffix.lower() in DOC_ASSETS
    ) or path == "docs/document_registry.json":
        profiles.add("documentation")
    if path in {"README.md", "CHANGELOG.md", "CITATION.cff"} | PACKAGE_FILES or path.startswith(
        ("requirements/", "examples/", "src/qf_solver/docs/")
    ):
        profiles.add("packaging")
    if path.startswith(("src/", "tests/", "examples/")) and not path.startswith("tests/development_ci/"):
        profiles.add("software")
    if path in PACKAGE_FILES | {"qf_solver.py", "mitc4_solver.py"}:
        profiles.add("software")
    if path.startswith((".github/", "scripts/", "tools/", "requirements/", "tests/development_ci/")) or path in {
        ".gitattributes", ".gitignore", ".dockerignore", ".coveragerc-p0", "AGENTS.md", "development_autonomous_policy.json",
    } or (path.startswith("docs/") and "documentation" not in profiles):
        profiles.add("infrastructure")
    if path in WITNESS_INPUTS:
        profiles.add("infrastructure")
    if path.startswith(("qualification/", ".github/release-data/", "docs/evidence/", "docs/verification/")) or path in {
        "PUBLIC_RELEASE_POLICY.md", "QF_0212_PUBLIC_INTEGRATION_DECISION.md", ".coveragerc-p0",
    } or re.search(r"(?:owner_promotion|qualification_scope)\.json$", path):
        profiles.update(("qualification", "packaging"))
    if path.startswith("research/") or path.startswith("experiments/"):
        profiles.add("research")
    if path.startswith("src/solveur/"):
        module = path.removeprefix("src/solveur/")
        # Public exports can redirect any formulation to a different implementation.
        if module in {"api/public.py", "api/__init__.py"}:
            profiles.update(MECHANICS)
        if module.startswith("compat/mitc4/"):
            profiles.add("structures")
        for profile, prefixes in MECHANICS.items():
            if module.startswith(prefixes):
                profiles.add(profile)
        if module.startswith(("elements/", "experimental/")) and not profiles.intersection(MECHANICS):
            profiles.update(MECHANICS)
    if path.startswith(("src/qf_solver/experimental/", "tests/verification/")):
        profiles.update(MECHANICS)
    if path == "qf_solver.py":
        profiles.update(MECHANICS)
    if path == "mitc4_solver.py":
        profiles.add("structures")
    if path.startswith("tests/unit/test_"):
        name = path.removeprefix("tests/unit/test_")
        if name.startswith(("hex", "tet", "wedge", "solid_material", "composite_material")):
            profiles.add("solids")
        if name.startswith(("beam", "mitc", "shell", "contact")):
            profiles.add("structures")
        if name.startswith(("modal", "newmark", "harmonic", "nonlinear", "mesh_validation")):
            profiles.add("methods")
    if not profiles:
        raise ScopeError(f"unclassified path: {path!r}")
    return profiles


def inspect(base: str, candidate: str, *, head: str | None = None, branch: str = "") -> dict:
    changes = delta(base, candidate)
    if head is not None:
        ancestor = git("merge-base", "--all", base, head).decode("ascii").splitlines()
        if len(ancestor) != 1:
            raise ScopeError("ambiguous PR merge base")
        for path, modes in delta(ancestor[0], head).items():
            changes.setdefault(path, set()).update(modes)
        if not changes:
            raise ScopeError("empty PR delta")
    scopes = {path: classify(path) for path in sorted(changes)}
    for path, profiles in scopes.items():
        if "documentation" in profiles and changes[path] != {"100644"}:
            raise ScopeError(f"documentation must be a non-executable regular file: {path!r}")
        if branch.startswith("docs/") and not (
            "documentation" in profiles and profiles <= {"documentation", "packaging"}
        ):
            raise ScopeError(f"docs/ claim refused for {path!r}: {', '.join(sorted(profiles))}")
    if changes:
        git("diff", "--check", "--no-ext-diff", base, candidate, "--")
    profiles = set().union(*scopes.values())
    if branch.startswith("release/") or (
        "pyproject.toml" in changes and project_version(base) != project_version(candidate)
    ):
        profiles.update(("release", "packaging", "software"))
    mechanics = sorted(profiles.intersection(MECHANICS))
    # These two existing fixtures exercise solid/core assembly, not every formulation.
    witness = any(
        path.startswith(("src/solveur/elements/solid/", "src/solveur/materials/", "src/solveur/core/"))
        for path in changes
    )
    return {
        "files": {path: sorted(scope) for path, scope in scopes.items()},
        "profiles": sorted(profiles),
        "mechanics": mechanics,
        "witness": witness,
    }


def project_version(revision: str) -> str:
    return tomllib.loads(git("show", f"{revision}:pyproject.toml").decode("utf-8"))["project"]["version"]


def event_plan() -> dict:
    env = os.environ
    event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    repository = env["GITHUB_REPOSITORY"]
    sha = commit(env["GITHUB_SHA"])
    ref = env["GITHUB_REF"]
    name = env["GITHUB_EVENT_NAME"]
    parents = git("show", "-s", "--format=%P", sha).decode("ascii").split()
    if (
        event["repository"]["full_name"] != repository
        or git("rev-parse", "HEAD").decode("ascii").strip() != sha
        or git("status", "--porcelain", "--untracked-files=normal")
    ):
        raise ScopeError("event repository, checkout or working tree differs")
    head = number = None
    branch = ""
    default_branch = event["repository"]["default_branch"]
    if name == "pull_request":
        pr = event["pull_request"]
        number = event["number"]
        base = commit(pr["base"]["sha"])
        target = pr["base"]["ref"]
        head = commit(pr["head"]["sha"])
        branch = pr["head"]["ref"]
        if (
            pr["base"]["repo"]["full_name"] != repository
            or pr["number"] != number
            or ref != f"refs/pull/{number}/merge"
            or parents != [base, head]
        ):
            raise ScopeError("PR identity or ordered merge parents differ from the event")
    elif name == "push":
        target = ref.removeprefix("refs/heads/")
        if not ref.startswith("refs/heads/") or event["ref"] != ref or event["after"] != sha:
            raise ScopeError("push identity differs from the event")
        if event["before"] == "0" * 40 and event["created"] and not event["deleted"]:
            base = sha  # Branch enrollment points to an existing protected commit.
        else:
            base = commit(event["before"])
            git("merge-base", "--is-ancestor", base, sha)
    else:
        raise ScopeError(f"unsupported event: {name!r}")
    plan = inspect(base, sha, head=head, branch=branch)
    files = plan["files"]
    plan["owner"] = name == "pull_request" and target == default_branch and any(
        "documentation" not in scopes or set(scopes) - {"documentation", "packaging"} for scopes in files.values()
    )
    plan["owner"] |= name == "pull_request" and target == default_branch and "release" in plan["profiles"]
    plan["witness"] = plan["witness"] and name == "pull_request" and target != default_branch
    plan["identity"] = {
        "repository": repository, "event": name, "run_id": int(env["GITHUB_RUN_ID"]),
        "attempt": int(env["GITHUB_RUN_ATTEMPT"]), "ref": ref, "target": target,
        "pr": number, "base": base, "head": head, "commit": sha, "parents": parents,
        "tree": git("rev-parse", f"{sha}^{{tree}}").decode("ascii").strip(),
    }
    return plan


def write_event_plan(path: Path) -> None:
    plan = event_plan()
    serialized = json.dumps(plan, ensure_ascii=True, indent=2)
    print(serialized)
    path.write_text(serialized + "\n", encoding="utf-8")
    profiles = plan["profiles"]
    outputs = {
        key: key in profiles
        for key in ("documentation", "packaging", "software", "infrastructure", "qualification", "release")
    }
    outputs.update({key: bool(plan[key]) for key in ("mechanics", "owner", "witness")})
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        for key, value in outputs.items():
            output.write(f"{key}={str(value).lower()}\n")
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        summary.write(f"### Git identity and selected development profiles\n\n```json\n{serialized}\n```\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event-plan", type=Path)
    parser.add_argument("--base")
    parser.add_argument("--candidate")
    parser.add_argument("--head")
    parser.add_argument("--branch", default="")
    args = parser.parse_args()
    try:
        if args.event_plan:
            write_event_plan(args.event_plan)
        else:
            if not args.base or not args.candidate:
                parser.error("--base and --candidate or --event-plan are required")
            plan = inspect(commit(args.base), commit(args.candidate), head=commit(args.head) if args.head else None,
                           branch=args.branch)
            print(json.dumps(plan, ensure_ascii=True, indent=2))
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        print(f"Development scope refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
