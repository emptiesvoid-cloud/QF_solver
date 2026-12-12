"""Supplementary Code_Aster constitutive probes at the exact requested parent sites.

These disconnected local probes do not change the historical C48 mesh or solve
anything. The input is sampled from each polynomial, never from a stress or F.
"""

import json
from pathlib import Path
import subprocess
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import gate, tensor, metrics
from run import COMMAND, IMAGE, HERE
from archive import verify_files, geometry, read_step, sha, read, arrays, require, crosswalk
from reconstruction import EDGES
from replay import maximum


def sample(bary):
    basis = np.eye(4)
    nodes = np.vstack((basis, [(basis[i] + basis[j]) / 2 for i, j in EDGES]))
    # Translation in the parent simplex. T_q(centroid)=q, DT_q=I.
    lam = bary[:, None, :] + (nodes[None, :, :] - 0.25)
    return np.concatenate(
        [lam * (2 * lam - 1), np.stack([4 * lam[:, :, i] * lam[:, :, j] for i, j in EDGES], axis=2)], axis=2
    )


def launch(folder, x, u, ids):
    inp = folder / "input"
    inp.mkdir(parents=True)
    (folder / "work").mkdir()
    np.save(inp / "u.npy", u.reshape(-1, 3))
    (inp / "fixed.comm").write_bytes((HERE / "fixed.comm").read_bytes())
    with (inp / "mesh.mail").open("w", encoding="ascii", newline="\n") as f:
        print("TITRE\nC48_PROBES\nFINSF\nCOOR_3D", file=f)
        for i, v in enumerate(x.reshape(-1, 3)):
            print("N" + str(i + 1), *map(repr, v.tolist()), file=f)
        print("FINSF\nTETRA10", file=f)
        for i in range(len(x) * 14):
            print("M" + str(i + 1), *["N" + str(k + 1) for k in range(i * 10, i * 10 + 10)], file=f)
        print("FINSF\nFIN", file=f)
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
        scope="P2 polynomial reparameterization, centroid only",
        step=471,
        p=1.5,
        first=int(ids[0]),
        last=int(ids[-1]),
        wall_s=210,
        solve_calls=0,
    )
    (folder / "manifest.json").write_text(json.dumps(spec, indent=2))
    with (folder / "log").open("wb") as stream:
        result = subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT, timeout=210)
    require(result.returncode == 0, "inspect " + str(folder))


def main(root, execute):
    gate(root / "element")
    ct, m, j, _ = verify_files()
    x, cells, clamp, _, _, _, pts, bary, xyz, wt = geometry(ct, m)
    w, r, receipt = read_step(471, j[471], bary, xyz, wt, clamp)
    rows, q = crosswalk(r, w["q_coordinates_m"])
    ref = r["sigma"][rows[:, None], q]
    lim = 1e-4 + 1e-10 * abs(ref)
    path = root / "replay/C48-R1-fixed-H.npz"
    require(sha(path) == "b53c1eb29e999f44e50a0151d16623e5d0c1623ea2332b02c8e1211f6c202979", "R1")
    with np.load(path) as rf:
        r1 = rf["sigma_Pa"]
    oracle = Path("E:/qf_c48_cauchy_replay_030/diagnostic/diagnostic-fields.npz")
    require(sha(oracle) == "3e2e9b4f61b28a13328840ac49a8c7cd4114f9efeecd15a3d5334a4f61f23847", "oracle")
    with np.load(oracle) as z0:
        rat = z0["rational_sigma_Pa"]
    n = sample(bary)
    target = np.empty_like(ref)
    results = []
    for block, ids in enumerate([np.array([4582])] + list(np.array_split(np.arange(len(cells)), 8))):
        folder = root / ("sites%02d" % block)
        el = cells[ids]

        def local(v):
            return n @ (v[el] - v[el[:, :1]])[:, None]

        xe, ue = local(x), local(r["u"])
        if execute:
            launch(folder, xe, ue, ids)
        manifest = read(folder / "manifest.json")
        if manifest["runner"] != sha(Path(__file__)):
            require(
                manifest["runner"]
                == "e36da6cfbae6effe545e3764ad2fb9c07a8786c9d85dd07818407014eacea0cf"
                == sha(root / "source/sites.py"),
                "original probe runner",
            )
        for key, pin in manifest["files"].items():
            require(sha(folder / "input" / key) == pin, "source")
        require(sha(HERE / "fixed.comm") == manifest["files"]["fixed.comm"] and IMAGE in manifest["cmd"], "producer")
        data = folder / "work/fields.npz"
        z = arrays(data)
        require(np.array_equal(z["u"], ue.reshape(-1, 3)), "prescribed values")
        coord = z["xyz"][:, 0].reshape(len(ids), 14, 3) + x[el[:, :1]]
        err = maximum(coord - xyz[ids])
        require(err < 2e-12, "centroid mapping")
        s = tensor(z["sig"][:, 0]).reshape(len(ids), 14, 3, 3)
        g = tensor(z["green"][:, 0]).reshape(s.shape)
        parts = tensor(z["parts"][:, :, 0])
        h = np.stack([parts[i, :, i, :] for i in range(3)], axis=-2).reshape(s.shape) * (2 - np.eye(3))
        dh = maximum(h + np.eye(3) - w["deformation_gradient"][ids])
        dg = maximum(g - w["green_lagrange_strain"][ids])
        results.append(dict(fields=sha(data), manifest=sha(folder / "manifest.json"), xyz=err, H=dh, E=dg))
        if block == 0:
            require(dh < 1e-12 and dg < 1e-12 and np.all(abs(s - rat[ids]) <= lim[ids]), "local control")
            probe = s.copy()
        else:
            target[ids] = s
        print(block, results[-1], flush=True)
    require(np.array_equal(probe[0], target[4582]), "pilot repeat")
    comp = {
        name: metrics(target, v, lim)
        for name, v in dict(v8=w["cauchy_stress_Pa"], rational=rat, R1=r1, archive=ref).items()
    }
    mask = abs(target - ref) > lim
    old = abs(w["cauchy_stress_Pa"] - ref) > lim
    result = dict(
        blocks=results,
        comparison=comp,
        common=int((mask & old).sum()),
        historical_sites=int(old.any(axis=(-2, -1)).sum()),
    )
    if execute:
        np.savez_compressed(root / "probes.npz", sigma_Pa=target, X_m=xyz, archive_row=rows, archive_q=q)
        (root / "sites.json").write_text(json.dumps(result, indent=2))
    else:
        require(
            read(root / "sites.json") == result and np.array_equal(arrays(root / "probes.npz")["sigma_Pa"], target),
            "replay",
        )
    print(json.dumps(comp))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), sys.argv[2] == "capture")
