"""Prospective release-surface expectations, reviewed independently of package metadata.

Change these values only when the intended public and candidate states have
been explicitly established. Historical evidence and errata retain their own
fixed versions in the tests.
"""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class ReleaseIntent:
    candidate: str
    published: str
    phase: str

    def __post_init__(self) -> None:
        if self.phase != "PRE_PUBLICATION":
            raise ValueError("This expectation describes a prepublication candidate.")
        if not all(re.fullmatch(r"\d+\.\d+\.\d+", value) for value in (self.candidate, self.published)):
            raise ValueError("Release expectations require explicit three-part versions.")
        if self.candidate == self.published:
            raise ValueError("A candidate must be distinct from the published release.")

    @property
    def candidate_documentation(self) -> str:
        return f"{self.candidate}-candidate"

    @property
    def public_document_audit_id(self) -> str:
        return f"QF-PUBLIC-DOC-AUDIT-{self.candidate.replace('.', '')}-001"


RELEASE_INTENT = ReleaseIntent(candidate="0.3.2", published="0.3.1", phase="PRE_PUBLICATION")
