"""Clean review environment with no QF at offline replay."""

import venv, subprocess
from pathlib import Path

H = Path.cwd()
p = H / "venv"
if not p.exists():
    venv.create(p, with_pip=True)
exe = str(p / "Scripts/python.exe")
subprocess.run(
    [
        exe,
        "-I",
        "-B",
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--only-binary=:all:",
        "--retries",
        "1",
        "--timeout",
        "25",
        "--no-input",
        "-c",
        "repo/requirements/baseline-standard.txt",
        "numpy",
        "scipy",
        "matplotlib",
        "psutil",
        "threadpoolctl",
    ],
    check=True,
)
subprocess.run(
    [
        exe,
        "-I",
        "-B",
        "-c",
        "import sys,importlib.util,numpy,scipy,matplotlib;assert importlib.util.find_spec('solveur') is None;print(sys.prefix)",
    ],
    check=True,
)
