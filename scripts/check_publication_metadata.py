"""Validate release-facing metadata in explicit pre- or post-publication phase."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 compatibility.
    import tomli as tomllib


CONCEPT_DOI = "10.5281/zenodo.22697897"
VERSION_RE = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
# Candidate-specific editorial obligations live in data. Common publication
# state checks apply to every candidate.
CANDIDATE_CONTENT = {
    "0.3.2": {
        "ref": "working_0.3.2",
        "heading": "Performance and prismatic elements",
        "warning": "Newmark and WEDGE6 users of 0.3.1",
        "scope": (
            "rejects competing global Newmark histories",
            "corrects the consistent WEDGE6 mass for non-affine prisms",
        ),
        "links": (
            "whats-new/0.3.2.md",
            "whats-new/0.3.1-erratum.md",
            "whats-new/wedge6-032.md",
            "whats-new/0.3.2-mpc-erratum.md",
            "performance/0.3.2.md",
        ),
    },
}
DOI_RE = re.compile(r"10\.5281/zenodo\.(\d+)\Z")
PUBLIC_PAGES = (
    "README.md",
    "CHANGELOG.md",
    "docs/index.md",
    "docs/getting-started/installation.md",
    "docs/capabilities/index.md",
    "docs/reference/feuille_de_route.md",
    "CONTRIBUTING.md",
    "SUPPORT.md",
    "SECURITY.md",
)
ROTATING_PAGES = (
    "docs/whats-new/0.2.11.md",
    "docs/verification/0_2_11/README.md",
)
FORBIDDEN_PUBLIC_CLAIMS = (
    re.compile(r"\bqualified\s+rotordynamics\b", re.IGNORECASE),
    re.compile(r"\bvalidated\s+general\s+critical[- ]speed(?:\s+prediction)?\b", re.IGNORECASE),
    re.compile(r"\bindustrial\s+(?:rotor|rotordynamics)\s+solver\b", re.IGNORECASE),
    re.compile(r"\bgeneral\s+rotordynamics\s+(?:solver|support)\b", re.IGNORECASE),
    re.compile(
        r"\b(?:whole|full)[- ]repository(?:\s+source)?\s+archive\s+(?:is\s+)?(?:cleared|audited|qualified)\b",
        re.IGNORECASE,
    ),
)


def _field(text: str, name: str) -> str | None:
    match = re.search(rf"(?m)^{re.escape(name)}:\s*(.*?)\s*$", text)
    if match is None:
        return None
    value = match.group(1).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"\"", "'"}:
        value = value[1:-1]
    return value


def _released_versions(changelog: str) -> list[str]:
    return re.findall(r"(?mi)^##\s+(\d+\.\d+\.\d+)\s+-\s+Released\b", changelog)


def _require(condition: bool, message: str, failures: list[str]) -> None:
    if not condition:
        failures.append(message)


def _phase_inputs(
    phase: str, version_doi: str | None, release_date: str | None, failures: list[str]
) -> tuple[str | None, str | None]:
    phase = phase.upper()
    if phase not in {"PRE_PUBLICATION", "POST_PUBLICATION", "POST_PUBLICATION_PYPI"}:
        failures.append("publication phase must be PRE_PUBLICATION, POST_PUBLICATION or POST_PUBLICATION_PYPI")
        return None, None
    if phase == "PRE_PUBLICATION":
        _require(version_doi is None, "PRE_PUBLICATION must not claim a version DOI", failures)
        _require(release_date is None, "PRE_PUBLICATION must not claim a release date", failures)
        return None, None

    if phase == "POST_PUBLICATION_PYPI":
        _require(version_doi is None, "POST_PUBLICATION_PYPI must not claim a version DOI", failures)
        valid_date = False
        if release_date is not None:
            try:
                valid_date = date.fromisoformat(release_date).isoformat() == release_date
            except ValueError:
                valid_date = False
        _require(valid_date, "POST_PUBLICATION_PYPI needs the factual ISO publication date", failures)
        return None, release_date
    valid_doi = version_doi is not None and DOI_RE.fullmatch(version_doi) is not None
    _require(valid_doi, "POST_PUBLICATION needs a captured Zenodo version DOI", failures)
    valid_date = False
    if release_date is not None:
        try:
            valid_date = date.fromisoformat(release_date).isoformat() == release_date
        except ValueError:
            valid_date = False
    _require(valid_date, "POST_PUBLICATION needs the factual ISO release date", failures)
    if version_doi == CONCEPT_DOI:
        failures.append("the project concept DOI cannot be used as a version DOI")
    return version_doi, release_date


def _check_citation(
    citation: str,
    version: str,
    phase: str,
    version_doi: str | None,
    release_date: str | None,
    failures: list[str],
) -> None:
    _require(_field(citation, "version") == version, "CITATION.cff version differs from the release", failures)
    _require(CONCEPT_DOI in citation, "CITATION.cff must preserve the project concept DOI", failures)
    citation_doi = _field(citation, "doi")
    citation_date = _field(citation, "date-released")
    if phase in {"PRE_PUBLICATION", "POST_PUBLICATION_PYPI"}:
        _require(citation_doi is None, f"{phase} CITATION.cff must not assert a version DOI", failures)
        _require(citation_date is None, f"{phase} CITATION.cff must not assert a release date", failures)
        if phase == "PRE_PUBLICATION":
            _require("without asserting a release date or version doi" in citation.lower()
                     or "unreleased candidate" in citation.lower(),
                     "PRE_PUBLICATION CITATION.cff must state that release metadata is not yet asserted", failures)
        return

    _require(citation_doi == version_doi, "CITATION.cff DOI differs from the captured version DOI", failures)
    _require(citation_date == release_date, "CITATION.cff date differs from the factual release date", failures)


def _check_current_publication_claims(contents: dict[str, str], version: str, tag: str, phase: str,
                                     failures: list[str]) -> None:
    readme = contents["README.md"]
    changelog = contents["CHANGELOG.md"]
    index = contents["docs/index.md"]
    install = " ".join(contents["docs/getting-started/installation.md"].split())
    capabilities = contents["docs/capabilities/index.md"]
    roadmap = " ".join(contents["docs/reference/feuille_de_route.md"].split())

    # Earlier snapshots have separate historical source-only contracts.
    # Candidates from 0.3.0 onward share publication-state checks.
    candidate = phase == "PRE_PUBLICATION" and tuple(map(int, version.split("."))) >= (0, 3, 0)
    if candidate:
        published = _released_versions(changelog)
        current = re.findall(r"(?i)current QF Solver release is\s+`([^`]+)`", readme)
        normalized_readme = " ".join(readme.split())
        if version == "0.3.0":
            _require(f"QF Solver {version} is a bounded release" in normalized_readme,
                     "README.md must identify the bounded release scope", failures)
        elif version == "0.3.1":
            _require(f"QF Solver {version} corrects stress recovery" in normalized_readme
                     and f"QF Solver {version} is a bounded release" in normalized_readme
                     and "unpublished corrective candidate" not in normalized_readme,
                     "README.md must identify the corrective maintenance scope", failures)
            base = f"https://github.com/emptiesvoid-cloud/QF_solver/blob/{tag}/docs/"
            for target in ("whats-new/0.3.1.md", "whats-new/0.3.0-erratum.md", "capabilities/0.3.1.md"):
                _require(f"]({base}{target})" in readme, f"README.md needs an absolute link to {target}", failures)
        else:
            # METADATA and PKG-INFO survive publication. Keep the candidate
            # state in the repository indexes, not in the installed description.
            if version in CANDIDATE_CONTENT:
                _require(f"QF Solver {version} is a bounded release for engineering-method development."
                         in normalized_readme, "README.md must identify the bounded candidate scope", failures)
                _require("https://github.com/emptiesvoid-cloud/QF_solver/releases)" in readme
                         and not re.search(r"(?i)release candidate|published package is still|\*\*stable release\*\*",
                                           normalized_readme),
                         "README.md must use a publication-neutral release link and description", failures)
            else:
                _require(f"QF Solver {version} is a bounded release candidate" in normalized_readme,
                         "README.md must identify the bounded candidate", failures)
            notes = rf"\]\(https://github\.com/emptiesvoid-cloud/QF_solver/blob/[^/]+/docs/whats-new/{re.escape(version)}\.md\)"
            _require(re.search(notes, readme) is not None,
                     "README.md needs an absolute link to the candidate release notes", failures)
        contract = CANDIDATE_CONTENT.get(version)
        if contract is not None:
            _require(f"> **{contract['warning']}**" in readme,
                     "README.md must retain the candidate's historical user warnings", failures)
            for phrase in contract["scope"]:
                _require(phrase in normalized_readme, f"README.md must describe {phrase}", failures)
            base = f"https://github.com/emptiesvoid-cloud/QF_solver/blob/{contract['ref']}/docs/"
            for target in contract["links"]:
                _require(f"]({base}{target})" in readme, f"README.md needs an absolute link to {target}", failures)
        _require(bool(published) and version not in published and not current,
                 "README.md must avoid an unverified current release claim and retain the released history", failures)
        for path, page in (("docs/index.md", index), ("capability index", capabilities)):
            claims = re.findall(r"(?mi)^\*\*Current published release:\*\*\s*`([^`]+)`", page)
            _require(bool(published) and claims == published[:1] and "**Current release documentation:" not in page,
                     f"{path} must distinguish the candidate from the latest published release", failures)
        # Permit a single, explicitly conditional example in the long description.
        # An unguarded pin anywhere else (including the install guide) remains an error.
        pin = f"qf-solver=={version}"
        example = (
            f"\n\nFor the examples on this page, use the following pin only if PyPI lists {version}.\n\n"
            f"```bash\npip install {pin}\n```\n"
        )
        install_readme = readme.replace(example, "", 1) if version == "0.3.0" else readme
        _require(pin not in install_readme and pin not in install,
                 "unpublished candidate must not be offered as a PyPI install", failures)
        _require(not re.search(rf"(?i)\b{re.escape(version)}\b`?\s+(?:is (?:now )?available (?:on|from) PyPI|is on PyPI)", readme),
                 "README.md must not claim publication of the candidate", failures)
        for path in PUBLIC_PAGES:
            page = contents[path]
            if path.startswith("docs/"):
                _require(_field(page, "applicable_version") == f"{version}-candidate",
                         f"{path} must identify the candidate in its front matter", failures)
            _require(
                re.search(rf"(?i)`?{re.escape(version)}`?\s+(?:is (?:now )?(?:the current (?:published )?release|published)|has been published)", page) is None,
                f"{path} must not claim publication of the candidate", failures,
            )
    elif phase == "PRE_PUBLICATION" and version == "0.2.12":
        _require("This source describes QF Solver 0.2.12." in readme,
                 "README.md must identify the 0.2.12 source version", failures)
    else:
        _require(
            re.search(rf"(?i)current QF Solver release is\s+`{re.escape(version)}`", readme) is not None,
            "README.md must identify the requested current release semantically", failures,
        )
    label = "Candidate documentation" if candidate else "Current release documentation"
    _require(
        re.search(rf"(?mi)^\*\*{label}:\*\*\s*`{re.escape(version)}`", index)
        is not None,
        "docs/index.md must identify the current release documentation version",
        failures,
    )
    _require(
        f"This guide applies to QF Solver `{version}`" in install,
        "installation guide must identify the applicable package version",
        failures,
    )
    _require(
        re.search(rf"(?mi)^\*\*{label}:\*\*\s*`{re.escape(version)}`", capabilities)
        is not None,
        "capability index must identify the current release documentation version",
        failures,
    )
    _require(
        re.search(
            rf"(?i)(?:version\s+|qf solver\s+){re.escape(version)}\s+is the current documentation baseline",
            roadmap,
        )
        is not None,
        "public roadmap must identify the current documentation baseline",
        failures,
    )

    if phase == "PRE_PUBLICATION" and version == "0.2.12":
        _require('qf-solver==0.2.12' in readme
                 and not re.search(r"(?i)0\.2\.12 (?:is (?:now )?published|has been published)", readme),
                 "README.md must not claim PyPI availability before publication", failures)
        _require(re.search(r"(?mi)^##\s+0\.2\.12\s+[—-]\s+Preparation\s*\(unreleased\)", changelog) is not None,
                 "CHANGELOG.md must keep 0.2.12 explicitly marked as unreleased preparation", failures)
        _require(not re.search(r"(?im)^\s*(?:date-released|doi):", contents["CITATION.cff"]),
                 "prepublication citation must not assert a release date or version DOI", failures)
        released = _released_versions(changelog)
        _require(bool(released), "CHANGELOG.md must retain an explicit latest published entry", failures)
        latest_published = released[0] if released else None
        if latest_published is not None:
            _require(f"QF Solver `{latest_published}` (`v{latest_published}`) is the current published release"
                     in contents["CONTRIBUTING.md"],
                     "CONTRIBUTING.md must distinguish latest published release from candidate", failures)
            _require(f"currently `{latest_published}`" in contents["SUPPORT.md"],
                     "SUPPORT.md must retain actual latest published release during prepublication", failures)
            _require(f"Current release: `{latest_published}` / `v{latest_published}`" in contents["SECURITY.md"],
                     "SECURITY.md must retain actual latest published release during prepublication", failures)
    elif phase == "PRE_PUBLICATION":
        heading = re.search(rf"(?mi)^##\s+{re.escape(version)}\s+-\s+([^\n]+)", changelog)
        _require(heading is not None, "CHANGELOG.md must contain this version's entry", failures)
        if heading is not None:
            if version == "0.3.0":
                _require(heading.group(1).strip().lower() == "bounded release",
                         "PRE_PUBLICATION changelog must describe the bounded release without asserting publication",
                         failures)
            elif version == "0.3.1":
                _require(heading.group(1).strip() == "Corrective maintenance",
                         "PRE_PUBLICATION changelog must describe the correction without a release claim", failures)
            elif version in CANDIDATE_CONTENT:
                _require(heading.group(1).strip() == CANDIDATE_CONTENT[version]["heading"],
                         "PRE_PUBLICATION changelog needs the reviewed neutral heading", failures)
            else:
                _require(
                    "candidate" in heading.group(1).lower() and "not published" in heading.group(1).lower(),
                    "PRE_PUBLICATION changelog entry must remain explicitly unpublished",
                    failures,
                )
        released = _released_versions(changelog)
        _require(bool(released), "CHANGELOG.md must retain an explicit latest published entry", failures)
        latest_published = released[0] if released else None
        if latest_published is not None:
            _require(
                f"QF Solver `{latest_published}` (`v{latest_published}`) is the current published release"
                in contents["CONTRIBUTING.md"],
                "CONTRIBUTING.md must distinguish the latest published release from the candidate",
                failures,
            )
            _require(
                f"currently `{latest_published}`" in contents["SUPPORT.md"],
                "SUPPORT.md must retain the actual latest published release during prepublication",
                failures,
            )
            _require(
                f"Current release: `{latest_published}` / `v{latest_published}`" in contents["SECURITY.md"],
                "SECURITY.md must retain the actual latest published release during prepublication",
                failures,
            )
    elif phase == "POST_PUBLICATION":
        _require(
            re.search(rf"(?mi)^##\s+{re.escape(version)}\s+-\s+Released\b", changelog) is not None,
            "POST_PUBLICATION changelog must mark this version released",
            failures,
        )
        _require(
            f"selected QF Solver `{version}` wheel and sdist are the audited PyPI release artifacts" in install,
            "POST_PUBLICATION installation guide must identify the audited release artifacts",
            failures,
        )
        _require(
            f"QF Solver {version} is the current published release" in roadmap,
            "POST_PUBLICATION roadmap must identify the current published release",
            failures,
        )
        _require(
            f"QF Solver `{version}` (`{tag}`) is the current published release" in contents["CONTRIBUTING.md"],
            "POST_PUBLICATION CONTRIBUTING.md must identify the current published release",
            failures,
        )
        _require(
            f"currently `{version}`" in contents["SUPPORT.md"],
            "POST_PUBLICATION SUPPORT.md must identify the current published release",
            failures,
        )
        _require(
            f"Current release: `{version}` / `{tag}`" in contents["SECURITY.md"],
            "POST_PUBLICATION SECURITY.md must identify the current published release",
            failures,
        )
        _require(
            not re.search(r"(?i)without asserting (?:a )?publication date or version DOI", readme + index),
            "POST_PUBLICATION public pages must not retain prepublication citation wording",
            failures,
        )


def _check_forbidden_claims(contents: dict[str, str], failures: list[str]) -> None:
    combined = "\n".join(contents.values())
    for pattern in FORBIDDEN_PUBLIC_CLAIMS:
        _require(pattern.search(combined) is None, f"prohibited public claim detected: {pattern.pattern}", failures)


def _check_bounded_claims(contents: dict[str, str], failures: list[str]) -> None:

    readme = " ".join(contents["README.md"].lower().split())
    whats_new = " ".join(contents.get("docs/whats-new/0.2.11.md", "").lower().split())
    summary = " ".join(contents.get("docs/verification/0_2_11/README.md", "").lower().split())
    capabilities = contents["docs/capabilities/index.md"].lower()
    _require("rotating_modal" in readme and "experimental" in readme, "README must retain experimental rotating-modal status", failures)
    _require("campbell" in readme and "experimental" in readme, "README must retain experimental Campbell status", failures)
    _require("100 rad/s" in readme and "ambig" in readme, "README must retain the 100 rad/s ambiguity", failures)
    _require("internal mesh-convergence evidence" in readme, "README must limit GYRO-06 to internal mesh convergence", failures)
    _require("not independent physical validation" in readme,
             "README must state that internal convergence is not physical validation", failures)
    _require("100 rad/s" in whats_new and "ambiguous" in whats_new, "What's New must preserve the 100 rad/s ambiguity", failures)
    _require("internal mesh-convergence evidence" in whats_new, "What's New must identify GYRO-06 as internal convergence evidence", failures)
    _require("not independent physical validation" in whats_new,
             "What's New must state that GYRO-06 is not physical validation", failures)
    _require("experimental" in capabilities and "rotating_modal" in capabilities and "campbell" in capabilities,
             "capability index must retain experimental rotating-analysis maturity", failures)
    _require("fail_preserved" in summary and "hold_not_promoted" in summary,
             "V&V summary must preserve historical G03 and WP14 statuses", failures)
    _require(re.search(r"(?i)(?:whole|full|complete)[ -]repository archive is not cleared", summary) is not None,
             "V&V summary must state that the whole-repository archive is not cleared", failures)


def _artifact_hashes(items: object) -> dict[str, str] | None:
    if not isinstance(items, list):
        return None
    result: dict[str, str] = {}
    for item in items:
        if not isinstance(item, dict):
            return None
        filename, sha256 = item.get("filename"), item.get("sha256")
        if (
            not isinstance(filename, str)
            or not isinstance(sha256, str)
            or not re.fullmatch(r"[0-9a-f]{64}", sha256)
            or filename in result
        ):
            return None
        result[filename] = sha256
    return result


def _check_postpublication_record(
    record_path: Path | None,
    contract_path: Path | None,
    version: str,
    tag: str,
    version_doi: str | None,
    release_date: str | None,
    failures: list[str],
) -> None:
    if record_path is None or contract_path is None:
        failures.append("POST_PUBLICATION requires a captured publication record and selected-release contract")
        return
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        failures.append(f"POST_PUBLICATION evidence is unreadable: {type(exc).__name__}")
        return

    _require(record.get("schema_version") == 1, "POST_PUBLICATION record schema is unsupported", failures)
    _require(record.get("status") == "PUBLICATION_VERIFIED", "POST_PUBLICATION record is not verified", failures)
    _require(record.get("publication_phase") == "POST_PUBLICATION", "publication record phase is not POST_PUBLICATION", failures)
    _require(record.get("version") == version, "publication record version differs from the release", failures)
    _require(record.get("tag") == tag, "publication record tag differs from the release", failures)
    _require(record.get("version_doi") == version_doi, "publication record DOI differs from the captured DOI", failures)
    _require(record.get("release_date") == release_date, "publication record date differs from the factual release date", failures)
    _require(record.get("concept_doi") == CONCEPT_DOI, "publication record must preserve the project concept DOI", failures)
    _require(record.get("tag_exists") is True, "POST_PUBLICATION must confirm the immutable tag exists", failures)
    _require(record.get("main_contains_tag_target") is True, "POST_PUBLICATION must confirm the tag target is in main history", failures)

    expected_source = contract.get("source_sha")
    _require(
        contract.get("status") == "OWNER_AUTHORIZED_SELECTED_PACKAGE_RELEASE"
        and contract.get("package_version") == version
        and contract.get("release_tag") == tag
        and contract.get("tag_target_sha") == expected_source
        and contract.get("publication_scope") == "SELECTED_DISTRIBUTION"
        and record.get("source_sha") == expected_source,
        "publication record and selected-release contract do not bind the same exact source",
        failures,
    )
    authorization = contract.get("authorization", {})
    _require(
        isinstance(authorization, dict)
        and authorization.get("selected_package_publication_allowed") is True
        and authorization.get("github_release_allowed") is True
        and authorization.get("pypi_publication_allowed") is True
        and authorization.get("zenodo_selected_artifact_publication_allowed") is True
        and authorization.get("whole_repository_archive_cleared") is False
        and authorization.get("whole_repository_archive_publication_allowed") is False,
        "postpublication contract does not preserve selected-only authorization",
        failures,
    )
    _require(
        contract.get("g03_status") == "FAIL_PRESERVED"
        and contract.get("whole_repository_archive_cleared") is False
        and contract.get("wp14_status") == "HOLD_NOT_PROMOTED",
        "postpublication contract must preserve G03, whole-repository and WP14 statuses",
        failures,
    )

    contract_artifacts = contract.get("audited_artifacts")
    manifest = contract.get("sha256_manifest")
    if not isinstance(contract_artifacts, dict) or not isinstance(manifest, dict):
        failures.append("selected-release contract has no exact artifact bindings")
        return
    expected_all = {
        contract_artifacts.get(kind, {}).get("filename"): contract_artifacts.get(kind, {}).get("sha256")
        for kind in ("wheel", "sdist")
    }
    expected_all[manifest.get("filename")] = manifest.get("sha256")
    if any(
        not isinstance(name, str) or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
        for name, digest in expected_all.items()
    ):
        failures.append("selected-release contract artifact bindings are malformed")
        return
    expected_pypi = {name: digest for name, digest in expected_all.items() if name.endswith((".whl", ".tar.gz"))}

    tag_record = record.get("tag_verification", {})
    _require(
        isinstance(tag_record, dict)
        and tag_record.get("target_sha") == expected_source
        and tag_record.get("annotated") is True,
        "POST_PUBLICATION tag target does not match the audited source",
        failures,
    )
    github = record.get("github_release", {})
    _require(
        isinstance(github, dict)
        and github.get("published") is True
        and github.get("tag") == tag
        and _artifact_hashes(github.get("selected_assets")) == expected_all,
        "GitHub Release or its selected asset hashes do not match the contract",
        failures,
    )
    pypi = record.get("pypi", {})
    _require(
        isinstance(pypi, dict)
        and pypi.get("published") is True
        and pypi.get("version") == version
        and pypi.get("install_probe") == "PASS"
        and _artifact_hashes(pypi.get("files")) == expected_pypi,
        "PyPI publication, install probe or selected file hashes do not match the contract",
        failures,
    )
    zenodo = record.get("zenodo", {})
    _require(
        isinstance(zenodo, dict)
        and zenodo.get("published") is True
        and zenodo.get("doi_resolves") is True
        and zenodo.get("version_doi") == version_doi
        and zenodo.get("concept_doi") == CONCEPT_DOI
        and zenodo.get("release_date") == release_date
        and zenodo.get("whole_repository_archive_present") is False
        and _artifact_hashes(zenodo.get("files")) == expected_all,
        "Zenodo record, DOI, selected files or archive boundary do not match the contract",
        failures,
    )


def _check_pypi_postpublication_record(
    record_path: Path | None, contract_path: Path | None, version: str, tag: str,
    release_date: str | None, failures: list[str],
) -> None:
    """PyPI-only receipt: schema 1, phase POST_PUBLICATION_PYPI, pypi.files exact hashes, no Zenodo fields."""
    if record_path is None or contract_path is None:
        failures.append("POST_PUBLICATION_PYPI requires a PyPI publication record and selected-release contract")
        return
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        failures.append(f"POST_PUBLICATION_PYPI evidence is unreadable: {type(exc).__name__}")
        return
    if not isinstance(record, dict) or not isinstance(contract, dict):
        failures.append("POST_PUBLICATION_PYPI record and contract must be JSON objects")
        return
    _require(record.get("schema_version") == 1, "POST_PUBLICATION_PYPI record schema is unsupported", failures)
    _require(record.get("status") == "PUBLICATION_VERIFIED", "POST_PUBLICATION_PYPI record is not verified", failures)
    _require(record.get("publication_phase") == "POST_PUBLICATION_PYPI", "publication record phase is not POST_PUBLICATION_PYPI", failures)
    _require(record.get("version") == version and record.get("tag") == tag,
             "PyPI publication record version or tag differs from the release", failures)
    _require(record.get("release_date") == release_date, "publication record date differs from the factual publication date", failures)
    _require(record.get("version_doi") is None and "zenodo" not in record
             and "github_release" not in record and "github" not in record,
             "PyPI-only record must not claim a version DOI, GitHub Release or Zenodo publication", failures)
    _require(contract.get("release_channels") == ["pypi"],
             "PyPI-only contract must select exactly the pypi channel", failures)
    source_sha = contract.get("source_sha")
    _require(isinstance(source_sha, str) and re.fullmatch(r"[0-9a-f]{40}", source_sha) is not None
             and contract.get("package_version") == version and contract.get("release_tag") == tag
             and contract.get("tag_target_sha") == source_sha and record.get("source_sha") == source_sha,
             "PyPI publication record and contract do not bind the same exact source", failures)
    authorization = contract.get("authorization", {})
    _require(contract.get("publication_scope") == "SELECTED_DISTRIBUTION"
             and isinstance(authorization, dict) and authorization.get("pypi_publication_allowed") is True
             and authorization.get("github_release_allowed") is False
             and authorization.get("zenodo_selected_artifact_publication_allowed") is False
             and authorization.get("whole_repository_archive_publication_allowed") is False,
             "PyPI-only contract does not authorize PyPI publication", failures)
    artifacts = contract.get("audited_artifacts", {})
    if not isinstance(artifacts, dict) or not isinstance(artifacts.get("wheel"), dict) or not isinstance(artifacts.get("sdist"), dict):
        failures.append("PyPI-only contract artifact bindings are malformed")
        return
    expected = {artifacts[kind].get("filename"): artifacts[kind].get("sha256") for kind in ("wheel", "sdist")}
    if any(not isinstance(name, str) or not isinstance(digest, str)
           or not re.fullmatch(r"[0-9a-f]{64}", digest) for name, digest in expected.items()) or len(expected) != 2:
        failures.append("PyPI-only contract artifact bindings are malformed")
        return
    wheel_names = [name for name in expected if name.startswith(f"qf_solver-{version}-") and name.endswith(".whl")]
    sdist_names = [name for name in expected if name == f"qf_solver-{version}.tar.gz"]
    if len(wheel_names) != 1 or len(sdist_names) != 1:
        failures.append("PyPI-only contract must bind one correctly versioned wheel and sdist")
        return
    pypi = record.get("pypi", {})
    _require(isinstance(pypi, dict) and pypi.get("published") is True
             and pypi.get("version") == version and pypi.get("install_probe") == "PASS"
             and _artifact_hashes(pypi.get("files")) == expected,
             "PyPI publication, install probe or exactly two selected file hashes do not match the contract", failures)


def check_publication_metadata(
    root: Path,
    tag: str,
    phase: str = "PRE_PUBLICATION",
    version_doi: str | None = None,
    release_date: str | None = None,
    publication_record: Path | None = None,
    release_contract: Path | None = None,
) -> list[str]:
    """Validate release metadata against the explicitly selected publication phase."""
    failures: list[str] = []
    if not tag.startswith("v") or len(tag) > 65 or not VERSION_RE.fullmatch(tag[1:]):
        return ["release tag must be a stable vMAJOR.MINOR.PATCH tag"]
    version = tag[1:]
    if not VERSION_RE.fullmatch(version):
        return ["release version must be a stable MAJOR.MINOR.PATCH version"]
    phase = phase.upper()
    version_doi, release_date = _phase_inputs(phase, version_doi, release_date, failures)
    try:
        project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    except (OSError, KeyError, ValueError) as exc:
        return [f"project metadata is unreadable: {type(exc).__name__}"]
    _require(project.get("version") == version, "pyproject.toml version differs from release tag", failures)

    required_paths = (*PUBLIC_PAGES, "CITATION.cff")
    contents: dict[str, str] = {}
    for relative in required_paths:
        try:
            contents[relative] = (root / relative).read_text(encoding="utf-8")
        except OSError:
            failures.append(f"missing public metadata: {relative}")
    if version == "0.2.11":
        for relative in ROTATING_PAGES:
            try:
                contents[relative] = (root / relative).read_text(encoding="utf-8")
            except OSError:
                failures.append(f"missing bounded rotating-analysis evidence page: {relative}")
    if any(path not in contents for path in required_paths):
        return failures

    citation = contents["CITATION.cff"]
    _check_citation(citation, version, phase, version_doi, release_date, failures)
    if phase != "POST_PUBLICATION_PYPI":
        _check_current_publication_claims(contents, version, tag, phase, failures)
    _check_forbidden_claims(contents, failures)
    if version == "0.2.11":
        _check_bounded_claims(contents, failures)
    if phase == "POST_PUBLICATION":
        _check_postpublication_record(
            publication_record, release_contract, version, tag, version_doi, release_date, failures
        )
    elif phase == "POST_PUBLICATION_PYPI":
        _check_pypi_postpublication_record(
            publication_record, release_contract, version, tag, release_date, failures
        )
    _require(
        phase in {"PRE_PUBLICATION", "POST_PUBLICATION", "POST_PUBLICATION_PYPI"},
        "publication phase is invalid",
        failures,
    )
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--tag", required=True)
    parser.add_argument("--phase", choices=("PRE_PUBLICATION", "POST_PUBLICATION", "POST_PUBLICATION_PYPI"), required=True)
    parser.add_argument("--version-doi")
    parser.add_argument("--release-date")
    parser.add_argument("--publication-record", type=Path)
    parser.add_argument("--release-contract", type=Path)
    args = parser.parse_args()
    failures = check_publication_metadata(
        args.root,
        args.tag,
        args.phase,
        version_doi=args.version_doi,
        release_date=args.release_date,
        publication_record=args.publication_record,
        release_contract=args.release_contract,
    )
    for failure in failures:
        print(f"PUBLICATION METADATA FAIL: {failure}", file=sys.stderr)
    if failures:
        return 1
    print(f"PUBLICATION METADATA: PASS for {args.tag} in {args.phase}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
