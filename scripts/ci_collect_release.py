"""Collect changed tests one explicit function at a time without executing tests.

Recollection on the protected CI path must reproduce the proposed module
inventory, including every parameter ID. Baseline modules can be requested
explicitly for separate profiles, coverage supplements or transitional reviews.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys

from ci_031_r6_contract import ROOT, canonical, contract, digest, equal, require, save, sha
from ci_main_reviewed_suite import SCOPE
from ci_release_catalogue import changed_tests, functions, identity, module_digest, path_of
from qf_cicd_release.contract import data_file, decode, project


def collect_module(root, path):
    import pytest

    targets = functions(root, path)
    sys.path[:0] = [str(root / "src"), str(root)]
    nodes = []
    for target in targets:
        class Selected:
            def pytest_collection_finish(self, session):
                self.nodes = [item.nodeid for item in session.items]

        selected = Selected()
        capture = io.StringIO()
        with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
            code = pytest.main(["--collect-only", "-q", "-p", "no:cacheprovider", target], plugins=[selected])
        require(code == 0 and selected.nodes and all(
            n.split("[", 1)[0] == target and path_of(n) == path for n in selected.nodes
        ), "incomplete collection: " + target)
        nodes.extend(selected.nodes)
    require(len(nodes) == len(set(nodes)), "duplicate collected IDs")
    return dict(sha256=module_digest(root, path), functions=len(targets), nodeids=nodes)


def collect(root, extra):
    source = identity(root)
    previous = contract()
    paths = changed_tests(root, previous["tests"]["commit"]) | set(extra)
    require(sha(root / SCOPE) == previous["binding"]["catalogue_sha256"], "baseline inventory drift")
    for profile in decode((root / SCOPE).read_bytes())["profiles"].values():
        paths.update(name for name, pin in profile["module_sha256"].items() if module_digest(root, name) != pin)
    tracked = subprocess.check_output(["git", "--no-replace-objects", "ls-files", "-z", "--", "tests"], cwd=root)
    require(paths and paths <= set(tracked.decode().split("\0")), "missing or untracked test module")
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONDONTWRITEBYTECODE="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONUTF8="1")
    for name in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(name, None)
    require(not any(k.startswith(("QF_MANIFEST_", "QF_APPROVED_")) for k in env), "protected inputs in collector")
    result = {}
    for path in sorted(paths):
        path_of(path + "::test_inventory")
        raw = subprocess.check_output([sys.executable, "-B", str(Path(__file__).resolve()), "--leaf", path],
                                      env=env, cwd=root, timeout=180)
        result[path] = decode(raw)
        print(path, result[path]["functions"], len(result[path]["nodeids"]), flush=True)
    equal(identity(root), source, "checkout changed during collection")
    return dict(identity=source, collection_status="COMPLETE", modules=result,
                collection=dict(method="pytest --collect-only per explicit function",
                                plugin_autoload=False, python=sys.version, failures=[], test_execution=False,
                                dependency_lock_sha256=sha(root / "requirements/baseline-standard.txt"),
                                docs_lock_sha256=sha(root / "requirements/baseline-docs.txt"),
                                pytest_config_sha256=sha(root / "pyproject.toml"),
                                conftest_sha256=sha(root / "tests/conftest.py")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--extra-module", action="append", default=[])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verify-request", action="store_true")
    parser.add_argument("--leaf", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.leaf:
        require(os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD") == "1", "external pytest plugins")
        path_of(args.leaf + "::test_inventory")
        print(json.dumps(collect_module(Path.cwd(), args.leaf)))
        return
    root = args.source.resolve(strict=True)
    require(not args.output.resolve().is_relative_to(root), "collection output inside source")
    if args.verify_request:
        require(not args.extra_module, "no unreviewed additions to a request")
        data = ROOT / data_file(project(root)["project"]["version"])
        proposed = decode(data.read_bytes())["collection"]
        actual = collect(root, proposed["modules"])
        equal(actual["identity"], proposed["identity"], "different commit")
        equal(actual["modules"], proposed["modules"], "collection differs from request")
        save(args.output, dict(identity=actual["identity"], modules_sha256=digest(canonical(actual["modules"])),
                               observed=actual["collection"], status="COLLECTION_ONLY"))
    else:
        save(args.output, collect(root, args.extra_module))


if __name__ == "__main__":
    main()
