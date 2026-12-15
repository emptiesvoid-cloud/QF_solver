"""Read the authenticated archives, installed distribution and public preflight."""
import base64
import csv
import hashlib
from decimal import Decimal, localcontext
import importlib.metadata
import io
import platform
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import AXES, B1, B1_MODEL, BASE, CASES, FIXED, FORCE, FREE, HERE, PR200, REPO, ROOT, SRC, TREE, WHEEL
from common import blob_id, read, save, sha

FILES = ("TET4_MODAL_THREE.json", "ANALYTICAL_REFERENCE.json", "MODAL_BASIS.json", "CHECKS.json", "PROVENANCE.json")


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPO), *args])


def verify_zip(path):
    with zipfile.ZipFile(path) as archive:
        manifest = {}
        for line in archive.read("SHA256SUMS").decode().splitlines():
            digest, name = line.split("  ", 1)
            assert hashlib.sha256(archive.read(name)).hexdigest() == digest, name
            manifest[name] = digest
        assert set(archive.namelist()) == {*manifest, "SHA256SUMS"}
    return manifest


def authenticated_inputs():
    public = ROOT / "B1-public.zip"
    owner = ROOT.parent / "qf_l03_b1_20261215/owner/L03-B1-Owner.zip"
    build_archive = ROOT / "baseline-wheel.zip"
    committed_manifest = git("show", f"{B1}:research/l03_b1/SHA256SUMS").decode()
    committed_hashes = {name: digest for digest, name in (line.split("  ", 1) for line in committed_manifest.splitlines())}
    assert sha(public) == committed_hashes["L03-B1-public.zip"]
    public_members = verify_zip(public)
    owner_info = __import__("json").loads(git("show", f"{B1}:research/l03_b1/OWNER_ARCHIVE.json"))
    owner_summary = {"path": str(owner), "status": "UNAVAILABLE"}
    if owner.is_file():
        assert sha(owner) == owner_info["sha256"]
        owner_members = verify_zip(owner)
        assert len(owner_members) == owner_info["internal_manifest_items"]
        assert all(owner_members["study/" + name] == public_members[name] for name in FILES)
        owner_summary.update(status="VERIFIED", sha256=sha(owner), members=len(owner_members))
    b1_evidence = HERE / "evidence/b1"
    b1_evidence.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(public) as archive:
        for name in FILES:
            data = archive.read(name)
            assert data == git("show", f"{B1}:research/l03_b1/{name}")
            (b1_evidence / name).write_bytes(data)
        (b1_evidence / "SHA256SUMS.upstream").write_bytes(archive.read("SHA256SUMS"))
    assert blob_id((b1_evidence / FILES[0]).read_bytes()) == B1_MODEL
    assert git("rev-parse", BASE + ":tests/l01/tet4_modal_three.json").decode().strip() == B1_MODEL
    assert read(b1_evidence / "CHECKS.json")["verdict"] == "PASS_ARCHIVED_MODAL_TRANSFER"
    assert git("rev-parse", BASE + "^{tree}", BASE + ":src").decode().splitlines() == [TREE, SRC]
    assert not git("diff", "--name-only", "cd30baa31f", BASE, "--", ":!research")
    for excluded in (PR200, B1):
        assert subprocess.run(["git", "-C", str(REPO), "merge-base", "--is-ancestor", excluded, BASE]).returncode == 1

    assert sha(build_archive) == "44d12bd26ebc032d8a84ed4fe1bfada673a4be3316d1308072c102fcc49208da"
    wheel, = (ROOT / "ci-wheel/direct").glob("*.whl")
    assert sha(wheel) == WHEEL
    with zipfile.ZipFile(build_archive) as archive:
        assert archive.read("direct/" + wheel.name) == wheel.read_bytes()
        (HERE / "evidence/WHEEL_BUILD_REPORT.json").write_bytes(archive.read("report.json"))
    report = read(HERE / "evidence/WHEEL_BUILD_REPORT.json")
    assert report["source_sha"] == BASE and report["source_tree"] == TREE
    assert any(item["sha256"] == WHEEL for item in report["artifacts"])
    inventory = {name.removeprefix("src/"): meta.split()[2]
                 for meta, name in (line.split("\t") for line in git("ls-tree", "-r", BASE, "--", "src").decode().splitlines())}
    prefix = Path(sys.prefix).resolve()
    site = Path(importlib.metadata.distribution("qf-solver").locate_file("")).resolve()
    assert site.is_relative_to(prefix) and not Path.cwd().is_relative_to(REPO)
    payload = {}
    with zipfile.ZipFile(wheel) as archive:
        record, = [name for name in archive.namelist() if name.endswith(".dist-info/RECORD")]
        manifest = list(csv.reader(io.StringIO(archive.read(record).decode())))
        assert {file for file, _, _ in manifest} == set(archive.namelist())
        for file, digest, length in manifest:
            if file == record:
                assert not digest and not length
                continue
            data = archive.read(file)
            assert len(data) == int(length)
            assert digest == "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
            installed = prefix / file.split(".data/data/", 1)[1] if ".data/data/" in file else site / file
            assert installed.resolve().is_relative_to(prefix) and installed.read_bytes() == data
            if file.startswith(("qf_solver/", "solveur/")):
                assert inventory[file] in (blob_id(data), blob_id(data.replace(b"\r\n", b"\n")))
            payload[file] = hashlib.sha256(data).hexdigest()
    save(HERE / "evidence/WHEEL_PAYLOAD_SHA256.json", payload)
    return dict(b1_public_sha256=sha(public), b1_owner=owner_summary,
                b1_public_members=len(public_members), b1_commit=B1, baseline=BASE, product_tree=TREE,
                source_tree=SRC, initial_remote_observed_utc="2026-12-15T19:56:55Z",
                baseline_wheel_sha256=WHEEL, wheel_filename=wheel.name,
                wheel_artifact_run=49623519586, wheel_artifact_id=16919213150,
                wheel_artifact_sha256=sha(build_archive), wheel_authenticated_payload_members=len(payload),
                python=sys.version, platform=platform.platform(), prefix=str(prefix),
                dependencies={dist.metadata["Name"]: dist.version for dist in importlib.metadata.distributions()})


