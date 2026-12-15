"""Write a new immutable measurement inventory, without running a scientific reader."""

from pathlib import Path
import hashlib
import json
import subprocess
import sys

here = Path(__file__).resolve().parent
home = here.parents[2]
phase = sys.argv[1]
assert phase in ("A", "B")
files = []
for k in (
    ("inputs", "study", "spectral", "b4c", "objects")
    if phase == "A"
    else ("spectrum", "checkdata", "analysis", "review")
):
    files.extend(f for f in (home / k).rglob("*") if f.is_file())
files.extend(f for f in here.glob("*") if f.is_file() and f.name not in ("freeze_B.json",))
data = {}
for f in sorted(files):
    with f.open("rb") as stream:
        data[f.relative_to(home).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
dest = here / ("freeze.json" if phase == "A" else "freeze_B.json")
with dest.open("x", encoding="utf-8", newline="\n") as f:
    json.dump(
        dict(parent=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(), phase=phase, files=data),
        f,
        indent=2,
        sort_keys=True,
    )
    f.write("\n")
print(phase, len(data), hashlib.sha256(dest.read_bytes()).hexdigest())
