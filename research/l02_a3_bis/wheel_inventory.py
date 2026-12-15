"""Compare a wheel and its installation to a Git revision, without rebuilding."""

import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import zipfile

repo, wheel, output = map(Path, sys.argv[1:4])
baseline = "9221c810d1b25f668c22eb4ef34606a7672dfaad"
expected_wheel = "1345ad2eb9ec1ae5c7f722d7e55d5bfdceba0f7d3d21709fa40e5350d8a9fce8"
sha = lambda data: hashlib.sha256(data).hexdigest()
wheel_bytes = wheel.read_bytes()
if sha(wheel_bytes) != expected_wheel:
    raise ValueError("wheel hash mismatch")
tar_data = subprocess.check_output(["git", "-C", str(repo), "archive", baseline, "src/solveur", "src/qf_solver"])
with tarfile.open(fileobj=io.BytesIO(tar_data), mode="r:") as tar:
    source = {member.name: tar.extractfile(member).read() for member in tar if member.isfile()}
site = Path(sys.prefix) / "Lib/site-packages"
with zipfile.ZipFile(io.BytesIO(wheel_bytes)) as archive:
    names = [
        name for name in archive.namelist() if name.startswith(("solveur/", "qf_solver/")) and not name.endswith("/")
    ]
    entries = []
    for name in names:
        data = archive.read(name)
        src = source.get("src/" + name)
        installed = site / name
        if src != data or not installed.is_file() or installed.read_bytes() != data:
            raise ValueError(f"wheel/source/install mismatch: {name}")
        entries.append({"path": name, "sha256": sha(data), "size": len(data)})
    for package in ("solveur", "qf_solver"):
        actual = {
            p.relative_to(site).as_posix()
            for p in (site / package).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        }
        if actual != {name for name in names if name.startswith(package + "/")}:
            raise ValueError("installed product inventory mismatch")
packages = subprocess.check_output([sys.executable, "-I", "-m", "pip", "freeze"], text=True).splitlines()
output.write_text(
    json.dumps(
        {
            "baseline": baseline,
            "wheel_sha256": expected_wheel,
            "product_files": entries,
            "package_versions": packages,
            "build_log_historical": "not retained; not reconstructed",
            "fem_solve_calls": 0,
        },
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
