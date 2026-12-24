"""Re-authenticate the published campaign in place, before adding any native observation."""

from pathlib import Path
import hashlib
from importlib.metadata import version
import json
import subprocess
import sys
import tarfile
import zipfile

import numpy as np
import scipy.linalg
import solveur
from solveur.api.public import load_model
from solveur.compatibility.mitc3_public_scope import model_sha256
from threadpoolctl import threadpool_info


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


home, out = map(Path, sys.argv[1:3])
here = Path(__file__).parent
repo = home / "repo"
old = here / "blocked"
published = "4d5a800d2c6d62bf853e37b5c271667f94ada175"
wheel = "c7a7c688ff05f939e3b6b05aa977e1b3552660ba1447eca0401dd39c11430176"
frozen = read(old / "freeze.json")
seal = sha(old / "freeze.json")
assert seal == "e5bf8923b68ead4af482c9b7cb007df143dbe2f0d7f9a96adae6096c0dfc702f"
assert sha(here / "freeze.json") == seal and not frozen["native_small_diagnostics_authorized"]
assert all(sha(home / k) == v for k, v in frozen["files"].items())
assert read(home / "counter/gateA.json")["passed"] and not read(old / "gateB.json")["passed"]
cfg = read(here / "execution.json")
github = read(here / "github-before.json")
pr = github["pr"]
assert pr["headRefOid"] == published and pr["isDraft"] and pr["state"] == "OPEN"
assert pr["baseRefOid"] == cfg["base"] and pr["baseRefName"] == "0.3.0" and pr["headRefName"] == cfg["branch"]
rules = {r["type"]: r for r in github["rules"]}
assert {"deletion", "non_fast_forward", "pull_request", "update"} <= rules.keys()
required = rules["required_status_checks"]["parameters"]
assert required["strict_required_status_checks_policy"]
assert {x["context"] for x in required["required_status_checks"]} == {
    "qf-030-" + k + "-complete" for k in ("software", "distribution", "l01")
}
inv = read(home / "build-data/inventory.json")
commit = inv["commit"]
assert commit == frozen["commit"] == "a334b82235fde9315cbe4e9a9be98cfd1b4004b7"
assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo).decode().strip() == published
subprocess.run(["git", "merge-base", "--is-ancestor", commit, published], cwd=repo, check=True)
subprocess.run(["git", "diff", "--exit-code", commit, "--", "src", "pyproject.toml"], cwd=repo, check=True)
paths = (old / "SHA256SUMS.txt").read_text().splitlines()
batch = [published + ":research/l02_b4b/" + row.split("  ", 1)[1] for row in paths]
raw = subprocess.check_output(["git", "cat-file", "--batch"], cwd=repo, input=("\n".join(batch) + "\n").encode())
pos = 0
for row in paths:
    end = raw.index(b"\n", pos)
    size = int(raw[pos:end].split()[2])
    pos = end + 1
    assert hashlib.sha256(raw[pos : pos + size]).hexdigest() == row[:64], row
    pos += size + 1
assert pos == len(raw)
del raw
with zipfile.ZipFile(home / "build-data/source.zip") as z:
    assert z.comment.decode() == commit
    assert {
        k: hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist() if k.startswith("src/") and not k.endswith("/")
    } == inv["source"]
(binary,) = (home / "build-data").glob("*.whl")
assert sha(binary) == inv["wheel"] == frozen["wheel"] == wheel
with zipfile.ZipFile(binary) as z:
    files = {k: hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist() if k.startswith(("solveur/", "qf_solver/"))}
site = home / "venv/Lib/site-packages"
installed = {
    f.relative_to(site).as_posix(): sha(f)
    for prefix in ("solveur", "qf_solver")
    for f in (site / prefix).rglob("*")
    if f.is_file() and "__pycache__" not in f.parts
}
assert installed == files == inv["installed"]
assert all(inv["source"]["src/" + k] == v for k, v in installed.items())
assert Path(solveur.__file__).resolve() == (home / inv["origin"]).resolve()
deps = dict(line.split("==") for line in (here / "requirements-windows.txt").read_text().splitlines())
assert sys.version == inv["python"] and all(version(k) == v for k, v in deps.items())
assert np.__version__ == inv["numpy"] and scipy.__version__ == inv["scipy"]
pools = [{k: p[k] for k in ("internal_api", "prefix", "num_threads", "version")} for p in threadpool_info()]
assert pools == inv["blas"] and all(p["num_threads"] == 1 for p in pools)
prior = read(old / "delivery.json")
for k, v in prior["archives"].items():
    assert sha(home / "delivery" / k) == sha(home / "blocked-4d5a800d" / k) == v["sha256"]
with zipfile.ZipFile(home / "delivery/L02-B4b-full.zip") as z:
    manifest = json.loads(z.read("SHA256.json"))
    retained = {k: v["sha256"] for k, v in manifest.items() if k.startswith(("states/", "verify-", "review-"))}
    assert retained and all(sha(home / k) == v for k, v in retained.items())
