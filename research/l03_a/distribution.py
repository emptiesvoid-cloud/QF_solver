"""Build the distribution from the exact selected Git tree, install outside the checkout."""

import subprocess, hashlib, json, os, sys
import zipfile
from pathlib import Path

H = Path.cwd()
R = H / "repo"
BASE = "dfdd3cfd053312ab2da4d66870b8cc31c782d1c0"
P = H / "build"
PY = H / "venv/Scripts/python.exe"


def run(*a, here=H):
    print("COMMAND", *a, flush=True)
    subprocess.run([str(x) for x in a], cwd=here, check=True)


def git(*a):
    return subprocess.check_output(["git", "-C", str(R), *a]).decode().strip()


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p, obj):
    p.write_bytes((json.dumps(obj, indent=2, sort_keys=True) + "\n").encode())


def main():
    P.mkdir()
    os.environ["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    os.environ["SOURCE_DATE_EPOCH"] = git("show", "-s", "--format=%ct", BASE)
    paths = [
        "src",
        "pyproject.toml",
        "MANIFEST.in",
        "README.md",
        "CHANGELOG.md",
        "LICENSE",
        "LICENSE-DOCS",
        "NOTICE",
        "CITATION.cff",
        "THIRD_PARTY_LICENSES.md",
        "examples",
        "qualification",
        "requirements",
    ]
    # Only wheel inputs. No checkout or unrelated campaign output enters the builder.
    tree = git("ls-tree", "-r", BASE, "--", *paths)
    wanted = {}
    import tomllib

    table = tomllib.loads((R / "pyproject.toml").read_text())["tool"]["setuptools"]["data-files"]
    for globs in table.values():
        for pattern in globs:
            for file in R.glob(pattern):
                wanted[file.relative_to(R).as_posix()] = True
    entries = {}
    for line in tree.splitlines():
        meta, name = line.split("\t")
        if not (name.startswith("src/") or name in paths or name in wanted):
            continue
        data = (R / name).read_bytes()
        digest = meta.split()[-1]
        if hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != digest:
            data = subprocess.check_output(["git", "-C", str(R), "cat-file", "blob", digest])
        assert hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == digest
        dest = P / "source" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        entries[name] = digest
    assert set(wanted) <= entries.keys()
    save(P / "source-hashes.json", entries)
    run(PY, "-I", "-B", "-m", "pip", "wheel", "--no-deps", "--verbose", "--wheel-dir", P / "dist", P / "source")
    (wh,) = (P / "dist").glob("qf_solver-0.3.0-*.whl")
    run(PY, "-I", "-B", "-m", "pip", "install", "--no-index", "--no-deps", wh)
    run(PY, "-I", "-B", "-m", "pip", "check")
    verify()


def verify():
    import base64, csv, io

    entries = json.loads((P / "source-hashes.json").read_bytes())
    (wh,) = (P / "dist").glob("qf_solver-0.3.0-*.whl")
    os.environ["SOURCE_DATE_EPOCH"] = git("show", "-s", "--format=%ct", BASE)
    deps = subprocess.check_output([PY, "-I", "-B", "-m", "pip", "list", "--format", "json"])
    installed = {}
    with zipfile.ZipFile(wh) as z:
        rec = next(n for n in z.namelist() if n.endswith(".dist-info/RECORD"))

        def validate(blob, reader):
            count = 0
            for key, hashval, length in csv.reader(io.StringIO(blob.decode())):
                if not hashval:
                    assert key == rec or key.endswith(".pyc")
                    continue
                data = reader(key)
                assert str(len(data)) == length
                assert hashval == "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip(
                    "="
                )
                count += 1
            return count

        lib = H / "venv/Lib/site-packages"

        def from_disk(rel):
            path = (lib / rel).resolve()
            assert path.is_relative_to(H / "venv")
            return path.read_bytes()

        assert validate(z.read(rec), z.read) == len(z.namelist()) - 1
        installed_count = validate(from_disk(rec), from_disk)
        for name in z.namelist():
            if name.endswith("/"):
                continue
            if ".data/data/" in name:
                path = H / "venv" / name.split(".data/data/")[1]
            else:
                path = H / "venv/Lib/site-packages" / name
            content = z.read(name)
            if name != rec:
                assert content == path.read_bytes(), name
            if name.startswith(("qf_solver/", "solveur/")):
                assert content == (P / "source/src" / name).read_bytes(), name
            installed[name] = sha(path)
    save(P / "installed.json", installed)
    run(
        PY,
        "-I",
        "-B",
        "-c",
        "import qf_solver,solveur,sys; print(sys.prefix,qf_solver.__file__,solveur.__file__,qf_solver.__version__)",
    )
    save(
        P / "wheel.json",
        dict(
            base=BASE,
            tree=git("rev-parse", BASE + "^{tree}"),
            src=git("rev-parse", BASE + ":src"),
            entries=len(entries),
            source=sha(P / "source-hashes.json"),
            installed=sha(P / "installed.json"),
            installed_count=len(installed),
            installed_record_hashes=installed_count,
            record_rewritten_by_pip=True,
            build_backend="setuptools 84.2.1",
            wheel=wh.name,
            sha256=sha(wh),
            size=wh.stat().st_size,
            environment=json.loads(deps),
            python=sys.version,
            epoch=os.environ["SOURCE_DATE_EPOCH"],
        ),
    )
    print(sha(wh), len(installed), "verified")


if __name__ == "__main__":
    if sys.argv[1:] == ["verify"]:
        verify()
    else:
        main()
