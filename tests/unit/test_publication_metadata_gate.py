"""Publication metadata must match the current release phase and evidence."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from scripts.check_publication_metadata import PUBLIC_PAGES, check_publication_metadata
from tests.helpers.release_expectations import RELEASE_INTENT


ROOT = Path(__file__).resolve().parents[2]
VERSION = "0.2.11"
TAG = "v0.2.11"
VERSION_DOI = "10.5281/zenodo.23214487"
RELEASE_DATE = "2026-10-07"
PUBLICATION_RECORD = ROOT / "qualification/0_2_11/publication_verification_0_2_11.json"
RELEASE_CONTRACT = ROOT / "qualification/0_2_11/authorized_selected_package_release_contract_afd2efa.json"


def _write_release_copy(root: Path, phase: str, *, doi: str | None = None, released: bool = False) -> None:
    root.mkdir(parents=True, exist_ok=True)
    citation_fields = [
        "cff-version: 1.2.0",
        f'message: "Use concept DOI 10.5281/zenodo.22697897. {"Published version DOI is available." if doi else "This metadata identifies version 0.2.11 without asserting a release date or version DOI."}"',
        "type: software",
        f'version: "{VERSION}"',
    ]
    if released:
        citation_fields.extend([f'date-released: "{RELEASE_DATE}"', f'doi: "{doi}"'])
    citation_fields.extend([
        'title: "QF Solver"',
        'license: "Apache-2.0"',
        'authors: [{family-names: "Farinazzo", given-names: "Quentin"}]',
    ])
    changelog_heading = f"## {VERSION} - Released" if released else f"## {VERSION} - Release candidate; not published"
    old_version = "0.2.10"
    files = {
        "pyproject.toml": f'[project]\nname = "qf-solver"\nversion = "{VERSION}"\n',
        "CITATION.cff": "\n".join(citation_fields) + "\n",
        "README.md": (
            f"The current QF Solver release is `{VERSION}`. Rotating_modal and Campbell remain EXPERIMENTAL.\n"
            "At 100 rad/s the high-frequency pair is ambiguous. GYRO-06 provides internal mesh-convergence "
            "evidence, not independent physical validation.\n"
            "Historical G03 remains FAIL_PRESERVED; the full-repository archive is not cleared and WP14 remains "
            "HOLD_NOT_PROMOTED.\n"
            + (f"Version DOI: https://doi.org/{doi}\n" if released else "")
        ),
        "CHANGELOG.md": (
            f"{changelog_heading}\n\n"
            + ("QF Solver 0.2.11 release.\n" if released else "This release candidate is not published.\n")
            + f"\n## {old_version} - Released\n"
        ),
        "docs/index.md": (
            f"**Current release documentation:** `{VERSION}`\n"
            + (f"Version DOI: https://doi.org/{doi}\n" if released else "")
            + ("This metadata identifies version 0.2.11 without asserting a publication date or version DOI.\n" if not released else "")
        ),
        "docs/getting-started/installation.md": (
            f"This guide applies to QF Solver `{VERSION}`.\n"
            + (f"The selected QF Solver `{VERSION}` wheel and sdist are the audited PyPI release artifacts.\n"
               if released else "Install after its release upload.\n")
        ),
        "docs/capabilities/index.md": (
            f"**Current release documentation:** `{VERSION}`\n"
            "rotating_modal and Campbell remain EXPERIMENTAL.\n"
        ),
        "docs/reference/feuille_de_route.md": (
            f"Version {VERSION} is the current documentation baseline.\n"
            + (f"QF Solver {VERSION} is the current published release.\n" if released else "")
        ),
        "CONTRIBUTING.md": (
            f"QF Solver `{VERSION}` (`{TAG}`) is the current published release.\n"
            if released else f"QF Solver `{old_version}` (`v{old_version}`) is the current published release.\n"
        ),
        "SUPPORT.md": (
            f"latest published release, currently `{VERSION}`\n"
            if released else f"latest published release, currently `{old_version}`\n"
        ),
        "SECURITY.md": (
            f"Current release: `{VERSION}` / `{TAG}`\n"
            if released else f"Current release: `{old_version}` / `v{old_version}`\n"
        ),
        "docs/whats-new/0.2.11.md": (
            "At 100 rad/s, the high-frequency pair remains ambiguous. GYRO-06 is internal mesh-convergence evidence, "
            "not independent physical validation. Both routes remain EXPERIMENTAL.\n"
        ),
        "docs/verification/0_2_11/README.md": (
            "The complete repository archive is not cleared. Historical G03 is FAIL_PRESERVED and WP14 is "
            "HOLD_NOT_PROMOTED.\n"
        ),
    }
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def _write_postpublication_evidence(root: Path, *, doi: str = VERSION_DOI) -> tuple[Path, Path]:
    wheel_name = f"qf_solver-{VERSION}-py3-none-any.whl"
    sdist_name = f"qf_solver-{VERSION}.tar.gz"
    manifest_name = f"qf_solver-{VERSION}-afd2efa4-SHA256SUMS.txt"
    wheel_hash = "a" * 64
    sdist_hash = "b" * 64
    manifest_hash = "c" * 64
    source_sha = "d" * 40
    contract = {
        "status": "OWNER_AUTHORIZED_SELECTED_PACKAGE_RELEASE",
        "package_version": VERSION,
        "release_tag": TAG,
        "source_sha": source_sha,
        "tag_target_sha": source_sha,
        "publication_scope": "SELECTED_DISTRIBUTION",
        "audited_artifacts": {
            "wheel": {"filename": wheel_name, "sha256": wheel_hash},
            "sdist": {"filename": sdist_name, "sha256": sdist_hash},
        },
        "sha256_manifest": {"filename": manifest_name, "sha256": manifest_hash},
        "g03_status": "FAIL_PRESERVED",
        "whole_repository_archive_cleared": False,
        "wp14_status": "HOLD_NOT_PROMOTED",
        "authorization": {
            "selected_package_publication_allowed": True,
            "github_release_allowed": True,
            "pypi_publication_allowed": True,
            "zenodo_selected_artifact_publication_allowed": True,
            "whole_repository_archive_cleared": False,
            "whole_repository_archive_publication_allowed": False,
        },
    }
    contract_path = root / "release-contract.json"
    contract_path.write_text(json.dumps(contract), encoding="utf-8")
    all_files = [
        {"filename": wheel_name, "sha256": wheel_hash},
        {"filename": sdist_name, "sha256": sdist_hash},
        {"filename": manifest_name, "sha256": manifest_hash},
    ]
    record = {
        "schema_version": 1,
        "status": "PUBLICATION_VERIFIED",
        "publication_phase": "POST_PUBLICATION",
        "version": VERSION,
        "tag": TAG,
        "source_sha": source_sha,
        "version_doi": doi,
        "release_date": RELEASE_DATE,
        "concept_doi": "10.5281/zenodo.22697897",
        "tag_exists": True,
        "main_contains_tag_target": True,
        "tag_verification": {"target_sha": source_sha, "annotated": True},
        "github_release": {"published": True, "tag": TAG, "selected_assets": all_files},
        "pypi": {
            "published": True,
            "version": VERSION,
            "install_probe": "PASS",
            "files": all_files[:2],
        },
        "zenodo": {
            "published": True,
            "doi_resolves": True,
            "version_doi": doi,
            "concept_doi": "10.5281/zenodo.22697897",
            "release_date": RELEASE_DATE,
            "whole_repository_archive_present": False,
            "files": all_files,
        },
    }
    record_path = root / "publication-record.json"
    record_path.write_text(json.dumps(record), encoding="utf-8")
    return contract_path, record_path


def test_candidate_metadata_names_version_and_preserves_published_release() -> None:
    project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    citation = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    candidate = RELEASE_INTENT.candidate
    published = RELEASE_INTENT.published
    assert f'version = "{candidate}"' in project
    assert '"Latest Published Release" = "https://github.com/emptiesvoid-cloud/QF_solver/releases/latest"' in project
    assert '"0.2.12 Release" = "https://github.com/emptiesvoid-cloud/QF_solver/releases/tag/v0.2.12"' in project
    assert "QF Solver 0.3.1 corrects stress recovery" in readme
    assert f"QF Solver {candidate} is a bounded release candidate" in readme
    assert f"The published {published} distribution" in " ".join(readme.split())
    assert "Official qualification is pending" in readme
    assert citation["version"] == candidate
    assert "10.5281/zenodo.22697897" in citation["message"]
    assert "without asserting a release date or version DOI" in citation["message"]
    assert "doi" not in citation
    assert "date-released" not in citation
    assert f"## {candidate} - Candidate (not published), pending qualification" in changelog.splitlines()
    assert f"## {published} - Released · Performance and prismatic elements" in changelog.splitlines()
    assert f"## {candidate} - Released" not in changelog
    assert "Scientific qualification is pending" not in changelog
    assert "The published package is still" not in readme
    assert "checksums on the [corresponding GitHub release](https://github.com/emptiesvoid-cloud/QF_solver/releases)" in readme
    assert "[Published versions and checksums](https://github.com/emptiesvoid-cloud/QF_solver/releases)" in readme
    assert "## 0.3.1 - Released (2026-12-27)" in changelog
    assert "## 0.2.12 - Released (2026-11-08)" in changelog
    assert "The selected distributions are the" in readme
    assert "qf-solver==0.2.12" in readme
    assert "when that version is available" not in readme
    for page in PUBLIC_PAGES:
        text = (ROOT / page).read_text(encoding="utf-8")
        assert f"qf-solver=={candidate}" not in text, page
        assert f"{candidate} is available on PyPI" not in text, page
        if page.startswith("docs/"):
            assert f"applicable_version: {RELEASE_INTENT.candidate_documentation}" in text, page


def test_unpublished_030_names_the_actual_published_version(tmp_path: Path) -> None:
    # Historical 0.3.0 prepublication surface, independent of the current checkout.
    documents = {
        "pyproject.toml": '[project]\nname = "qf-solver"\nversion = "0.3.0"\n',
        "CITATION.cff": (
            'version: "0.3.0"\n'
            'message: "Use 10.5281/zenodo.22697897 without asserting a release date or version DOI."\n'
        ),
        "README.md": (
            "**QF Solver 0.3.0 is a bounded release for engineering-method development.**\n"
            "QF Solver computes displacements. Rotating_modal and Campbell remain EXPERIMENTAL.\n"
            "Historical G03 remains FAIL_PRESERVED and WP14 remains HOLD_NOT_PROMOTED.\n"
            "\nFor the examples on this page, use the following pin only if PyPI lists 0.3.0.\n\n"
            "```bash\npip install qf-solver==0.3.0\n```\n"
        ),
        "CHANGELOG.md": "## 0.3.0 - Bounded release\n\n## 0.2.12 - Released (2026-11-08)\n",
        "docs/index.md": (
            "**Candidate documentation:** `0.3.0`\n**Current published release:** `0.2.12`\n"
        ),
        "docs/capabilities/index.md": (
            "**Candidate documentation:** `0.3.0`\n**Current published release:** `0.2.12`\n"
            "Rotating_modal and Campbell remain EXPERIMENTAL.\n"
        ),
        "docs/getting-started/installation.md": (
            "This guide applies to QF Solver `0.3.0`. Use pip install /path/to/selected.whl.\n"
        ),
        "docs/reference/feuille_de_route.md": (
            "QF Solver 0.3.0 is the current documentation baseline.\n"
            "QF Solver 0.2.12 is the current published release.\n"
        ),
        "CONTRIBUTING.md": "QF Solver `0.2.12` (`v0.2.12`) is the current published release.\n",
        "SUPPORT.md": "The latest published release, currently `0.2.12`.\n",
        "SECURITY.md": "Current release: `0.2.12` / `v0.2.12`\n",
    }
    for relative, content in documents.items():
        target = tmp_path / relative
        target.parent.mkdir(exist_ok=True, parents=True)
        if relative.startswith("docs/"):
            content = "---\napplicable_version: 0.3.0-candidate\n---\n\n" + content
        target.write_text(content, encoding="utf-8")
    assert check_publication_metadata(tmp_path, "v0.3.0", "PRE_PUBLICATION") == []
    for relative, old, new, diagnostic in (
        ("README.md", "QF Solver 0.3.0 is a bounded release", "QF Solver 0.3.0 has an unspecified scope", "bounded release scope"),
        ("README.md", "**QF Solver 0.3.0", "The current QF Solver release is `0.3.0`.\n\n**QF Solver 0.3.0", "current release claim"),
        ("README.md", "only if PyPI lists 0.3.0", "to install now", "PyPI install"),
        ("README.md", "pip install qf-solver==0.3.0", "pip install qf-solver==0.3.0\npip install qf-solver==0.3.0", "PyPI install"),
        ("README.md", "QF Solver computes", "0.3.0 is available on PyPI. QF Solver computes", "claim publication"),
        ("docs/index.md", "Current published release:** `0.2.12`", "Current published release:** `0.3.0`", "distinguish"),
        ("docs/index.md", "Candidate documentation", "Current release documentation", "distinguish"),
        ("docs/getting-started/installation.md", "0.3.0-candidate", "0.2.12", "front matter"),
        ("docs/getting-started/installation.md", "install /path/", "install qf-solver==0.3.0 # /path/", "PyPI install"),
        ("docs/reference/feuille_de_route.md", "0.2.12 is the current published", "0.3.0 is the current published",
         "claim publication"),
        ("CHANGELOG.md", "## 0.3.0 - Bounded release", "## 0.3.0 - Released", "bounded release"),
    ):
        target = tmp_path / relative
        original = target.read_text(encoding="utf-8")
        assert old in original, (relative, old)
        target.write_text(original.replace(old, new, 1), encoding="utf-8")
        failures = check_publication_metadata(tmp_path, "v0.3.0", "PRE_PUBLICATION")
        assert any(diagnostic in failure for failure in failures), (relative, failures)
        target.write_text(original, encoding="utf-8")


def test_unpublished_031_requires_corrective_scope_and_published_history(tmp_path: Path) -> None:
    # Historical 0.3.1 prepublication surface, independent of the current checkout.
    documents = {
        "pyproject.toml": '[project]\nname = "qf-solver"\nversion = "0.3.1"\n',
        "CITATION.cff": (
            'version: "0.3.1"\n'
            'message: "Use 10.5281/zenodo.22697897 without asserting a release date or version DOI."\n'
        ),
        "README.md": (
            "**QF Solver 0.3.1 is a bounded release for engineering-method development.**\n"
            "QF Solver computes displacements. Rotating_modal and Campbell remain EXPERIMENTAL.\n"
            "Historical G03 remains FAIL_PRESERVED and WP14 remains HOLD_NOT_PROMOTED.\n"
            "QF Solver 0.3.1 corrects stress recovery.\n"
            "[Notes](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/whats-new/0.3.1.md)\n"
            "[Erratum](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/whats-new/0.3.0-erratum.md)\n"
            "[Scope](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.3.1/docs/capabilities/0.3.1.md)\n"
        ),
        "CHANGELOG.md": "## 0.3.1 - Corrective maintenance\n\n## 0.3.0 - Released (2026-12-25)\n",
        "docs/index.md": (
            "**Candidate documentation:** `0.3.1`\n**Current published release:** `0.3.0`\n"
        ),
        "docs/capabilities/index.md": (
            "**Candidate documentation:** `0.3.1`\n**Current published release:** `0.3.0`\n"
            "Rotating_modal and Campbell remain EXPERIMENTAL.\n"
        ),
        "docs/getting-started/installation.md": (
            "This guide applies to QF Solver `0.3.1`. Use pip install /path/to/selected.whl.\n"
        ),
        "docs/reference/feuille_de_route.md": (
            "QF Solver 0.3.1 is the current documentation baseline.\n"
            "QF Solver 0.3.0 is the current published release.\n"
        ),
        "CONTRIBUTING.md": "QF Solver `0.3.0` (`v0.3.0`) is the current published release.\n",
        "SUPPORT.md": "The latest published release, currently `0.3.0`.\n",
        "SECURITY.md": "Current release: `0.3.0` / `v0.3.0`\n",
    }
    for relative, content in documents.items():
        target = tmp_path / relative
        target.parent.mkdir(exist_ok=True, parents=True)
        if relative.startswith("docs/"):
            content = "---\napplicable_version: 0.3.1-candidate\n---\n\n" + content
        target.write_text(content, encoding="utf-8")
    assert check_publication_metadata(tmp_path, "v0.3.1", "PRE_PUBLICATION") == []
    for relative, suffix, diagnostic in (
        ("README.md", "\nThe current QF Solver release is `0.3.1`.\n", "current release claim"),
        ("README.md", "\nQF Solver 0.3.1 is available on PyPI.\n", "claim publication"),
        ("README.md", "\npip install qf-solver==0.3.1\n", "PyPI install"),
        ("docs/getting-started/installation.md", "\npip install qf-solver==0.3.1\n", "PyPI install"),
        ("CHANGELOG.md", "\n## 0.3.1 - Released\n", "released history"),
        ("CITATION.cff", '\ndate-released: "2026-12-26"\n', "release date"),
    ):
        target = tmp_path / relative
        original = target.read_text(encoding="utf-8")
        target.write_text(original + suffix, encoding="utf-8")
        failures = check_publication_metadata(tmp_path, "v0.3.1", "PRE_PUBLICATION")
        assert any(diagnostic in failure for failure in failures), (relative, failures)
        target.write_text(original, encoding="utf-8")

    readme = tmp_path / "README.md"
    readme.write_text(
        readme.read_text(encoding="utf-8").replace("corrects stress recovery", "adds capabilities"),
        encoding="utf-8",
    )
    assert any("corrective maintenance scope" in failure for failure in
               check_publication_metadata(tmp_path, "v0.3.1", "PRE_PUBLICATION"))


def test_current_and_future_candidates_preserve_publication_boundaries(tmp_path: Path) -> None:
    # Exercise the actual candidate and a synthetic later version without
    # changing any tracked public document.
    candidate = RELEASE_INTENT.candidate
    for version in (candidate, "0.4.0"):
        root = tmp_path / version
        for relative in (*PUBLIC_PAGES, "CITATION.cff", "pyproject.toml"):
            target = root / relative
            target.parent.mkdir(exist_ok=True, parents=True)
            data = (ROOT / relative).read_bytes()
            if version != candidate:
                data = data.replace(candidate.encode(), version.encode())
            target.write_bytes(data)
        tag = f"v{version}"
        assert check_publication_metadata(root, tag, "PRE_PUBLICATION") == []
        for relative, old, new, diagnostic in (
            ("README.md", "bounded release", "unspecified release", "bounded candidate"),
            ("README.md", f"whats-new/{version}.md", "whats-new/missing.md", "absolute link"),
            ("docs/index.md", f"{version}-candidate", "0.2.0", "front matter"),
            ("CHANGELOG.md", f"## {version} - Candidate (not published)", f"## {version} - Released",
             "explicitly unpublished"),
            ("README.md", "# QF Solver", f"# QF Solver\n{version} is available on PyPI.", "claim publication"),
            ("README.md", "# QF Solver", f"# QF Solver\npip install qf-solver=={version}", "PyPI install"),
            ("CITATION.cff", f'version: "{version}"', f'date-released: "2026-12-27"\nversion: "{version}"', "release date"),
        ):
            target = root / relative
            original = target.read_text(encoding="utf-8")
            assert old in original
            target.write_text(original.replace(old, new, 1), encoding="utf-8")
            failures = check_publication_metadata(root, tag, "PRE_PUBLICATION")
            assert any(diagnostic in failure for failure in failures), (version, relative, failures)
            target.write_text(original, encoding="utf-8")


def test_candidate_content_requires_scoped_warnings_and_exact_working_links(tmp_path: Path) -> None:
    # The 0.3.2 neutral-heading contract applies to its prepublication phase.
    # Preserve the real warnings and links, with consistent historical metadata.
    readme = tmp_path / "README.md"
    current = (ROOT / "README.md").read_text(encoding="utf-8")
    original = (
        "# QF Solver\n\nQF Solver 0.3.2 is a bounded release for engineering-method development.\n\n"
        + current[current.index("**Open-source finite element analysis"):]
    )
    header = "applicable_version: 0.3.2-candidate\n"
    index = header + "**Candidate documentation:** `0.3.2`\n**Current published release:** `0.3.1`\n"
    heading = "## 0.3.2 - Performance and prismatic elements"
    files = {
        "pyproject.toml": '[project]\nversion = "0.3.2"\n',
        "CITATION.cff": 'version: "0.3.2"\nmessage: "Unreleased candidate. Concept DOI 10.5281/zenodo.22697897"\n',
        "README.md": original,
        "CHANGELOG.md": f"{heading}\n\n## 0.3.1 - Released\n",
        "docs/index.md": index,
        "docs/capabilities/index.md": index,
        "docs/getting-started/installation.md": header + "This guide applies to QF Solver `0.3.2`.\n",
        "docs/reference/feuille_de_route.md": header + "QF Solver 0.3.2 is the current documentation baseline.\n",
        "CONTRIBUTING.md": "QF Solver `0.3.1` (`v0.3.1`) is the current published release.\n",
        "SUPPORT.md": "Latest published release, currently `0.3.1`.\n",
        "SECURITY.md": "Current release: `0.3.1` / `v0.3.1`.\n",
    }
    for relative, content in files.items():
        target = tmp_path / relative
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_text(content, encoding="utf-8")
    assert check_publication_metadata(tmp_path, "v0.3.2") == []
    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text(files["CHANGELOG.md"].replace(heading, "## 0.3.2 - Released"), encoding="utf-8")
    assert any("neutral heading" in error for error in check_publication_metadata(tmp_path, "v0.3.2"))
    changelog.write_text(files["CHANGELOG.md"], encoding="utf-8")
    for target in (
        "whats-new/0.3.2.md", "whats-new/0.3.1-erratum.md",
        "whats-new/wedge6-032.md", "performance/0.3.2.md", "whats-new/0.3.2-mpc-erratum.md",
    ):
        prefix = "https://github.com/emptiesvoid-cloud/QF_solver/blob/"
        link = f"{prefix}working_0.3.2/docs/{target}"
        assert link in original
        readme.write_text(original.replace(link, f"{prefix}v0.3.2/docs/{target}"), encoding="utf-8")
        assert any(target in error for error in check_publication_metadata(tmp_path, "v0.3.2"))
    for stale in ("The published package is still 0.3.1.", "**Stable release** · 0.3.1", "Release candidate"):
        readme.write_text(original + "\n" + stale, encoding="utf-8")
        assert any("publication-neutral" in error for error in check_publication_metadata(tmp_path, "v0.3.2"))
    for old in (
        "Newmark and WEDGE6 users of 0.3.1",
        "rejects competing global Newmark histories",
        "corrects the\nconsistent WEDGE6 mass for non-affine prisms",
    ):
        assert old in original
        readme.write_text(original.replace(old, "unspecified scope", 1), encoding="utf-8")
        failures = check_publication_metadata(tmp_path, "v0.3.2")
        assert any("historical user warnings" in error or "must describe" in error for error in failures)
    readme.write_text(original, encoding="utf-8")
    assert check_publication_metadata(tmp_path, "v0.3.2") == []


def test_prepublication_rejects_a_doi_or_date_claim(tmp_path: Path) -> None:
    _write_release_copy(tmp_path, "PRE_PUBLICATION", doi=VERSION_DOI, released=True)
    failures = check_publication_metadata(tmp_path, TAG, "PRE_PUBLICATION")
    assert "CITATION.cff version differs from the release" not in failures
    assert "PRE_PUBLICATION CITATION.cff must not assert a version DOI" in failures
    assert "PRE_PUBLICATION CITATION.cff must not assert a release date" in failures

    assert "PRE_PUBLICATION must not claim a version DOI" in check_publication_metadata(
        tmp_path, TAG, "PRE_PUBLICATION", version_doi=VERSION_DOI
    )


def test_postpublication_requires_doi_and_date_and_accepts_captured_values(tmp_path: Path) -> None:
    _write_release_copy(tmp_path, "POST_PUBLICATION", released=False)
    missing = check_publication_metadata(tmp_path, TAG, "POST_PUBLICATION")
    assert "POST_PUBLICATION needs a captured Zenodo version DOI" in missing
    assert "POST_PUBLICATION needs the factual ISO release date" in missing

    _write_release_copy(tmp_path, "POST_PUBLICATION", doi=VERSION_DOI, released=True)
    contract_path, record_path = _write_postpublication_evidence(tmp_path)
    assert check_publication_metadata(
        tmp_path,
        TAG,
        "POST_PUBLICATION",
        version_doi=VERSION_DOI,
        release_date=RELEASE_DATE,
        publication_record=record_path,
        release_contract=contract_path,
    ) == []


def test_postpublication_rejects_concept_doi_and_mismatched_citation(tmp_path: Path) -> None:
    _write_release_copy(tmp_path, "POST_PUBLICATION", doi=VERSION_DOI, released=True)
    contract_path, record_path = _write_postpublication_evidence(tmp_path)
    citation = tmp_path / "CITATION.cff"
    citation.write_text(citation.read_text(encoding="utf-8").replace(VERSION_DOI, "10.5281/zenodo.22697897"), encoding="utf-8")
    failures = check_publication_metadata(
        tmp_path,
        TAG,
        "POST_PUBLICATION",
        version_doi=VERSION_DOI,
        release_date=RELEASE_DATE,
        publication_record=record_path,
        release_contract=contract_path,
    )
    assert "CITATION.cff DOI differs from the captured version DOI" in failures

    concept_doi = check_publication_metadata(
        tmp_path,
        TAG,
        "POST_PUBLICATION",
        version_doi="10.5281/zenodo.22697897",
        release_date=RELEASE_DATE,
        publication_record=record_path,
        release_contract=contract_path,
    )
    assert "the project concept DOI cannot be used as a version DOI" in concept_doi


def test_postpublication_requires_all_channels_and_exact_public_hashes(tmp_path: Path) -> None:
    _write_release_copy(tmp_path, "POST_PUBLICATION", doi=VERSION_DOI, released=True)
    contract_path, record_path = _write_postpublication_evidence(tmp_path)
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["zenodo"]["whole_repository_archive_present"] = True
    record["github_release"]["selected_assets"].pop()
    record_path.write_text(json.dumps(record), encoding="utf-8")
    failures = check_publication_metadata(
        tmp_path,
        TAG,
        "POST_PUBLICATION",
        version_doi=VERSION_DOI,
        release_date=RELEASE_DATE,
        publication_record=record_path,
        release_contract=contract_path,
    )
    assert "GitHub Release or its selected asset hashes do not match the contract" in failures
    assert "Zenodo record, DOI, selected files or archive boundary do not match the contract" in failures


def test_published_citation_is_rejected_as_prepublication(tmp_path: Path) -> None:
    _write_release_copy(tmp_path, "POST_PUBLICATION", doi=VERSION_DOI, released=True)
    failures = check_publication_metadata(tmp_path, TAG, "PRE_PUBLICATION")
    assert "PRE_PUBLICATION CITATION.cff must not assert a version DOI" in failures
    assert "PRE_PUBLICATION CITATION.cff must not assert a release date" in failures


def test_pypi_only_postpublication_accepts_pypi_receipt_and_rejects_channel_or_doi_claim(tmp_path: Path) -> None:
    _write_release_copy(tmp_path, "POST_PUBLICATION")
    wheel = f"qf_solver-{VERSION}-py3-none-any.whl"
    sdist = f"qf_solver-{VERSION}.tar.gz"
    hashes = {wheel: "a" * 64, sdist: "b" * 64}
    source = "d" * 40
    contract = {
        "package_version": VERSION, "release_tag": TAG, "release_channels": ["pypi"],
        "publication_scope": "SELECTED_DISTRIBUTION",
        "source_sha": source, "tag_target_sha": source,
        "audited_artifacts": {"wheel": {"filename": wheel, "sha256": hashes[wheel]},
                              "sdist": {"filename": sdist, "sha256": hashes[sdist]}},
        "authorization": {"pypi_publication_allowed": True, "github_release_allowed": False,
                          "zenodo_selected_artifact_publication_allowed": False,
                          "whole_repository_archive_publication_allowed": False},
    }
    receipt = {
        "schema_version": 1, "status": "PUBLICATION_VERIFIED", "publication_phase": "POST_PUBLICATION_PYPI",
        "version": VERSION, "tag": TAG, "source_sha": source, "release_date": RELEASE_DATE,
        "pypi": {"published": True, "version": VERSION, "install_probe": "PASS",
                 "files": [{"filename": name, "sha256": digest} for name, digest in hashes.items()]},
    }
    contract_path, receipt_path = tmp_path / "contract.json", tmp_path / "receipt.json"
    contract_path.write_text(json.dumps(contract), encoding="utf-8")
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    args = (tmp_path, TAG, "POST_PUBLICATION_PYPI")
    kwargs = dict(release_date=RELEASE_DATE, publication_record=receipt_path, release_contract=contract_path)
    assert check_publication_metadata(*args, **kwargs) == []

    contract["release_channels"] = ["pypi", "zenodo"]
    receipt["version_doi"] = VERSION_DOI
    contract_path.write_text(json.dumps(contract), encoding="utf-8")
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    failures = check_publication_metadata(*args, **kwargs)
    assert "PyPI-only contract must select exactly the pypi channel" in failures
    assert "PyPI-only record must not claim a version DOI, GitHub Release or Zenodo publication" in failures

    contract["release_channels"] = ["pypi"]
    receipt.pop("version_doi")
    receipt["pypi"]["files"].append(receipt["pypi"]["files"][0])
    contract_path.write_text(json.dumps(contract), encoding="utf-8")
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    assert "PyPI publication, install probe or exactly two selected file hashes do not match the contract" in check_publication_metadata(*args, **kwargs)

    receipt["pypi"]["files"] = []
    receipt["github_release"] = {"published": True}
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    assert "PyPI-only record must not claim a version DOI, GitHub Release or Zenodo publication" in check_publication_metadata(*args, **kwargs)


def test_unstable_or_mismatched_tag_is_rejected() -> None:
    assert check_publication_metadata(ROOT, "../../v0.2.9", "PRE_PUBLICATION") == [
        "release tag must be a stable vMAJOR.MINOR.PATCH tag"
    ]
    assert "pyproject.toml version differs from release tag" in check_publication_metadata(
        ROOT, "v0.2.10", "PRE_PUBLICATION"
    )
    for tag in ("v00.3.2", "v0.03.2", "v0.3.02", "v0.3.2rc1", "v0.3.2\n", "v٠.٣.٢", "v" + "1" * 100 + ".0.0"):
        assert check_publication_metadata(ROOT, tag) == ["release tag must be a stable vMAJOR.MINOR.PATCH tag"]


def test_public_claim_gate_rejects_forbidden_rotordynamics_claims(tmp_path: Path) -> None:
    claims = (
        "This is qualified rotordynamics.",
        "This is a validated general critical-speed prediction.",
        "This is an industrial rotor solver.",
        "The whole-repository archive is cleared.",
    )
    for index, claim in enumerate(claims):
        root = tmp_path / str(index)
        _write_release_copy(root, "PRE_PUBLICATION")
        readme = root / "README.md"
        readme.write_text(readme.read_text(encoding="utf-8") + claim + "\n", encoding="utf-8")
        failures = check_publication_metadata(root, TAG, "PRE_PUBLICATION")
        assert any("prohibited public claim detected" in failure for failure in failures), claim


def test_public_claim_gate_rejects_whole_archive_clearance_claim(tmp_path: Path) -> None:
    _write_release_copy(tmp_path, "PRE_PUBLICATION")
    readme = tmp_path / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8") + "The whole-repository archive is cleared.\n", encoding="utf-8")
    failures = check_publication_metadata(tmp_path, TAG, "PRE_PUBLICATION")
    assert any("whole|full" in failure and "cleared" in failure for failure in failures)


def test_selected_release_scope_is_distinct_from_repository_archive_policy() -> None:
    from scripts.public_release_scope import publication_scope_decision

    assert publication_scope_decision("SELECTED_DISTRIBUTION", "FAIL_PRESERVED", False) == "ALLOWED"
    assert publication_scope_decision("WHOLE_REPOSITORY_ARCHIVE", "FAIL_PRESERVED", False) == "DENIED"
    assert publication_scope_decision("SELECTED_DISTRIBUTION", "FAIL_PRESERVED", True) == "DENIED"
    assert publication_scope_decision("SELECTED_DISTRIBUTION", "PASS", True) == "ALLOWED"
    assert publication_scope_decision("WHOLE_REPOSITORY_ARCHIVE", "PASS", True) == "ALLOWED"
    assert publication_scope_decision("WHOLE_REPOSITORY_ARCHIVE", "PASS", False) == "DENIED"
    assert publication_scope_decision("unknown", "FAIL_PRESERVED", False) == "DENIED"


def test_public_release_policy_keeps_channel_and_archive_clearance_separate() -> None:
    policy = " ".join((ROOT / "PUBLIC_RELEASE_POLICY.md").read_text(encoding="utf-8").split())
    assert "SELECTED_DISTRIBUTION_CLEARANCE" in policy
    assert "WHOLE_REPOSITORY_ARCHIVE_CLEARANCE" in policy
    assert "automatically generated `Source code (zip)`" in policy
    assert "version DOI absent" in policy
    assert "fails the `POST_PUBLICATION` gate" in policy


def test_pypi_workflow_uses_prepublication_phase_and_selected_artifact_gates() -> None:
    workflow = yaml.safe_load((ROOT / ".github/workflows/publish-pypi.yml").read_text(encoding="utf-8"))
    assert set(workflow["jobs"]) == {"preflight", "quality", "docs", "build", "publish"}
    assert workflow["jobs"]["publish"]["needs"] == ["preflight", "quality", "docs", "build"]
    assert "inputs.confirm_publish == true" in workflow["jobs"]["publish"]["if"]
    assert workflow["jobs"]["publish"]["environment"]["name"] == "pypi"
    preflight = str(workflow["jobs"]["preflight"])
    build = str(workflow["jobs"]["build"])
    assert "check_publication_metadata.py" in preflight
    assert "PRE_PUBLICATION" in preflight
    assert "git merge-base --is-ancestor" in preflight
    assert "prepare_wp14_recovered_evidence.py" in str(workflow["jobs"]["quality"])
    assert "mkdocs build --strict" in str(workflow["jobs"]["docs"])
    events = workflow.get("on", workflow.get(True))
    assert "default" not in events["workflow_dispatch"]["inputs"]["release_tag"]
    assert "default" not in events["workflow_dispatch"]["inputs"]["contract_path"]
    assert "publication_scope" in preflight
    assert "audit_wp14_public_scope.py" in build
    assert "verify_authorized_release_artifacts.py" in build
    assert "gh release download" in build
    assert "qf-package-candidate/dist" in build
    assert "python -m build" not in build
    assert "verify_public_package.py" not in build
    assert "PASS_AUTHORIZED_SELECTED_ARTIFACTS_ONLY" in build
