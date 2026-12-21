"""Distribution inventory and archive refusal tests using synthetic bytes only."""

import base64
import csv
import hashlib
import io
import json
import tarfile
import zipfile

import pytest

from scripts.validate_030_distribution import STEM, inspect_distributions


META = b"Metadata-Version: 2.4\nName: qf-solver\nVersion: 0.3.0\nRequires-Python: >=3.10\nLicense-File: LICENSE\n\nFixture\n"


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _wheel(path, contents, *, corrupt_record=False):
    files = dict(contents)
    record = f"{STEM}.dist-info/RECORD"
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    for name, payload in sorted(files.items()):
        digest = base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).rstrip(b"=").decode("ascii")
        writer.writerow((name, "sha256=" + ("A" * len(digest) if corrupt_record else digest), len(payload)))
    writer.writerow((record, "", ""))
    files[record] = stream.getvalue().encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name, payload in files.items():
            archive.writestr(name, payload)


def _sdist(path, contents):
    with tarfile.open(path, "w:gz") as archive:
        for name, payload in sorted(contents.items()):
            info = tarfile.TarInfo(f"{STEM}/{name}")
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))


@pytest.fixture
def distributions(tmp_path):
    source = tmp_path / "source"
    config = b'''[project]
name = "qf-solver"
version = "0.3.0"
requires-python = ">=3.10"
dependencies = []
license-files = ["LICENSE"]
[project.optional-dependencies]
[tool.setuptools.data-files]
examples = ["examples/*.json"]
[tool.setuptools.package-data]
qf_solver = ["docs/*.md"]
'''
    source_files = {
        "pyproject.toml": config,
        "MANIFEST.in": b"fixture",
        "README.md": b"fixture",
        "CHANGELOG.md": b"fixture",
        "CITATION.cff": b"fixture",
        "LICENSE": b"fixture",
        "scripts/check_distribution_cell.py": b"fixture",
        "scripts/check_installed_distribution.py": b"fixture",
        "src/qf_solver/__init__.py": b"fixture = True\n",
        "src/solveur/__init__.py": b"fixture = True\n",
        "src/qf_solver/docs/a.md": b"guide a",
        "src/qf_solver/docs/b.md": b"guide b",
        "examples/a.json": b"{}",
        "examples/b.json": b"{}",
    }
    for name, payload in source_files.items():
        _write(source / name, payload)
    contract = {
        "schema": "qf-030-reviewed-distribution-inventory/1",
        "reference_commit": "b0319c09a755bd8655261a1dfb9a2410c7ff84de",
        "data_files": {"examples": {"patterns": ["examples/*.json"], "files": ["examples/a.json", "examples/b.json"]}},
        "package_data": {"qf_solver": {"patterns": ["docs/*.md"], "files": ["docs/a.md", "docs/b.md"]}},
        "sdist_only": ["scripts/check_distribution_cell.py", "scripts/check_installed_distribution.py"],
        "pinned_sha256": {},
    }
    _write(source / "scripts/distribution_030_inventory.json", json.dumps(contract).encode())
    generated = {
        "PKG-INFO": META,
        "setup.cfg": b"fixture",
        "src/qf_solver.egg-info/PKG-INFO": META,
        "src/qf_solver.egg-info/SOURCES.txt": b"",
        "src/qf_solver.egg-info/dependency_links.txt": b"",
        "src/qf_solver.egg-info/entry_points.txt": b"",
        "src/qf_solver.egg-info/requires.txt": b"",
        "src/qf_solver.egg-info/top_level.txt": b"qf_solver\nsolveur\n",
    }
    source_archive = {**source_files, **generated}
    source_archive["src/qf_solver.egg-info/SOURCES.txt"] = (
        "\n".join(sorted(set(source_archive) - {"PKG-INFO", "setup.cfg"})) + "\n"
    ).encode()
    sdist = tmp_path / f"{STEM}.tar.gz"
    _sdist(sdist, source_archive)
    dist_info = f"{STEM}.dist-info/"
    wheel = {
        "qf_solver/__init__.py": source_files["src/qf_solver/__init__.py"],
        "solveur/__init__.py": source_files["src/solveur/__init__.py"],
        "qf_solver/docs/a.md": b"guide a",
        "qf_solver/docs/b.md": b"guide b",
        f"{STEM}.data/data/examples/a.json": b"{}",
        f"{STEM}.data/data/examples/b.json": b"{}",
        dist_info + "licenses/LICENSE": b"fixture",
        dist_info + "METADATA": META,
        dist_info + "WHEEL": b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        dist_info + "entry_points.txt": b"",
        dist_info + "top_level.txt": b"qf_solver\nsolveur\n",
    }
    direct = tmp_path / "direct" / f"{STEM}-py3-none-any.whl"
    rebuilt = tmp_path / "rebuilt" / f"{STEM}-py3-none-any.whl"
    _wheel(direct, wheel)
    _wheel(rebuilt, wheel)
    return source, sdist, direct, rebuilt, source_archive, wheel


