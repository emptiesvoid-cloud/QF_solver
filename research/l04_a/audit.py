"""Read-only archival chain, producer inventories and two historical wheels. No solver import."""

import sys
import hashlib
import subprocess
import zipfile
import tarfile
import io
import json
import shutil
from pathlib import Path

home, out = map(Path, sys.argv[1:])
repo = home / "repo"
src = Path(__file__).parent
config = json.loads((src / "execution.json").read_bytes())
paths = {k: Path(v) for k, v in config["archives"].items()}
c, v = paths["confirmation"], paths["v2"]
reg = repo / "qualification/studies/c48_frozen_global_030"


def read(f):
    return json.loads(f.read_bytes())


def sha(f):
    with f.open("rb") as r:
        return hashlib.file_digest(r, "sha256").hexdigest()


def save(f, v):
    f.write_bytes((json.dumps(v, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode())


def git(*a):
    return subprocess.check_output(["git", *a], cwd=repo)


def sub(root, m):
    bad = []
    for k, h in m.items():
        f = root / k
        if not f.is_file() or sha(f) != h:
            bad.append(k)
    return dict(total=len(m), discrepancies=bad)


def index(root):
    return {
        row.split("  ", 1)[1]: row.split("  ", 1)[0]
        for row in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
        if row
    }


def git_files(commit):
    by = git("archive", "--format=tar", commit, "src")
    with tarfile.open(fileobj=io.BytesIO(by)) as z:
        return {r.name[4:]: z.extractfile(r).read() for r in z if r.isfile() and r.name.endswith(".py")}


assert git("rev-parse", config["base"] + ":src").decode().strip() == config["src_tree"]
for f in reg.rglob("*"):
    if f.is_file():
        raw = git("show", config["base"] + ":" + f.relative_to(repo).as_posix())
        assert raw == f.read_bytes(), f.name
subprocess.run([sys.executable, "-I", "-B", reg / "verify.py"], check=True, cwd=repo)
registry = read(reg / "registry.json")
pins = registry["full_replay"]
checks = {
    "confirmation": c / "RESULTAT_CONFIRMATION.md",
    "index": c / "SHA256SUMS",
    "review": c / "terra/audit_final.json",
    "path": c / "analysis/mesures/curve.csv",
}
targets = ["confirmation_report_sha256", "confirmation_index_sha256", "terra_audit_sha256", "sealed_curve_sha256"]
for f, k in zip(checks.values(), targets):
    assert sha(f) == pins[k], k
summary = dict(
    base=config["base"],
    src=config["src_tree"],
    commit=git("show", "-s", "--format=%H %T %P", config["base"]).decode().strip(),
    registry=sha(reg / "registry.json"),
    full_replay=pins,
    confirmation_index=sub(c, index(c)),
    producers={},
    wheels={},
    supplementary={},
)
assert not summary["confirmation_index"]["discrepancies"]
for key, root in [("qf", c / "qf"), ("aster", v / "aster")]:
    p = registry["producers"][key]
    manifest = read(root / "manifest.json")
    assert sha(root / "manifest.json") == p["manifest_sha256"]
    for name in ("artifacts", "ledger", "receipt"):
        assert (root / (name + ".json")).read_bytes() == (reg / p[name]).read_bytes()
    ledger = read(root / "ledger.json")
    assert sha(root / "ledger-before.json") == manifest["ledger_before"]
    assert sha(root / "reservation.json") == ledger["reservation_sha256"]
    inventory = read(root / "artifacts.json")
    arc = sub(root / "run", inventory)
    assert not arc["discrepancies"], arc
    actual = {f.relative_to(root / "run").as_posix() for f in (root / "run").rglob("*") if f.is_file()}
    arc.update(
        bytes=sum((root / "run" / k).stat().st_size for k in inventory),
        extra=sorted(actual - set(inventory)),
        increments=sum(k.startswith("steps/") for k in inventory),
        checkpoints=sum(k.startswith("state.step") for k in inventory),
        corrections=sum(k.startswith("operators/") for k in inventory),
        manifest=p["manifest_sha256"],
        accepted=read(root / "receipt.json")["accepted"],
        packet=sub(root.parent / "packet", manifest["packet"]),
        anchors=sub(Path(), manifest["pins"]),
        runtime=sub(Path(), manifest["runtime"]),
    )
    summary["producers"][key] = arc
    print(
        key,
        arc["total"],
        arc["bytes"],
        [(tag, len(arc[tag]["discrepancies"])) for tag in ("packet", "anchors", "runtime")],
        flush=True,
    )
qfm = read(c / "qf/manifest.json")
assert sha(paths["witness"]) == qfm["pins"][paths["witness"].as_posix()]
assert sha(v / "input/qf.json") == registry["model"]["input_json_sha256"] == read(c / "qf/run/identity.json")["input"]
assert sha(v / "SHA256SUMS") == qfm["pins"][(v / "SHA256SUMS").as_posix()]
summary["v2_index"] = sub(v, index(v))
summary["v2_failure"] = read(v / "qf/ledger.json")
assert summary["v2_failure"]["status"] == "FAILED"
for key, digest in config["pins"].items():
    f = paths[key]
    actual = sha(f) if f.is_file() else None
    summary["supplementary"][key] = dict(expected=digest, actual=actual, verified=actual == digest)
assert all(x["verified"] for x in summary["supplementary"].values())
for k in ("R1", "v8", "dolfinx", "probes"):
    assert config["pins"][k] in (repo / "research/c48_aster/CONTRE_EPREUVE.md").read_text(encoding="utf-8")
current = git_files(config["base"])


def normal(b):
    return b.replace(b"\r\n", b"\n")


def digest(b):
    return hashlib.sha256(b).hexdigest()


assert all(normal((repo / "src" / name).read_bytes()) == normal(data) for name, data in current.items())
save(out / "SOURCE_INVENTORY.json", {k: digest(normal(raw)) for k, raw in current.items()})
summary["current_python_files"] = len(current)
for kind, root in [("failed_v2", v), ("confirmation", v / "route-fix")]:
    wheel = next((root / "dist").glob("qf_solver*.whl"))
    origin = config["historical"][kind]
    s = sha(wheel)
    assert s == index(v)[wheel.relative_to(v).as_posix()]
    if kind == "confirmation":
        assert (
            s
            == registry["producers"]["qf"]["wheel_sha256"]
            == qfm["wheel_sha256"]
            == read(c / "qf/run/identity.json")["wheel"]
        )
        assert origin == registry["producers"]["qf"]["source"] == qfm["product"]
    hist = git_files(origin)
    with zipfile.ZipFile(wheel) as z:
        assert z.testzip() is None
        files = {k: z.read(k) for k in z.namelist() if k.endswith(".py") and k.startswith(("solveur/", "qf_solver/"))}
    different = [k for k, val in files.items() if normal(val) != normal(hist.get(k, b""))]
    installed = [
        k
        for k, val in files.items()
        if not (root / "runtime/Lib/site-packages" / k).exists()
        or normal((root / "runtime/Lib/site-packages" / k).read_bytes()) != normal(val)
    ]
    missing = sorted(set(files) - set(current))
    changed = sorted(k for k in set(files) & set(current) if normal(current[k]) != normal(files[k]))
    summary["wheels"][kind] = dict(
        sha256=s,
        source=origin,
        git_tree=git("rev-parse", origin + ":src").decode().strip(),
        modules=len(files),
        wheel_git_mismatch=different,
        wheel_installed_mismatch=installed,
        absent_current=missing,
        changed_current=changed,
        added_current=sorted(set(current) - set(files)),
    )
    save(out / (kind + "-inventory.json"), {k: digest(raw) for k, raw in files.items()})
    print(kind, len(files), len(different), len(installed), len(missing), len(changed))
for name in [
    "qualification/capability_registry.json",
    "qualification/reviews/tet10_material_nonlinear_owner_review_2026-08-20.json",
    "qualification/reviews/tet4_material_nonlinear_owner_review_2026-08-20.json",
]:
    data = git("show", config["base"] + ":" + name)
    (out / name.split("/")[-1]).write_bytes(data)
shutil.copytree(reg, out / "registry")
summary["passed"] = True
save(out / "audit.json", summary)
