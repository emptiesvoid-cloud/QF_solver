"""Non-FEM checks for selected archive layout and independent review holds."""

from __future__ import annotations

import io
import tarfile
import zipfile
from pathlib import Path

import pytest

from scripts.plan_public_package import scan_selected_payloads
from scripts.public_package_diagnostics import diagnose_inherited_findings
from scripts.public_package_layout import data_file_layout
from scripts.verify_public_package import verify_archives

ROOT = Path(__file__).resolve().parents[2]
CONSUMER = "src/qf_solver/archive_tools/archive_consumer.py"
J2 = "src/solveur/verification/j2_multifamily_performance.py"


def _inputs() -> dict[str, bytes]:
    return {path: (ROOT / path).read_bytes() for path in (CONSUMER, J2)}


def _review(payloads: dict[str, bytes]) -> dict:
    return diagnose_inherited_findings(payloads, scan_selected_payloads(payloads), {p: p for p in payloads})


def test_declared_relocation_uses_destination_and_basename() -> None:
    selected = {"qualification/study/model.json": b"{}", "examples/input.json": b"[]"}
    project = {"tool": {"setuptools": {"data-files": {
        "examples/frozen": ["qualification/study/model.json"], "examples": ["examples/*.json"],
    }}}}
    assert data_file_layout(selected, project) == {
        "examples/frozen/model.json": "qualification/study/model.json",
        "examples/input.json": "examples/input.json",
    }


def test_layout_rejects_missing_duplicate_and_recursive_inputs() -> None:
    selected = {"a/model.json": b"{}", "b/model.json": b"[]"}
    for patterns in (["missing.json"], ["a/model.json", "b/model.json"], ["**/model.json"]):
        project = {"tool": {"setuptools": {"data-files": {"examples": patterns}}}}
        with pytest.raises(ValueError):
            data_file_layout(selected, project)


def test_inherited_findings_remain_unapproved_in_source_and_wheel() -> None:
    selected = _inputs()
    result = _review(selected)
    assert result["technical_status"] == "MATCHED"
    assert result["distribution_decision"] == "HOLD_INDEPENDENT_REVIEW"
    assert result["raw_scan_status"] == "FAIL"
    assert result["publication_authorized"] is False
    installed = {name.removeprefix("src/"): data for name, data in selected.items()}
    names = {name.removeprefix("src/"): name for name in selected}
    wheel = diagnose_inherited_findings(installed, scan_selected_payloads(installed), names)
    assert wheel["technical_status"] == "MATCHED"
    assert len(wheel["matched"]) == 2
    assert wheel["distribution_decision"] == "HOLD_INDEPENDENT_REVIEW"


def test_inherited_finding_mutation_and_new_findings_fail_closed() -> None:
    selected = _inputs()
    selected[CONSUMER] += b"\n# changed\n"
    result = _review(selected)
    assert result["technical_status"] == "FAIL"
    assert result["unexpected"][0]["path"] == CONSUMER
    selected = _inputs()
    selected["src/new.py"] = ("C:/" + "Users/private/file").encode()
    result = _review(selected)
    assert result["technical_status"] == "FAIL"
    assert any(item["path"] == "src/new.py" for item in result["unexpected"])


def test_guard_changes_cannot_receive_inherited_disposition() -> None:
    selected = _inputs()
    selected[J2] = selected[J2].replace(b"branch != EXPECTED_BRANCH", b"branch == EXPECTED_BRANCH")
    assert _review(selected)["technical_status"] == "FAIL"
    selected = _inputs()
    selected[J2] += b"\n# " + b"codex/wp13-r2-multifamily" + b"\n"
    assert _review(selected)["technical_status"] == "FAIL"


def test_archive_relocation_requires_exact_bytes_and_destination(tmp_path: Path) -> None:
    selected = {
        "pyproject.toml": b'[project]\nname="qf-solver"\nversion="1.2.3"\n'
                          b'[tool.setuptools.data-files]\n"examples/study"=["qualification/model.json"]\n',
        "qualification/model.json": b'{"value": 1}',
    }
    with tarfile.open(tmp_path / "qf_solver-1.2.3.tar.gz", "w:gz") as archive:
        for name, payload in (selected | {"PKG-INFO": b"Version: 1.2.3\n"}).items():
            member = tarfile.TarInfo("qf_solver-1.2.3/" + name)
            member.size = len(payload)
            archive.addfile(member, io.BytesIO(payload))
    wheel = tmp_path / "qf_solver-1.2.3-py3-none-any.whl"
    for destination, content, expected in (
        ("examples/study/model.json", selected["qualification/model.json"], True),
        ("examples/other/model.json", selected["qualification/model.json"], False),
        ("examples/study/model.json", b"altered", False),
    ):
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr("qf_solver-1.2.3.dist-info/METADATA", b"Version: 1.2.3\n")
            archive.writestr("qf_solver-1.2.3.data/data/" + destination, content)
        if expected:
            assert verify_archives(tmp_path, selected, "1.2.3")["status"] == "PASS"
        else:
            with pytest.raises(ValueError, match="content mismatch"):
                verify_archives(tmp_path, selected, "1.2.3")
