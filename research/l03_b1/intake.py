"""Authenticate existing L01 artifacts and the installed baseline wheel without a solve."""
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
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO, ROOT = HERE.parents[1], HERE.parents[2]
BASE = "cd30baa31fab2b03cc5b22014ca873d4825efb22"
HISTORICAL = "97dc84e80c8d24b9725672b2e3a12499a3157d91"
INITIAL = "923ddf7c0eb9158bb1dbbf99715319697796493f"
PR200 = "4a8e2f90cba1cd23b87fbdca4ee1889f06369b92"
FREEZE = "3b31fa9d813db141cac6299fa2bd430ea72812d5"
CELL = "windows-latest__3.13"
CASE = "tet4_modal_three"
WHEEL = "qf_solver-0.3.0-py3-none-any.whl"
MODEL = "tests/l01/tet4_modal_three.json"
ARTIFACTS = {
    "result": (49609538043, 16913723573, "ba9eea0435d535e1f3c41a17cbaeaab6a3100bf01b62b29d1c63208854d5de85"),
    "manifest": (49609538043, 16914236745, "05815dcda4ba9ff96b305a36f312ca1d4c75d58f3d15dbe18747c5d7fa3c9fb5"),
    "wheel": (49609538043, 16911984183, "a7d8aa0fac19659aaf8b50580e34f9641f36300c0bf5b7297609e830402d2080"),
    "review": (49609538043, 16913148436, "558042ab9c7afb86ed8b1a5c5cf4e5c59db6d0bae93abf178c37ec97a634f8ce"),
    "preflight": (49609538043, 16914346021, "c3578bcbc76026fb4685b97cfdab097399c37814e20d193b1a25a6e5bf74ccf7"),
    "baseline-result": (49616468985, 16918210913, "ac544eb1adbb389c327b41345e5c6a173f9f0b32d774248d3071f8a4c1485274"),
    "baseline-manifest": (49616468985, 16916099109, "e696ef61926f5ec24d2be977c14d00aeb83ef6c84d46dd964b4771c432cabca6"),
    "baseline-review": (49616468985, 16918500353, "5559e58d3cf9696228c6861d184ba81296d68d16e7ff3e074f499881a4ee8fe3"),
    "baseline-wheel": (49616468985, 16914834304, "a66182b981495bc8944912986caa63554c64b143181f981f4990b2a3ebfc7e00"),
    "initial-result": (49284142140, 16751092124, "bb93df76795a9c00c856badf5ead5c42abfb444584123e7f502526c39dfd6613"),
    "initial-manifest": (49284142140, 16750421784, "3572a18bf806a37eb7e7f0a8364b92eab63970b47fde88fa4aa0855db48917c0"),
    "initial-wheel": (49284142140, 16748812694, "f544907cd643263d8c18a659bd5160829d3983d754a71410f7676e3f6ea77c12"),
}


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def save(path, data):
    path.write_bytes((json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPO), *args])


def tree(commit):
    return git("rev-parse", commit + "^{tree}").decode().strip()


def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def wheel_entries(data):
    with zipfile.ZipFile(io.BytesIO(data)) as wheel:
        entries = {item.filename: wheel.read(item) for item in wheel.infolist() if not item.is_dir()}
    assert len(entries) > 400
    record = next(name for name in entries if name.endswith(".dist-info/RECORD"))
    rows = list(csv.reader(io.StringIO(entries.pop(record).decode())))
    assert {row[0] for row in rows} == {*entries, record} and len(rows) == len(entries) + 1
    for name, digest, size in rows:
        if name == record:
            assert digest == size == ""
        else:
            assert digest == "sha256=" + base64.urlsafe_b64encode(
                hashlib.sha256(entries[name]).digest()).decode().rstrip("=")
            assert int(size) == len(entries[name])
    return entries


def verify_case(zip_path, manifest_blob, commit, model, route, evidence, prefix):
    manifest = json.loads(manifest_blob)
    assert manifest["sha"] == commit and manifest.get("tree", manifest["merge_tree"]) == tree(commit)
    name = f"l01-suite/{route}/{CASE}/"
    with zipfile.ZipFile(zip_path) as bundle:
        receipt_bytes = bundle.read(name + "receipt.json")
        receipt = json.loads(receipt_bytes)
        assert receipt["run_id"] == manifest["run_id"] and receipt["run_attempt"] == manifest["run_attempt"]
        assert receipt["manifest_sha256"] == sha(manifest_blob)
        assert receipt["source_commit"] == commit and receipt["source_tree"] == tree(commit)
        assert receipt["nodeid"] == "tests/l01/test_native_remaining.py::test_installed_wheel_witness[tet4_modal_three]"
        assert receipt["cell"] == CELL and receipt["wheel_sha256"] == manifest["wheels"][CELL][route]["sha256"]
        assert manifest["source_files_sha256"][MODEL] == sha(model)
        working_sha = receipt["input_working_sha256_before"][MODEL]
        assert working_sha in (sha(model), sha(model.replace(bytes([10]), bytes([13, 10]))))
        assert receipt["input_working_sha256_after"][MODEL] == working_sha
        assert receipt["failure"] is None and receipt["supervisor"]["active_processes_after"] == 0
        assert receipt["supervisor"]["exit_code"] == 0 and not receipt["supervisor"]["stop_reason"]
        for file, digest in receipt["outputs_sha256"].items():
            data = bundle.read(name + file)
            assert sha(data) == digest
            (evidence / (prefix + "-" + file.replace("/", "-"))).write_bytes(data)
        (evidence / (prefix + "-receipt.json")).write_bytes(receipt_bytes)
    identity = json.loads((evidence / (prefix + "-primary-identity.json")).read_bytes())
    assert identity["version"] == "0.3.0"
    assert all(value.startswith(identity["prefix"] + "\\Lib\\site-packages\\") for value in identity["origins"].values())
    return receipt


