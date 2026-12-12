"""Frozen displacement-only Code_Aster probe. No Newton step or load."""

import json
import subprocess
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "c48_cauchy"))
from archive import verify_files, geometry, read_step, sha, require

HERE = Path(__file__).resolve().parent

IMAGE = "simvia/code_aster@sha256:4629a21a109309bb97fbdc27d750445cc869e151e2e2ed6290f69539614e4435"
COMMAND = """set -e
a=/opt/spack/opt/spack/linux-zen/code-aster-18.1.0-owafurl325k3dbxls3s645zyfmvakxsg
export RUNASTER_ROOT=$a
source $a/share/aster/profile.sh
root=/opt/spack/opt/spack/linux-zen
export PYTHONPATH=$(find $root -type d -path '*/lib/python3.11/site-packages' | paste -sd: -):${PYTHONPATH:-}
export LD_LIBRARY_PATH=$(find $root -type d -name lib -o -name lib64 | paste -sd: -):${LD_LIBRARY_PATH:-}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
exec python3 /input/fixed.comm --last --link=F::mail::/input/mesh.mail::D::20 --memory 3072 --tpmax 150 --numthreads 1
"""


def prepare(folder, full):
    contract, m, journals, _ = verify_files()
    x, cells, clamp, _, _, _, pts, bary, xyz, wt = geometry(contract, m)
    _, r, _ = read_step(471, journals[471], bary, xyz, wt, clamp)
    ids = np.arange(len(x)) if full else cells[4582]
    tet = cells if full else np.arange(10)[None, :]
    inp = folder / "input"
    inp.mkdir(parents=True)
    (folder / "work").mkdir()
    np.save(inp / "u.npy", r["u"][ids])
    (inp / "fixed.comm").write_bytes((HERE / "fixed.comm").read_bytes())
    with (inp / "mesh.mail").open("w", encoding="ascii", newline="\n") as f:
        print("TITRE\nC48\nFINSF\nCOOR_3D", file=f)
        for i, v in enumerate(x[ids]):
            print("N" + str(i + 1), *map(repr, v.tolist()), file=f)
        print("FINSF\nTETRA10", file=f)
        for i, t in enumerate(tet):
            print("M" + str(i + 1), *["N" + str(k + 1) for k in t], file=f)
        print("FINSF\nFIN", file=f)
    return inp


def run(folder, full):
    require(not folder.exists(), "new run only")
    if full:
        from compare import gate

        gate(folder.parent / "element")
    inp = prepare(folder, full)
    cmd = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--network=none",
        "--cpus=1",
        "--memory=4g",
        "--pids-limit=128",
        "-v",
        str(inp) + ":/input:ro",
        "-v",
        str(folder / "work") + ":/work",
        "-w",
        "/work",
        "--entrypoint",
        "/bin/bash",
        IMAGE,
        "-c",
        COMMAND,
    ]
    spec = dict(
        files={p.name: sha(p) for p in inp.iterdir()},
        runner=sha(Path(__file__)),
        cmd=cmd,
        scope="prescribed displacement only",
        step=471,
        p=1.5,
        full=full,
        wall_s=210,
        solve_calls=0,
    )
    (folder / "manifest.json").write_text(json.dumps(spec, indent=2))
    with (folder / "log").open("wb") as stream:
        result = subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT, timeout=210)
    require(result.returncode == 0 and (folder / "work/fields.npz").exists(), "inspect log")


if __name__ == "__main__":
    require(len(sys.argv) == 3 and sys.argv[2] in ("element", "full"), "run.py NEW_FOLDER element|full")
    run(Path(sys.argv[1]).resolve(), sys.argv[2] == "full")
