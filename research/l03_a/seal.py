"""Persist the pre-assembly and pre-invocation file sets. Exclusive ledgers."""

import sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import H, R, C, I, check, sha, load, encode
from threadpoolctl import threadpool_info

BASE = "dfdd3cfd053312ab2da4d66870b8cc31c782d1c0"
WH = "0240b8fbcd046798e231a9b898e27ac82e0dd73bec70ca6b85a651b217725793"
MODEL = "5d2529623546177e61afacf5147e43e33c649e59a89751aa54a9be253276a525"


def installed():
    import qf_solver, solveur

    check()
    site = H / "venv/Lib/site-packages"
    assert not str(R / "src") in sys.path
    assert Path(sys.prefix).resolve() == (H / "venv").resolve()
    doc = load(H / "build/wheel.json")
    assert doc["base"] == BASE and WH == doc["sha256"] == sha(H / "build/dist" / doc["wheel"])
    assert doc["installed"] == sha(H / "build/installed.json")
    for filename, digest in load(H / "build/installed.json").items():
        p = site / filename if ".data/data/" not in filename else H / "venv" / filename.split(".data/data/")[1]
        assert sha(p) == digest
    origins = {}
    for name, m in list(sys.modules.items()):
        if name.split(".")[0] in ("solveur", "qf_solver") and getattr(m, "__file__", None):
            path = Path(m.__file__).resolve()
            assert path.is_relative_to(site)
            origins[name] = path.relative_to(site).as_posix()
    return dict(
        modules=origins,
        version=qf_solver.__version__,
        wheel=WH,
        python=sys.version,
        site="venv/Lib/site-packages",
        blas=[{k: t.get(k) for k in ("internal_api", "num_threads", "version")} for t in threadpool_info()],
    )


def verify(path):
    for name, dig in load(path)["files"].items():
        assert sha(H / name) == dig, name


def freeze(stage):
    assert stage in ("design02", "ready")
    check()
    assert not (H / "invoked.json").exists()
    assert sha(H / "J23_MODEL.json") == MODEL
    assert all(sha(I / k) == v for k, v in load(H / "input-hashes.json").items())
    if stage == "design02":
        names = [
            "job.py",
            "common.py",
            "seal.py",
            "preflight.py",
            "native.py",
            "model.py",
            "acquire.py",
            "capabilities.py",
            "distribution.py",
            "bootstrap.py",
            "intake.py",
            "l01.py",
            "DYNAMIC_CAPABILITY_MATRIX.csv",
            "PROTOCOL.md",
            "J23_TRANSFER_CONTRACT.md",
            "L01_RESIDUAL_COMPARISON.csv",
            "L01_HISTORY.csv",
            "L01_STATISTICS.csv",
        ]
        files = (
            [C / k for k in names]
            + [
                H / k
                for k in (
                    "J23_MODEL.json",
                    "input-hashes.json",
                    "build/wheel.json",
                    "build/installed.json",
                    "replay.json",
                    "forcing-difference.json",
                    "owner-identity.json",
                )
            ]
            + list(I.iterdir())
        )
        jobnames = ["bootstrap", "replay", "buildverify", "acquire02", "l0102", "cap", "model02"]
    else:
        verify(H / "design02.json")
        assert load(H / "preflight.json")["gate"] == "PASS" and not (H / "native").exists()
        files = [
            H / k for k in ("design02.json", "preflight.json", "K.npz", "M.npz", "forces.npz", "preflight-origin.json")
        ] + [C / "compare.py"]
        jobnames = ["design02", "preflight02"]
    for name in jobnames:
        p = H / "jobs" / name / "receipt.json"
        rec = load(p)
        assert (
            not rec["stop_reason"]
            and rec["exit_code"] == rec["active_processes_after"] == 0
            and rec["peak_job_commit_bytes"] <= 2**32
        )
        files.append(p)
    out = H / (stage + ".json")
    with out.open("xb") as f:
        f.write(
            encode(
                dict(phase=stage, time_epoch=time.time(), files={p.relative_to(H).as_posix(): sha(p) for p in files})
            )
        )
    print(stage, sha(out), len(files))


if __name__ == "__main__":
    freeze(sys.argv[1])

