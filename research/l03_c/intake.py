"""Authenticate the product wheel and transfer the archived L01 coarse trajectory."""
import base64
import csv
import hashlib
import importlib.metadata
import io
import json
import platform
import subprocess
import sys
import zipfile
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ARCHIVES, BASE, CELL, COARSE_BASE, HERE, MODEL_BLOB, MODEL_PATH, REPO, ROOT, SOURCE_TREE, WHEEL
from common import WHEEL_NAME, read, save, sha


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPO), *args])


def digest(content):
    return hashlib.sha256(content).hexdigest()


def blob(content):
    return hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()


def members(wheel):
    with zipfile.ZipFile(io.BytesIO(wheel)) as archive:
        content = {name: archive.read(name) for name in archive.namelist() if not name.endswith("/")}
    record, = [name for name in content if name.endswith(".dist-info/RECORD")]
    rows = list(csv.reader(io.StringIO(content.pop(record).decode())))
    assert {row[0] for row in rows} == {*content, record}
    for path, hash_value, length in rows:
        if path == record:
            assert hash_value == length == ""
        else:
            assert len(content[path]) == int(length)
            assert hash_value == "sha256=" + base64.urlsafe_b64encode(
                hashlib.sha256(content[path]).digest()).decode().rstrip("=")
    return content


def archive(name):
    return zipfile.ZipFile(ROOT / (name + ".zip"))


def retain(name, data):
    (HERE / "evidence" / name).write_bytes(data)


