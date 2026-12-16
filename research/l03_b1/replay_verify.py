"""Check public evidence hashes and compare a regenerated modal replay."""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = (
    "ARCHIVE_COMPARISON.csv", "MATRIX_COMPARISON.csv", "EIGENPAIR_COMPARISON.csv",
    "MASS_ORTHOGONALITY.csv", "SUBSPACE_COMPARISON.csv", "PROJECTION_INVARIANCE.csv",
    "CHECKS.json", "MODAL_BASIS.json",
)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest(root):
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        candidate = (root / name).resolve()
        if not candidate.is_relative_to(root.resolve()) or sha(candidate) != digest:
            raise ValueError(f"Hash mismatch for {name}")


if __name__ == "__main__":
    manifest(HERE)
    if len(sys.argv) > 1:
        replay = Path(sys.argv[1])
        for name in FILES:
            if (HERE / name).read_bytes() != (replay / name).read_bytes():
                raise ValueError(f"Replay differs for {name}")
        print(f"{len(FILES)} numerical outputs match byte for byte")
    else:
        print("SHA-256 manifest verified")
