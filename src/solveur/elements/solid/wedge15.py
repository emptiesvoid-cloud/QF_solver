"""Private, unregistered affine WEDGE15 for small-strain linear statics.

This development kernel has no global analysis, mass or nonlinear route.
Physical execution requires a separate monitored development admission.
"""

from __future__ import annotations

from collections.abc import Iterator
from math import hypot

import numpy as np

from solveur.elements.solid import wedge15_reference as ref
from solveur.elements.solid.common import strain_displacement_from_gradients, symmetrize, von_mises_3d
from solveur.materials.solid import SolidMaterial


def _finite(values: np.ndarray, name: str) -> np.ndarray:
    if not np.all(np.isfinite(values)):
        raise ValueError(f"WEDGE15_RANGE: nonfinite {name}.")
    return values


def _kinematics(jac: np.ndarray, point: ref.Point | np.ndarray) -> np.ndarray:
    deriv = ref.shape_derivatives_reference(point)
    gradients = np.linalg.solve(jac, deriv.T).T
    return strain_displacement_from_gradients(_finite(gradients, "physical gradients"))


def _face_points(face: tuple[int, ...]) -> Iterator[tuple[np.ndarray, float]]:
    """Natural coordinates and weights on the unit triangle or unit square."""
    nodes = np.asarray(ref.NODES)
    a, b, d = nodes[[face[0], face[1], face[len(face) // 2 - 1]]]
    if len(face) == 6:
        for u, v, weight in ref.TRIANGLE:
            yield a + u * (b - a) + v * (d - a), weight
    else:
        for xi, wx in ref.LINE:
            for eta, wy in ref.LINE:
                yield a + (1 + xi) / 2 * (b - a) + (1 + eta) / 2 * (d - a), wx * wy / 4


class Wedge15Element:
    """Three translations per node, positive orientation and exact affine geometry."""

    node_count = 15
    dof_count = 45
    reference_nodes = ref.NODES
    integration_point_count = len(ref.RULE)
    integration_points = tuple(p for p, _ in ref.RULE)
    integration_weights = tuple(w for _, w in ref.RULE)
    shape_functions = staticmethod(ref.shape_functions)
    shape_derivatives_reference = staticmethod(ref.shape_derivatives_reference)

    def __init__(self, material: SolidMaterial) -> None:
        # Nonlinear materials in this package also inherit from SolidMaterial.
        if type(material) is not SolidMaterial:
            raise TypeError("WEDGE15 requires exactly the linear isotropic SolidMaterial.")
        e = float(ref.real_array(material.E, (), "Young modulus").item())
        nu = float(ref.real_array(material.nu, (), "Poisson ratio").item())
        if not (e > 0 and -1 < nu < 0.5):
            raise ValueError("WEDGE15 requires E > 0 and -1 < nu < 0.5.")
        self.material = material
        # Avoid relying on mutable contents of a caller's cached matrix.
        self._elasticity = _finite(SolidMaterial(E=e, nu=nu).elasticity_matrix, "elasticity matrix")
        if np.min(np.linalg.eigvalsh(self._elasticity)) <= 0:
            raise ValueError("WEDGE15_RANGE: unresolved elastic positive definiteness.")

    @staticmethod
    def validate_geometry(coords: np.ndarray) -> None:
        ref.affine_geometry(coords)

    @staticmethod
    def jacobian(coords: np.ndarray, point: ref.Point | np.ndarray) -> np.ndarray:
        ref.shape_functions(point)
        return ref.affine_geometry(coords)[0]

    @staticmethod
    def signed_volume(coords: np.ndarray) -> float:
        """Reference volume is unity. Inverted prisms are rejected."""
        return ref.affine_geometry(coords)[1]

    volume = signed_volume

    @staticmethod
    def b_matrix(coords: np.ndarray, point: ref.Point | np.ndarray) -> tuple[np.ndarray, float]:
        jac, det = ref.affine_geometry(coords)
        return _kinematics(jac, point), det

    @staticmethod
    def integration_data(coords: np.ndarray) -> tuple[tuple[ref.Point, float, np.ndarray, float], ...]:
        """Return point, reference weight, strain-displacement matrix and det J."""
        jac, det = ref.affine_geometry(coords)
        return tuple((p, w, _kinematics(jac, p), det) for p, w in ref.RULE)

    def stiffness(self, coords: np.ndarray) -> np.ndarray:
        """Return the symmetric 45 by 45 matrix for homogeneous isotropic elasticity."""
        raw = np.zeros((45, 45))
        for _, w, b, det in self.integration_data(coords):
            raw += (w * det) * (b.T @ self._elasticity @ b)
        _finite(raw, "unsymmetrized stiffness")
        scale = float(np.max(np.abs(raw)))
        if scale == 0 or np.max(np.abs(raw - raw.T)) > 1e-12 * scale:
            raise ValueError("WEDGE15_STIFFNESS: vanished or asymmetric raw stiffness.")
        return _finite(symmetrize(raw), "stiffness")

    @staticmethod
    def body_force_vector(coords: np.ndarray, force_density: np.ndarray) -> np.ndarray:
        """Consistent nodal forces for a constant global force per unit volume."""
        det = ref.affine_geometry(coords)[1]
        force = ref.real_array(force_density, (3,), "body force per volume")
        out = np.zeros((15, 3))
        for p, w in ref.RULE:
            out += (w * det) * ref.shape_functions(p)[:, None] * force
        return _finite(out.ravel(), "body force vector")

    @staticmethod
    def face_load_vector(
        coords: np.ndarray,
        face_index: int,
        *,
        traction: np.ndarray | None = None,
        pressure: float | None = None,
    ) -> np.ndarray:
        """Integrate one inward pressure or global traction, constant or face-nodal.

        Face indices 0..4 and nodal traction order follow ref.FACES. Pressure is
        a constant scalar. Nodal tractions use the complete TRI6 or QUAD8 trace.
        """
        if isinstance(face_index, bool) or not isinstance(face_index, (int, np.integer)) or not 0 <= face_index < 5:
            raise ValueError("WEDGE15 face index must be an integer from 0 to 4.")
        if (traction is None) == (pressure is None):
            raise ValueError("WEDGE15 requires exactly one traction or pressure.")
        x = ref.real_array(coords, (15, 3), "coordinates")
        ref.affine_geometry(x)
        face = ref.FACES[face_index]
        ids = list(face)
        a, b, d = x[[face[0], face[1], face[len(face) // 2 - 1]]]
        normal_area = np.cross(b - a, d - a)
        measure = hypot(*normal_area)
        if not np.isfinite(measure) or measure == 0:
            raise ValueError("WEDGE15_RANGE: unresolved face measure.")
        if pressure is not None:
            load = -float(ref.real_array(pressure, (), "pressure").item()) * normal_area
        else:
            size = (3,) if np.shape(traction) == (3,) else (len(face), 3)
            load = ref.real_array(traction, size, "global traction") * measure
        out = np.zeros((15, 3))
        for p, weight in _face_points(face):
            shape = ref.shape_functions(p)[ids]
            applied = load if load.ndim == 1 else shape @ load
            out[ids] += weight * shape[:, None] * applied
        return _finite(out.ravel(), "face load vector")

    def strain_at(
        self, coords: np.ndarray, local_displacement: np.ndarray, point: ref.Point | np.ndarray
    ) -> np.ndarray:
        u = ref.real_array(local_displacement, (45,), "local displacement")
        return _finite(self.b_matrix(coords, point)[0] @ u, "strain")

    def stress_at(
        self, coords: np.ndarray, local_displacement: np.ndarray, point: ref.Point | np.ndarray
    ) -> np.ndarray:
        return _finite(self._elasticity @ self.strain_at(coords, local_displacement, point), "stress")

    def strain(self, coords: np.ndarray, local_displacement: np.ndarray) -> np.ndarray:
        """Centroid value, distinct from an integration average."""
        return self.strain_at(coords, local_displacement, (1 / 3, 1 / 3, 0.0))

    def stress(self, coords: np.ndarray, local_displacement: np.ndarray) -> np.ndarray:
        return self.stress_at(coords, local_displacement, (1 / 3, 1 / 3, 0.0))

    def integration_point_results(self, coords: np.ndarray, local_displacement: np.ndarray) -> list[dict[str, object]]:
        """Return 18 physical samples. No extrapolation or nodal smoothing."""
        x = ref.real_array(coords, (15, 3), "coordinates")
        u = ref.real_array(local_displacement, (45,), "local displacement")
        rows: list[dict[str, object]] = []
        for i, (p, w, b, det) in enumerate(self.integration_data(x)):
            strain = _finite(b @ u, "strain")
            stress = _finite(self._elasticity @ strain, "stress")
            vm = von_mises_3d(stress)
            if not np.isfinite(vm):
                raise ValueError("WEDGE15_RANGE: nonfinite equivalent stress.")
            position = x[0] + ref.shape_functions(p) @ (x - x[0])
            rows.append(
                dict(
                    index=i,
                    location="gauss",
                    natural_coordinates=list(p),
                    coordinates=_finite(position, "position").tolist(),
                    weight=w * det,
                    strain=strain.tolist(),
                    stress=stress.tolist(),
                    von_mises=vm,
                )
            )
        return rows
