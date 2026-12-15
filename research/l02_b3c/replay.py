"""Solver-free readback of all five measured states. Never start a public analysis."""

import hashlib
import json
import os
import sys
from pathlib import Path

for variable in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "GOTO_NUM_THREADS",
):
    os.environ[variable] = "1"
import numpy as np


def load(p):
    return json.loads(p.read_bytes())


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pointcheck(folder):
    with np.load(folder / "operator.npz") as a, np.load(folder / "fields.npz") as b:
        q = a["Q_stiffness"]
        w = a["weight"]
        ref = b["cell_ref2"].sum()
        assert q.shape[1:] == (7, 2)
        assert np.all(w > 0) and abs(w.sum() - 0.8) < 1e-12
        diff = np.sqrt((w[:, :, None] * (q - a["Q_edges"]) ** 2).sum() / ref)
        centre = np.sqrt((w.sum(1)[:, None] * (q[:, 0] - a["native_centres"]) ** 2).sum() / ref)
        ri = np.linalg.norm(a["internal_matrix"] - b["internal"]) / np.linalg.norm(b["internal"])
        assert max(ri, centre, diff) < 1e-8
        return dict(n=len(q) * 7, stiffness_vs_edges=diff, native_vs_stiffness=centre, internal=ri)


def main(home, out):
    assert __debug__ and sys.flags.isolated and sys.flags.dont_write_bytecode
    data = home / "campaign"
    h, p = home / "history/campaign", home / "prior/campaign"
    root = data / "frozen/research/l02_b3c"
    sys.path.insert(0, str(root))
    import analyse
    import residuals

    manifest = load(data / "manifest.json")
    assert sha(data / "sources.json") == manifest["source_sha256"]
    assert sha(root / "contract.json") == manifest["contract_sha256"]
    assert sha(root / "PROTOCOL.md") == manifest["protocol_sha256"]
    assert load(data / "closed.json")["calls"] == 2
    for name, value in load(data / "sources.json")["files"].items():
        assert sha(data / "frozen" / name) == value, name
    for case in manifest["cases"]:
        key = case["id"]
        assert sha(data / "models" / key / "model.json") == case["model_sha256"]
        assert load(data / key / "reservation.json")["manifest"] == sha(data / "manifest.json")
        assert load(data / key / "started.json")["public_calls"] == 1
    out.mkdir(exist_ok=False, parents=True)
    records = {}
    for tag in ("DAM40", "AC40", "COL40", "AC80", "DAM80"):
        phase = "phaseA" if tag.endswith("40") else "phaseB"
        ref = data / phase / tag
        dest = out / phase / tag
        analyse.run(tag, data, h, p, out / phase, "--replay")
        old = load(ref / "review.json")["metrics"]
        new = load(dest / "review.json")["metrics"]
        gaps = {k: abs(new[k] - v) for k, v in old.items() if isinstance(v, (int, float))}
        assert max(gaps.values()) <= 1e-9, (tag, gaps)
        for key in ["max_closure", "max_regional_closure"]:
            assert new[key] <= 1e-10
        equality = {q.name: sha(q) == sha(ref / q.name) for q in dest.glob("*.csv")}
        arrays = {}
        for q in dest.glob("*.npz"):
            with np.load(q) as now, np.load(ref / q.name) as then:
                assert set(now.files) == set(then.files)
                exact = all(np.array_equal(then[x], now[x]) for x in then.files)
                if not exact:
                    for x in then.files:
                        np.testing.assert_allclose(now[x], then[x], rtol=1e-9, atol=1e-12)
                arrays[q.name] = exact
        records[tag] = dict(
            max_gap=max(gaps.values()), csv_exact=equality, array_exact=arrays, operator=pointcheck(ref)
        )
    target = out / "phaseA/cross"
    target.mkdir()
    residuals.cross(h / "MITC3-T2-N3", p / "AC", target)
    crossed = load(target / "cross.json")
    assert crossed["difference"]["exact_identity"]
    assert not any(n.split(".")[0] in ("solveur", "qf_solver") for n in sys.modules)
    report = dict(
        calls=0, product_import=False, states=records, crossed_exact=crossed == load(data / "phaseA/cross/cross.json")
    )
    (out / "readback.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    print("Solver-free readback", len(records), "states", max(v["max_gap"] for v in records.values()))


if __name__ == "__main__":
    main(*[Path(x).resolve() for x in sys.argv[1:]])
