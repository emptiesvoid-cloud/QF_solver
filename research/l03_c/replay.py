"""Check hashes and replay convergence comparisons from recorded public data."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare
import independent
import oracle
from common import HERE, read, save, sha

OUTPUTS = ("ANALYTICAL_TRAJECTORIES.json", "INDEPENDENT_TRAJECTORIES.json", "TIME_HISTORIES.csv",
           "ENERGY_BALANCE.csv", "DYNAMIC_RESIDUALS.csv", "CONVERGENCE_ORDERS.csv", "COMMON_TIMES.csv", "RESULTS.json")


def verify(study):
    for line in (study/"SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, member = line.split("  ", 1)
        path = (study/member).resolve()
        if not path.is_relative_to(study.resolve()) or sha(path) != digest:
            raise ValueError(f"Evidence hash mismatch: {member}")
    for member, digest in read(study/"EXECUTION_MANIFEST.json")["sha256"].items():
        if sha(study/member) != digest:
            raise ValueError(f"Frozen input hash mismatch: {member}")


def main(study):
    verify(study)
    with tempfile.TemporaryDirectory(prefix="l03-c-replay-") as directory:
        output = Path(directory)
        save(output/"ANALYTICAL_TRAJECTORIES.json", oracle.exact(study))
        save(output/"INDEPENDENT_TRAJECTORIES.json", independent.recurrence(study))
        compare.run(study, output)
        for name in OUTPUTS:
            if (study/name).read_bytes() != (output/name).read_bytes():
                raise ValueError(f"Numerical replay differs: {name}")
    print(f"{len(OUTPUTS)} outputs reproduced byte for byte")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else HERE)
