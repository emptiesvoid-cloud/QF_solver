"""Warped MITC4 static facet. Only local arrays, no system assembly."""

import numpy as np

from solveur.core.dofs import DofManager, SHELL_DOFS
from solveur.core.model import FiniteElementModel
from solveur.elements.registry import ElementRegistry
from solveur.elements.shell.mitc4 import MITC4Element, Q4FullShearElement, ShellMaterial
from solveur.materials.composite import OrthotropicLamina
from solveur.materials.laminate import ClassicalLaminate, LaminaPly, LaminateShellMaterial
from solveur.post.audit import PostProcessingAuditor
from solveur.post.stress import StressPostProcessor


def test_mitc4_physical_transport():
    x = np.array([[0, 0, 0], [1.1, 0, 0.1], [1, 0.9, 0.18], [0.1, 1, -0.04]])
    material = ShellMaterial(E=70e9, nu=0.3, t=0.02, density=2700)
    el = MITC4Element(material)
    R, xy, T = el.calculation_map(x)
    A = el.transform_dofs(R)
    xp = x.mean(axis=0) + xy @ R[:2]
    d = xp - x
    v = np.sin(np.arange(24)).reshape(4, 6)
    g = np.cos(np.arange(24)).reshape(4, 6)
    local = np.c_[v[:, :3] + np.cross(v[:, 3:], d), v[:, 3:]].reshape(8, 3) @ R.T
    f = g[:, :3] @ R
    dual = np.c_[f, g[:, 3:] @ R + np.cross(d, f)]
    np.testing.assert_allclose(T @ v.ravel(), local.ravel(), atol=1e-14)
    np.testing.assert_allclose(T.T @ g.ravel(), dual.ravel(), atol=1e-14)
    np.testing.assert_allclose(np.sum(v * dual), local.ravel() @ g.ravel(), atol=1e-14)
    K = el.stiffness(x)
    old = A.T @ el.stiffness_local(xy) @ A
    h = max(np.linalg.norm(x - np.roll(x, 1, axis=0), axis=1))
    D = np.tile([1, 1, 1, 1 / h, 1 / h, 1 / h], 4)
    for k, expected in ((old, 2), (K, 0)):
        S = k * np.outer(D, D)
        rigid = np.stack([np.c_[np.cross(a, x), np.tile(a, (4, 1))].ravel() / D for a in np.eye(3)])
        assert (
            np.count_nonzero(np.linalg.svd(S @ rigid.T, compute_uv=False) > 1e-10 * h * np.linalg.norm(S, 2))
            == expected
        )
        assert np.linalg.matrix_rank(S, tol=1e-10 * np.linalg.norm(S, 2)) == 18
    model = FiniteElementModel.from_raw(
        nodes=x.tolist(),
        elements=[dict(type="MITC4", nodes=[0, 1, 2, 3], material="m")],
        materials={"m": dict(type="shell_isotropic", E=70e9, nu=0.3, t=0.02, density=2700)},
    )
    dofs = DofManager.from_node_requirements({i: set(SHELL_DOFS) for i in range(4)})
    calc, _ = PostProcessingAuditor._calculation_displacement(model, model.elements[0], v.ravel())
    np.testing.assert_allclose(calc, local.ravel(), atol=1e-14)
    post = StressPostProcessor()
    center = post.element_results(model, dofs, v.ravel())
    B = el.strain_matrices_local(xy, 0, 0, el.shear_tying_vectors(xy))
    np.testing.assert_allclose(center[0]["membrane_strain"], B.Bm @ local.ravel(), atol=1e-14)
    assert all("membrane_strain" not in row for row in post.nodal_results(model, center))
    spec = ElementRegistry.get("MITC4")
    np.testing.assert_array_equal(spec.for_analysis(material, "linear_static").stiffness(x), K)
    for other in ("modal", "harmonic", "transient", "nonlinear_static", "buckling"):
        np.testing.assert_array_equal(spec.for_analysis(material, other).stiffness(x), old)
    laminate = LaminateShellMaterial(
        ClassicalLaminate((LaminaPly(OrthotropicLamina(100e9, 10e9, 0.25, 5e9, G13=4e9, G23=3e9), 0.012, 30),))
    )
    for other_el in (MITC4Element(laminate), Q4FullShearElement(material)):
        np.testing.assert_array_equal(other_el.calculation_map(x)[2], A)
    mass = A.T @ el.mass_local(xy) @ A
    np.testing.assert_array_equal(el.mass(x), 0.5 * (mass + mass.T))
    flat = x.copy()
    flat[:, 2] = 0
    frame, _, mapping = el.calculation_map(flat)
    np.testing.assert_array_equal(mapping, el.transform_dofs(frame))
