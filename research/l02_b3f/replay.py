"""Verify every member. Read frozen arrays, never call a product operator or a solver."""

from pathlib import Path, PurePosixPath
import hashlib
import json
import subprocess
import sys
import tarfile
import time
import numpy as np
from threadpoolctl import threadpool_info


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_archive(path, work):
    manifest = json.loads((path / "ARCHIVE.json").read_bytes())
    archive = path / "evidence.tar.xz"
    assert archive.stat().st_size == manifest["size"] and sha(archive.read_bytes()) == manifest["sha256"]
    dig = {}
    with tarfile.open(archive, mode="r|xz") as stream:
        for obj in stream:
            key = PurePosixPath(obj.name)
            p = (work / key).resolve()
            assert obj.isfile() and not key.is_absolute() and ".." not in key.parts and p.is_relative_to(work)
            assert obj.size < 64 * 2**20 and obj.name not in dig
            data = stream.extractfile(obj).read()
            dig[obj.name] = sha(data)
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("xb") as f:
                f.write(data)
    assert len(dig) == manifest["members"] and dig.pop("INDEX.json") == manifest["index_sha256"]
    assert json.loads((work / "INDEX.json").read_bytes()) == dig
    return manifest


def replay():
    assert sys.flags.isolated and __debug__ and sys.flags.dont_write_bytecode
    assert all(t["num_threads"] == 1 for t in threadpool_info())
    c = Path(__file__).resolve().parent
    work = Path(sys.argv[1]).resolve()
    work.mkdir(exist_ok=False)
    m = read_archive(Path(sys.argv[2]) if len(sys.argv) > 2 else c, work)
    times = {}
    for task in [
        "capture.py audit",
        "rigid.py",
        "polynomial.py",
        "work.py",
        "predict.py",
        "independent.py",
        "audit_change.py",
        "roundoff.py",
        "attribution.py",
        "summary.py",
    ]:
        filename, *args = task.split()
        assert sha((c / filename).read_bytes()) == sha((work / "scripts" / filename).read_bytes())
        t = time.perf_counter()
        subprocess.run([sys.executable, "-I", "-B", str(c / filename), *args], cwd=work, check=True)
        times[task] = time.perf_counter() - t

    def names(folder):
        return {p.relative_to(folder) for p in folder.rglob("*") if p.is_file()}

    files = names(work / "expected")
    assert files == names(work / "out")
    assert (work / "operator-seal.json").read_bytes() == (c / "OPERATOR_SEAL.json").read_bytes()
    arrays = identical = 0
    for name in sorted(files):
        a, b = [work / key / name for key in ["expected", "out"]]
        if a.suffix == ".npz":
            with np.load(a, allow_pickle=False) as one, np.load(b, allow_pickle=False) as two:
                assert set(one.files) == set(two.files)
                for key in one.files:
                    assert (
                        one[key].dtype == two[key].dtype
                        and one[key].shape == two[key].shape
                        and one[key].tobytes() == two[key].tobytes()
                    ), (
                        name,
                        key,
                    )
                    arrays += 1
        else:
            assert sha(a.read_bytes()) == sha(b.read_bytes()), name
            identical += 1
    summary = dict(
        archive=m,
        byte_identical=identical,
        npz=len(files) - identical,
        arrays_equal=arrays,
        steps_seconds=times,
        product_calls=0,
        global_solves=0,
    )
    (work / "REPLAY.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    print(summary)


if __name__ == "__main__":
    replay()
