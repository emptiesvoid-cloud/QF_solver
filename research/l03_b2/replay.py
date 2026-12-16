"""Offline replay of the archived evidence. No QF Solver dependency."""
import tempfile
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blocked_replay
import independent
import oracle
from common import HERE, read, save, sha

OUTPUTS = (
    "ANALYTICAL_SWEEP.json", "INDEPENDENT_SWEEP.json", "MODAL_INVARIANCE.csv", "HARMONIC_RESULTS.csv",
    "HARMONIC_RESULTS.json", "DYNAMIC_RESIDUALS.csv", "VERDICTS.json",
)


def verify(study):
    manifest_path = study / "SHA256SUMS"
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        digest, member = line.split("  ", 1)
        file = (study / member).resolve()
        if not file.is_relative_to(study.resolve()) or sha(file) != digest:
            raise ValueError(f"Evidence archive mismatch: {member}")
    manifest = read(study / "EXECUTION_MANIFEST.json")
    for member, digest in manifest["sha256"].items():
        if sha(study / member) != digest:
            raise ValueError(f"Frozen input mismatch: {member}")


def main(study):
    verify(study)
    with tempfile.TemporaryDirectory(prefix="l03-b2-replay-") as directory:
        output = Path(directory)
        save(output / "ANALYTICAL_SWEEP.json", oracle.evaluate(study))
        independent.run(study, output)
        blocked_replay.run(study, output)
        for name in OUTPUTS:
            if (study / name).read_bytes() != (output / name).read_bytes():
                raise ValueError(f"Numerical replay differs: {name}")
    print(f"{len(OUTPUTS)} outputs reproduced byte for byte")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE)
