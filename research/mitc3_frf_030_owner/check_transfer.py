"""Optional local provenance checks. No assembly, solve or subprocess solver."""
import argparse
import hashlib
import inspect
import json
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

from replay import BANK, HERE, ZIP, digest, require

BASE = "aa5678f23d969465d2b89956a462fb8041a1f5b0"
CONTROLLER = "a4895eff3f9ea26ced0542cba6097e4aa30ade3c"


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def check(bank, controller, capture):
    root = HERE.parents[1]
    require(git(bank, "rev-parse", "HEAD") == BANK and git(controller, "rev-parse", "HEAD") == CONTROLLER, "Checkout identity")
    receipt = json.loads((HERE / "receipt.json").read_bytes())
    binding = receipt["binding"]
    for checkout, identity in ((bank, binding["source"]), (controller, binding["controller"]["identity"])):
        require(git(checkout, "rev-parse", "HEAD^{tree}") == identity["tree"] and
                not git(checkout, "status", "--porcelain"), "Source tree identity")
    package = bank / "src"
    fingerprint = hashlib.sha256()
    for path in sorted((package / "solveur").rglob("*.py"), key=lambda p: p.relative_to(package).as_posix()):
        fingerprint.update(path.relative_to(package).as_posix().encode() + b"\0")
        fingerprint.update(hashlib.sha256(path.read_bytes()).digest())
    require(fingerprint.hexdigest() == binding["source"]["src_sha256"], "Imported package fingerprint")
    with ZipFile(ZIP) as archive:
        manifest = json.loads(archive.read("native/manifest.json"))
        child = json.loads(archive.read("child.json"))
        require(Path(child["origin"]).resolve() == (package / "solveur/__init__.py").resolve()
                and child["stage"] == "execute" and child["nodeid"] == binding["nodeid"], "Executed child")
    bench = bank / "research/mitc3_frf_030/exact_guard"
    require(digest((bench / "manifest.json").read_bytes()) == binding["manifest_sha256"], "Executed manifest")
    for name, expected in manifest["files"].items():
        require(digest((bench / name).read_bytes()) == expected, name)
    for lot, item in binding["historical_ledgers"].items():
        require(digest(Path(item["path"]).read_bytes()) == manifest["historical_technical_stops"][lot], lot)
    require(digest(capture.read_bytes()) == manifest["capture_sha256"], "R1 operands")
    changes = git(root, "diff", "--name-status", BANK, "HEAD", "--", "src")
    require(not git(root, "diff", "--name-only", BASE, "HEAD", "--", "src"), "Product source change")
    # Exercise the actual candidate guard on stored coefficients from R1.
    sys.path.insert(0, str(root / "src"))
    import numpy as np
    from scipy.sparse import csr_matrix
    import solveur
    from solveur.api import load_model
    from solveur.compatibility import preflight_model
    from solveur.core.analyses.harmonic import HarmonicResponseSolver
    from solveur.core.errors import NumericalConvergenceError
    from solveur.core.solvers.linear import LinearSystemSolver
    require(Path(solveur.__file__).resolve().is_relative_to(root / "src"), "Candidate import")
    model = load_model(bench.parent / "model.json")
    report = preflight_model(model)
    report.raise_for_error()
    require({(row.status, row.registry_maturity) for row in report.results}
            == {("EXPERIMENTAL_ROUTE", "EXPERIMENTAL")}, "Declared product maturity changed")
    require("experimental_exact_mitc3_guard" not in inspect.signature(HarmonicResponseSolver).parameters,
            "Product constructor changed")
    with np.load(capture, allow_pickle=False) as data:
        a = csr_matrix((data["A_data"], data["A_indices"], data["A_indptr"]), shape=tuple(data["A_shape"]))
        try:
            LinearSystemSolver._validated_residual_metrics(a, data["rhs"], data["solution"], "direct_frequency",
                                                          {"residual_failure_tolerance": 1e-7})
        except NumericalConvergenceError as exc:
            bound = exc.diagnostics["relative_residual_upper_bound"]
        else:
            raise ValueError("Current product admitted the historical candidate")
    require(bound == 6.118283075959763e-7, "Unexpected product guard bound")
    return dict(product_preflight="EXPERIMENTAL_ROUTE", product_first_candidate="REJECT_BOUND", bound=bound,
                experimental_source_sha256=fingerprint.hexdigest(), source_differences=changes.splitlines())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bank", "controller", "capture"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.bank, args.controller, args.capture), indent=2))
