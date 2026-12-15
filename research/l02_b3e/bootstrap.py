"""Private intake of the immutable B3c/B3d proofs. No numerical evaluation."""

import hashlib
import json
import shutil
import subprocess
import sys
import venv
import zipfile
from pathlib import Path

H = Path.cwd()
C = H.parent / "qf_l02_b3c_20261215"
D = H.parent / "qf_l02_b3d_20261215"
path = H / "repo/research/l02_b3e"


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(*a):
    subprocess.run([sys.executable, "-I", "-B", *map(str, a)], check=True)


if __name__ == "__main__":
    files = {}
    for k, peer, ref, h, oh, n in [
        (
            "c",
            C,
            "52f665e989e235a2cc8b7aea87e94f151e7fa853",
            "1ccf6f0a0d43ba1a49808be044d7f014404a8807ef5cad30c41bc37ed07a0c7f",
            "9eaecc1ddef3ea5bba2d618bfde9993f544d6efda5e699d9996b1f0707b28255",
            925,
        ),
        (
            "d",
            D,
            "54e25e2d7212d6df09e7399b986e79f92aa830fb",
            "4fa2410eaa344badcc181854ceb66db9c16d41b92bb82e50bb099e734d06085f",
            "e811e26bf9d162761be114fcc8725b1f21fd9e5419dfbbf2cba05cece79fb44e",
            404,
        ),
    ]:
        owner = peer / f"L02-B3{k}-Owner.zip"
        assert sha(owner) == oh == owner.with_suffix(".zip.sha256").read_text().split()[0]
        with zipfile.ZipFile(owner) as z:
            prefix = f"L02-B3{k}/"
            m = prefix + "SHA256SUMS.txt"
            reg = {prefix + p: v for v, p in (s.split("  ", 1) for s in z.read(m).decode().splitlines())}
            assert len(z.namelist()) == n and set(z.namelist()) == set(reg) | {m}
            for p, v in reg.items():
                with z.open(p) as fh:
                    assert hashlib.file_digest(fh, "sha256").hexdigest() == v, p
        stem = f"research/l02_b3{k}"
        root = peer / "repo" / stem
        tree = (
            subprocess.check_output(["git", "-C", str(H / "repo"), "ls-tree", "-r", ref, "--", stem])
            .decode()
            .splitlines()
        )
        for row in tree:
            meta, p = row.split("\t")
            raw = (peer / "repo" / p).read_bytes()
            assert hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == meta.split()[-1], p
        for line in (root / "SHA256SUMS.txt").read_text().splitlines():
            v, p = line.split("  ", 1)
            assert sha(root / p) == v, p
        arc = root / "evidence.tar.xz"
        assert sha(arc) == h
        files[k] = dict(owner=oh, entries=n, public=h, git=ref, blobs=len(tree))
        print(k, files[k], flush=True)
        if k == "c":
            run(root / "verify_archive.py", arc, H / "input")
        else:
            run(root / "archive_io.py", "unpack", arc, H / "dproof")
            assert sha(H / "dproof/B3c/evidence.tar.xz") == files["c"]["public"]
            for leaf in ("solves", "fields"):
                shutil.copytree(H / "dproof" / leaf, H / leaf)
    assert (
        sha(H / "repo/research/l02_b1/evidence.tar.xz")
        == "ece99a88307cff843d2425a4fa504c777dabcf380cf20c441ac8ccb65b1ea541"
    )
    shutil.copytree(C / "setup", H / "setup")
    w = json.loads((H / "setup/wheel.json").read_bytes())
    assert (
        sha(H / "setup/dist" / w["filename"])
        == w["sha256"]
        == "0559e9c321dc8b21c8e7b94bf174a6a335a778d8759c7dcf305301ab243480f2"
    )
    venv.create(H / "venv", with_pip=False)
    for leaf in ("Lib", "qualification", "requirements", "examples", "share"):
        src = C / "venv" / leaf
        dst = H / "venv" / leaf
        shutil.copytree(
            src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "pip", "pip-*", "*.whl")
        )
        for p in dst.rglob("*"):
            if p.is_file():
                assert sha(p) == sha(src / p.relative_to(dst))
    files["wheel"] = w
    (H / "intake.json").write_text(json.dumps(files, indent=2))
    print("B1, B3c, B3d, venv verified.", flush=True)
