"""Read the four rejected payloads alongside the four returned states. No product import.

The original ledger, qualification decisions and first summary are immutable.
Only the frozen readers are used for the numerical comparisons.
"""

import csv
import math
from pathlib import Path
import shutil
import sys
import tempfile
import numpy as np


def audit_only(src, dest):
    """Second implementation using all eight CSR matrices, including refused payloads."""
    import crosscheck
    from evidence import load, save

    checks = {}
    diagnostics = {}
    for c in load(src / "manifest.json")["cases"]:
        k = c["id"]
        root = src / k
        checks[k] = crosscheck.check(root)
        state = load(root / "native.json")
        with np.load(root / "primary.npz") as v, np.load(root / "elements.npz") as blocks:
            xyz, u, dofs, conn = (v[x] for x in ("xyz", "u", "dofs", "conn"))
            # Independent virtual rotations. Compare torque on true and projected arms.
            physical, projected, difference = [], [], []
            for i, face in enumerate(conn):
                n = np.asarray(state["element_results"][i]["local_frame"][2])
                pts = xyz[face]
                centre = np.mean(pts, axis=0)
                offset = np.outer((pts - centre) @ n, n)
                acts = blocks["Ke"][i]
                disp = u[dofs[face].ravel()]
                r = np.asarray([math.fsum(a * b for a, b in zip(row, disp)) for row in acts]).reshape(-1, 6)
                for store, x, with_couples in (
                    (physical, pts, True),
                    (projected, pts - offset, True),
                    (difference, offset, False),
                ):
                    store.append(
                        [
                            math.fsum(np.sum(np.cross(axis, x) * r[:, :3], axis=1))
                            + (math.fsum(r[:, 3:] @ axis) if with_couples else 0.0)
                            for axis in np.eye(3)
                        ]
                    )

            def total(rows):
                return np.array([math.fsum(a) for a in zip(*rows)])

            f = v["f"][dofs]
            r = v["reactions"][dofs]

            def torque(vectors):
                return total(vectors[:, 3:] + np.cross(xyz, vectors[:, :3]))

            residual = v["native_residual"].copy()
            residual[v["fixed"]] = 0
            free_m = torque(residual[dofs])
            ma, mr = torque(f), torque(r)
            norm = np.linalg.norm
            val = norm(ma + mr) / max(norm(ma), norm(mr), 1.0)
            native = state["audit"]["equilibrium"]["moment_balance_relative_error"]
            assert abs(val - native) < 1e-12
            units = 4.4482216152605 * 0.3048
            diagnostics[k] = dict(
                native_moment=native,
                true_Nm=total(physical),
                projected_Nm=total(projected),
                offsets_Nm=total(difference),
                free_residual_Nm=free_m,
                external_Nm=ma + mr,
                closure_with_offsets=norm(ma + mr + free_m - total(difference)) / units,
                torque_vs_Ke=norm(ma + mr + free_m - total(physical)) / units,
                native_vs_physical=val - checks[k]["moment"],
            )
    save(dest / "crosscheck.json", checks)
    save(dest / "torque.json", diagnostics)


def copy_inputs(src, root):
    from evidence import load, sha

    cases = load(src / "manifest.json")["cases"]
    for c in cases:
        k = c["id"]
        folder = root / k
        folder.mkdir()
        record = load(src / k / "receipt.json")
        assert record["attempts"] == 1
        for filename, digest in record["files"].items():
            if filename == "junit.xml":
                continue  # redacted hostname, no numerical data
            assert sha(src / k / filename) == digest, filename
        for name in (
            "K.npz",
            "primary.npz",
            "elements.npz",
            "native.json",
            "reduced.npz",
            "observation.json",
            "product.json",
            "api.json",
            "export.json",
            "started.json",
            "receipt.json",
        ):
            shutil.copyfile(src / k / name, folder / name)
        shutil.copytree(src / "models" / k, root / "models" / k)
        for job in (k, "post-" + k):
            receipt = src / "jobs" / job / "receipt.json"
            if receipt.exists():
                out = root / "jobs" / job
                out.mkdir(parents=True)
                shutil.copyfile(receipt, out / "receipt.json")
    return cases


