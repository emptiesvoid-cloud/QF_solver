"""Element registry used by validation and assembly."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol

import numpy as np

from solveur.core.dofs import BEAM_DOFS, SHELL_DOFS, SOLID_DOFS
from solveur.elements.beam.beam2 import Beam2Element
from solveur.elements.shell.mitc3 import Mitc3ShellElement
from solveur.elements.shell.mitc4 import Mitc4ShellElement
from solveur.elements.solid.tet10 import Tet10Element
from solveur.elements.solid.tet4 import Tet4Element
from solveur.elements.solid.hex8 import Hex8Element
from solveur.elements.solid.hex20 import Hex20Element
from solveur.elements.solid.wedge6 import Wedge6Element
from solveur.elements.solid.pyramid5 import Pyramid5Element
from solveur.elements.solid.hex8_eas_experimental import (
    HEX8_EAS_EXPERIMENTAL,
    Hex8EASExperimentalElement,
)


class ElementProtocol(Protocol):
    def stiffness(self, coords: np.ndarray) -> np.ndarray:
        """Return the element stiffness matrix."""


@dataclass(frozen=True)
class ElementSpec:
    name: str
    node_count: int
    dofs: tuple[str, ...]
    material_types: tuple[str, ...]
    factory: Callable[[object], ElementProtocol]

    def for_analysis(self, material: object, analysis_type: str) -> ElementProtocol:
        """Keep assembly and element audit on the same analysis-specific route."""
        if self.factory is Mitc4ShellElement:
            return Mitc4ShellElement(material, analysis_type=analysis_type)
        return self.factory(material)


def _paired_l1_only(material: object) -> ElementProtocol:
    # A single 24-dof brick has no independent L1 stiffness.
    raise ValueError("HEX8_L1_EXPERIMENTAL requires the paired J7 static assembler.")


class ElementRegistry:
    """Central list of element families supported by the solver."""

    _specs = {
        "BEAM2": ElementSpec("BEAM2", 2, BEAM_DOFS, ("beam_isotropic",), Beam2Element),
        "MITC3": ElementSpec("MITC3", 3, SHELL_DOFS, ("shell_isotropic", "shell_laminate"), Mitc3ShellElement),
        "MITC4": ElementSpec("MITC4", 4, SHELL_DOFS, ("shell_isotropic", "shell_laminate"), Mitc4ShellElement),
        "TET4": ElementSpec(
            "TET4",
            4,
            SOLID_DOFS,
            (
                "isotropic_3d",
                "orthotropic_3d",
                "composite_orthotropic_3d",
                "nonlinear_isotropic_3d",
                "von_mises_elastoplastic_3d",
            ),
            Tet4Element,
        ),
        "TET10": ElementSpec(
            "TET10",
            10,
            SOLID_DOFS,
            (
                "isotropic_3d",
                "orthotropic_3d",
                "composite_orthotropic_3d",
                "nonlinear_isotropic_3d",
                "von_mises_elastoplastic_3d",
            ),
            Tet10Element,
        ),
        "HEX8": ElementSpec(
            "HEX8",
            8,
            SOLID_DOFS,
            (
                "isotropic_3d",
                "orthotropic_3d",
                "composite_orthotropic_3d",
                "nonlinear_isotropic_3d",
                "von_mises_elastoplastic_3d",
            ),
            Hex8Element,
        ),
        "HEX8_L1_EXPERIMENTAL": ElementSpec(
            "HEX8_L1_EXPERIMENTAL", 8, SOLID_DOFS, ("isotropic_3d",), _paired_l1_only,
        ),
        HEX8_EAS_EXPERIMENTAL: ElementSpec(
            HEX8_EAS_EXPERIMENTAL,
            8,
            SOLID_DOFS,
            ("isotropic_3d",),
            Hex8EASExperimentalElement,
        ),
        "HEX20": ElementSpec(
            "HEX20",
            20,
            SOLID_DOFS,
            (
                "isotropic_3d",
                "orthotropic_3d",
                "composite_orthotropic_3d",
                "nonlinear_isotropic_3d",
                "von_mises_elastoplastic_3d",
            ),
            Hex20Element,
        ),
        "WEDGE6": ElementSpec(
            "WEDGE6",
            6,
            SOLID_DOFS,
            ("isotropic_3d",),
            Wedge6Element,
        ),
        "PYRAMID5": ElementSpec(
            "PYRAMID5",
            5,
            SOLID_DOFS,
            ("isotropic_3d",),
            Pyramid5Element,
        ),
    }

    @classmethod
    def get(cls, element_type: str) -> ElementSpec:
        key = str(element_type).upper()
        if key not in cls._specs:
            raise ValueError(f"Unsupported element type {element_type!r}.")
        return cls._specs[key]
