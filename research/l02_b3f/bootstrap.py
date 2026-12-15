"""Verify the frozen B3e sources, both full inventories and the B1 wheel. No model evaluation."""

from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import tarfile
import zipfile
import venv

H = Path.cwd()
PEER = H.parent / "qf_l02_b3e_20261215"
ROOT = PEER / "repo/research/l02_b3e"
REF = "9f64377274f649c2cc87bfff9aa57ba300daec97"
PUBLIC = "af8166aa31fefacaca7453c7233c34da3f06506a5bc493adfc77bf4e8149617d"
OWNER = "50f9a0637b865b97ea839fcb03382308c342f47438c6a1dc7eaab275cf0e2fb8"
WHEEL = "0559e9c321dc8b21c8e7b94bf174a6a335a778d8759c7dcf305301ab243480f2"


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def reader(p):
    return json.loads(p.read_bytes())


def main():
    report = {}
    tree = (
        subprocess.check_output(["git", "-C", str(H / "repo"), "ls-tree", "-r", REF, "--", "research/l02_b3e"])
        .decode()
        .splitlines()
    )
    for line in tree:
        meta, n = line.split("\t")
        b = (PEER / "repo" / n).read_bytes()
        assert hashlib.sha1(f"blob {len(b)}\0".encode() + b).hexdigest() == meta.split()[-1], n
    for row in (ROOT / "SHA256SUMS").read_text().splitlines():
        assert sha(ROOT / row[66:]) == row[:64]
    for f, stat in reader(H / "reading.json").items():
        assert sha(ROOT / f) == stat["sha256"]
    report.update(git=REF, blobs=len(tree), reading_sha=sha(H / "reading.json"))
    assert sha(ROOT / "evidence.tar.xz") == PUBLIC == reader(ROOT / "archive.json")["sha256"]
    got = {}
    with tarfile.open(ROOT / "evidence.tar.xz", "r|xz") as z:
        for member in z:
            assert member.isfile() and member.name not in got
            buf = z.extractfile(member).read()
            if member.name == "SHA256.json":
                assert hashlib.sha256(buf).hexdigest() == reader(ROOT / "archive.json")["inventory"]
                inv = json.loads(buf)["files"]
            else:
                got[member.name] = hashlib.sha256(buf).hexdigest()
    assert got == {k: r["sha256"] for k, r in inv.items()}
    report.update(public=PUBLIC, indexed=len(got))
    arc = PEER / "L02-B3e-Owner.zip"
    assert sha(arc) == OWNER == arc.with_suffix(".zip.sha256").read_text().split()[0]
    with zipfile.ZipFile(arc) as z:
        index = "L02-B3e/SHA256SUMS.txt"
        reg = {s[66:]: s[:64] for s in z.read(index).decode().splitlines()}
        assert len(z.namelist()) == 1 + len(reg) and set(z.namelist()) == set(reg) | {index}
        for n, v in reg.items():
            with z.open(n) as f:
                assert hashlib.file_digest(f, "sha256").hexdigest() == v, n
        report.update(owner=OWNER, entries=len(z.namelist()))
        take = {}
        for tag in ["AC40", "DAM40", "AC80", "DAM80"]:
            src = {"AC40": "prior/campaign/AC", "DAM40": "history/campaign/MITC3-T2-N3"}.get(tag, "campaign/" + tag)
            for name in [
                "input/" + src + "/primary.npz",
                "imposed01/" + tag + "/blocks.npz",
                "imposed01/" + tag + "/fields.npz",
                "imposed01/" + tag + "/probe.npz",
                "imposed01/" + tag + "/consistency.npz",
                "campaign/" + tag + "/primary.npz",
                "history/" + tag + "/fields.npz",
                "results/" + tag + "/fields.npz",
            ]:
                key = "L02-B3e/" + name
                if key not in reg:
                    print("not present", name, flush=True)
                    continue
                if name in inv:
                    assert reg[key] == inv[name]["original"]
                short = tag + "/" + name.split("/")[0] + "-" + name.split("/")[-1]
                target = H / "data" / short
                target.parent.mkdir(exist_ok=True, parents=True)
                target.write_bytes(z.read(key))
                assert sha(target) == reg[key]
                take[short] = dict(sha256=reg[key], name=name, in_public=name in inv)
        for n in ("setup/wheel.json", "setup/dist/qf_solver-0.3.0-py3-none-any.whl"):
            t = H / n
            t.parent.mkdir(exist_ok=True, parents=True)
            t.write_bytes(z.read("L02-B3e/" + n))
        report["input"] = take
    wheel = H / "setup/dist/qf_solver-0.3.0-py3-none-any.whl"
    assert (
        WHEEL
        == sha(wheel)
        == reader(H / "setup/wheel.json")["sha256"]
        == reader(ROOT / "contract.json")["wheel"]
        == reader(ROOT / "EXECUTION_MANIFEST.json")["wheel"]
    )
    report["wheel"] = reader(H / "setup/wheel.json")
    print({k: v for k, v in report.items() if k != "input"}, flush=True)
    env = H / "venv"
    venv.create(env, with_pip=False)
    for folder in ("Lib", "qualification", "requirements", "examples", "share"):
        src = PEER / "venv" / folder
        shutil.copytree(
            src, env / folder, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "pip", "pip-*", "*.whl")
        )
    with zipfile.ZipFile(wheel) as z:
        py = [n for n in z.namelist() if n.startswith(("qf_solver/", "solveur/")) and n.endswith(".py")]
        for name in py:
            assert z.read(name) == (env / "Lib/site-packages" / name).read_bytes()
        report["python_sources"] = len(py)
    (H / "intake.json").write_bytes((json.dumps(report, indent=2, sort_keys=True) + "\n").encode())
    print(len(take), "inputs and", len(py), "installed Python sources checked", flush=True)


if __name__ == "__main__":
    main()
