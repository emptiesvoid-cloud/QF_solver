"""Prescribed complex strain recovery in the resolved ply axes only."""

from types import SimpleNamespace

import numpy as np
import pytest
from scipy.sparse import csr_matrix

from solveur.core.analyses.dynamic_history import history_row
from solveur.core.dofs import DOF_ORDER, DofManager
from solveur.post import harmonic_shell as post

ROT = np.array([[0.8, 0, 0.6], [0, 1, 0], [-0.6, 0, 0.8]])
MEMBRANE = np.array([0.001 + 0.0005j, 0, 0])
MIXED = np.array([0.0003 + 0.0007j, -0.0002 + 0.0004j, 0.0009 - 0.0001j])
BEND = np.array([0.09 - 0.15j, -0.1j, 0.04 + 0.05j])


def _material(angles, isotropic=False):
    e1, e2, g = (70e9, 70e9, 28e9) if isotropic else (140e9, 10e9, 5e9)
    return dict(type="shell_laminate", plies=[
        dict(E1=e1, E2=e2, G12=g, G13=g, G23=g, nu12=0.25, density=1600, thickness=0.002, angle_deg=a)
        for a in angles
    ])


def _problem(kind, material, axes):
    xy = [[0, 0], [2, 0], [0, 1]] if kind == "MITC3" else [[0, 0], [2, 0], [2, 1], [0, 1]]
    nodes = np.c_[xy, np.zeros(len(xy))] @ axes.T
    dofs = DofManager.from_node_requirements({i: set(DOF_ORDER) for i in range(len(xy))})
    element = SimpleNamespace(type=kind, nodes=tuple(range(len(xy))), material="skin")
    return SimpleNamespace(nodes=nodes, materials={"skin": material}, elements=[element]), dofs


def _oracle(strain, angle, ply):
    # Engineering shear in the strain vector, tensor shear in stress.
    c, s = np.cos(np.deg2rad(angle)), np.sin(np.deg2rad(angle))
    x, y, shear = strain
    local = np.array([c*c*x + s*s*y + c*s*shear, s*s*x + c*c*y - s*c*shear,
                      2*c*s*(y-x) + (c*c-s*s)*shear])
    e1, e2, nu, g = (ply[k] for k in ("E1", "E2", "nu12", "G12"))
    compliance = np.array([[1/e1, -nu/e1, 0], [-nu/e1, 1/e2, 0], [0, 0, 1/g]])
    a, b, t = np.linalg.solve(compliance, local)
    global_stress = [c*c*a+s*s*b-2*c*s*t, s*s*a+c*c*b+2*c*s*t, c*s*(a-b)+(c*c-s*s)*t]
    return local, np.array([a, b, t]), np.array(global_stress)


def _verify(encoded, expected):
    value = np.asarray(encoded["real"]) + 1j * np.asarray(encoded["imag"])
    norm = float(np.max(np.abs(expected)))
    np.testing.assert_allclose(value, expected, rtol=1e-12, atol=1e-12 * norm)
    np.testing.assert_allclose(encoded["amplitude"], np.abs(expected), rtol=1e-12, atol=1e-12 * norm)
    # Phases wrap at 180 degrees and are undefined at a zero component.
    active = np.abs(expected) > 1e-10 * norm
    phase = np.deg2rad(encoded["phase_degrees"])[active]
    np.testing.assert_allclose(np.exp(1j*phase), np.exp(1j*np.angle(expected[active])), rtol=1e-11, atol=1e-12)


