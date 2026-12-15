"""Extract authenticated historical operands without solving or importing QF."""

from pathlib import Path
import sys, subprocess, zipfile, io, json, collections, shutil
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import H, R, I, check, sha, digest, load, save, encode, arr

check()
I.mkdir(exist_ok=True)


def blob(commit, path):
    return subprocess.check_output(["git", "-C", str(R), "show", commit + ":" + path])


def original():
    ref = "b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf"
    folder = "research/j23/transient_flexure_reference/"
    contract = load(R / folder / "contract.json")
    data = blob(ref, folder + "contract.json")
    assert digest(data) == contract["historical_contract_sha256"]
    (I / "original-contract.json").write_bytes(data)
    original = json.loads(data)
    case = H / "j23/case"
    for file, h in load(case / "manifest.json")["artifacts"].items():
        assert sha(case / file) == h
    for file, q in load(case / "qf/artifact_manifest.json")["files"].items():
        assert sha(case / "qf" / file) == q["sha256"]
    receipt = load(H / "j23/attempt-002/attempt.json")
    ex = H / "j23/attempt-002/execution-manifest.json"
    assert receipt["manifest_sha256"] == sha(ex) and receipt["exit_code"] == 0 and receipt["stop"] is None
    assert sha(case / "manifest.json") == load(ex)["case_manifest_sha256"]
    registry = {}
    for filename, d in original["input_artifacts"].items():
        if not filename.startswith("data/") or "animation" in filename:
            continue
        raw = blob(ref, folder + filename)
        assert digest(raw) == d
        target = I / Path(filename).name
        target.write_bytes(raw)
        registry[filename] = d
        print(
            filename,
            str({k: a.shape for k, a in arr(target).items()})[:910] if filename.endswith("npz") else list(load(target)),
        )
    for k in ("j13_tet10_8x4x4_model_inputs.npz", "j13_tet10_8x4x4_qf_history.npz"):
        assert load(case / "manifest.json")["inputs_and_tools"][k] == sha(I / k)
    for k in ("model.json", "node-map.csv", "element-map.csv", "transfer.npz"):
        shutil.copyfile(case / k, I / k)
    for k in ("sondes-uz.csv", "torseurs.csv", "maxima.csv"):
        shutil.copyfile(H / "replay03" / k, I / k)
    save(
        I / "j23-source.json",
        dict(
            source=ref,
            files=registry,
            case_manifest=sha(case / "manifest.json"),
            execution=sha(ex),
            attempt=sha(H / "j23/attempt-002/attempt.json"),
        ),
    )
    print("Transfer", {k: a.shape for k, a in arr(I / "transfer.npz").items()})