def tables(src, dest):
    from evidence import load, save
    from post import analyze
    from summarize import ledger, compare, plots
    from geometry import table
    from replay import compare as equivalent

    checks = load(dest / "crosscheck.json")
    torque = load(dest / "torque.json")
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for c in copy_inputs(src, root):
            k = c["id"]
            folder = root / k
            data = analyze(root, k, write_tables=True)
            save(folder / "metrics.json", data)
            row = ledger(root, c, checks)
            audit = load(folder / "native.json")["audit"]
            api = load(folder / "api.json")
            failed = [x for x in audit["checks"] if x["status"] == "FAIL"]
            blocked = api.get("exception") == "QualificationGateError"
            assert (blocked and row["state"] == "REFUSED_OR_ERROR") or (api["state"] == "RETURNED" and not blocked)
            row["ledger_state"] = row["state"]
            row["serialized_status"] = row["api"]
            row["source"] = "exception.result" if blocked else "returned"
            row["api"] = "REFUSED" if blocked else api["status"]
            row["state"] = "REFUSED" if blocked else "RETURNED"
            row["audit_failures"] = ",".join(x["name"] for x in failed)
            row["native_moment"] = torque[k]["native_moment"]
            row["distance_only"] = row["accuracy"]
            row["threshold_applicable"] = not blocked and c["mesh"] == "M2"
            if blocked:
                assert row["verdict"] == "FAIL" and row["audit_failures"] == "equilibrium:global_moment_balance"
                row["accuracy"] = "NOT_VERIFIED"
            else:
                equivalent(load(src / k / "metrics.json"), load(folder / "metrics.json"), k)
                equivalent(load(src / "crosscheck.json")[k], checks[k], k)
            data["public_disposition"] = row["api"]
            data["audit_failures"] = failed
            data["native"]["serialized_status"] = data["native"].pop("api")
            data["native"]["api"] = row["api"]
            data["point"]["distance_only"] = data["point"].pop("accuracy")
            data["point"]["accuracy"] = row["accuracy"]
            (dest / k).mkdir()
            save(dest / k / "metrics.json", data)
            for name in ("energy.csv", "support.csv"):
                shutil.copyfile(folder / name, dest / k / name)
            rows.append(row)
        pairs = compare(root, rows)
        for group, item in pairs.items():
            item["includes_refused"] = not group.startswith("MITC3")
        out = dest / "summary"
        out.mkdir()
        save(out / "results.json", dict(cells=rows, comparisons=pairs))
        cols = list(dict.fromkeys(k for r in rows for k in r))
        table(out / "results.csv", [{k: r.get(k) for k in cols} for r in rows])
        plots(root, rows, out)
        for name in ("deformed.svg", "distances.svg"):
            path = out / name
            text = (
                path.read_text(encoding="utf-8")
                .replace("◆ MITC4", "◆ MITC4 refusé")
                .replace('x="924" y="43"', 'x="907" y="43"')
                .replace("Vues obliques du voile pré-vrillé", "Poutre pré-vrillée · MITC4 refusé par l’API")
            )
            path.write_text(text, encoding="utf-8", newline="\n")


def validate_tables(src, dest):
    from evidence import load, save
    from geometry import table
    from validate import verify

    doc = load(dest / "summary/results.json")
    with (dest / "summary/results.csv").open(encoding="utf-8", newline="") as f:
        csv_rows = list(csv.DictReader(f))
    assert len(csv_rows) == len(doc["cells"]) == 8
    for row, text in zip(doc["cells"], csv_rows):
        k = row["id"]
        for key, val in row.items():
            assert text[key] == ("" if val is None else str(val))
        api = load(src / k / "api.json")
        rejected = api["state"] != "RETURNED"
        assert row["api"] == ("REFUSED" if rejected else "PASS")
        assert not rejected or (row["accuracy"] == "NOT_VERIFIED" and not row["balance_pass"])
        if not rejected:
            assert row["accuracy"] == row["distance_only"]
        # The frozen verifier checks the numerical threshold only. Its temporary
        # input uses the distance classification, never an API acceptance claim.
        row["accuracy"] = row["distance_only"]
        text["accuracy"] = text["distance_only"]
        assert row["api"] != "REFUSED" or api["exception"] == "QualificationGateError"
        m = load(dest / k / "metrics.json")
        assert m["public_disposition"] == row["api"]
        for j in ("residual", "force", "moment", "work"):
            assert (row[j] <= 1e-8) == (row["dyadic_" + j] <= 1e-8)
        assert (
            row["native_moment"]
            == load(src / k / "native.json")["audit"]["equilibrium"]["moment_balance_relative_error"]
        )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for r in doc["cells"]:
            k = r["id"]
            (root / k).mkdir()
            shutil.copyfile(src / k / "primary.npz", root / k / "primary.npz")
        shutil.copyfile(dest / "crosscheck.json", root / "crosscheck.json")
        out = root / "summary"
        out.mkdir()
        for filename in ("distances.svg", "deformed.svg"):
            path = dest / "summary" / filename
            assert "MITC4 refusé" in path.read_text(encoding="utf-8")
            shutil.copyfile(path, out / filename)
        save(out / "results.json", doc)
        table(out / "results.csv", csv_rows)
        result = verify(root)
    result["refusals"] = sum(1 for r in doc["cells"] if r["api"] == "REFUSED")
    result["public_statuses_checked"] = True
    save(dest / "validation.json", result)
    print(result)


if __name__ == "__main__":
    assert sys.flags.optimize == 0
    task, src, dest = sys.argv[1:]
    src, dest = Path(src).resolve(), Path(dest).resolve()
    sys.path.insert(0, str(src / "frozen/research/l02_b4"))
    assert dest != src and (src not in dest.parents or dest == src / "supplement")
    assert (src / "finished.json").is_file()
    {"audit": audit_only, "tables": tables, "verify": validate_tables}[task](src, dest)
