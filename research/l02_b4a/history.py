"""Read all archived MITC4 element operands, with no global operator."""

import csv
import hashlib
import io
import json
import zipfile

import numpy as np
from numpy.linalg import norm
from common import CASES, L, P, PARTS, PUBLIC, OUT, arrays, save


def same(a, b):
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


def wrench(x, g):
    return np.r_[g[:, :3].sum(0), (np.cross(x, g[:, :3]) + g[:, 3:]).sum(0)]


def rotations(x, scaled, scale, largest):
    ratios = []
    for a in np.eye(3):
        q = np.c_[np.cross(a, x), np.tile(a, (4, 1))].ravel() / scale
        ratios.append(norm(scaled @ q) / (norm(q) * largest))
    return max(ratios)


def readback(element):
    summary = {}
    with zipfile.ZipFile(PUBLIC) as z:
        old = json.loads(z.read("campaign/supplement/torque.json"))
        results = json.loads(z.read("campaign/supplement/summary/results.json"))["cells"]
        for key in CASES:
            row = next(r for r in results if r["id"] == key)
            assert row["source"] == "exception.result" and row["api"] == "REFUSED"
            assert (
                row["audit_failures"] == "equilibrium:global_moment_balance" and row["accuracy"] == "NOT_VERIFIED"
            )
            root = "campaign/" + key + "/"
            actual = json.loads(z.read(root + "native.json"))
            assert json.loads(z.read(root + "api.json"))["exception"] == "QualificationGateError"
            p = arrays(z, key + "/primary")
            b = arrays(z, key + "/elements")
            pre = arrays(z, "models/" + key + "/preflight")
            for k in ("xyz", "dofs", "fixed", "conn"):
                assert np.array_equal(pre[k], p[k])
            xyz, dofs, f, u, r = p["xyz"], p["dofs"], p["f"], p["u"], p["reactions"]
            assert np.array_equal(p["native_internal"] - f, p["native_residual"])
            assert np.array_equal(r[p["fixed"]], p["native_residual"][p["fixed"]])
            assert not r[p["free"]].any() and np.array_equal(f, p["audit_f"])
            residual = p["native_residual"].copy()
            residual[p["fixed"]] = 0
            load, support, free = [wrench(xyz, v[dofs]) for v in (f, r, residual)]
            ext = load + support
            previous = list(
                csv.DictReader(io.StringIO(z.read("campaign/supplement/" + key + "/energy.csv").decode()))
            )
            warps = list(csv.DictReader(io.StringIO(z.read("campaign/models/" + key + "/warping.csv").decode())))
            n = len(p["conn"])
            assert len(previous) == len(warps) == n == row["elements"]
            matches = dict.fromkeys((*PARTS, "Ke", "frame"), 0)
            details = []
            modes = []
            errors = []
            for e, face in enumerate(p["conn"]):
                x = xyz[face]
                R, xy = element.project_to_local_midplane(x)
                export = np.asarray(actual["element_results"][e]["local_frame"])
                matches["frame"] += int(same(R, pre["native_frames"][e]) and same(R, export))
                idx = dofs[face].ravel()
                assert np.array_equal(idx, b["indices"][e])
                native = element.stiffness_local_components(xy)
                for k in PARTS:
                    matches[k] += int(same(native[k], b[k][e]))
                K = b["Ke"][e]
                matches["Ke"] += int(same(K, element.stiffness(x)))
                c = x.mean(0)
                xp = c + xy @ R[:2]
                offset = x - xp
                g = (K @ u[idx]).reshape(4, 6)
                moment = np.cross(offset, g[:, :3]).sum(0)
                h = max(norm(np.roll(x, -1, axis=0) - x, axis=1))
                scale = np.tile([1.0, 1.0, 1.0, 1 / h, 1 / h, 1 / h], 4)
                S = K * np.outer(scale, scale)
                eig = np.linalg.eigvalsh(0.5 * (S + S.T))
                s = max(abs(eig))
                d = np.outer((x - c) @ R[2], R[2])
                ra = rotations(x - c, S, scale, s)
                rp = rotations(x - c - d, S, scale, s)
                nulls = int(sum(abs(eig) <= s * 1e-10))
                neg = int(sum(eig < -s * 1e-10))
                ref = previous[e]
                assert (
                    int(ref["element"]) == e
                    and int(ref["zero_count"]) == nulls == 6
                    and int(ref["negative_count"]) == neg == 0
                )
                a = (u[idx].reshape(8, 3) @ R.T).ravel()
                energies = [0.5 * a @ (b[k][e] @ a) for k in PARTS]
                errors.append(
                    [
                        abs(ra - float(ref["rigid_actual"])),
                        abs(rp - float(ref["rigid_projected"])),
                        np.max(abs(offset - d)),
                        abs(norm(offset, axis=1).max() - float(warps[e]["max_abs_m"])),
                        max(abs(value - float(ref[k])) for value, k in zip(energies, PARTS)),
                    ]
                )
                details.append((x, xp, g, moment, wrench(x, g), wrench(xp, g), energies))
                modes.append([ra, rp, nulls, neg])
            data = dict(
                zip(
                    ("x", "xp", "action", "offset_moment", "physical", "projected", "parts_J"),
                    map(np.array, zip(*details)),
                )
            )
            np.savez_compressed(OUT / (key + ".npz"), **data, rigid=np.array(modes), conn=p["conn"])
            pred = data["offset_moment"].sum(0)
            phys = data["physical"].sum(0)
            plane = data["projected"].sum(0)
            gap = ext[3:] + free[3:] - pred
            ratios = np.max(modes, axis=0)[:2]
            reference = old[key]
            comparison = max(
                norm(v - reference[name]) / (P * L)
                for v, name in [
                    (ext[3:], "external_Nm"),
                    (free[3:], "free_residual_Nm"),
                    (pred, "offsets_Nm"),
                    (phys[3:], "true_Nm"),
                    (plane[3:], "projected_Nm"),
                ]
            )
            maxerr = np.max(errors, axis=0)
            native = actual["audit"]["equilibrium"]["moment_balance_relative_error"]
            assert native == reference["native_moment"]
            closure = norm(gap) / (P * L)
            summary[key] = dict(
                api="REFUSED",
                source="exception.result",
                accuracy="NOT_VERIFIED",
                blocking=row["audit_failures"],
                elements=n,
                identical=matches,
                raw_Ke_sha256=hashlib.sha256(b["Ke"].tobytes()).hexdigest(),
                load=load,
                support=support,
                external=ext,
                free=free,
                native_ratio=native,
                replay_ratio=norm(ext[3:]) / (P * L),
                projected=plane,
                physical=phys,
                delta_Nm=pred,
                gap_Nm=gap,
                closure=closure,
                closure_B4=reference["closure_with_offsets"],
                max_vector_gap_B4_PL=comparison,
                force_ratio=norm(ext[:3]) / P,
                rigid_max=ratios,
                max_gaps=dict(zip(("rigid", "rigid_projected", "offset_m", "warp_m", "energy_J"), maxerr)),
                passed=bool(
                    min(matches.values()) == n
                    and max(maxerr[:2]) <= 1e-10
                    and max(maxerr[2:4]) <= 1e-14
                    and max(
                        closure,
                        comparison,
                        norm(plane[3:]) / (P * L),
                        abs(norm(ext[3:]) / (P * L) - row["moment"]),
                    )
                    <= 1e-8
                ),
            )
    save("history.json", summary)
    return all(v["passed"] for v in summary.values())
