"""Read the three public volumes offline. Never imports QF or calls a linear solver."""

from pathlib import Path
import tempfile, hashlib, tarfile, zipfile, sys, os, subprocess, shutil, json, csv, math

C = Path(__file__).resolve().parent


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def safe(root, name):
    target = (root / name).resolve()
    assert target.is_relative_to(root) and target != root
    return target


def unpack(out):
    with tarfile.open(C / "evidence.tar.xz", "r:xz") as pack:
        for info in pack:
            assert info.isfile()
            path = safe(out, info.name)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as dst, pack.extractfile(info) as src:
                shutil.copyfileobj(src, dst)
    members = load(out / "CONTENTS.json")
    assert set(members) == {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()} - {"CONTENTS.json"}
    for name, value in members.items():
        assert sha(safe(out, name)) == value, name
    states = load(out / "checkpoint-hashes.json")
    assert len(states) == 800
    for series in (1, 2):
        with zipfile.ZipFile(C / f"states-{series:03d}.zip") as z:
            assert len(z.infolist()) == 400
            for entry in z.infolist():
                assert entry.filename in states
                dest = safe(out / "native", entry.filename)
                with dest.open("xb") as f:
                    f.write(z.read(entry))
                assert sha(dest) == states[entry.filename]
    assert len(list((out / "native").glob("state.step*.npz"))) == 800
    return members


def compare(left, right):
    if left.read_bytes() == right.read_bytes():
        return "IDENTICAL"
    with left.open(encoding="utf-8-sig", newline="") as a, right.open(encoding="utf-8-sig", newline="") as b:
        for i, (l, r) in enumerate(zip(csv.reader(a), csv.reader(b), strict=True)):
            for j, (u, v) in enumerate(zip(l, r, strict=True)):
                if u == v:
                    continue
                try:
                    ok = math.isclose(float(u), float(v), abs_tol=0, rel_tol=1e-12)
                except ValueError:
                    ok = False
                assert ok, (left.name, i, j, u, v)
    return "NUMERIC_REPLAY_ONLY"


def run():
    assert __debug__ and sys.flags.isolated and sys.flags.dont_write_bytecode
    if (C / "SHA256SUMS").exists():
        for line in (C / "SHA256SUMS").read_text().splitlines():
            h, n = line.split("  ", 1)
            assert sha(safe(C, n)) == h, n
    env = dict(os.environ)
    env.update(
        {
            k: "1"
            for k in [
                "OMP_NUM_THREADS",
                "MKL_NUM_THREADS",
                "OPENBLAS_NUM_THREADS",
                "BLIS_NUM_THREADS",
                "NUMEXPR_NUM_THREADS",
                "VECLIB_MAXIMUM_THREADS",
            ]
        }
    )
    with tempfile.TemporaryDirectory() as name:
        d = Path(name).resolve()
        members = unpack(d)
        root = d / "readback"
        root.mkdir()
        for mod in ("common", "l01", "compare", "context_metrics", "supplement", "balances"):
            shutil.copyfile(C / (mod + ".py"), root / (mod + ".py"))
        # Only a temporary copy of reviewed scripts writes regenerated tables.
        for script in ("l01", "compare", "context_metrics", "supplement", "balances"):
            subprocess.run([sys.executable, "-I", "-B", str(root / (script + ".py"))], check=True, cwd=d, env=env)
        assert (
            sha(d / "J23_LAST_FREE.csv") == members["J23_LAST_FREE.csv"]
            and sha(d / "supplement.json") == members["supplement.json"]
        )
        comparisons = {p.name: compare(p, C / p.name) for p in sorted(root.glob("*.csv"))}
        assert len(comparisons) == 10
        assert load(d / "checkpoint-hashes.json") == {p.name: sha(p) for p in (d / "native").glob("state.step*.npz")}
        assert load(d / "statistics.json")["comparison"] == load(d / "recorded-statistics.json")["comparison"]
        print("Verified", len(members), "members + 800 states", comparisons)


if __name__ == "__main__":
    run()