@pytest.mark.parametrize("kind", ["MITC3", "MITC4"])
@pytest.mark.parametrize("angle", [0.0, 45.0, 90.0, -31.0])
@pytest.mark.parametrize("case", ["explicit", "reference", "isotropic", "tilted-stack", "shear"])
def test_resolved_axes(monkeypatch, kind, angle, case):
    tilted = case == "tilted-stack"
    axes = ROT if tilted else np.eye(3)
    plies = [17.0, -36.0] if tilted else [angle if case == "explicit" else 0.0]
    material = _material(plies, isotropic=case == "isotropic")
    if case != "explicit":
        a = np.deg2rad(angle)
        material["reference_direction"] = (axes @ [np.cos(a), np.sin(a), 0.2]).tolist()
    e = MIXED if tilted else MEMBRANE
    if case == "shear":
        e = np.array([0.0, 0.0, 0.001 - 0.0007j])
    k = BEND if tilted else np.zeros(3)
    model, dofs = _problem(kind, material, axes)
    # No FE matrices. Supply the same prescribed generalized strains to
    # every recovery point, independently of the displacement carrier.
    monkeypatch.setattr(post, "_generalized_strains", lambda *args: (e, k))
    processor = post.HarmonicShellStressPostProcessor()
    carrier = np.zeros(dofs.ndof, dtype=complex)
    result = processor.frequency_results(model, dofs, np.array([100.0]), [carrier])[0]
    row = result["element_results"][0]
    assert len(row["ply_results"]) == 3 * len(plies)
    print("S11 bottom", row["shell_faces"][0]["stress"]["amplitude"][0])
    faces = []
    for ip, point in enumerate(row["ply_results"]):
        layer, loc = divmod(ip, 3)
        z = (-len(plies) + 2 * layer + loc) * 0.001
        assert point["z"] == pytest.approx(z, abs=1e-15)
        assert point["location"] == ("lower", "middle", "upper")[loc]
        assert point["ply_index"] == layer
        orientation = angle if case == "explicit" else angle + plies[layer]
        em, sm, se = _oracle(e + z * k, orientation, material["plies"][layer])
        _verify(point["stress_element"], se)
        _verify(point["stress_material"], sm)
        _verify(point["strain_material"], em)
        _verify(point["strain_element"], e + z * k)
        if ip in (0, len(plies) * 3 - 1):
            faces.append(se)
    for i, face in enumerate(("bottom", "top")):
        _verify(row["shell_faces"][i]["stress"], faces[i])
        value = processor.averaged_nodal_stress(model, dofs, carrier, 0, face=face)
        np.testing.assert_allclose(value, faces[i], rtol=1e-12, atol=1e-12 * np.max(abs(faces[i])))
    assert result["peak_component"]["amplitude"] == pytest.approx(np.max(np.abs(faces)), rel=1e-12)


@pytest.mark.parametrize("kind", ["MITC3", "MITC4"])
@pytest.mark.parametrize("phase", [0.0, 0.9, 2.4])
def test_probe_reconstruction(monkeypatch, kind, phase):
    material = _material([13.0])
    material["reference_direction"] = [0.0, 1.0, 0.0]
    model, dofs = _problem(kind, material, np.eye(3))
    exp = np.exp(1j * phase)
    monkeypatch.setattr(post, "_generalized_strains", lambda *args: ((MIXED * exp).real, (BEND * exp).real))
    v = np.zeros(dofs.ndof)
    empty = csr_matrix((v.size, v.size))
    row = history_row(
        0, 0, 0, v, v, v, empty, empty, empty, 0, 1, [], model=model, dofs=dofs,
        shell_stress_probes=[("s11", 0, "top", 0)], shell_stress_post=post.HarmonicShellStressPostProcessor(),
    )
    target = _oracle(MIXED + 0.001 * BEND, 103, material["plies"][0])[2][0]
    assert row["shell_stress_probes"]["s11"] == pytest.approx((target * exp).real, rel=1e-12, abs=1e-7)


def test_orientation_guards(monkeypatch):
    material = _material([0.0])
    material["reference_direction"] = [0.0, 0.0, 1.0]
    model, dofs = _problem("MITC4", material, np.eye(3))
    processor = post.HarmonicShellStressPostProcessor()
    v = np.zeros(dofs.ndof)
    monkeypatch.setattr(post, "_generalized_strains", lambda *args: (MEMBRANE, np.zeros(3)))
    with pytest.raises(ValueError, match="parallel"):
        processor.averaged_nodal_stress(model, dofs, v, 0)
    material["reference_direction"] = [1.0, 0.0, 0.0]
    model.elements.append(SimpleNamespace(type="MITC4", nodes=(1, 2, 3, 0), material="skin"))
    with pytest.raises(ValueError, match="aligned"):
        processor.averaged_nodal_stress(model, dofs, v, 0)
