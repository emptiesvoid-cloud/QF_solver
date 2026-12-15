"""Publish the offline operands, native histories and redacted receipts. Keep private logs separately."""

import sys, zipfile, tarfile, io, json, re, hashlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import H, C, I, check, sha, digest, load, save, encode, table

check()


def clean(raw):
    s = raw.decode("utf-8", errors="replace")
    # All public paths are logical, raw logs are retained in the private review set.
    for prefix, label in [
        (str(H), "<STUDY>"),
        (str(Path.home()), "<HOME>"),
        ("D:\\qf_solver_L01_PR184_FINAL_CLOSEOUT_2614575591", "<L01>"),
        ("C:\\Python313", "<BASE_PYTHON>"),
    ]:
        for old in [prefix.replace("\\", "\\\\"), prefix, prefix.replace("\\", "/")]:
            s = re.sub(re.escape(old), lambda m: label, s, flags=re.I)
    return s.encode()


def verify_public(name, data):
    if name.endswith((".npz", ".zip")):
        return
    matches = re.findall(
        rb"(?i)(?:[A-Z]:[\\/](?!/)|/(?:home|Users|root)/|gh[pousr]_[a-z0-9]{20,}|github_pat_|authorization: bearer |PRIVATE KEY-----)",
        data,
    )
    assert not matches, (name, matches[:3])


def pack():
    bag = {}
    for name in (
        "K.npz",
        "M.npz",
        "forces.npz",
        "J23_MODEL.json",
        "input-hashes.json",
        "checkpoint-hashes.json",
        "replay.json",
        "owner-identity.json",
        "closeout-difference.json",
        "forcing-difference.json",
        "design.json",
        "design02.json",
        "ready.json",
        "preflight.json",
        "preflight-origin.json",
        "invoked.json",
        "nodal-reactions.csv",
        "supplement.json",
        "J23_LAST_FREE.csv",
        "build/wheel.json",
        "build/installed.json",
        "build/source-hashes.json",
        "native/origin.json",
        "native/end-origin.json",
        "native/receipt.json",
        "native/result.json",
        "native/state.npz",
        "review/reference_runs.json",
    ):
        bag[name] = (H / name).read_bytes()
    bag["recorded-statistics.json"] = (H / "statistics.json").read_bytes()
    for f in I.iterdir():
        bag["inputs/" + f.name] = f.read_bytes()
    for f in sorted((H / "incidents").glob("*")):
        if f.is_file():
            bag["incidents/" + f.name] = clean(f.read_bytes())
    receipts = []
    for job in sorted((H / "jobs").iterdir(), key=lambda d: load(d / "command.json")["elapsed"]):
        if job.name.startswith(("pack", "offline", "delivery", "bundle", "render", "proof", "inspect")):
            continue
        command = job / "command.json"
        rec = load(job / "receipt.json")
        assert sha(command) == rec["command_sha256"] and not rec["stop_reason"] and rec["active_processes_after"] == 0
        assert rec["peak_job_commit_bytes"] <= 2**32
        assert load(command)["controls"]["OPENBLAS_NUM_THREADS"] == "1"
        for log, h in rec["logs"].items():
            assert sha(job / "logs" / log) == h
        for f in [command, job / "receipt.json", *sorted((job / "logs").glob("*.log"))]:
            name = f.relative_to(H).as_posix()
            bag[name] = clean(f.read_bytes())
        receipts.append(
            dict(
                job=job.name,
                exit=rec["exit_code"],
                reason=rec["stop_reason"] or "normal process exit",
                seconds=rec["elapsed_seconds"],
                commit_bytes=rec["peak_job_commit_bytes"],
                rss_sample_bytes=rec["peak_sampled_rss_bytes"],
                active_at_exit=rec["active_processes_after"],
                receipt_sha256=sha(job / "receipt.json"),
            )
        )
    assert sum(1 for r in receipts if r["job"] == "native") == 1
    table(C / "JOB_RECEIPTS.csv", receipts)
    for name, data in bag.items():
        verify_public(name, data)
    bag["CONTENTS.json"] = encode({k: digest(v) for k, v in bag.items()})
    with tarfile.open(C / "evidence.tar.xz", "w:xz", preset=5, format=tarfile.GNU_FORMAT) as tf:
        for name, value in sorted(bag.items()):
            entry = tarfile.TarInfo(name)
            entry.size = len(value)
            entry.mode = 0o644
            tf.addfile(entry, io.BytesIO(value))
    for j in (1, 2):
        with zipfile.ZipFile(C / f"states-{j:03d}.zip", "w", compression=zipfile.ZIP_STORED) as z:
            for n in range(400 * (j - 1) + 1, 400 * j + 1):
                file = H / "native" / f"state.step{n:08d}.npz"
                z.writestr(zipfile.ZipInfo(file.name), file.read_bytes())
    print(
        len(bag),
        len(receipts),
        [(f.name, f.stat().st_size, sha(f)) for f in sorted(C.iterdir()) if f.suffix in (".xz", ".zip")],
    )


if __name__ == "__main__":
    pack()
