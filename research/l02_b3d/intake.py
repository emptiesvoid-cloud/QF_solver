"""Verify original Owner data and independently check all B3c publication bytes."""

import csv
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath

HOME = Path.cwd()
PEER = HOME.parent / "qf_l02_b3c_20261215"
REF = "52f665e989e235a2cc8b7aea87e94f151e7fa853"
PUBLIC = "1ccf6f0a0d43ba1a49808be044d7f014404a8807ef5cad30c41bc37ed07a0c7f"
OWNER = "9eaecc1ddef3ea5bba2d618bfde9993f544d6efda5e699d9996b1f0707b28255"


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def select(n, private):
    if private:
        return n.startswith(("original/campaign/AC80/", "original/campaign/DAM80/"))
    return n.startswith("public/research/l02_b3c/")


def main(mode):
    dst = HOME / "source"
    dst.mkdir(exist_ok=False)
    owner = PEER / "L02-B3c-Owner.zip"
    assert sha(owner) == owner.with_suffix(".zip.sha256").read_text().split()[0] == OWNER
    with zipfile.ZipFile(owner) as z:
        prefix = "L02-B3c/"
        reg = {
            n: h for h, n in (s.split("  ", 1) for s in z.read(prefix + "SHA256SUMS.txt").decode("utf8").splitlines())
        }
        assert set(z.namelist()) == {prefix + n for n in [*reg, "SHA256SUMS.txt"]} and len(z.namelist()) == 925
        for n, h in sorted(reg.items()):
            path = PurePosixPath(n)
            assert not path.is_absolute() and ".." not in path.parts and "\\" not in n and ":" not in n
            with z.open(prefix + n) as f:
                assert hashlib.file_digest(f, "sha256").hexdigest() == h, n
            if select(n, True) or select(n, False):
                p = dst.joinpath(*path.parts)
                p.parent.mkdir(parents=True, exist_ok=True)
                with z.open(prefix + n) as f, p.open("xb") as out:
                    shutil.copyfileobj(f, out)
    root = dst / "public/research/l02_b3c"
    tree = (
        subprocess.check_output(["git", "-C", str(HOME / "repo"), "ls-tree", "-r", REF, "--", "research/l02_b3c"])
        .decode()
        .splitlines()
    )
    assert len(tree) == len(list(p for p in root.rglob("*") if p.is_file()))
    for line in tree:
        meta, n = line.split("\t")
        raw = (dst / "public" / n).read_bytes()
        assert hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == meta.split()[-1], n
    for line in (root / "SHA256SUMS.txt").read_text("utf8").splitlines():
        h, n = line.split("  ", 1)
        assert sha(root / n) == h, n
    assert sha(root / "evidence.tar.xz") == PUBLIC
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            str(root / "verify_archive.py"),
            str(root / "evidence.tar.xz"),
            str(HOME / "input"),
        ],
        check=True,
    )
    records = json.loads((HOME / "input/SHA256.json").read_bytes())["files"]
    for k in ("AC80", "DAM80"):
        for n in ("primary.npz", "K.npz", "reduced.npz", "transform.npz", "native-fields.npz"):
            name = f"campaign/{k}/{n}"
            assert sha(dst / "original" / name) == sha(HOME / "input" / name) == records[name]["original"], name
    readings = {}
    for n in (
        "REPORT.md",
        "PROTOCOL.md",
        "PHASE_A.md",
        "PREFLIGHT.md",
        "METHODS.md",
        "README.md",
        "contract.json",
        "results/states.csv",
        "results/decisions.json",
        "results/regions.csv",
        "results/distance.csv",
        "results/native_rings.csv",
        "results/term_zones.csv",
    ):
        p = root / n
        s = p.read_text("utf8")
        count = len(list(csv.DictReader(s.splitlines()))) if p.suffix == ".csv" else len(s.splitlines())
        readings[n] = dict(sha256=sha(p), count=count)
    # Copy only the pinned numerical/plotting stack into the dedicated environment.
    site = PEER / "venv/Lib/site-packages"
    dest = HOME / "venv/Lib/site-packages"
    deps = {}
    for p in sorted(site.iterdir()):
        if (
            p.name.startswith(("_pytest", "__pycache__", "solveur", "qf_solver", "pip", "pytest", "py.py"))
            or p.suffix == ".whl"
        ):
            continue
        if p.is_dir():
            shutil.copytree(p, dest / p.name, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copyfile(p, dest / p.name)
    for p in dest.rglob("*"):
        if p.is_file():
            assert sha(p) == sha(site / p.relative_to(dest))
            deps[p.relative_to(dest).as_posix()] = sha(p)
    (HOME / "intake.json").write_text(
        json.dumps(
            dict(
                owner=OWNER,
                public=PUBLIC,
                owner_entries=925,
                commit=REF,
                files=readings,
                dependencies=deps,
                records=records,
            ),
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("Owner 925, public", len(records), "B3c Git", len(tree), "dependencies", len(deps), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
