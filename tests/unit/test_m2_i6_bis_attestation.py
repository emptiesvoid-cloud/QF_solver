"""Synthetic technical binding witnesses, not a human or scientific visa."""
from dataclasses import replace

import pytest

import qf_solver as qf
from test_experimental_shell_native import shell


@pytest.mark.parametrize("variant", ("N", "D"))
def test_synthetic_source_binding_validates_exact_request_locally(variant, monkeypatch):
    from solveur.experimental.shells import assembly

    model, authority = shell(variant)
    monkeypatch.setattr(assembly, "assemble", lambda *a, **k: pytest.fail("global assembly entered"))
    envelope = authority.verify(model)
    incidences = authority.approved.incidences(model)
    assert envelope["scope"]["semantic_sha256"] == model.semantic_sha256
    assert incidences.shape == (2, 4, 3)
    assert qf.inspect_experimental_model(model).status is qf.ShellAvailability.INDEPENDENT_ATTESTATION_REQUIRED


@pytest.mark.parametrize("change", ("pin", "source", "physical_request", "variant", "local_chart"))
def test_synthetic_source_binding_rejects_mismatch(change, monkeypatch):
    from solveur.experimental.shells import assembly

    model, authority = shell("N")
    monkeypatch.setattr(assembly, "assemble", lambda *a, **k: pytest.fail("global assembly entered"))
    if change == "pin":
        authority = replace(authority, expected_sha256="0" * 64)
    elif change == "source":
        authority = replace(authority, approved=replace(authority.approved, source_record=b"{}"))
    elif change == "physical_request":
        doc = model.to_dict()
        doc["materials"]["s"]["E"] *= 0.9
        model = qf.experimental_model_from_dict(doc)
    elif change == "variant":
        model = shell("D")[0]
    else:
        authority = replace(authority, approved=replace(authority.approved, origin=(1., 0., 0.)))
    with pytest.raises((ValueError, qf.ExperimentalShellError)):
        authority.verify(model)
