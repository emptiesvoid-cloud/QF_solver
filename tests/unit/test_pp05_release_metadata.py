"""Targeted guards for the current public release metadata and trust surface."""

from __future__ import annotations

import json
import re
from pathlib import Path

from tests.helpers.release_expectations import RELEASE_INTENT

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10 compatibility
    import tomli as tomllib


ROOT = Path(__file__).resolve().parents[2]


def _text(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def _markdown_section(text: str, heading: str) -> str:
    match = re.search(rf"(?ms)^## {re.escape(heading)}\s*$\n(.*?)(?=^## |\Z)", text)
    assert match, f"missing Markdown section: {heading}"
    return match.group(0)


def test_028_changelog_is_structured_released_and_bounded() -> None:
    section = _markdown_section(_text("CHANGELOG.md"), "0.2.8 - Released")
    for heading in (
        "### Added",
        "### Improved",
        "### Verification and qualification",
        "### API and packaging",
        "### Documentation",
        "### Known limitations",
    ):
        assert heading in section
    assert "10.5281/zenodo.22697898" in section
    assert "10.5281/zenodo.22697897" in section
    assert "NOT_VALIDATED" in section
    assert "RESEARCH_ONLY" in section
    assert "No distributed mixed" in section
    assert "NOT_PUBLISHED_YET" not in section
    assert "NOT_AVAILABLE_YET" not in section


def test_security_policy_identifies_current_and_older_release_channels() -> None:
    security = _text("SECURITY.md")
    assert "Latest published release" in security
    published = RELEASE_INTENT.published
    assert f"Current `{published}` release" in security
    assert f"Current release: `{published}` / `v{published}`" in security
    assert f"Current `{RELEASE_INTENT.candidate}` release" not in security
    assert "Older releases" in security
    assert "0.2.7 = supported" not in security
    assert "best-effort basis" in security


def test_candidate_citation_has_unpublished_version_metadata() -> None:
    project = tomllib.loads(_text("pyproject.toml"))["project"]
    runtime = _text("src/solveur/version.py")
    citation = _text("CITATION.cff")
    assert project["version"] == RELEASE_INTENT.candidate
    assert f'__version__ = "{RELEASE_INTENT.candidate}"' in runtime
    assert 'title: "QF Solver"' in citation
    assert f'version: "{RELEASE_INTENT.candidate}"' in citation
    assert "without asserting a release date or version DOI" in citation
    assert "date-released:" not in citation
    assert "doi:" not in citation
    assert "10.5281/zenodo.22697897" in citation
    assert 'license: "Apache-2.0"' in citation
    assert 'repository-code: "https://github.com/emptiesvoid-cloud/QF_solver"' in citation
    assert "NOT_PUBLISHED_YET" not in citation
    assert "NOT_AVAILABLE_YET" not in citation

    for relative in (
        "README.md",
        "CHANGELOG.md",
        "OPEN_SOURCE_READINESS.md",
        "PUBLIC_RELEASE_POLICY.md",
        "SECURITY.md",
        "SUPPORT.md",
    ):
        text = _text(relative)
        assert "NOT_PUBLISHED_YET" not in text, relative
        assert "NOT_AVAILABLE_YET" not in text, relative

    assert "0.2.8" in _text("README.md")
    assert "0.2.8" in _text("CHANGELOG.md")
    assert "QF Solver 0.3.1 corrects stress recovery" in _text("README.md")
    assert f"QF Solver {RELEASE_INTENT.candidate} is a bounded release" in _text("README.md")
    assert "10.5281/zenodo.23106744" in _text("README.md")
    assert "10.5281/zenodo.22697897" in _text("README.md")
    assert "qf-solver==0.2.12" in _text("README.md")


def test_public_release_policy_classifies_reviewed_evidence_and_exclusions() -> None:
    policy = " ".join(_text("PUBLIC_RELEASE_POLICY.md").split())
    for phrase in (
        "controlled V&V contracts",
        "selected qualification records",
        "Owner/delivery decisions",
        "evidence manifests",
        "Large raw arrays",
        "temporary runtime outputs",
        "credentials and secrets",
    ):
        assert phrase in policy


def test_release_registry_and_public_boundaries_remain_unchanged() -> None:
    registry = json.loads(_text("qualification/0_2_8/consolidated_registry.json"))
    assert registry["combination_registry"]["state_counts"] == {
        "QUALIFIED_BOUNDED": 32,
        "EXPERIMENTAL": 14,
        "NOT_QUALIFIED": 0,
    }
    assert "no general HPC or nonlinear distributed claim" in _text("README.md")
    assert "`NOT_VALIDATED`" in _text("README.md")
    assert f"QF Solver `{RELEASE_INTENT.published}` (`v{RELEASE_INTENT.published}`) is the current published release" in _text("CONTRIBUTING.md")
    assert "10.5281/zenodo.23214487" in _text("SECURITY.md")
    assert "haven't had the time to put everything on GitHub" not in _text("CONTRIBUTING.md")
