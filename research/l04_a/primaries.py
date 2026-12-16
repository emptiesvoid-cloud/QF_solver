"""Stage the large private ZIP64 payload in a single bounded streaming pass."""

from pathlib import Path
import sys
import json
import hashlib
import zipfile

home, out = map(Path, sys.argv[1:])


def read(f):
    return json.loads(f.read_bytes())


cfg = read(Path(__file__).parent / "execution.json")
paths = {k: Path(v) for k, v in cfg["archives"].items()}
c, v = paths["confirmation"], paths["v2"]
expected = {}
paths_to_save = {}
for base in [c, v]:
    for line in (base / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if line:
            digest, key = line.split("  ", 1)
            expected[base / key] = digest
    paths_to_save[base / "SHA256SUMS"] = None
for base in [c / "qf", v / "aster"]:
    for key, digest in read(base / "artifacts.json").items():
        expected[base / "run" / key] = digest
    for f in base.iterdir():
        if f.is_file():
            paths_to_save[f] = None
for f in expected:
    if f.is_file():
        paths_to_save[f] = None
for k, key in paths.items():
    if k not in ("confirmation", "v2"):
        expected[key] = cfg["pins"].get(k, read(c / "qf/manifest.json")["pins"].get(key.as_posix()))
        paths_to_save[key] = None
paths_to_save[v / "input/qf.json"] = None
for root in (v / "dist", v / "route-fix/dist"):
    paths_to_save[next(root.glob("qf_solver*.whl"))] = None
assert all(f.is_file() for f in expected)
nbytes = sum(f.stat().st_size for f in paths_to_save)
print("private members, bytes", len(paths_to_save), nbytes, flush=True)
assert nbytes < 34 * 2**30
manifest = {}
with zipfile.ZipFile(out / "L04-A-full.zip", "x", allowZip64=True) as z:
    for f in sorted(paths_to_save):
        name = "owner/" + f.relative_to(f.anchor).as_posix()
        assert name not in manifest
        entry = zipfile.ZipInfo(name, (2026, 12, 15, 0, 0, 0))
        entry.create_system = 3
        entry.external_attr = 0o100644 << 16
        entry.file_size = f.stat().st_size
        h = hashlib.sha256()
        with z.open(entry, "w") as w, f.open("rb") as r:
            while chunk := r.read(4 * 1024**2):
                h.update(chunk)
                w.write(chunk)
        if f in expected:
            assert h.hexdigest() == expected[f], name
        manifest[name] = dict(bytes=entry.file_size, sha256=h.hexdigest())
        if not len(manifest) % 500:
            print(len(manifest), z.fp.tell(), flush=True)
(out / "private.json").write_text(json.dumps(manifest, sort_keys=True, indent=2), encoding="utf-8")
print(len(manifest), nbytes)
