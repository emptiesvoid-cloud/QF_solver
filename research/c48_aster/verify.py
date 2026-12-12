"""Read-only, no Docker: replay pinned raw arrays and both C48 comparisons."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import gate, analyze
from sites import main as probes
from archive import read, sha, require


def verify(root):
    for name, pin in {
        "element/work/fields.npz": "f585a16944b19a31036971ea539681e55a8fe0fef6d5272d61adea26177c91b2",
        "element/manifest.json": "bb02d08d162b0e359a26f9bf53f7f3d2b755947b139c09ec79d2d99a6702a72e",
        "metrics.json": "13b8a8a89c087ca7fbb141f5045b82d49e8fc6bae881114877e0f3ca47a9388d",
        "sites.json": "ea9a0d145ac527dfb4983da99b8c378a318440da94a22e7cceaeb5cbb2587c9e",
        "probes.npz": "fcdc9ac843587af7d74e44093f0319fca9cc845448db18ac7d17ac2d3f3d8268",
        "replay/aggregate-14dfb1eb.json": "29a84c4a5423d8f51691bd548f2b6b2efea29389bbcb9ee7720c2d1d9d9bceb8",
    }.items():
        require(sha(root / name) == pin, name)
    print("Element", gate(root / "element")["native_vs_rational"])
    full = analyze(root / "full", True)
    require(full == read(root / "metrics.json"), "full aggregate")
    print("Native", full["native_vs_rational"])
    print("Transfer", full["basix"]["transfer_vs_v8"])
    probes(root, False)


if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve())
