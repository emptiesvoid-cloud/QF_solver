"""S1. Linked, read-only checks of saved CSR rows and the frame of patch nodal averages.

The original criteria and primary files are sealed. Nothing in this program
can generate a state. The supervisor must launch the arithmetic child on Windows.
"""

from pathlib import Path
import sys
import json
import shutil
import hashlib

MANIFEST = "46abcce1b06ed14fe5f0f1a0e0447d8081cee0775b0259479efcd9e0a6ae7384"
HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def exact_rows(folder):
    from fractions import Fraction
    import numpy as np
    from scipy.sparse import load_npz

    k = load_npz(folder / "K.npz")
    with np.load(folder / "primary.npz", allow_pickle=False) as data:
        u, f, free = [data[key] for key in ("u", "f", "free")]
    assert k.format == "csr" and k.dtype == u.dtype == f.dtype == np.dtype(float)
    # Floating summation order is not used in the ratio or in its comparison.
    # Lc=1 m, so the numerical values of the scaled rows are unchanged.
    z = Fraction(0)
    x = list(map(Fraction, u.tolist()))
    val = k.data.tolist()
    col = k.indices.tolist()
    mx = sf = sa = z
    index = None
    for i in free.tolist():
        a = sum((Fraction(val[p]) * x[col[p]] for p in range(k.indptr[i], k.indptr[i + 1])), z)
        b = Fraction(float(f[i]))
        sf = max(sf, abs(b))
        sa = max(sa, abs(a))
        if abs(a - b) > mx:
            mx = abs(a - b)
            index = i
    assert max(sf, sa) > 0
    ratio = mx / max(sf, sa)
    return dict(
        exact_ratio_numerator=str(ratio.numerator),
        exact_ratio_denominator=str(ratio.denominator),
        ratio=float(ratio),
        largest_row=index,
        max_abs_residual=float(mx),
        scale=float(max(sf, sa)),
        within_scientific_limit=ratio * 100_000_000 <= 1,
    )


def patch_frames(folder):
    """Read the actual public JSON. Keep the engineering shear factor explicit."""
    import numpy as np

    doc = read(folder / "native.json")
    target = np.array([1.0e-6, -2.0e-7, 5.0e-7])
    contributions = {}
    for e in doc["element_results"]:
        frame = np.array(e["local_frame"])[:2, :2]
        for n in e["nodal_results"]:
            assert n["method"] == "center_result"
            xx, yy, g = n["membrane_strain"]
            local = np.array([[xx, g / 2], [g / 2, yy]])
            xy = frame.T @ local @ frame
            global_vec = [xy[0, 0], xy[1, 1], 2 * xy[0, 1]]
            contributions.setdefault(n["node"], []).append(
                dict(element=e["element"], axes_xy=frame.tolist(), local=[xx, yy, g], global_xy=global_vec)
            )
    nodes = []
    for n in doc["nodal_results"]:
        rows = contributions[n["node"]]
        assert n["source"] == "element_nodal_average" and n["contributing_element_count"] == len(rows)
        local = np.mean([r["local"] for r in rows], axis=0)
        transformed = np.mean([r["global_xy"] for r in rows], axis=0)
        exported = np.array(n["membrane_strain"])

        def error(delta):
            return float(np.max(np.abs(delta)) / np.max(np.abs(target)))

        nodes.append(
            dict(
                node=n["node"],
                contributions=rows,
                exported=exported.tolist(),
                xy=transformed.tolist(),
                raw_local_mean_gap=error(exported - local),
                if_read_as_XY=error(exported - target),
                after_common_XY=error(transformed - target),
            )
        )
    return dict(
        worst_node=max(nodes, key=lambda v: v["if_read_as_XY"])["node"],
        nodes=nodes,
        max_relative={k: max(v[k] for v in nodes) for k in ("raw_local_mean_gap", "if_read_as_XY", "after_common_XY")},
    )


