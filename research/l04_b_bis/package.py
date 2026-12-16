"""Build, verify and reproduce the deterministic L04-B-bis public ZIP."""

import argparse
import hashlib
from pathlib import Path, PurePosixPath
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ARCHIVE = "L04-B-bis-public.zip"
WHEEL = "qf_solver-0.3.0-py3-none-any.whl"
FIXED_TIME = (2026, 12, 15, 0, 0, 0)
MANIFEST = "SHA256SUMS"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def index(members):
    return "".join(f"{sha(data)}  {name}\n" for name, data in sorted(members.items())).encode("ascii")


def safe_name(name):
    parts = PurePosixPath(name).parts
    return (bool(parts) and not name.startswith("/") and "\\" not in name
            and all(part not in {".", ".."} and ":" not in part for part in parts)
            and name == "/".join(parts))


def make_zip(path, members):
    with ZipFile(path, "w") as archive:
        for name, data in sorted(members.items()):
            info = ZipInfo(name, FIXED_TIME)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_STORED)


def verified(path):
    with ZipFile(path) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) and all(safe_name(name) for name in names)
        assert sum(info.file_size for info in archive.infolist()) < 2**26
        members = {name: archive.read(name) for name in names}
    expected = members.pop(MANIFEST)
    assert index(members) == expected
    return members | {MANIFEST: expected}


def build(research, artifacts):
    excluded = {ARCHIVE, ARCHIVE + ".sha256", MANIFEST}
    members = {path.relative_to(research).as_posix(): path.read_bytes()
               for path in research.rglob("*")
               if path.is_file() and path.name not in excluded and "__pycache__" not in path.parts}
    unit = "test_finite_kinematic_gauss_positions.py"
    members[f"tests/{unit}"] = (research.resolve().parents[1] / "tests" / "unit" / unit).read_bytes()
    members["inputs/L04-B-public.zip"] = (artifacts / "L04-B-public.zip").read_bytes()
    members[f"wheel/{WHEEL}"] = (artifacts / "wheel" / WHEEL).read_bytes()
    for prefix, subdir in (("before", "before-terminal"), ("after", "after-gui-terminal")):
        for name in ("result.json", "nodal_displacements.csv", "element_results.csv", "result.vtu"):
            members[f"terminal/{prefix}/{name}"] = (artifacts / subdir / name).read_bytes()
    members[MANIFEST] = index(members)
    (research / MANIFEST).write_bytes(members[MANIFEST])
    output = research / ARCHIVE
    make_zip(output, members)
    assert verified(output) == members
    (research / (ARCHIVE + ".sha256")).write_bytes(f"{sha(output.read_bytes())}  {ARCHIVE}\n".encode("ascii"))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    generate = sub.add_parser("generate")
    generate.add_argument("research", type=Path)
    generate.add_argument("artifacts", type=Path)
    verify = sub.add_parser("verify")
    verify.add_argument("archive", type=Path)
    repack = sub.add_parser("repack")
    repack.add_argument("archive", type=Path)
    repack.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.action == "generate":
        path = build(args.research, args.artifacts)
    else:
        members = verified(args.archive)
        path = args.archive
        if args.action == "repack":
            make_zip(args.output, members)
            assert args.output.read_bytes() == args.archive.read_bytes()
            path = args.output
    print(f"{sha(path.read_bytes())}  {path.name}")
