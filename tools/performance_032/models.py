"""Deterministic SI cantilevers. Generation never calls the solver."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

FAMILIES = ("BEAM2", "TET4", "TET10", "HEX8", "HEX20", "WEDGE6", "MITC3", "MITC4")
CORNERS = ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))
TETS = ((0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6))
PRISMS = ((0, 1, 2, 4, 5, 6), (0, 2, 3, 4, 6, 7))
HEX_EDGES = ((0, 1), (0, 3), (0, 4), (1, 2), (1, 5), (2, 3), (2, 6), (3, 7), (4, 5), (4, 7), (5, 6), (6, 7))
TET_EDGES = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))


def model(family: str, n: int, modal: bool = False) -> dict:
    """Clamp x=0, apply a total transverse tip force of 1 N or request three modes."""
    if family not in FAMILIES or n < 1:
        raise ValueError("Choose a supported family and a positive resolution.")
    shell, beam = family.startswith("MITC"), family == "BEAM2"
    dofs = ["UX", "UY", "UZ"] + (["RX", "RY", "RZ"] if shell or beam else [])
    material = dict(type="isotropic_3d", E=210e9, nu=0.3, density=7800.0)
    if shell:
        material.update(type="shell_isotropic", t=0.05)
    if beam:
        material.update(
            type="beam_isotropic",
            A=0.01,
            Iy=2e-6,
            Iz=3e-6,
            J=5e-6,
            kappa_y=5 / 6,
            kappa_z=5 / 6,
            reference_vector=[0.0, 1.0, 0.0],
        )
    # Integer half-cell lattice also shares high-order nodes on face diagonals.
    ids = {}
    elements = []
    nx, ny, nz = (n, 1, 1) if beam else (2 * n, n, 1 if shell else n)
    parts = (tuple(range(8)),)
    edges = ()
    if family.startswith("TET"):
        parts = TETS
        edges = TET_EDGES if family == "TET10" else ()
    elif family == "HEX20":
        edges = HEX_EDGES
    elif family == "WEDGE6":
        parts = PRISMS
    elif shell:
        parts = ((0, 1, 2), (0, 2, 3)) if family == "MITC3" else ((0, 1, 2, 3),)
    elif beam:
        parts = ((0, 1),)
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                cell = [(2 * (i + x), 2 * (j + y), 2 * (k + z)) for x, y, z in CORNERS]
                for part in parts:
                    loc = [cell[m] for m in part]
                    for a, b in edges:
                        loc.append(tuple((left + right) // 2 for left, right in zip(loc[a], loc[b], strict=True)))
                    elements.append(dict(type=family, nodes=[ids.setdefault(p, len(ids)) for p in loc], material="m"))
    nodes = [[i / nx, j / (2 * ny), k / (2 * nz)] for i, j, k in ids]
    tip = [a for (x, _, _), a in ids.items() if x == 2 * nx]
    fixed = [dict(node=a, dofs=dofs) for (x, _, _), a in ids.items() if x == 0]
    loads = [dict(node=a, dof="UZ" if shell else "UY", value=1 / len(tip)) for a in tip]
    analysis = dict(type="modal", method="eigh", modes=3) if modal else dict(type="linear_static", method="direct")
    return dict(
        schema_version=1,
        units={"system": "SI"},
        verification_profile="engineering",
        analysis=analysis,
        nodes=nodes,
        elements=elements,
        materials={"m": material},
        fixed_dofs=fixed,
        loads=[] if modal else loads,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=FAMILIES)
    parser.add_argument("n", type=int)
    parser.add_argument("path", type=Path)
    parser.add_argument("--modal", action="store_true")
    args = parser.parse_args()
    data = model(args.family, args.n, args.modal)
    with args.path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
    print(len(data["elements"]), len(data["nodes"]) * len(data["fixed_dofs"][0]["dofs"]))


if __name__ == "__main__":
    main()
