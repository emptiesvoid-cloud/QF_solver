"""C48-R1: offline, fixed-gradient contrast. Historical sources are data only."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive import (
    PROJECT,
    CAPTURE,
    EVIDENCE,
    RUN,
    V8,
    read,
    sha,
    verify_files,
    geometry,
    read_step,
    crosswalk,
    require,
    same_bits,
    ADDENDUM_SHA,
)
from reconstruction import DL, EDGES, YOUNG, transpose, integers, push, p2_derivatives
from replay import replay, stress_stats, maximum


def restore(name, data, expected):
    s = data.decode().replace("\r\n", "\n")
    if name.endswith(".json"):
        s = s.split(',\n  "f36_dolfinx_accepted_path_registration"')[0] + "\n}\n"
    elif name.startswith("scripts/"):
        s = (
            s[: s.index('    if selected[:1] == ["f36-dolfinx-accepted-path"]')]
            + s[s.index('    if selected[:1] == ["c24-dolfinx-hammer4"]') :]
        )
    else:
        s = s.replace(", *, use_secant_predictor=True", "").replace(
            "if use_secant_predictor and previous", "if previous"
        )
        s = (
            s[: s.index("        guess = (last")]
            + "        guess = last.copy() if previous is None else last + predictor_ratio * (last - previous)\n"
            + s[s.index('        record = {"increment"') :]
        )
        s = s.replace('                  "predictor_enabled": bool(use_secant_predictor),\n', "")
    require(hashlib.sha256(s.encode()).hexdigest() == expected, "unverified reconstruction: " + name)
    return s.encode()


def dump(path, obj):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, sort_keys=True, allow_nan=False, indent=2) + "\n")


def provenance(out):
    contract, model, journals, audit = verify_files()
    manifest = read(RUN / "manifest.json")
    for name, pins in audit["current_source_drift"].items():
        target = out / "historical" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(restore(name, (PROJECT / name).read_bytes(), pins["expected"]))
    for name, digest in manifest["files"].items():
        base = out / "historical" if name in audit["current_source_drift"] else PROJECT
        require(sha(base / name) == digest, name)
    require(sha(V8 / "postprocess-addendum-v1.json") == ADDENDUM_SHA, "addendum")
    audit.update(
        base="14dfb1eb",
        verified_manifest_files=len(manifest["files"]),
        code={p.name: sha(p) for p in Path(__file__).parent.glob("*.py")},
        numpy=np.__version__,
        python=sys.version,
        primary=journals[471]["sha256"],
        historical_addendum=ADDENDUM_SHA,
    )
    dump(out / "provenance.json", audit)
    return contract, model, journals[471]


def fixed_exact(h):
    # Evaluate both polynomials on exactly the SAME dyadic H. No longdouble assumptions.
    v, d = integers(h)
    unit = np.eye(3, dtype=int).astype(object)
    f = v + d * unit
    left = transpose(f) @ f - d * d * unit
    right = d * (v + transpose(v)) + transpose(v) @ v
    require(np.array_equal(left, right), "integer Green identity")
    return (left / (2 * d * d)).astype(float)


def gradient(values, cells, pts):
    # Independent P2 decomposition: linear part plus midpoint deviations.
    v = values[cells]
    deriv = np.broadcast_to(transpose(v[:, 1:4] - v[:, :1])[:, None], (len(cells), len(pts), 3, 3)).copy()
    lmb = np.column_stack((1 - pts.sum(axis=1), pts))
    for k, (i, j) in enumerate(EDGES, 4):
        offset = (v[:, k] - v[:, i]) + (v[:, k] - v[:, j])
        g = 2 * (lmb[:, i, None] * DL[j] + lmb[:, j, None] * DL[i])
        deriv += offset[:, None, :, None] * g[None, :, None, :]
    return deriv


def main(out):
    require(
        not out.exists() and not any(out.is_relative_to(p.resolve()) for p in (PROJECT, CAPTURE, EVIDENCE)),
        "new output outside archives required",
    )
    out.mkdir(parents=True)
    contract, model, journal = provenance(out)
    x, cells, clamp, _, _, _, pts, bary, xyz, weights = geometry(contract, model)
    w, r, receipt = read_step(471, journal, bary, xyz, weights, clamp)
    rows, q = crosswalk(r, w["q_coordinates_m"])
    er, sr, jr = [r[k][rows[:, None], q] for k in ("E_GL", "sigma", "det")]
    sw = w["cauchy_stress_Pa"]
    lim = 1e-4 + 1e-10 * abs(sr)
    aggregate, table, oracle = replay()
    encoded = (json.dumps(aggregate, indent=2, allow_nan=False, sort_keys=True) + "\n").encode()
    require(
        hashlib.sha256(encoded).hexdigest() == "29a84c4a5423d8f51691bd548f2b6b2efea29389bbcb9ee7720c2d1d9d9bceb8",
        "14dfb1eb aggregate",
    )
    (out / "aggregate-14dfb1eb.json").write_bytes(encoded)
    dx = gradient(x, cells, pts)
    h = gradient(r["u"], cells, pts) @ np.linalg.inv(dx)
    dn = p2_derivatives(bary) @ DL
    u = r["u"][cells]
    hv = transpose(u - u[:, :1])[:, None] @ (
        dn @ transpose(np.linalg.inv(transpose(dn) @ (x[cells] - x[cells[:, :1]])[:, None]))
    )
    require(same_bits(hv + np.eye(3), w["deformation_gradient"]), "native F")
    f = np.eye(3) + h
    j = np.linalg.det(f)
    require(np.all(j > 0) and np.all(np.linalg.det(dx) > 0), "orientation")
    classical = (transpose(f) @ f - np.eye(3)) / 2
    stable = (h + transpose(h) + transpose(h) @ h) / 2
    exact = fixed_exact(h)

    def stress(e):
        return push(f, YOUNG * e, j)

    before, after = stress(er), stress(exact)
    historical = abs(sw - sr) > lim

    def compare(ref):
        mask = abs(sw - ref) > lim
        return dict(
            **stress_stats(sw, ref, lim),
            remaining=int((mask & historical).sum()),
            removed=int((historical & ~mask).sum()),
            added=int((mask & ~historical).sum()),
            per_component=mask.sum(axis=(0, 1)).tolist(),
        )

    trials = {
        key: compare(v)
        for key, v in dict(
            historical=sr, control=before, corrected=after, classical=stress(classical), stable=stress(stable)
        ).items()
    }
    require(
        len(table) == 768
        and trials["historical"]["outside_components"] == 768
        and trials["corrected"]["outside_components"] == 0,
        "sealed regression",
    )
    residual = abs(sw - after)
    idx = np.unravel_index((residual / lim).argmax(), sw.shape)
    e, k, i, t = map(int, idx)

    def worst(mask):
        return [[int(a), int(b), "xyz"[i] + "xyz"[j]] for a, b, i, j in np.argwhere(mask)]

    summary = dict(
        reference="C48-R1-fixed-H",
        historical="FAIL",
        qualification="NONE",
        provenance_sha256=sha(out / "provenance.json"),
        native_sha256=receipt["site_npz_sha256"],
        trials=trials,
        gradient_delta=maximum(h - hv),
        det_dx_min=float(np.linalg.det(dx).min()),
        J_delta=maximum(j - jr),
        archive_E_asymmetry=maximum(er - transpose(er)),
        E_binary_delta=maximum(stable - classical),
        E_exact_delta=0,
        E_classical_error=maximum(classical - exact),
        E_stable_error=maximum(stable - exact),
        E_ref_error=maximum(er - exact),
        E_ref_error_ij=abs(er - exact).max(axis=(0, 1)).tolist(),
        sigma_formula_delta_Pa=maximum(stress(stable) - stress(classical)),
        sigma_control_vs_archive=stress_stats(before, sr, lim),
        sigma_corrected_vs_oracle=stress_stats(after, oracle["rational_sigma_Pa"], lim),
        changed_by_control=worst(historical ^ (abs(sw - before) > lim)),
        remaining=worst(residual > lim),
        worst_remaining_ratio=dict(
            cell=e,
            q=k,
            ij="xyz"[i] + "xyz"[t],
            X=w["q_coordinates_m"][e, k].tolist(),
            delta_Pa=float(residual[idx]),
            limit=float(lim[idx]),
        ),
        max_residual_per_component_Pa=residual.max(axis=(0, 1)).tolist(),
    )
    target = out / "C48-R1-fixed-H.npz"
    with target.open("xb") as stream:
        np.savez_compressed(
            stream,
            identifier=summary["reference"],
            primary_sha256=journal["sha256"],
            provenance_sha256=summary["provenance_sha256"],
            step=471,
            p=1.5,
            cell_qf_id=np.arange(len(cells)),
            archive_row=rows,
            archive_q=q,
            X_m=w["q_coordinates_m"],
            H=h,
            F=f,
            J=j,
            E_GL=exact,
            sigma_Pa=after,
            control_sigma_Pa=before,
            limit_Pa=lim,
            historical_mask=historical,
        )
    summary["reference_sha256"] = sha(target)
    dump(out / "contrast.json", summary)
    print(summary["trials"]["corrected"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    main(parser.parse_args().out.resolve())
