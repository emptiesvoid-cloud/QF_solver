"""Closed identities for the experimental shell envelope. No registry factories."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal

from solveur.core.errors import InputValidationError

FORMAT = "qf.experimental.shell/1"
DOMAIN_REVISION = "shell-input/2"
PLATE_DOFS = ("UX", "UY", "RZ", "w", "px", "py", "gx", "gy")
SHELL_DOFS = ("UX", "UY", "UZ", "RX", "RY", "RZ")


class ShellIdentity(str, Enum):
    HCT3 = "QF-HCT3"
    MITC4D_N = "QF-MITC4D-N"
    MITC4D_D = "QF-MITC4D-D"


class ExperimentalShellError(InputValidationError):
    """Report a refusal with a machine-readable cause and a JSON field path."""

    def __init__(
        self, code: str, path: str, message: str, *, stage: str = "input", other_causes: tuple[str, ...] = ()
    ) -> None:
        self.causes = (code, *other_causes)
        self.code = code
        self.path = path
        self.stage = stage
        super().__init__(f"{code} at {path}: {message}")


@dataclass(frozen=True, slots=True)
class Selection:
    formulation: Literal["QF-HCT3", "QF-MITC4D"]
    stabilization: Literal["N", "D"] | None
    resolved_id: ShellIdentity

    def __post_init__(self) -> None:
        if self.resolved_id is ShellIdentity.HCT3:
            valid = self.formulation == "QF-HCT3" and self.stabilization is None
        else:
            valid = self.formulation == "QF-MITC4D" and (
                (self.stabilization == "N" and self.resolved_id is ShellIdentity.MITC4D_N)
                or (self.stabilization == "D" and self.resolved_id is ShellIdentity.MITC4D_D)
            )
        if not valid:
            raise ValueError("Inconsistent experimental shell identity.")

    @property
    def plate(self) -> bool:
        return self.resolved_id is ShellIdentity.HCT3

    @property
    def maturity(self) -> Literal["EXPERIMENTAL", "RESEARCH"]:
        """Owner-assigned maturity, independent of input or execution status."""
        return "EXPERIMENTAL" if self.plate else "RESEARCH"

    @property
    def nodal_dofs(self) -> tuple[str, ...]:
        return PLATE_DOFS if self.plate else SHELL_DOFS

    @property
    def element_dofs(self) -> int:
        return 27 if self.plate else 24


def require_release_family(selection: Selection, stage: str) -> None:
    """0.3.0 has no campaign override for either reserved MITC4D identity."""
    if selection.resolved_id is not ShellIdentity.HCT3:
        raise ExperimentalShellError(
            "MITC4D_PUBLIC_EXCLUDED", "$.formulation",
            "QF-MITC4D N/D are inspection-only in 0.3.0, including previously attested inputs.",
            stage=stage,
        )


def resolve_selection(document: dict) -> Selection:
    family = document.get("formulation")
    if type(family) is str and family == "QF-HCT3":
        if "stabilization" in document:
            raise ExperimentalShellError("UNEXPECTED_SELECTION", "$.stabilization", "Omit this key for QF-HCT3.")
        return Selection("QF-HCT3", None, ShellIdentity.HCT3)
    if type(family) is not str or family != "QF-MITC4D":
        raise ExperimentalShellError("UNKNOWN_FORMULATION", "$.formulation", "Expected QF-HCT3 or QF-MITC4D.")
    choice = document.get("stabilization")
    if type(choice) is not str or choice not in ("N", "D"):
        raise ExperimentalShellError("SELECTION_REQUIRED", "$.stabilization", "Specify exactly N or D.")
    if choice == "N":
        return Selection("QF-MITC4D", "N", ShellIdentity.MITC4D_N)
    return Selection("QF-MITC4D", "D", ShellIdentity.MITC4D_D)


RESERVED_TYPES = frozenset({"QF-MITC4D", *(item.value for item in ShellIdentity)})