def authenticate():
    assert not git("diff", "--name-only", COARSE_BASE, BASE, "--", ":!research")
    assert [git("rev-parse", sha_ + ":src").decode().strip() for sha_ in (COARSE_BASE, BASE)] == [SOURCE_TREE] * 2
    artifact_proof = {}
    for name, (run, item, digest_) in ARCHIVES.items():
        path = ROOT / (name + ".zip")
        assert sha(path) == digest_, name
        artifact_proof[name] = dict(run=run, id=item, sha256=digest_)
    source = git("show", f"{BASE}:{MODEL_PATH}")
    assert git("show", f"{COARSE_BASE}:{MODEL_PATH}") == source and blob(source) == MODEL_BLOB
    with archive("fallback-manifest") as z:
        old_manifest_bytes = z.read("manifest.json")
        old_manifest = json.loads(old_manifest_bytes)
    with archive("c-manifest") as z:
        new_manifest = json.loads(z.read("manifest.json"))
    with archive("fallback-wheel") as z:
        old_wheel = z.read("direct/" + WHEEL_NAME)
        old_report = json.loads(z.read("report.json"))
    with archive("c-wheel") as z:
        new_wheel = z.read("direct/" + WHEEL_NAME)
        new_report = json.loads(z.read("report.json"))
    for source_sha, report, manifest, wheel in [(COARSE_BASE, old_report, old_manifest, old_wheel),
                                                (BASE, new_report, new_manifest, new_wheel)]:
        tree = git("rev-parse", source_sha + "^{tree}").decode().strip()
        assert report["source_sha"] == manifest["sha"] == source_sha
        assert report["source_tree"] == manifest["tree"] == tree
        assert digest(wheel) == manifest["wheels"][CELL]["direct"]["sha256"]
        assert any(record["sha256"] == digest(wheel) for record in report["artifacts"])
    assert digest(new_wheel) == WHEEL
    wheel_path = ROOT / "ci-wheel/direct" / WHEEL_NAME
    assert sha(wheel_path) == WHEEL
    payload = members(new_wheel)
    assert payload == members(old_wheel)
    assert old_manifest["source_files_sha256"][MODEL_PATH] == digest(source)
    with archive("fallback-result") as z:
        path = "l01-suite/direct/tet4_newmark/"
        receipt_bytes = z.read(path + "receipt.json")
        receipt = json.loads(receipt_bytes)
        assert receipt["cell"] == CELL and receipt["source_commit"] == COARSE_BASE
        assert receipt["source_tree"] == old_manifest["tree"] and receipt["manifest_sha256"] == digest(old_manifest_bytes)
        assert receipt["wheel_sha256"] == digest(old_wheel) and receipt["failure"] is None
        assert receipt["run_id"] == old_manifest["run_id"] and receipt["run_attempt"] == old_manifest["run_attempt"]
        assert receipt["nodeid"] == "tests/l01/test_native_remaining.py::test_installed_wheel_witness[tet4_newmark]"
        assert receipt["supervisor"]["exit_code"] == receipt["supervisor"]["active_processes_after"] == 0
        assert not receipt["supervisor"]["stop_reason"]
        assert digest(z.read("l01-preflight/preflight.json")) == receipt["preflight_sha256"]
        assert receipt["input_working_sha256_before"][MODEL_PATH] in (digest(source), digest(source.replace(b"\n", b"\r\n")))
        assert receipt["input_working_sha256_before"][MODEL_PATH] == receipt["input_working_sha256_after"][MODEL_PATH]
        for name, expected in receipt["outputs_sha256"].items():
            data = z.read(path + name)
            assert digest(data) == expected
        result_bytes = z.read(path + "primary/result.json")
        archived_identity = json.loads(z.read(path + "primary/identity.json"))
        assert all(value.startswith(archived_identity["prefix"] + "\\Lib\\site-packages\\")
                   for value in archived_identity["origins"].values())
        restart_dir = "l01-suite/direct/tet4_restart/"
        restart_receipt = json.loads(z.read(restart_dir + "receipt.json"))
        assert restart_receipt["manifest_sha256"] == digest(old_manifest_bytes)
        restart_reserved = {}
        for variant in ("continuous", "resumed"):
            name = f"primary/{variant}-result.json"
            content = z.read(restart_dir + name)
            assert digest(content) == restart_receipt["outputs_sha256"][name]
            run = json.loads(content)
            restart_reserved[variant] = dict(
                sha256=digest(content), run_verdict=run["run_verdict"],
                warnings=run["qualification_summary"]["warnings"],
                terminal_free_residual_N=run["audit"]["equilibrium"]["free_residual_norm"],
            )
    retain("L01_COARSE_RESULT.json", result_bytes)
    retain("L01_COARSE_RECEIPT.json", receipt_bytes)
    retain("L01_COARSE_MANIFEST.json", old_manifest_bytes)
    save(HERE / "evidence/L01_COARSE_IDENTITY.json", archived_identity)
    save(HERE / "evidence/L01_RESTART_WARNING.json", restart_reserved)
    (HERE / "TET4_L01.json").write_bytes(source)
    data = read(HERE / "evidence/L01_COARSE_RESULT.json")
    solver = data["solver"]
    assert data["status"] == "PASS" and data["method"] == "newmark"
    assert solver["newmark_beta"] == 0.25 and solver["newmark_gamma"] == 0.5
    assert solver["time_step"] == 2e-5 and solver["step_count"] == 40
    assert solver["rayleigh_alpha"] == solver["rayleigh_beta"] == 0.0
    assert data["audit"]["boundary"]["free_indices"] == [3]
    assert data["audit"]["boundary"]["fixed_dof_count"] == 11
    assert len(solver["time_history"]) == len(solver["residual_history"]) == 40
    assert {"displacement", "velocity", "acceleration"} <= solver["time_history"][0]["probes"]["vertex_ux"].keys()
    retain("B1_ANALYTICAL_REFERENCE.json", git("show", f"{BASE}:research/l03_b1/ANALYTICAL_REFERENCE.json"))
    return payload, artifact_proof, old_report, new_report, restart_reserved