def test_validator_accepts_exact_resources_and_rejects_source_glob_changes(distributions):
    source, sdist, direct, rebuilt, _, _ = distributions
    info, receipts = inspect_distributions(source, sdist, (direct, rebuilt))
    assert info["version"] == "0.3.0" and len(receipts) == 3
    extra = source / "examples" / "unreviewed.json"
    extra.write_bytes(b"{}")
    with pytest.raises(ValueError, match="Data-file members differ"):
        inspect_distributions(source, sdist, (direct, rebuilt))
    extra.unlink()
    extra_guide = source / "src/qf_solver/docs/unreviewed.md"
    extra_guide.write_bytes(b"not approved")
    with pytest.raises(ValueError, match="Package-data members differ"):
        inspect_distributions(source, sdist, (direct, rebuilt))
    extra_guide.unlink()
    (source / "src/qf_solver/docs/b.md").unlink()
    with pytest.raises(ValueError, match="Package-data members differ"):
        inspect_distributions(source, sdist, (direct, rebuilt))


def test_validator_rejects_changed_frozen_resource(distributions):
    source, sdist, direct, rebuilt, _, _ = distributions
    inventory = source / "scripts/distribution_030_inventory.json"
    contract = json.loads(inventory.read_text(encoding="utf-8"))
    resource = source / "examples/a.json"
    contract["pinned_sha256"] = {"examples/a.json": hashlib.sha256(resource.read_bytes()).hexdigest()}
    inventory.write_text(json.dumps(contract), encoding="utf-8")
    inspect_distributions(source, sdist, (direct, rebuilt))
    resource.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Frozen distribution resource differs"):
        inspect_distributions(source, sdist, (direct, rebuilt))


@pytest.mark.parametrize("extra", [
    "qf_solver/docs/unreviewed.md",
    f"{STEM}.data/data/examples/result.npz",
    f"{STEM}.data/data/qualification/studies/unreviewed/model.json",
    f"{STEM}.dist-info/unreviewed.json",
    "scripts/check_installed_distribution.py",
])
def test_validator_rejects_extra_wheel_member_even_with_valid_record(distributions, extra):
    source, sdist, direct, rebuilt, _, wheel = distributions
    _wheel(rebuilt, {**wheel, extra: b"unreviewed"})
    with pytest.raises(ValueError, match="Unexpected members"):
        inspect_distributions(source, sdist, (direct, rebuilt))


@pytest.mark.parametrize("mutation", ["missing_guide", "changed_payload", "invalid_record", "changed_metadata"])
def test_validator_rejects_missing_or_tampered_wheel_content(distributions, mutation):
    source, sdist, direct, rebuilt, _, wheel = distributions
    changed = dict(wheel)
    if mutation == "missing_guide":
        del changed["qf_solver/docs/a.md"]
    elif mutation == "changed_payload":
        changed["qf_solver/docs/a.md"] = b"not the source"
    elif mutation == "changed_metadata":
        changed[f"{STEM}.dist-info/METADATA"] = META.replace(b"Fixture", b"Different description")
    _wheel(rebuilt, changed, corrupt_record=mutation == "invalid_record")
    with pytest.raises(ValueError):
        inspect_distributions(source, sdist, (direct, rebuilt))


@pytest.mark.parametrize("mutation", ["missing_script", "extra_study", "extra_egg_info", "changed_source_bytes", "changed_sources"])
def test_validator_rejects_sdist_missing_or_extra_members(distributions, mutation):
    source, sdist, direct, rebuilt, archive, _ = distributions
    changed = dict(archive)
    if mutation == "missing_script":
        del changed["scripts/check_installed_distribution.py"]
    elif mutation == "extra_study":
        changed["qualification/studies/unreviewed/result.npz"] = b"unreviewed"
    elif mutation == "extra_egg_info":
        changed["src/qf_solver.egg-info/unreviewed.json"] = b"unreviewed"
    elif mutation == "changed_source_bytes":
        changed["src/qf_solver/docs/a.md"] = b"not the source"
    else:
        changed["src/qf_solver.egg-info/SOURCES.txt"] = b"README.md\n"
    _sdist(sdist, changed)
    with pytest.raises(ValueError):
        inspect_distributions(source, sdist, (direct, rebuilt))
