"""Cross-check data and original frozen bytes, assemble public provenance after offline replay."""

from pathlib import Path
import ast, sys, subprocess, zipfile, io, tarfile, json

sys.path.insert(0, str(Path(__file__).parent))
from common import H, R, C, check, sha, digest, encode, load, save, rows, table
from pack import clean, verify_public

check()
first = "d2196d7108ab19ce286babf4366ec182f850f093"
pre = "1e1a4347ec4689c609bcc2e7dfcc5f6db3fb06ec"
ready = "c4bf0ba422a70c83773597df83529d16d6a0180c"
old = "5899bb07e6aaca1cc465dd7605652f4b718ad7e0"
base = "dfdd3cfd053312ab2da4d66870b8cc31c782d1c0"
nextbase = "1bba1fb5cbbd17ff88073df2dc7eb39a447c25f1"
candidate = "4a8e2f90cba1cd23b87fbdca4ee1889f06369b92"


def git(*args):
    return subprocess.check_output(["git", "-C", str(R), *args])


def show(*args):
    return git(*args).decode().strip()


def delta(start, end, prefix):
    files = show("diff", "--name-only", start, end).splitlines()
    assert files and all(p.startswith(prefix) for p in files)
    return dict(start=start, end=end, folder=prefix, changed=len(files), src=show("rev-parse", end + ":src"))


def frozen(commit):
    b = git("archive", "--format=tar", commit, "research/l03_a")
    with tarfile.open(fileobj=io.BytesIO(b)) as archive:
        return {p.name: archive.extractfile(p).read() for p in archive if p.isfile()}


a = frozen(first)
b = frozen(ready)
bag = {}
formatted = {}
for stage, files in [("design", a), ("design02", b), ("ready", b)]:
    for name, h in load(H / (stage + ".json"))["files"].items():
        if name.startswith("repo/"):
            path = name[len("repo/") :]
            content = files[path]
            assert digest(content) == h, name
            bag[stage + "/" + path] = content
            pub = (R / path).read_bytes()
            if stage != "design" and pub != content:
                if path.endswith(".py"):
                    assert ast.dump(ast.parse(pub)) == ast.dump(ast.parse(content))
                else:
                    assert pub.rstrip() == content.rstrip()
                formatted[path] = dict(sealed=h, published=digest(pub))
        elif stage != "design":
            assert sha(H / name) == h, name
assert show("rev-parse", old + ":src") == show("rev-parse", base + ":src") == show("rev-parse", nextbase + ":src")
for rev in [base, nextbase]:
    assert subprocess.run(["git", "-C", str(R), "merge-base", "--is-ancestor", candidate, rev]).returncode == 1
log = []
for p in sorted((H / "jobs").glob("*/receipt.json"), key=lambda x: load(x)["elapsed"]):
    folder = p.parent
    if folder.name.startswith(("release", "render", "proof", "inspect", "delivery", "bundle")):
        continue
    q = load(p)
    assert q["active_processes_after"] == 0 and q["stop_reason"] is None and q["peak_job_commit_bytes"] <= 2**32
    assert sha(folder / "command.json") == q["command_sha256"]
    assert load(folder / "command.json")["controls"]["OPENBLAS_NUM_THREADS"] == "1"
    for file, h in q["logs"].items():
        assert sha(folder / "logs" / file) == h
    for f in [p, folder / "command.json", *sorted((folder / "logs").glob("*.log"))]:
        bag[f.relative_to(H).as_posix()] = clean(f.read_bytes())
    log.append(
        dict(
            job=folder.name,
            exit=q["exit_code"],
            seconds=q["elapsed_seconds"],
            commit_bytes=q["peak_job_commit_bytes"],
            rss_sample_bytes=q["peak_sampled_rss_bytes"],
            active_at_exit=q["active_processes_after"],
            receipt_sha256=sha(p),
        )
    )
for p in (H / "incidents").glob("*"):
    if p.is_file():
        bag["incidents/" + p.name] = clean(p.read_bytes())
assert sum(r["job"] == "native" for r in log) == 1
assert load(H / "invoked.json")["public_call"] == 1 and load(H / "native/receipt.json")["n_steps"] == 800
assert len([r for r in rows(C / "J23_COMPARISONS.csv") if r["status"] == "PASS"]) == 8
assert len(rows(C / "L01_RESIDUAL_COMPARISON.csv")) == 32
assert load(H / "statistics.json")["comparison"] == "PASS" and not load(H / "supplement.json")["blocking_errors"]
assert (H / "jobs/offline02/logs/stdout.log").read_text().splitlines()[-1].count("IDENTICAL") == 10
assert all(
    load(H / "jobs" / j / "receipt.json")["exit_code"] == 0
    for j in ("native", "compare", "offline02", "supplement", "balances02", "preflight02")
)
table(C / "JOB_RECEIPTS.csv", log)
with zipfile.ZipFile(C / "receipts.zip", "w") as out:
    for name, data in sorted(bag.items()):
        verify_public(name, data)
        out.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
totals = dict(
    jobs=len(log),
    seconds=sum(z["seconds"] for z in log),
    peak_commit=max(z["commit_bytes"] for z in log),
    peak_sampled_rss=max(z["rss_sample_bytes"] for z in log),
    max_descendants_after=max(z["active_at_exit"] for z in log),
    nonzero_exit=[r["job"] for r in log if r["exit"]],
)
prov = dict(
    study="L03-A",
    repo="emptiesvoid-cloud/QF_solver",
    target="0.3.0",
    frozen=base,
    observed_updates=[delta(old, base, "research/l02_b3d/"), delta(base, nextbase, "research/l02_b5a/")],
    not_ancestor_PR200=candidate,
    frozen_commits=dict(first=first, design02=pre, ready=ready),
    formatting_only=formatted,
    gates={f: sha(H / (f + ".json")) for f in ["design", "design02", "ready", "invoked"]},
    wheel=load(H / "build/wheel.json"),
    installed_threads=load(H / "native/end-origin.json")["blas"],
    l01=dict(
        run=load(H / "owner-identity.json")["run"],
        archive=load(H / "owner-identity.json")["owner_sha256"],
        archive_entries=load(H / "owner-identity.json")["owner_entries"],
        reference_runs=load(H / "review/reference_runs.json"),
        counts=load(H / "inputs/l01-index.json")["counts"],
        capture=0,
        diagnostic="ARCHIVED_STATE_EQUILIBRIUM_ERROR_DOMINANT",
    ),
    j23=dict(
        source=load(H / "inputs/j23-source.json"),
        archive=load(H / "replay.json")["archive"],
        model=sha(H / "J23_MODEL.json"),
        public_invocations=1,
        mechanical_retries=0,
        native=load(H / "native/receipt.json"),
        transfer="PASS_TRANSFER",
        profile=load(H / "supplement.json"),
        missing_aster=[
            "full energies",
            "complete physical residuals",
            "full states and velocity and acceleration series",
        ],
    ),
    through_offline02=totals,
    archives={
        p.name: dict(bytes=p.stat().st_size, sha256=sha(p)) for p in sorted(C.iterdir()) if p.suffix in [".zip", ".xz"]
    },
)
save(C / "PROVENANCE.json", prov)
print(totals)
