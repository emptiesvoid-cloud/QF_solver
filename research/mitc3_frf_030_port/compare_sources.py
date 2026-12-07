"""Compare installed Python sources with the wheel and the executed bank."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy
import scipy
import solveur


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sources(root):
    return {path.relative_to(root).as_posix(): sha(path.read_bytes())
            for path in (root / "solveur").rglob("*.py")}


def compare(wheel, candidate, bank):
    installed = Path(solveur.__file__).resolve().parents[1]
    assert installed.is_relative_to(Path(sys.prefix).resolve())
    with ZipFile(wheel) as archive:
        packed = {name: sha(archive.read(name)) for name in archive.namelist()
                  if name.startswith("solveur/") and name.endswith(".py")}
    assert packed == sources(candidate / "src") == sources(installed)
    executed = sources(bank / "src")
    assert set(executed) == set(packed)
    changes = {name: {"bank_sha256": executed[name], "wheel_sha256": packed[name]}
               for name in sorted(packed) if packed[name] != executed[name]}
    assert set(changes) == {
        "solveur/compatibility/descriptors.py",
        "solveur/core/router.py",
        "solveur/verification/code_aster_mitc3_dynamic.py",
    }
    relevant = (
        "elements/registry.py", "elements/shell/mitc3.py", "elements/shell/mitc3_condensation.py",
        "core/assembly/assembler.py", "core/assembly/plan.py", "core/analyses/dynamic_reduction.py",
        "core/analyses/harmonic.py", "core/solvers/linear.py", "core/solvers/exact_residual.py",
        "core/results.py", "core/result_serialization.py", "post/harmonic_shell.py",
    )
    return dict(wheel_sha256=sha(wheel.read_bytes()), installed_root=str(installed),
                python=sys.version, numpy=numpy.__version__, scipy=scipy.__version__,
                python_files=len(packed), differences=changes,
                identical={name: packed[f"solveur/{name}"] for name in relevant})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("wheel", "candidate", "bank"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.wheel, args.candidate, args.bank), indent=2))
