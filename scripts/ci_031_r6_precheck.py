"""Exercise the actual release packaging leaves and both inventory contracts without FEM."""
from __future__ import annotations

import copy
import os
from pathlib import Path
import shutil
import sys
import tempfile
import tomllib

from ci_031_r6_contract import TESTS, check_source, contract, digest, read, require, save, sha
from ci_031_r6_worker import run_tests


def check_inventory(source):
    from scripts.validate_031_resources import IMAGE, LOCATION, RESOURCES, resolve_distribution_resources as resolve

    current = "scripts/distribution_031_inventory.json"
    baseline = "scripts/distribution_030_inventory.json"
    records = read(source / current)["sha256"]
    old = read(source / baseline)
    actual = tomllib.loads((source / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]
    prior = copy.deepcopy(actual)
    prior["data-files"][LOCATION].append(LOCATION + "/*.png")
    require(prior["data-files"][LOCATION] == old["data_files"][LOCATION]["patterns"], "unexpected R3 delta")
    data, wheel, package, only = resolve(source, actual)
    require(len(data) == len(wheel) == 102 and len(package) == 17 and len(only) == 2 and IMAGE not in data,
            "release resource counts")
    refused = []
    with tempfile.TemporaryDirectory() as name:
        base = Path(name)
        for path in [*records, current, baseline, "MANIFEST.in", ".gitattributes"]:
            (base / path).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(source / path, base / path)
        (base / IMAGE).write_bytes(b"synthetic withheld image placeholder")
        resolve(base, actual)

        def reject(label, config=actual):
            try:
                resolve(base, config)
            except ValueError:
                refused.append(label)
            else:
                raise AssertionError("accepted " + label)

        reject("PNG pattern restored", prior)
        for ext in ("json", "csv"):
            target = base / LOCATION / ("unreviewed." + ext)
            target.write_bytes(b"{}")
            reject("additional member " + target.name)
            target.unlink()
        csv = LOCATION + "/regular-comparison.csv"
        for path in (baseline, "MANIFEST.in", ".gitattributes", next(iter(old["pinned_sha256"])), csv,
                     "scripts/check_distribution_cell.py", "src/qf_solver/docs/candidate_examples.md", current):
            target = base / path
            original = target.read_bytes()
            target.write_bytes(b"{}")
            reject("changed " + path)
            target.write_bytes(original)
        (base / csv).unlink()
        reject("missing CSV")
    require(len(refused) == 12, "lost negative control")
    return dict(inventory=sha(source / current), resources=RESOURCES, excluded=IMAGE, negatives=refused,
                data=len(data), package=len(package), sdist_only=len(only))


def main(source, output):
    nodes = check_source(source, contract())["packaging-software"]
    require(len(nodes) == 12 and all(n.startswith("tests/integration/test_packaging.py::") for n in nodes)
            and all("check_mesh_and_solve_run" not in n for n in nodes), "non-mechanical selection")
    output.mkdir()
    sys.path[:0] = [str(source / "src"), str(source)]
    os.chdir(source)
    os.environ.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONDONTWRITEBYTECODE="1")
    report = check_inventory(source)
    require(run_tests(nodes, {}, "packaging-software", output) == 0, "real packaging checks failed")
    save(output / "precheck.json", dict(tests=TESTS, inventory=report, nodeids=nodes,
                                        junit=digest((output / "junit.xml").read_bytes())))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve())
