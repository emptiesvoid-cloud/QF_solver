from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from scripts import run_wp08_area_supported_m4_diagnostic_r1_10 as runner
from scripts.prepare_wp08_area_supported_benchmark import generate_preflight


def test_r1_10_parent_evidence_fails_closed_when_raw_cases_are_absent(tmp_path, monkeypatch) -> None:
    # Construct only the metadata required to reach the missing-case check.
    # No historical file, raw case, or qualification output is created.
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    # Keep the temporary parent tree below the Windows path limit.
    original = runner.M1_ROOT_REL
    parent = Path("parent")
    for key in ("PARENT_CONTRACT_REL", "PARENT_BINDING_REL", "PARENT_EXECUTION_BINDING_REL", "PARENT_M2M3_FINAL_REL"):
        monkeypatch.setattr(runner, key, parent / getattr(runner, key).relative_to(original))
    monkeypatch.setattr(runner, "M1_ROOT_REL", parent)
    root = tmp_path / parent
    manifest = {"synthetic": "unit test only"}
    digest = runner._canonical_sha(manifest)

    def write(relative, data):
        path = root / relative
        runner._write_json(path, {"synthetic": True, **data})
        return runner._sha(path)

    for name in ("source_file_manifest.json", "execution_source_manifest.json"):
        runner._write_json(root / name, manifest)
    contract = write("contract.json", {"artifact_id": runner.PARENT_ARTIFACT_ID})
    parent = write("freeze_binding.json", {"contract_sha256": contract, "source_bundle_sha256": digest})
    amendment = write(runner.PARENT_CONTRACT_REL.name, {
        "parent_freeze_binding_sha256": parent,
        "status": "FROZEN_R1_10_PROSPECTIVE_CONTACT_DIAGNOSTIC",
    })
    m1 = {"synthetic": True, "contract_sha256": amendment, "freeze_binding_sha256": None}
    m1["freeze_binding_sha256"] = runner._canonical_sha(m1)
    write(runner.PARENT_BINDING_REL.name, m1)
    m2 = {"synthetic": True, "contract_sha256": amendment, "source_bundle_sha256": digest}
    m2["execution_binding_sha256"] = runner._binding_sha(m2)
    write(runner.PARENT_EXECUTION_BINDING_REL.name, m2)
    write("final.json", {
        "contract_sha256": contract, "source_bundle_sha256": digest,
        "status": "M1_DIAGNOSTIC_PASS_M2_M3_READY",
    })
    write("M2_M3/final.json", {
        "artifact_id": runner.PARENT_ARTIFACT_ID, "contract_sha256": amendment, "source_bundle_sha256": digest,
        "status": "M2_M3_DIAGNOSTIC_CASES_PASS_REFINEMENT_UNCLASSIFIED",
    })
    with pytest.raises(FileNotFoundError, match="Incomplete R1.10 parent evidence"):
        runner._parent_evidence()


def test_m4_preflight_and_contract_are_diagnostic_only() -> None:
    preflight = generate_preflight(runner.M4_LEVEL)
    parent = {
        "cases_read_only": {"synthetic_unit_fixture": {"status": "NOT_QUALIFICATION_EVIDENCE"}},
        "source_bundle_sha256": "a" * 64,
    }
    contract = runner._contract_payload("0" * 64, parent)

    assert preflight["element_count"] == 6144
    assert preflight["body_node_count"] == 1377
    assert preflight["body_dofs"] == 4131
    assert preflight["node_count"] == 1381
    assert preflight["total_dofs_including_rigid_master_metadata"] == 4143
    assert preflight["contact_slave_node_count"] == 81
    assert preflight["contact_face_count"] == 128
    assert preflight["contact_support_affine_rank"] == 2
    assert preflight["all_slave_nodes_project_inside_master_patch"] is True
    assert preflight["contact_patch_area_m2"] == 0.5
    assert preflight["integrated_tangential_stiffness_N_per_m"] == 1_333_350.0
    assert contract["diagnostic_gates"]["mesh_refinement_threshold"] is None
    assert contract["limitations"]["formal_wp08_qualification"] is False
    assert contract["policy_context_only"]["governing_policy_enforced"] is False
    assert contract["parent_provenance"]["cases_read_only"]["synthetic_unit_fixture"]["status"] == (
        "NOT_QUALIFICATION_EVIDENCE"
    )


def test_m3_m4_comparison_is_descriptive_and_reproducible(tmp_path) -> None:
    coordinates = np.asarray([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    zeros = np.zeros((2, 3))
    active = np.asarray([True, False])
    areas = np.asarray([0.25, 0.25])
    paths = (tmp_path / "m3.npz", tmp_path / "m4.npz")
    for path in paths:
        np.savez_compressed(
            path,
            node_coordinates=coordinates,
            body_node_count=np.asarray([2]),
            displacement=zeros,
            contact_normal_force=zeros,
            contact_tangential_force_global=zeros,
            contact_active=active,
            contact_reference_area=areas,
        )

    comparison = runner._m3_m4_comparison(*paths)

    assert comparison["classification"] == "DESCRIPTIVE_ONLY_NO_FROZEN_MESH_THRESHOLD"
    assert comparison["common_node_displacement"]["relative_l2"] == 0.0
    assert comparison["active_area_fraction"] == {"M3": 0.5, "M4": 0.5}
