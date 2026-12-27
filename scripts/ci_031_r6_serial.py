"""One serial segment of a single authenticated reference run, never a retry."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from ci_031_r6_contract import GROUPS, ROOT, admitted, check_source, clean, contract, read, require, rev, save, sha
from ci_031_r6_results import check_prefix, combined, partition, rows, terminal
from ci_main_release_reference import REVIEWED_LIMITS, FLAGS
from ci_main_reviewed_suite import SCOPE


def linux_args(stage, folder, command):
    lim = stage["limits"]
    flags = {**FLAGS, "scratch_bytes": "--scratch-bytes", "artifact_bytes": "--artifact-bytes"}
    argv = [sys.executable, "-B", str(ROOT / "scripts/ci_linux_bounded_step.py")]
    for field, opt in flags.items():
        argv.extend([opt, str(lim[field])])
    if stage["stage"] in REVIEWED_LIMITS:
        argv.append("--mount-results")
    return [*argv, "--artifact-directory", str(folder), "--", *command]


def windows(stage, folder, command, source):
    sys.path.insert(1, str(ROOT))
    from ci_release_compatibility import windows_job

    temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    capacity = temp / "qf-release-wp13-capacity.json"
    volume = read(capacity)
    letter = volume["drive"]
    require(len(letter) == 1 and letter in "DEFGHIJKLMNOPQRSTUVWXYZ", "wrong scratch volume")
    scratch = Path(letter + ":/qf-wp13").resolve(strict=True)
    image = temp / "qf-release-wp13-mount/wp13.vhd"
    lim = stage["limits"]
    require(image.is_file() and image.stat().st_size == volume["image_bytes"] <= lim["scratch_bytes"]
            and shutil.disk_usage(scratch).total == volume["size"] and 0 < volume["size"] <= lim["scratch_bytes"]
            and not any(scratch.iterdir()), "nonempty or unverified WP13 volume")
    allow = {"SYSTEMROOT", "PATH", "PATHEXT", "COMSPEC", "USERPROFILE",
             "WINDIR", "PROGRAMFILES", "PROGRAMFILES(X86)", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE"}
    env = {k: v for k, v in os.environ.items() if k.upper() in allow}
    env.update(PYTHONUTF8="1", MPLCONFIGDIR=str(scratch / "matplotlib"))
    cores, rest = divmod(lim["cpu_quota_us"], lim["cpu_period_us"])
    require(cores == 2 and not rest, "unsupported WP13 CPU budget")
    status = windows_job(command, source, scratch, folder, env, lim, lim["scratch_bytes"], lim["artifact_bytes"],
                         stage["selection"]["count"], cpu_cores=cores, diagnostic_assertions=True)
    shutil.copyfile(capacity, folder / "capacity.json")
    file = folder / "supervisor.json"
    r = read(file)
    r["volume_bytes"] = volume["size"]
    file.write_bytes(json.dumps(r).encode())
    return status


def supervised(source, stage, folder):
    name = stage["stage"]
    require(not folder.exists(), "stage already attempted")
    require(stage["python"] == f"{sys.version_info.major}.{sys.version_info.minor}"
            and stage["platform"] == {"linux": "ubuntu-latest", "win32": "windows-latest"}[sys.platform],
            "runner mismatch")
    command = [sys.executable, "-B", str(ROOT / "scripts/ci_031_r6_worker.py"), name]
    if sys.platform == "win32":
        return windows(stage, folder, command, source)
    mount = source / "results"
    if name in REVIEWED_LIMITS:
        mount.mkdir()
    try:
        return subprocess.run(linux_args(stage, folder, command), cwd=source, check=False).returncode
    finally:
        if name in REVIEWED_LIMITS:
            mount.rmdir()


def inventory(folder):
    files = [p for p in folder.rglob("*") if p.is_file()]
    require(all(not p.is_symlink() for p in files), "unexpected evidence link")
    return sum(p.stat().st_size for p in files), {p.relative_to(folder).as_posix(): sha(p) for p in files}


def revalidate(source, plan, manifest):
    # Independent stages start new processes with their own scratch and
    # evidence. Only the immutable checkout and verified ledger are shared.
    clean(ROOT)
    require(rev(ROOT, "HEAD") == manifest["sha"] and rev(ROOT, "HEAD^{tree}") == manifest["tree"],
            "governance changed during diagnostics")
    check_source(source, plan)


def reserve_stage(ledger, stage, plan):
    used = sum(item["supervisor"]["elapsed_seconds"] for item in ledger["stages"])
    require(used + stage["limits"]["seconds"] <= plan["cumulative_limit_seconds"],
            "insufficient supervised time remaining for the full stage")


def execute(group, source, evidence, previous, manifest, plan, selections, *, launch=supervised, combine=combined):
    start, stop = GROUPS[group]
    evidence.mkdir()
    ledger = read(previous) if start else {"identity": manifest, "stages": [], "audit": {}}
    check_prefix(ledger, manifest, plan, start, diagnostics=True)
    profiles = read(source / SCOPE)["profiles"]
    audit = set(selections["audit-supplemental"])
    try:
        for index in range(start, stop):
            if any(item["result"] == "FAIL" for item in ledger["stages"]):
                revalidate(source, plan, manifest)
            stage = plan["stages"][index]
            reserve_stage(ledger, stage, plan)
            name = stage["stage"]
            folder = evidence / name
            nodes = selections[name]
            print(f"Starting {index + 1}/16 {name}", flush=True)
            save(evidence / (name + ".start.json"), dict(stage=name, index=index, started=time.time(), attempt=1))
            status = launch(source, stage, folder)
            require(status in (0, 1), f"{name}: supervised exit {status}")
            optional = profiles.get(stage["selection"].get("profile"), {}).get("optional_skips", {})
            stats = terminal(stage, folder, nodes, optional, ledger["audit"], status=status)
            if stats.get("failed"):
                require(audit.isdisjoint(stats["failed"]), "failed input to mandatory audit")
                revalidate(source, plan, manifest)
            if name in REVIEWED_LIMITS:
                partition(folder, stage, plan, manifest)
                ledger["audit"].update({r["nodeid"]: r["outcome"] for r in rows(folder) if r["nodeid"] in audit})
            if name == "quality-p0":
                ledger["coverage"] = combine(source, evidence, plan, profiles["quality-reference"], manifest)
            size, hashes = inventory(folder)
            result = "FAIL" if stats.get("failed") else "PASS"
            if result == "FAIL":
                print(f"::error::{name} failed. Collecting independent diagnostics only.", flush=True)
            ledger["stages"].append(dict(stage=name, result=result, attempt=1, bytes=size, evidence=hashes,
                                         supervisor=read(folder / "supervisor.json"), **stats))
            check_prefix(ledger, manifest, plan, index + 1, diagnostics=True)
            print(f"Verified {index + 1}/16 {name}", flush=True)
        if stop == 16:
            ledger["outcome"] = "FAIL" if any(s["result"] == "FAIL" for s in ledger["stages"]) else "COMPLETE"
        save(evidence / "ledger.json", ledger)
        budget = sum(s["limits"]["artifact_bytes"] for s in plan["stages"][start:stop])
        require(inventory(evidence)[0] <= budget, "segment evidence exceeds retained-byte ceiling")
        return ledger
    except BaseException as exc:
        # Keep the initial receipt, partial cases, stdout, checkpoints and supervisor even on interruption.
        ledger["outcome"] = "INTERRUPTED"
        ledger["error"] = str(exc)
        ledger["not_completed"] = [s["stage"] for s in plan["stages"][len(ledger["stages"]):]]
        save(evidence / "failure.json", ledger)
        raise


def main():
    if sys.argv[1:] == ["capacity"]:
        stages = contract()["stages"][12:14]
        sizes = {s["limits"]["scratch_bytes"] for s in stages}
        require(sizes == {512 * 1024**2}, "WP13 capacities disagree")
        print(sizes.pop() // 1024**2)
        return
    require(len(sys.argv) == 2 and sys.argv[1] == os.environ["GITHUB_JOB"] and sys.argv[1] in GROUPS, "stage route")
    source = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True) / "science"
    evidence = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True) / "qf031"
    plan, selections, manifest = admitted(source)
    if sys.argv[1] != "reference":
        prior = source.parent / "previous" / "ledger.json"
        require(sha(prior) == os.environ["PREVIOUS_LEDGER_SHA256"], "cross-job ledger digest")
    else:
        prior = None
    ledger = execute(sys.argv[1], source, evidence, prior, manifest, plan, selections)
    if sys.argv[1] == "finish":
        require(ledger["outcome"] == "COMPLETE", "mandatory assertions failed. See ledger.json")
        check_prefix(ledger, manifest, plan, 16)
    h = sha(evidence / "ledger.json")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as f:
        print(f"ledger={h}", file=f)
    print(f"Verified serial prefix of {len(ledger['stages'])} stages, receipt {h}")


if __name__ == "__main__":
    main()