def main():
    payload, archive_proof, old_report, new_report, restart = authenticate()
    src = {path.removeprefix("src/"): meta.split()[2] for meta, path in (
        line.split("\t") for line in git("ls-tree", "-r", BASE, "--", "src").decode().splitlines())}
    prefix = Path(sys.prefix).resolve()
    site = Path(importlib.metadata.distribution("qf-solver").locate_file("")).resolve()
    assert site.is_relative_to(prefix) and not Path.cwd().is_relative_to(REPO)
    payload_hashes = {}
    for name, data in payload.items():
        installed = prefix / name.split(".data/data/", 1)[1] if ".data/data/" in name else site / name
        assert installed.resolve().is_relative_to(prefix) and installed.read_bytes() == data
        if name.startswith(("qf_solver/", "solveur/")):
            assert src[name] in (blob(data), blob(data.replace(b"\r\n", b"\n"))), name
        payload_hashes[name] = digest(data)
    save(HERE / "evidence/WHEEL_PAYLOAD_SHA256.json", payload_hashes)

    import qf_solver
    import solveur
    from solveur.core.analyses.dynamic_controls import rayleigh_damping_definition
    from solveur.core.analyses.dynamic import _validated_newmark_parameters
    from threadpoolctl import threadpool_info

    paths = {module.__name__: str(Path(module.__file__).resolve()) for module in (qf_solver, solveur)}
    assert all(Path(path).is_relative_to(site) for path in paths.values())
    assert qf_solver.__version__ == importlib.metadata.version("qf-solver") == "0.3.0"
    threads = threadpool_info()
    assert threads and all(pool["num_threads"] == 1 for pool in threads)

    witness = read(HERE / "TET4_L01.json")
    assert set(witness) == {"analysis", "nodes", "elements", "materials", "fixed_dofs"}
    original_dt = Decimal(str(witness["analysis"]["time_step"]))
    original_steps = witness["analysis"]["steps"]
    cases = []
    for factor in (1, 2, 4, 8):
        dt, steps = original_dt / factor, original_steps * factor
        natural = {"case": f"d{factor}", "factor": factor, "time_step": str(dt), "steps": steps,
                   "horizon_s": str(original_dt * original_steps), "source": "archived" if factor == 1 else "native"}
        filename = f"models/d{factor}.json"
        params = dict(witness["analysis"], time_step=float(dt), steps=steps)
        save(HERE / filename, dict(witness, analysis=params))
        model = qf_solver.load_model(HERE / filename)
        compatibility = qf_solver.preflight_model(model)
        compatibility.raise_for_error()
        parameters = model.analysis.parameters
        dt_product, steps_product, beta, gamma = _validated_newmark_parameters(parameters)
        damping = rayleigh_damping_definition(parameters)
        assert (dt_product, steps_product, beta, gamma) == (float(dt), steps, 0.25, 0.5)
        assert damping.alpha == damping.beta == 0 and not model.loads and not model.distributed_loads
        assert model.dof_manager().ndof == 12
        cases.append(dict(**natural, file=filename, sha256=sha(HERE / filename),
                          compatibility=[item.as_dict() for item in compatibility.results]))
    save(HERE / "CASES.json", cases)
    save(HERE / "PROVENANCE.json", dict(
        baseline=BASE, source_tree=SOURCE_TREE, baseline_tree=git("rev-parse", BASE+"^{tree}").decode().strip(),
        initial_remote_observed_utc="2026-12-15T21:00:59Z", l01_model_blob=MODEL_BLOB,
        model_sha256=sha(HERE / "TET4_L01.json"), installed_wheel_sha256=WHEEL, imports=paths,
        equal_archive_and_baseline_wheel_members=len(payload), archive_commit=COARSE_BASE,
        pipe_archives=archive_proof, coarsest_disposition="AUTHENTICATED_TRANSFER",
        archived_build_install_dependencies=old_report["installs"]["direct"]["dependencies"],
        baseline_build_install_dependencies=new_report["installs"]["direct"]["dependencies"],
        replay_dependencies={dist.metadata["Name"]: dist.version for dist in importlib.metadata.distributions()},
        restart_warnings_preserved=restart, python=sys.version, platform=platform.platform(), blas_threads=threads,
        preflight_public_calls=0,
    ))
    print("Authenticated historical coarse result, identical installed payload, four admissible grids.")


if __name__ == "__main__":
    main()
