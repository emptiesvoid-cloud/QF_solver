"""Provenance and fail-closed checks for the R1.13 contact campaign."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from scripts import run_wp08_area_supported_m1_diagnostic_r1_10 as runner


def test_r1_13_freeze_fails_closed_without_preserved_r1_11_evidence(
    tmp_path: Path, monkeypatch: Any
) -> None:
    """Missing predecessor evidence blocks freeze rather than being fabricated."""
    monkeypatch.setattr(runner, "CAMPAIGN_REVISION", "R1.13")
    monkeypatch.setattr(
        runner, "ARTIFACT_ID", "QF-029-WP08-AREA-SUPPORTED-CONTACT-DIAGNOSTIC-R1.13"
    )
    monkeypatch.setattr(
        runner,
        "CONTRACT_DOCUMENT_REL",
        Path("docs/verification/0_2_9/wp08-area-supported-contact-r1-13-normalized-merit.md"),
    )

    # Only the earlier metadata must be present. Isolate it from the real
    # qualification tree and deliberately leave the R1.11 records absent.
    inventory = runner._source_inventory()
    state = runner._git_state()
    document = runner.ROOT / runner.CONTRACT_DOCUMENT_REL
    target = tmp_path / runner.CONTRACT_DOCUMENT_REL
    target.parent.mkdir(parents=True)
    target.write_bytes(document.read_bytes())
    base = tmp_path / "qualification/0_2_9/wp08_surface_stiffness_remediation"
    for relative in (
        "area_supported_r1_10_20260926/contract.json",
        "area_supported_r1_10_20260926/contract_r1_10_contact_requalification.json",
        "area_supported_r1_10_20260926/final.json",
        "area_supported_r1_10_20260926/M2_M3/final.json",
        "area_supported_r1_10_m4_slip_forensic_r2_20260926/forensic_review.json",
    ):
        path = base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"synthetic": true}', encoding="utf-8")
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    monkeypatch.setattr(runner, "_source_inventory", lambda: inventory)
    monkeypatch.setattr(runner, "_git_state", lambda: state)
    with pytest.raises(FileNotFoundError, match="R1.13 requires the preserved R1.11 M1/M2/M3 evidence"):
        runner._contract(tmp_path, owner_authorized=True)
