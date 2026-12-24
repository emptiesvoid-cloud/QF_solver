"""Prepare two clean installs of one candidate; never run mechanical analyses."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import venv


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", type=Path, required=True)
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--expected-version", default="0.3.0")
    args = parser.parse_args()
    dist = args.dist.resolve()
    wheels, sources = list(dist.glob("*.whl")), list(dist.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sources) != 1:
        raise SystemExit("Expected exactly one wheel and one sdist")
    work = args.workdir.resolve() if args.workdir else Path(tempfile.mkdtemp(prefix="qf-i6-cell-"))
    work.mkdir(parents=True, exist_ok=True)
    if any(work.iterdir()):
        raise SystemExit("Cell work directory must be empty")
    checker = Path(__file__).with_name("check_installed_distribution.py").resolve()
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    environment["PYTHONNOUSERSITE"] = "1"
    for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "BLIS_NUM_THREADS"):
        environment[key] = "1"

    def run(command):
        print("Running", *map(str, command), flush=True)
        subprocess.run(list(map(str, command)), cwd=work, env=environment, check=True)

    rebuilt = work / "rebuilt"
    rebuilt.mkdir()
    run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--wheel-dir", rebuilt, sources[0]])
    rebuilt_wheels = list(rebuilt.glob("*.whl"))
    if len(rebuilt_wheels) != 1:
        raise SystemExit("Expected exactly one wheel rebuilt from sdist")
    for label, wheel in (("direct", wheels[0]), ("sdist", rebuilt_wheels[0])):
        target = work / label
        venv.EnvBuilder(with_pip=True).create(target)
        python = target / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        run([python, "-m", "pip", "install", wheel])
        run([python, "-m", "pip", "check"])
        run([python, "-B", checker, "--expected-version", args.expected_version])
    print("Software-only cell checks completed in", work, flush=True)


if __name__ == "__main__":
    main()