def analyze(root, output):
    from threadpoolctl import threadpool_info
    from scipy.sparse import load_npz

    pools = threadpool_info()
    assert callable(load_npz) and pools and all(p["num_threads"] == 1 for p in pools)
    assert hashlib.sha256((root / "manifest.json").read_bytes()).hexdigest() == MANIFEST
    results = {}
    witness = [
        "# Relecture des sorties natives",
        "",
        "## Résidu libre en norme infinie",
        "",
        "Les multiplicateurs et les sommes sont dyadiques sur les opérandes binary64 archivés. Seul l’affichage du rapport est arrondi. Le numérateur et le dénominateur rationnels sont conservés dans `S1/audit.json`.",
        "",
        "| Cellule | CSR binary64 | Dyadique | Ligne du maximum | Limite de 1e-8 |",
        "|---|---:|---:|---:|---|",
    ]
    nodal = [
        "",
        "## Patchs et repère commun",
        "",
        "Les vecteurs du nœud intérieur 12 sont donnés en microdéformations, avec cisaillement d’ingénieur. Le repère XY donne pour cible (1, −0,2, 0,5). Les trois dernières colonnes sont des maxima relatifs sur les 25 nœuds.",
        "",
        "| Cas | Nœud 12, export brut | Nœud 12, rotation avant moyenne | Export / moyenne locale | Brut lu en XY | Moyenne XY / cible |",
        "|---|---|---|---:|---:|---:|",
    ]

    def micro(v):
        return "(" + ", ".join(f"{e * 1e6:.6g}" for e in v) + ")"

    for case in read(root / "manifest.json")["cases"]:
        folder = root / case["id"]
        if not (folder / "metrics.json").exists():
            results[case["id"]] = {"status": "NO_METRICS"}
            continue
        metrics = read(folder / "metrics.json")
        exact = exact_rows(folder)
        row = dict(exact=exact, native_csr=metrics["algebra"]["ratios"]["residual"])
        if case["kind"] == "patch":
            row["frames"] = patch_frames(folder)
            node = next(v for v in row["frames"]["nodes"] if v["node"] == 12)
            mr = row["frames"]["max_relative"]
            nodal.append(
                f"| {case['id']} | {micro(node['exported'])} | {micro(node['xy'])} | {mr['raw_local_mean_gap']:.5g} | {mr['if_read_as_XY']:.5g} | {mr['after_common_XY']:.5g} |"
            )
        witness.append(
            f"| {case['id']} | {row['native_csr']:.7g} | {exact['ratio']:.7g} | {exact['largest_row']} | {'OK' if exact['within_scientific_limit'] else 'FAIL'} |"
        )
        q = metrics["agreement"]["raw_relative"]
        row["raw_post_nonzero"] = {k: v for k, v in q.items() if v is not None}
        row["primary_energy"] = metrics["integrations"]["12"]["energies"]
        row["result_export"] = metrics["native_samples"].get("export")
        results[case["id"]] = row
        print(case["id"], exact["ratio"], exact["within_scientific_limit"], flush=True)
    (output.parent / "READBACK.md").write_text("\n".join(witness + nodal) + "\n", encoding="utf-8", newline="\n")
    with output.open("x", encoding="utf-8") as f:
        json.dump(dict(link=MANIFEST, results=results, global_calls=0, threadpools=pools), f, indent=2, allow_nan=False)


def supervised():
    import msvcrt

    sys.path.insert(0, str(HERE.parents[1] / "scripts"))
    from development_autonomous_l02_b1 import verify
    from l02_b1_job import HOME, DATA, PY, write, require, sha, utc, child, wall

    with (HOME / "campaign.lock").open("r+b") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            manifest = verify()
            require(sha(DATA / "manifest.json") == MANIFEST, "unexpected version")
            require(all((DATA / c["id"] / "receipt.json").is_file() for c in manifest["cases"]), "campaign in progress")
            out = DATA / "S1"
            out.mkdir()
            script = out / "supplement.py"
            shutil.copyfile(__file__, script)
            write(
                out / "link.json",
                dict(
                    version="S1",
                    utc=utc(),
                    elapsed=wall(),
                    parent_manifest=MANIFEST,
                    source_sha256=sha(script),
                    reason="Independent arithmetic on binary64 rows and archived patch JSON frames. No changes to the prospective evaluations.",
                ),
            )
            require(
                child("S1", [PY, "-I", "-B", script, "--read", DATA, out / "audit.json"], archive=out), "S1 failure"
            )
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--supervised":
        supervised()
    elif len(sys.argv) == 4 and sys.argv[1] == "--read":
        analyze(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        raise SystemExit(__doc__)
