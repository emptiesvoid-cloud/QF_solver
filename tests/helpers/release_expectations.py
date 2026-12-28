"""Prospective release-surface expectations, reviewed independently of package metadata.

Change these values only when the intended public and candidate states have
been explicitly established. Historical evidence and errata retain their own
fixed versions in the tests.
"""

from dataclasses import dataclass
import json
from pathlib import Path
import re


@dataclass(frozen=True)
class ReleaseIntent:
    candidate: str
    published: str
    phase: str

    def __post_init__(self) -> None:
        if self.phase != "PRE_PUBLICATION":
            raise ValueError("This expectation describes a prepublication candidate.")
        if not all(re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", value)
                   for value in (self.candidate, self.published)):
            raise ValueError("Release expectations require explicit three-part versions.")
        if tuple(map(int, self.candidate.split("."))) <= tuple(map(int, self.published.split("."))):
            raise ValueError("A candidate must follow the published release.")

    @property
    def candidate_documentation(self) -> str:
        return f"{self.candidate}-candidate"

    @property
    def public_document_audit_id(self) -> str:
        return f"QF-PUBLIC-DOC-AUDIT-{self.candidate.replace('.', '')}-001"


_file = Path(__file__).resolve().parents[2] / ".github/release-data/release-intent.json"
_reviewed = json.loads(_file.read_bytes())
if _reviewed["schema"] != "qf-release-intent/1":
    raise ValueError("Unknown reviewed release intent")
RELEASE_INTENT = ReleaseIntent(**{k: _reviewed[k] for k in ("candidate", "published", "phase")})