ledger = read(old / "receipts.json")["records"] | prior["records"]
assert len(ledger) == prior["total_jobs"] == 30
assert {p.parent.name for p in (home / "jobs").glob("*/command.json")} == set(ledger) | {"package-preflight", out.name}
spent = 0
for name, entry in sorted(ledger.items(), key=lambda item: item[1]["command"]["utc"]):
    folder = home / "jobs" / name
    cmd, r = read(folder / "command.json"), read(folder / "receipt.json")
    assert cmd == entry["command"] and r == entry["receipt"] and sha(folder / "command.json") == r["command_sha256"]
    assert all(sha(folder / "logs" / k) == v for k, v in r["logs"].items())
    assert r["active_processes_after"] == 0 and not r["stop_reason"]
    assert r["peak_job_commit_bytes"] <= r["job_commit_limit_bytes"] == 2**32
    assert r["charged_s"] <= 1200 and abs(cmd["prior_s"] - spent) < 1e-8
    spent += r["charged_s"]
    assert bool(r["exit_code"]) == (name in {"elementary", "build"})
assert abs(spent - prior["total_s"]) < 1e-8
previous = sorted(k for k, v in ledger.items() if v["receipt"]["stage"] == "native")
assert previous == ["NR3", "NR4", "NR5", "NR6"] == sorted(f.name for f in (home / "states").iterdir())
for cell in previous:
    d = home / "states" / cell
    assert read(d / "started.json")["public_calls"] == 1 and read(d / "api.json")["state"] == "RETURNED"
    assert read(d / "reservation.json")["freeze"] == seal and read(d / "imports.json")["wheel"] == wheel
    assert read(home / ("verify-" + cell) / "result.json")["passed"]
    check = read(home / ("review-" + cell) / "result.json")
    assert check["agrees"] and check["passed"]
print("Prior records, installation and product verified", spent, flush=True)
cases = {k: frozen["models"][k] for k in ("NR1", "NR2", "FY", "FZ")}
prep = home / "prepare"
sources = {"b1": home / "evidence.tar.xz", "b4": home / "L02-B4-public.zip"}
assert all(sha(f) == cfg["archives"][k] for k, f in sources.items())
wanted = {
    "campaign/models/" + v["historical"] + "/" + k: prep / c / k
    for c, v in cases.items()
    for k in ("model.json", "checks.json", "preflight.npz")
}
with tarfile.open(sources["b1"], "r|xz") as z:
    for m in z:
        if m.name in wanted:
            assert z.extractfile(m).read() == wanted.pop(m.name).read_bytes()
with zipfile.ZipFile(sources["b4"]) as z:
    assert len(wanted) == 6
    for k, file in wanted.items():
        assert z.read(k) == file.read_bytes()
    for k in ("contract.json", "references.json"):
        assert z.read("campaign/frozen/research/l02_b4/" + k) == (prep / k).read_bytes()
refs = read(prep / "references.json")
assert refs["units"] == "inches, signed positive in direction of force at midpoint A"
for cell, m in cases.items():
    folder = prep / cell
    check = read(folder / "checks.json")
    source = folder / "model.json"
    model = load_model(source)
    assert sha(source) == m["source"] == check["model_sha256"]
    assert model_sha256(model) == m["loaded"] == check["loaded_sha256"]
    assert (model.verification_profile, model.analysis.type, model.analysis.method, model.analysis.parameters) == (
        "engineering",
        "linear_static",
        "direct",
        {},
    )
    assert all(el.type == "MITC4" for el in model.elements)
    with np.load(folder / "primary.npz") as p:
        assert np.array_equal(model.nodes, p["xyz"]) and np.array_equal([el.nodes for el in model.elements], p["conn"])
        assert (len(p["f"]), len(p["free"])) == (m["ndof"], m["free"])
    if cell.startswith("NR"):
        assert (m["ndof"], m["free"]) == (150, 72) and check["distorted"] == (cell == "NR2")
        assert m["api"] == "RETURNED" and check["dense"]["audit"] == [150, 72]
    else:
        assert (m["ndof"], m["free"]) == (1470, 1440)
        assert not any(check["dense_static_prediction"].values())
        assert check["tip"] == 242 and check["load"] == cell and check["mesh"] == "M2"
        j = ["FY", "FZ"].index(cell)
        band = sorted(float(refs["table10"][k][j]) for k in ("S3", "S4"))
        assert [x * 0.0254 for x in band] == m["band_m"] and m["api"] == "REFUSED_OR_ERROR"
        assert read(folder / "api.json")["exception"] == "QualificationGateError"
        failed = [r["name"] for r in read(folder / "native.json")["audit"]["checks"] if r["status"] == "FAIL"]
        assert failed == ["equilibrium:global_moment_balance"]
summary = dict(
    published=published,
    commit=commit,
    wheel=wheel,
    installed=len(installed),
    source=len(inv["source"]),
    frozen_files=len(frozen["files"]),
    old_seal=seal,
    published_files=len(paths),
    cases=cases,
    versions=deps,
    python=sys.version,
    blas=pools,
    origin=inv["origin"],
    archives=prior["archives"],
    prior_jobs=len(ledger),
    prior_calls=previous,
    spent_s=spent,
    remaining_s=7200 - spent,
    prior_peak_bytes=max(v["receipt"]["peak_job_commit_bytes"] for v in ledger.values()),
    retained=retained,
    protected=sorted(rules),
    passed=True,
)
(out / "preflight.json").write_text(
    json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
)
print("Preflight passed", previous, list(cases))