def history():
    owner = Path(sys.argv[1])
    assert sha(owner) == load(H / "owner-identity.json")["owner_sha256"]
    orig = load(R / "tests/l01/tet4_newmark.json")
    orig["analysis"]["steps"] = 1000
    save(I / "witness.json", orig)
    reg = []
    checks = collections.Counter()
    with zipfile.ZipFile(owner) as z:

        def read(n):
            return json.loads(z.read(n))

        receipts = [n for n in z.namelist() if "/l01-result-" in n and n.endswith("/receipt.json")]
        assert len(receipts) == 128
        for n in sorted(receipts):
            r = read(n)
            assert (
                r["run_id"] == 49284142140
                and r["state"] == "PASS"
                and r["source_commit"] == "923ddf7c0eb9158bb1dbbf99715319697796493f"
                and r["source_tree"] == "ebe19c6a0802b9865b3dc417a39b2829f3581943"
            )
            assert r["manifest_sha256"] == "3734609748a0cddfbd42b8cff9ae46f4bdbbe736b02c8b2be7eb6423231a57f6"
            verdicts = r["primary_check"]["run_verdicts"]
            checks["warning_cases"] += int("WARNING" in verdicts)
            checks["warning_outputs"] += verdicts.count("WARNING")
            checks["rejections"] += int("invalid_connectivity" in n)
            for name, h in r["outputs_sha256"].items():
                assert digest(z.read(n.rsplit("/", 1)[0] + "/" + name)) == h, name
            if "/tet4_restart/" not in n:
                continue
            base = n.rsplit("/", 1)[0] + "/primary/"
            model = read(base + "continuous-model.json")
            assert model == orig
            cp = z.read(base + "state.npz")
            cmp = read(base + "restart-comparison.json")
            assert digest(cp) == cmp["checkpoint_sha256"]
            with np.load(io.BytesIO(cp), allow_pickle=False) as f:
                meta = json.loads(str(f["metadata_json"].item()))
                state = [float(f[k][3]) for k in ("displacement", "velocity", "acceleration")]
                assert all(not np.any(np.delete(f[k], 3)) for k in ("displacement", "velocity", "acceleration"))
            step = meta["completed_step"]
            assert step == cmp["restart_step"] and meta["model_signature"] == cmp["checkpoint_model_signature"]
            for route in ["continuous", "resumed"]:
                name = base + route + "-result.json"
                d = read(name)
                a = d["audit"]
                s = d["solver"]
                assert a["boundary"]["free_indices"] == [3] and a["dof_map"][1]["dofs"]["UX"] == 3
                assert d["run_verdict"] == "WARNING" and s["restart_step"] == (0 if route == "continuous" else step)
                assert a["boundary"]["fixed_indices"] == [i for i in range(12) if i != 3]
                (e,) = a["element_audits"]
                assert e["global_dof_indices"] == list(range(12))
                vec = {v["name"]: {str(t["index"]): t["value"] for t in v["nonzero_entries"]} for v in a["vectors"]}
                mats = {q["name"]: q for q in a["matrices"]}
                assert mats["mass"]["diagonal_min"] == mats["mass"]["diagonal_max"] == 130.0
                assert mats["damping"]["nnz"] == 0 and mats["effective_stiffness"]["shape"] == [1, 1]
                assert s["rayleigh_alpha"] == s["rayleigh_beta"] == 0 and (s["newmark_beta"], s["newmark_gamma"]) == (
                    0.25,
                    0.5,
                )
                hist = []
                for row, res in zip(s["time_history"], s["residual_history"], strict=True):
                    assert res == row["dynamic_residual_norm"]
                    point = row["probes"]["vertex_ux"]
                    hist.append(
                        [
                            row["step"],
                            row["time"],
                            *[point[k] for k in ("displacement", "velocity", "acceleration")],
                            res,
                            row["total_energy"],
                        ]
                    )
                if route == "continuous":
                    ref = hist
                    assert ref[step - 1][2:5] == state
                else:
                    assert hist == ref[step:]
                pack = dict(
                    history=ref,
                    stiffness_column=[v for v in e["assembly_entries"] if v["global_col"] == 3],
                    m=mats["mass"]["diagonal_min"],
                    ke=mats["effective_stiffness"]["diagonal_min"],
                    vectors=vec,
                    equilibrium=a["equilibrium"],
                    check=next(c for c in a["checks"] if c["name"] == "equilibrium:free_relative_residual"),
                    dt=s["time_step"],
                    beta=s["newmark_beta"],
                    gamma=s["newmark_gamma"],
                    eff_max=s["linear_execution"]["max_relative_residual_norm"],
                )
                assert e["matrices"][0]["values"][3][3] == next(
                    v["value"] for v in pack["stiffness_column"] if v["global_row"] == 3
                )
                # All numerical histories must remain attributable, including suffixes.
                obj = encode(pack)
                key = digest(obj)
                (I / ("l01-" + key + ".json")).write_bytes(obj)
                reg.append(
                    dict(
                        cell=r["cell"],
                        wheel=n.split("/tet4_restart")[0].split("/")[-1],
                        route=route,
                        first=hist[0][0],
                        count=len(hist),
                        raw=digest(z.read(name)),
                        receipt=digest(z.read(n)),
                        wheel_sha256=r["wheel_sha256"],
                        checkpoint=meta,
                        checkpoint_sha256=digest(cp),
                        checkpoint_state=state,
                        comparison=digest(z.read(base + "restart-comparison.json")),
                        data=key,
                    )
                )
    assert len(reg) == 32
    save(I / "l01-index.json", dict(counts=dict(checks), records=reg))
    print("witnesses", len(reg), len({r["data"] for r in reg}), checks)


original()
history()
save(H / "input-hashes.json", {f.name: sha(f) for f in I.iterdir()})