def main():
    evidence = HERE / "evidence"
    evidence.mkdir(exist_ok=True)
    artifact_proof = {}
    for name, (run, artifact_id, digest) in ARTIFACTS.items():
        data = (ROOT / (name + ".zip")).read_bytes()
        assert sha(data) == digest, name
        artifact_proof[name] = dict(run=run, id=artifact_id, sha256=digest, bytes=len(data))
    model = (HERE / "TET4_MODAL_THREE.json").read_bytes()
    model_blob = git_blob(model)
    assert model_blob == "cefe3e5a590e871434deb9ff6610b6bc3dc71503"
    for commit in (BASE, HISTORICAL, INITIAL):
        assert git("show", f"{commit}:{MODEL}") == model
    assert git("diff", "--name-only", HISTORICAL, BASE, "--", ":!research") == b""
    assert subprocess.run(["git", "-C", str(REPO), "merge-base", "--is-ancestor", PR200, BASE]).returncode == 1
    frozen = {}
    for name in ("ANALYTICAL_REFERENCE.json", "ANALYTICAL_REFERENCE.md", "CRITERIA.json",
                 "PROTOCOL.md", "oracle.py", "TET4_MODAL_THREE.json"):
        data = (HERE / name).read_bytes()
        assert git("show", f"{FREEZE}:research/l03_b1/{name}") == data
        frozen[name] = sha(data)

    with zipfile.ZipFile(ROOT / "manifest.zip") as archive:
        manifest = archive.read("manifest.json")
    with zipfile.ZipFile(ROOT / "initial-manifest.zip") as archive:
        initial_manifest = archive.read("manifest.json")
    (evidence / "L01-97-manifest.json").write_bytes(manifest)
    (evidence / "L01-initial-manifest.json").write_bytes(initial_manifest)
    historical_receipt = verify_case(ROOT / "result.zip", manifest, HISTORICAL, model, "direct", evidence, "L01-97-direct")
    verify_case(ROOT / "result.zip", manifest, HISTORICAL, model, "from-sdist", evidence, "L01-97-sdist")
    verify_case(ROOT / "initial-result.zip", initial_manifest, INITIAL, model, "direct", evidence, "L01-initial-direct")

    with zipfile.ZipFile(ROOT / "baseline-manifest.zip") as archive:
        baseline_manifest = archive.read("manifest.json")
    (evidence / "BASELINE-manifest.json").write_bytes(baseline_manifest)
    baseline_receipt = verify_case(ROOT / "baseline-result.zip", baseline_manifest, BASE, model, "direct", evidence, "BASELINE-direct")
    with zipfile.ZipFile(ROOT / "baseline-result.zip") as archive:
        baseline_preflight = archive.read("l01-preflight/preflight.json")
    assert sha(baseline_preflight) == baseline_receipt["preflight_sha256"]
    (evidence / "BASELINE-preflight.json").write_bytes(baseline_preflight)
    with zipfile.ZipFile(ROOT / "baseline-review.zip") as archive:
        (evidence / "BASELINE-matrix-review.json").write_bytes(archive.read("matrix.json"))

    baseline_file = ROOT / "baseline-wheel/direct" / WHEEL
    wheel_data = baseline_file.read_bytes()
    assert sha(wheel_data) == baseline_receipt["wheel_sha256"]
    baseline = wheel_entries(wheel_data)
    with zipfile.ZipFile(ROOT / "baseline-wheel.zip") as archive:
        assert archive.read(f"direct/{WHEEL}") == wheel_data
        baseline_build = json.loads(archive.read("report.json"))
    assert baseline_build["source_sha"] == BASE and baseline_build["source_tree"] == tree(BASE)
    assert any(row["sha256"] == sha(wheel_data) for row in baseline_build["artifacts"])
    with zipfile.ZipFile(ROOT / "wheel.zip") as archive:
        direct = archive.read(f"direct/{WHEEL}")
        sdist = archive.read(f"from-sdist/{WHEEL}")
        historical_build = json.loads(archive.read("report.json"))
    assert historical_build["source_sha"] == HISTORICAL and historical_build["source_tree"] == tree(HISTORICAL)
    historic_wheels = json.loads(manifest)["wheels"][CELL]
    assert sha(direct) == historic_wheels["direct"]["sha256"]
    assert sha(sdist) == historic_wheels["from-sdist"]["sha256"]
    assert baseline == wheel_entries(direct)
    assert baseline == wheel_entries(sdist)
    with zipfile.ZipFile(ROOT / "initial-wheel.zip") as archive:
        initial_wheel = archive.read(f"direct/{WHEEL}")
    assert sha(initial_wheel) == json.loads(initial_manifest)["wheels"][CELL]["direct"]["sha256"]
    old_entries = wheel_entries(initial_wheel)
    initial_changed = sorted(name for name in old_entries.keys() | baseline.keys()
                             if old_entries.get(name) != baseline.get(name))
    for label, digest in (("baseline", sha(wheel_data)), ("L01-97-direct", sha(direct)),
                          ("L01-97-sdist", sha(sdist)), ("L01-initial-direct", sha(initial_wheel))):
        print(label, digest)

    src = {}
    for line in git("ls-tree", "-r", BASE, "--", "src").decode().splitlines():
        metadata, name = line.split("\t")
        src[name.removeprefix("src/")] = metadata.split()[2]
    book = importlib.metadata.distribution("qf-solver")
    assert book.version == "0.3.0"
    prefix_path = Path(sys.prefix).resolve()
    site_path = Path(book.locate_file("")).resolve()
    assert site_path.is_relative_to(prefix_path) and not Path.cwd().is_relative_to(REPO)
    payload = {}
    for name, content in baseline.items():
        installed = (prefix_path / name.split(".data/data/", 1)[1] if ".data/data/" in name else site_path / name)
        assert installed.resolve().is_relative_to(prefix_path)
        assert content == installed.read_bytes(), name
        if name.startswith(("qf_solver/", "solveur/")):
            assert src[name] in (git_blob(content), git_blob(content.replace(b"\r\n", b"\n"))), name
        payload[name] = sha(content)
    import qf_solver
    import solveur
    from threadpoolctl import threadpool_info
    origins = {module.__name__: str(Path(module.__file__).resolve()) for module in (qf_solver, solveur)}
    assert all(Path(file).is_relative_to(site_path) for file in origins.values())
    assert all(callable(getattr(qf_solver, name)) for name in ("load_model", "solve_model", "save_result"))
    threads = threadpool_info()
    assert threads and all(pool["num_threads"] == 1 for pool in threads)

    with zipfile.ZipFile(ROOT / "preflight.zip") as archive:
        name, = [name for name in archive.namelist() if name.endswith("/preflight.json") or name == "preflight.json"]
        prior_preflight = archive.read(name)
    assert json.loads(prior_preflight)["manifest_sha256"] == sha(manifest)
    with zipfile.ZipFile(ROOT / "result.zip") as archive:
        preflight = archive.read("l01-preflight/preflight.json")
    assert sha(preflight) == historical_receipt["preflight_sha256"]
    (evidence / "L01-97-preflight.json").write_bytes(preflight)
    with zipfile.ZipFile(ROOT / "review.zip") as archive:
        name, = [name for name in archive.namelist() if name.endswith("/matrix.json") or name == "matrix.json"]
        (evidence / "L01-97-matrix-review.json").write_bytes(archive.read(name))
    save(evidence / "BASELINE-build.json", baseline_build)
    save(evidence / "L01-97-build.json", historical_build)
    save(evidence / "WHEEL-PAYLOAD.json", payload)
    save(HERE / "PROVENANCE.json", dict(
        baseline=BASE, baseline_tree=tree(BASE), src_tree=git("rev-parse", BASE + ":src").decode().strip(),
        start_remote_observed_utc="2026-12-15T18:39:51Z (immediately before clean fetch)",
        freeze_commit=FREEZE, frozen_sha256=frozen, model_git_blob=model_blob, model_sha256=sha(model),
        archive_artifacts=artifact_proof, historical_commit=HISTORICAL, historical_tree=tree(HISTORICAL),
        initial_commit=INITIAL, initial_tree=tree(INITIAL), initial_differing_payload_members=initial_changed,
        archived_wheel_sha256=sha(direct), baseline_wheel_sha256=sha(wheel_data),
        matching_wheel_members_excluding_record=len(payload),
        installed_origins=origins, installed_prefix=str(prefix_path), python=sys.version, platform=platform.platform(),
        installed_dependencies={d.metadata["Name"]: d.version for d in importlib.metadata.distributions()},
        blas_threadpools=threads, public_api="qf_solver.load_model → qf_solver.solve_model → qf_solver.save_result",
        local_public_modal_calls=0, local_other_public_calls=0, excluded_pr_200_head=PR200,
    ))


if __name__ == "__main__":
    main()
