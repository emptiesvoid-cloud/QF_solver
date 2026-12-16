"""Verify the ZIP and reproduce all mechanical tables without calling the solver."""

import hashlib
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

RESULTS = ("GLOBAL_RESULTS.csv", "FIELD_COMPARISON.csv", "NODAL_COMPARISON.csv", "ENERGY_BALANCE.csv",
           "NEWTON_HISTORY.csv", "VERDICTS.json", "INDEPENDENT.json")


def replay(path):
    with TemporaryDirectory(prefix="qf-l04-b-replay-") as work, ZipFile(path) as archive:
        members = archive.namelist()
        assert len(set(members)) == len(members)
        expected = {}
        for line in archive.read("SHA256SUMS").decode("ascii").splitlines():
            digest, name = line.split("  ", 1)
            assert name not in expected
            expected[name] = digest
        assert set(members) == set(expected) | {"SHA256SUMS"}
        root = Path(work) / "bundle"
        result = Path(work) / "result"
        result.mkdir()
        for name, digest in expected.items():
            member = PurePosixPath(name)
            assert not member.is_absolute() and ".." not in member.parts and ":" not in name and "\\" not in name
            data = archive.read(name)
            assert hashlib.sha256(data).hexdigest() == digest, name
            location = root.joinpath(*member.parts)
            location.parent.mkdir(parents=True, exist_ok=True)
            location.write_bytes(data)
        env = {k: v for k, v in os.environ.items() if k.upper() not in {"PYTHONPATH", "PYTHONHOME"}}
        env.update({key: "1" for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS")})
        subprocess.run([sys.executable, "-B", root / "compare.py", root, result], check=True, env=env)
        subprocess.run([sys.executable, "-B", root / "independent.py", root, result / "INDEPENDENT.json"],
                       check=True, env=env)
        for name in RESULTS:
            assert (result / name).read_bytes() == (root / name).read_bytes(), name
        print(f"{len(expected)} authenticated inputs and {len(RESULTS)} exact replay outputs")


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