def prepare():
    provenance = authenticated_inputs()
    p = HERE / "evidence/b1"
    basis = read(p / "MODAL_BASIS.json")
    ref = read(p / "ANALYTICAL_REFERENCE.json")
    assert basis["free_indices"] == FREE and basis["fixed_indices"] == FIXED
    assert [basis["dofs"][i]["dof"] for i in FREE] == list(AXES)
    model = read(p / "TET4_MODAL_THREE.json")
    values = ref["frequency_Hz_80_digits"]
    with localcontext() as context:
        context.prec = 80
        cases = [
            dict(case=label, band=band, multiplier=scale,
                 nominal_hz=str(Decimal(values[0 if band == "YZ" else 2]) * Decimal(scale)))
            for label, band, scale in CASES
        ]
    for row in cases:
        row["input_hz"] = float(row["nominal_hz"])
        assert min(abs(row["input_hz"] / float(f) - 1) for f in values) > 0.049
    parameters = dict(type="harmonic_response", method="modal_superposition",
                      modal_mode_count=3, modal_extraction_method="dense", rayleigh_alpha=0.0, rayleigh_beta=0.0,
                      frequencies_hz=[row["input_hz"] for row in cases])
    model["analysis"] = parameters
    model["loads"] = [dict(node=1, dof=axis, value=value) for axis, value in zip(AXES, FORCE)]
    save(HERE / "TET4_HARMONIC.json", model)
    save(HERE / "FREQUENCIES.json", cases)

    import qf_solver
    import solveur
    from solveur.compatibility.preflight import check_compatibility
    from solveur.core.analyses.dynamic_controls import rayleigh_damping_definition
    from solveur.core.analyses.harmonic import frequency_grid
    from threadpoolctl import threadpool_info

    prefix = Path(sys.prefix).resolve()
    origins = {m.__name__: str(Path(m.__file__).resolve()) for m in (qf_solver, solveur)}
    assert all(Path(path).is_relative_to(prefix / "Lib/site-packages") for path in origins.values())
    assert qf_solver.__version__ == importlib.metadata.version("qf-solver") == "0.3.0"
    parsed = qf_solver.load_model(HERE / "TET4_HARMONIC.json")
    compatibility = qf_solver.preflight_model(parsed)
    compatibility.raise_for_error()
    theta = rayleigh_damping_definition(parsed.analysis.parameters)
    assert theta.alpha == theta.beta == 0
    assert list(frequency_grid(parsed.analysis.parameters)) == parameters["frequencies_hz"]
    assert parsed.dof_manager().ndof == 12
    assert [(x.node, x.dof, x.value) for x in parsed.loads] == [(1, axis, val) for axis, val in zip(AXES, FORCE)]
    direct_model_path = ROOT / "preflight-direct.json"
    save(direct_model_path, {**model, "analysis": {
        "type": "harmonic_response", "method": "direct_frequency", "frequencies_hz": parameters["frequencies_hz"]}})
    direct_check = qf_solver.preflight_model(qf_solver.load_model(direct_model_path))
    direct_check.raise_for_error()
    threads = threadpool_info()
    assert threads and all(pool["num_threads"] == 1 for pool in threads)
    candidates = ("TET4", "TET10", "HEX8", "HEX8_L1_EXPERIMENTAL", "HEX20", "WEDGE6",
                  "BEAM2", "MITC3", "MITC4", "TRIA3", "QUAD4")
    route_inventory = {family: {
        route: check_compatibility(family, "harmonic_response",
                                   "beam_isotropic" if family == "BEAM2" else
                                   "shell_isotropic" if family in ("MITC3", "MITC4") else "isotropic_3d",
                                   formulation_or_route=route, load_categories=("nodal",)).as_dict()
        for route in ("harmonic_response", "modal_superposition")
    } for family in candidates}
    provenance.update(import_origins=origins, blas_threadpools=threads, public_methods=qf_solver.list_methods(),
                      selected_preflight=[item.as_dict() for item in compatibility.results],
                      direct_preflight=[item.as_dict() for item in direct_check.results],
                      descriptor_inventory=route_inventory, model_sha256=sha(HERE / "TET4_HARMONIC.json"),
                      public_calls_during_preflight=0)
    save(HERE / "PREFLIGHT.json", provenance)
    print("B1 archives authenticated; installed public preflight accepts the four-point undamped model.")


if __name__ == "__main__":
    prepare()
