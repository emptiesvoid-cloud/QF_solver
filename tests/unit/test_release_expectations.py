"""Check prospective release expectations without reading package metadata."""

import pytest

from tests.helpers.release_expectations import ReleaseIntent


def test_release_intent_is_explicit_and_rejects_invalid_states() -> None:
    intent = ReleaseIntent(candidate="2.4.0", published="2.3.1", phase="PRE_PUBLICATION")
    assert intent.candidate_documentation == "2.4.0-candidate"
    assert intent.public_document_audit_id == "QF-PUBLIC-DOC-AUDIT-240-001"
    for candidate, published, phase in (
        ("2.4.0", "2.4.0", "PRE_PUBLICATION"),
        ("2.3.9", "2.4.0", "PRE_PUBLICATION"),
        ("02.4.0", "2.3.1", "PRE_PUBLICATION"),
        ("2.4", "2.3.1", "PRE_PUBLICATION"),
        ("2.4.0", "2.3.1", "POST_PUBLICATION"),
    ):
        with pytest.raises(ValueError):
            ReleaseIntent(candidate=candidate, published=published, phase=phase)
