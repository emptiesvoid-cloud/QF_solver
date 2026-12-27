"""Small, independent development witnesses for the 0.3.0 external audit."""
from __future__ import annotations

from types import SimpleNamespace
import sys
import warnings
import time

import numpy as np
import pytest
from scipy.linalg import eigh
from scipy.sparse import csr_matrix, diags
from scipy.sparse.linalg import spsolve
from scipy.spatial.transform import Rotation

from solveur.core.analyses.modal_residual_validation import validate_modal_eigenpairs
try:
    from solveur.core.analyses.modal_sparse_validation import validate_modal_for_analysis
except ModuleNotFoundError:
    validate_modal_for_analysis = validate_modal_eigenpairs
from solveur.core.assembly.rotating_disk_gyro import RotatingDiskGyroAssembler
from solveur.core.errors import NumericalConvergenceError
from solveur.core.solvers.linear import LinearSystemSolver
from solveur.elements.beam.beam2 import Beam2Element
from solveur.elements.discrete import RotatingDisk
from solveur.elements.solid.hex8 import Hex8Element
from solveur.elements.solid.hex8_eas_experimental import Hex8EASExperimentalElement
from solveur.elements.solid.hex20 import Hex20Element
from solveur.elements.shell.mitc4.element import MITC4Element
from solveur.materials.beam import BeamSectionMaterial
from solveur.materials.solid import NonlinearSolidMaterial, SolidMaterial
from solveur.post.stress import StressPostProcessor


def section(kind="thin"):
    if kind == "circle":
        r = 0.03
        a, iy, iz = np.pi*r*r, np.pi*r**4/4, np.pi*r**4/4
        j = iy + iz
    else:
        b, h = (0.06, 0.06) if kind == "square" else (0.06, 0.002)
        a, iy, iz = b*h, b*h**3/12, h*b**3/12
        j = b*h**3*(1/3 - 0.21*(h/b)*(1-(h/b)**4/12))
    return BeamSectionMaterial(E=210e9, G=80e9, A=a, Iy=iy, Iz=iz, J=j, density=7800)


def beam_operators(material, n, length=2.0):
    element = Beam2Element(material)
    k = np.zeros((6*(n+1), 6*(n+1)))
    m = np.zeros_like(k)
    for i in range(n):
        coords = np.array([[length*i/n, 0., 0.], [length*(i+1)/n, 0., 0.]])
        ids = np.arange(6*i, 6*i+12)
        k[np.ix_(ids, ids)] += element.stiffness(coords)
        m[np.ix_(ids, ids)] += element.mass(coords)
    return k, m


def first_frequency(k, m, ids):
    v = eigh(k[np.ix_(ids, ids)], m[np.ix_(ids, ids)], eigvals_only=True,
             subset_by_index=(0, 0))[0]
    return np.sqrt(v)/(2*np.pi)


def test_beam_torsion():
    length = 2.
    all_errors = []
    for shape in ("circle", "square", "thin"):
        mat = section(shape)
        reference = np.sqrt(mat.G*mat.J/(mat.density*(mat.Iy+mat.Iz)))/(4*length)
        errors = []
        for n in (1, 4, 16):
            k, m = beam_operators(mat, n, length)
            ids = np.arange(1, n+1)*6 + 3
            f = first_frequency(k, m, ids)
            errors.append(abs(f/reference-1))
            print(f"{shape} n={n} f={f:.9g} reference={reference:.9g} rel={errors[-1]:.9g}")
        all_errors.append(errors)
    for errors in all_errors:
        assert errors[-1] < 5e-4
        assert errors[-1] < errors[1] < errors[0]


def test_beam_axial_bending():
    mat, n, length = section("circle"), 16, 2.
    k, m = beam_operators(mat, n, length)
    axial = first_frequency(k, m, np.arange(1, n+1)*6)
    bend = first_frequency(k, m, np.ravel(np.column_stack((np.arange(1, n+1)*6+1,
                                                          np.arange(1, n+1)*6+5))))
    axial_ref = np.sqrt(mat.E/mat.density)/(4*length)
    bend_ref = 1.875104068711961**2/(2*np.pi*length**2)*np.sqrt(mat.E*mat.Iz/(mat.density*mat.A))
    print(f"axial={axial:.9g} ref={axial_ref:.9g}; bending={bend:.9g} slender_ref={bend_ref:.9g}")
    assert abs(axial/axial_ref-1) < 0.002
    assert abs(bend/bend_ref-1) < 0.005


def shear_case(axis):
    mat = section("thin")
    mat = BeamSectionMaterial(E=mat.E, G=mat.G, A=mat.A, Iy=mat.Iy, Iz=mat.Iz, J=mat.J,
                              density=mat.density, kappa_y=0.72, kappa_z=0.91)
    coords = np.array([[0., 0., 0.], [2., 0., 0.]])
    element = Beam2Element(mat)
    k = element.local_stiffness(coords)
    load = np.zeros(6)
    load[axis] = 100.
    u = np.r_[np.zeros(6), np.linalg.solve(k[6:, 6:], load)]
    response = element.response(coords, u)
    return mat, coords, element, u, response, load


def test_beam_shear():
    for axis in (1, 2):
        mat, _, _, _, response, load = shear_case(axis)
        gamma = response["generalized_strain"][axis]
        kappa = mat.kappa_y if axis == 1 else mat.kappa_z
        expected = load[axis]/(kappa*mat.G*mat.A)
        end_force = response["local_end_forces"]
        print(f"axis={axis} gamma={gamma:.9g} expected={expected:.9g}")
        assert gamma == pytest.approx(expected, rel=2e-7)
        assert end_force["node_2"][axis] == pytest.approx(load[axis], rel=2e-7)
        assert end_force["node_1"][axis] == pytest.approx(-load[axis], rel=2e-7)


def test_beam_export():
    for axis in (1, 2):
        mat, coords, _, u, response, load = shear_case(axis)
        exported = StressPostProcessor._beam2_result(0, "BEAM2", (0, 1), mat, coords, u)
        assert exported["location"] == "element_local"
        assert exported["generalized_strain"] == response["generalized_strain"]
        assert exported["effective_shear_strain_local_yz"] == response["effective_shear_strain_local_yz"]
        assert exported["elastic_shear_force_local_yz"] == response["elastic_shear_force_local_yz"]
        assert exported["local_end_forces"]["node_2"][axis] == pytest.approx(load[axis], rel=2e-7)


def strain_tensor(e):
    return np.array([[e[0], e[3]/2, e[5]/2], [e[3]/2, e[1], e[4]/2], [e[5]/2, e[4]/2, e[2]]])


def strain_voigt(e):
    return np.array([e[0, 0], e[1, 1], e[2, 2], 2*e[0, 1], 2*e[1, 2], 2*e[0, 2]])


def stress_tensor(s):
    return np.array([[s[0], s[3], s[5]], [s[3], s[1], s[4]], [s[5], s[4], s[2]]])


def test_material_objectivity():
    mat = NonlinearSolidMaterial(210e9, 0.29, hardening=5e14)
    rotation = Rotation.from_rotvec([0.37, -0.81, 0.29]).as_matrix()
    states = (np.array([.012, 0, 0, 0, 0, 0]), np.array([0, 0, 0, .018, 0, 0]),
              np.array([.012, -.004, .007, .01, -.008, .003]))
    for e in states:
        rotated = strain_voigt(rotation @ strain_tensor(e) @ rotation.T)
        s, _ = mat.stress_tangent(e)
        sr, _ = mat.stress_tangent(rotated)
        expected = rotation @ stress_tensor(s) @ rotation.T
        error = np.linalg.norm(stress_tensor(sr)-expected)/np.linalg.norm(expected)
        energy = .5*e @ mat.elasticity_matrix @ e + mat.hardening/4*np.sum(strain_tensor(e)**2)**2
        energy_rot = .5*rotated @ mat.elasticity_matrix @ rotated + mat.hardening/4*np.sum(strain_tensor(rotated)**2)**2
        print(f"state={e.tolist()} stress_rotation_relative_error={error:.9g}")
        assert error < 1e-12
        assert energy_rot == pytest.approx(energy, rel=1e-12)


def test_material_tangent():
    mat = NonlinearSolidMaterial(210e9, 0.29, hardening=5e14)
    e = np.array([.012, -.004, .007, .01, -.008, .003])
    direction = np.array([.3, -.7, .2, .5, -.4, .9])
    h = 1e-7
    stress, tangent = mat.stress_tangent(e)
    fd = (mat.stress_tangent(e+h*direction)[0]-mat.stress_tangent(e-h*direction)[0])/(2*h)
    error = np.linalg.norm(fd-tangent@direction)/np.linalg.norm(fd)
    print(f"tangent_directional_relative_error={error:.9g}")
    assert error < 1e-8
    assert np.allclose(tangent, tangent.T, rtol=1e-13)
    assert np.isfinite(stress).all()


def test_material_linear():
    e = np.array([.01, -.003, .004, .002, -.005, .006])
    linear = SolidMaterial(210e9, .29)
    nonlinear = NonlinearSolidMaterial(210e9, .29, hardening=0.)
    for a, b in zip(linear.stress_tangent(e), nonlinear.stress_tangent(e)):
        np.testing.assert_array_equal(a, b)


def test_modal_boundary():
    for n in (127, 128, 129, 160):
        k, m = diags(np.arange(1., n+1), format="csr"), diags(np.ones(n), format="csr")
        phi = np.zeros((n, 1))
        phi[0, 0] = 1.
        result = validate_modal_for_analysis(k, m, np.array([1.]), phi, 1e-8)
        print(f"n={n} status={result.status} reason={result.reason}")
        assert result.status == "PASS_CERTIFIED"


def test_modal_model():
    from solveur.core.model import FiniteElementModel
    from solveur.core.analyses.modal import ModalAnalysisSolver
    nodes = [[float(i), float(j), 0.] for i in range(13) for j in (0, 1)]
    cells = [{"type": "MITC4", "nodes": [2*i, 2*i+2, 2*i+3, 2*i+1], "material": "skin"}
             for i in range(12)]
    model = FiniteElementModel.from_raw(
        nodes=nodes, elements=cells,
        materials={"skin": {"type": "shell_isotropic", "E": 70e9, "nu": .3, "t": .05, "density": 2700.}},
        fixed_dofs=[{"node": i, "dofs": ["UX", "UY", "UZ", "RX", "RY", "RZ"]} for i in (0, 1)],
        analysis={"type": "modal", "method": "eigsh", "parameters": {"modes": 3}},
    )
    result = ModalAnalysisSolver().solve(model)
    print(f"modal_global_dofs={result.dofs.ndof} frequencies={result.frequencies_hz.tolist()} "
          f"status={result.status} validation={result.solver.get('modal_validation_status')}")
    assert result.dofs.ndof - 12 > 128
    assert result.status == "PASS"
    assert result.solver["spectral_completeness"] == "NOT_VERIFIED"


def test_modal_bad_pairs():
    n = 129
    k, m = diags(np.arange(1., n+1), format="csr"), diags(np.ones(n), format="csr")
    phi = np.zeros((n, 1))
    phi[0, 0] = 1.
    result = validate_modal_for_analysis(k, m, np.array([2.]), phi, 1e-8)
    assert result.status == "FAIL"
    invalid = validate_modal_for_analysis(k, m, np.array([1.]), np.full((n, 1), np.nan), 1e-8)
    assert invalid.status == "INCONCLUSIVE"


def test_modal_mass_and_spectrum():
    n = 127
    k, m = diags(np.arange(1., n+1), format="csr"), diags(np.ones(n), format="csr")
    phi = np.zeros((n, 2))
    phi[1, :] = 1.
    result = validate_modal_for_analysis(k, m, np.array([2., 2.]), phi, 1e-8)
    print(f"duplicate exact eigenpairs residual_status={result.status}")
    # Repeated copies cannot establish two independent lowest modes.
    assert result.status != "PASS_CERTIFIED"
    repeated = diags([1., 1.] + list(np.arange(3., n+1)), format="csr")
    vectors = np.eye(n, 2)
    result = validate_modal_for_analysis(repeated, m, np.array([1., 1.]), vectors, 1e-8)
    assert result.status == "PASS_CERTIFIED"
    assert result.to_dict()["spectral_completeness"] == "NOT_VERIFIED"
    nonsymmetric = k.tolil()
    nonsymmetric[0, 1] = 1.
    result = validate_modal_for_analysis(nonsymmetric.tocsr(), m, np.array([1.]), vectors[:, :1], 1e-8)
    assert result.status == "FAIL" and result.reason == "nonsymmetric_stiffness"
    indefinite = m.tolil()
    indefinite[1, 1] = -1.
    result = validate_modal_for_analysis(k, indefinite.tocsr(), np.array([1.]), vectors[:, :1], 1e-8)
    assert result.status == "FAIL" and result.reason == "nonpositive_mass_diagonal"


def test_residual_roundoff():
    a = csr_matrix([[1e12, 1., -1e12], [0., 1., 0.], [0., 0., 1.]])
    x = np.ones(3)
    b = np.ones(3)
    info = LinearSystemSolver._validated_residual_metrics(a, b, x, "direct", {"residual_failure_tolerance": 1e-8})
    print(f"represented_system_residual={info}")
    assert info[1] <= 1e-8
    bad = csr_matrix([[1e16, 1., -1e16], [0., 1., 0.], [0., 0., 1.]])
    with pytest.raises(NumericalConvergenceError):
        LinearSystemSolver._validated_residual_metrics(bad, np.array([0., 1., 1.]), x, "direct",
                                                        {"residual_failure_tolerance": 1e-8})


def test_residual_free_dofs():
    element = Hex20Element(SolidMaterial(2.1e11, .3))
    corners = np.asarray(Hex20Element.node_signs, dtype=float)
    edges = [0.5*(corners[a]+corners[b]) for a, b in ((0,1),(0,3),(0,4),(1,2),(1,5),(2,3),(2,6),(3,7),(4,5),(4,7),(5,6),(6,7))]
    xyz = np.vstack((corners, edges))*np.array([25., .5, .5])
    k = element.stiffness(xyz)
    fixed = np.repeat(np.isclose(xyz[:, 0], -25.), 3)
    free = np.flatnonzero(~fixed)
    force = np.zeros(60)
    tip_y = np.flatnonzero(np.isclose(xyz[:, 0], 25.))*3+1
    force[tip_y] = 1./len(tip_y)
    u = np.zeros(60)
    reduced = csr_matrix(k[np.ix_(free, free)])
    u[free] = spsolve(reduced, force[free])
    raw = np.linalg.norm((k@u-force)[free])/np.linalg.norm(force[free])
    print(f"HEX20 dofs={len(free)} initial_relative={raw:.9g} condition={np.linalg.cond(reduced.toarray()):.9g}")
    solution, info = LinearSystemSolver().solve(
        reduced, force[free], method="direct",
        parameters={"residual_failure_tolerance": 1e-8, "_exact_direct_refinement": True},
    )
    u[free] = solution
    reaction = np.zeros(60)
    reaction[fixed] = (k@u-force)[fixed]
    balance = (force+reaction).reshape(-1, 3).sum(axis=0)
    moment = np.cross(xyz, (force+reaction).reshape(-1, 3)).sum(axis=0)
    print(f"final_relative={info.relative_residual_norm:.9g} refinement={info.direct_refinement_iterations} "
          f"force_balance={np.linalg.norm(balance):.9g} moment_balance={np.linalg.norm(moment):.9g}")
    assert info.relative_residual_norm <= 1e-8
    assert np.linalg.norm(balance) < 1e-6
    assert np.linalg.norm(moment) < 1e-5


def hex_mesh(n, length=8., height=1., width=1.):
    nodes = []
    for i in range(n+1):
        for y, z in ((-height/2, -width/2), (height/2, -width/2),
                     (height/2, width/2), (-height/2, width/2)):
            nodes.append([length*i/n, y, z])
    elements = []
    for i in range(n):
        a, b = 4*i, 4*(i+1)
        elements.append([a, b, b+1, a+1, a+3, b+3, b+2, a+2])
    return np.array(nodes), elements


def test_hex8_eas_bending():
    mat = SolidMaterial(1e7, .3)
    eas, standard = Hex8EASExperimentalElement(mat), Hex8Element(mat)
    reference = 8.**3/(3*mat.E*(1./12)) + 8./((5/6)*(mat.E/(2*(1+mat.nu))))
    for nx, ny in ((2, 1), (4, 1), (8, 1), (2, 2), (4, 2), (2, 4)):
        nodes = np.array([[8.*i/nx, j/ny-.5, k-.5]
                          for i in range(nx+1) for j in range(ny+1) for k in (0, 1)])
        def node(i, j, k):
            return 2*(i*(ny+1)+j)+k
        cells = [[node(i,j,0), node(i+1,j,0), node(i+1,j+1,0), node(i,j+1,0),
                  node(i,j,1), node(i+1,j,1), node(i+1,j+1,1), node(i,j+1,1)]
                 for i in range(nx) for j in range(ny)]
        for label, element in (("EAS", eas), ("HEX8", standard)):
            k = np.zeros((nodes.size, nodes.size))
            for cell in cells:
                ids = np.array([[3*i+d for d in range(3)] for i in cell]).ravel()
                k[np.ix_(ids, ids)] += element.stiffness(nodes[cell])
            f = np.zeros(nodes.size)
            tip = np.flatnonzero(nodes[:, 0] == 8.)
            f[tip*3+1] = 1./len(tip)
            fixed = 3*2*(ny+1)
            u = np.zeros_like(f)
            u[fixed:] = np.linalg.solve(k[fixed:, fixed:], f[fixed:])
            displacement = np.mean(u.reshape(-1, 3)[tip, 1])
            print(f"{label} nx={nx} ny={ny} tip={displacement:.9g} "
                  f"beam_reference={reference:.9g} ratio={displacement/reference:.9g}")
            assert np.isfinite(displacement) and displacement > 0
            assert np.linalg.norm(k[fixed:, fixed:]@u[fixed:]-f[fixed:]) < 1e-6
    # Pure bending energy of an independently prescribed displacement field.
    for aspect in (1., 4., 8.):
        xyz = Hex8Element.node_signs*np.array([aspect/2, .5, .5])
        x, y, z = xyz.T
        curvature = .001
        u = np.column_stack((-curvature*x*y,
                             .5*curvature*(x*x+mat.nu*(y*y-z*z)),
                             mat.nu*curvature*y*z)).ravel()
        reference_energy = .5*mat.E*curvature**2*aspect/12
        for label, element in (("EAS", eas), ("HEX8", standard)):
            energy = .5*u @ element.stiffness(xyz) @ u
            print(f"{label} aspect={aspect:g} pure_bending_energy_ratio={energy/reference_energy:.9g}")
            assert energy > 0


def test_mitc4_warp_guard():
    from solveur.elements.shell.mitc4.material import ShellMaterial
    material = ShellMaterial(E=70e9, nu=.3, t=.01, density=2700.)
    element = MITC4Element(material)
    flat = np.array([[0., 0., 0.], [1., 0., 0.], [1., 1., 0.], [0., 1., 0.]])
    element.stiffness(flat)
    warped = flat.copy()
    warped[2, 2] = .1
    omega = np.array([.3, -.4, .7])
    rigid = np.column_stack((np.cross(omega, warped), np.tile(omega, (4, 1)))).ravel()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        stiffness = element.stiffness(warped)
    print(f"warped_rigid_energy={rigid@stiffness@rigid:.9g}")
    assert any("Warped MITC4" in str(w.message) for w in caught)


def test_rotor_gyro_scope():
    disk = RotatingDisk(node=0, mass=2., diametral_inertia=.1, polar_inertia=.2,
                        axis_global=(1., 0., 0.))
    class Dofs:
        ndof = 6
        def node_indices(self, node, names):
            return np.array([3, 4, 5])
    assembler = RotatingDiskGyroAssembler()
    no_disk = assembler.assemble(SimpleNamespace(concentrated_masses=[]), Dofs()).toarray()
    g = assembler.assemble(SimpleNamespace(concentrated_masses=[disk]), Dofs()).toarray()
    np.testing.assert_array_equal(no_disk, np.zeros((6, 6)))
    np.testing.assert_allclose(g+g.T, 0., atol=1e-15)
    assert np.linalg.norm(g) > 0
    from solveur.core.model import FiniteElementModel
    from solveur.core.analyses.rotating_modal import RotatingModalSolver
    mat = section("circle")
    model = FiniteElementModel.from_raw(
        nodes=[[0., 0., 0.], [2., 0., 0.]],
        elements=[{"type": "BEAM2", "nodes": [0, 1], "material": "shaft"}],
        materials={"shaft": {"type": "beam_isotropic", "E": mat.E, "G": mat.G,
                             "A": mat.A, "Iy": mat.Iy, "Iz": mat.Iz, "J": mat.J, "density": mat.density}},
        fixed_dofs=[{"node": 0, "dofs": ["UX", "UY", "UZ", "RX", "RY", "RZ"]}],
        concentrated_masses=[{"type": "rotating_disk", "node": 1, "mass": 1.,
                              "diametral_inertia": .01, "polar_inertia": .02, "axis_global": [1., 0., 0.]}],
        analysis={"type": "rotating_modal", "method": "dense_qep", "parameters": {
            "rotation": {"axis_global": [1., 0., 0.], "speed_rad_s": 1000.,
                         "frame_convention": "global_fixed_right_hand_rule"}, "modes": 4}},
    )
    result = RotatingModalSolver().solve(model)
    print(f"disk_unit_spin_gyro_norm={np.linalg.norm(g):.9g}; "
          f"frequencies={result.frequencies_hz[list(result.selected_mode_indices)].tolist()}")
    assert result.diagnostics["gyroscopic_scope"]["shaft"] == "OMITTED"
    # Proposed distributed shaft term, evaluated as a separate mechanical
    # illustration and never inserted into the production rotor solution.
    xyz = np.array([[0., 0., 0.], [2., 0., 0.]])
    beam = Beam2Element(mat)
    k, m = beam.local_stiffness(xyz), beam.local_mass(xyz)
    cross = np.array([[0., 0., 0.], [0., 0., -1.], [0., 1., 0.]])
    shaft_g = np.zeros((12, 12))
    r = [3, 4, 5, 9, 10, 11]
    shaft_g[np.ix_(r, r)] = -mat.density*(mat.Iy+mat.Iz)*2./6*np.kron([[2., 1.], [1., 2.]], cross)
    np.testing.assert_allclose(shaft_g + shaft_g.T, 0., atol=1e-14)
    ids = [7, 8, 10, 11]
    k, m, shaft_g = (a[np.ix_(ids, ids)] for a in (k, m, shaft_g))
    from scipy.linalg import eig
    def frequencies(speed):
        z, eye = np.zeros_like(k), np.eye(len(k))
        roots = eig(np.block([[z, eye], [-k, -speed*shaft_g]]),
                    np.block([[eye, z], [z, m]]), right=False)
        return np.sort(roots.imag[roots.imag > 0])/(2*np.pi)
    print(f"illustrative_shaft_only_f0={frequencies(0.).tolist()} "
          f"f1000={frequencies(1000.).tolist()}")
    assert np.max(np.abs(frequencies(1000.)-frequencies(0.))) > 0


def test_hex8_geometry():
    element = Hex8Element(SolidMaterial(1e7, .3, density=1.))
    xyz = (Hex8Element.node_signs+1)/2
    xyz[6] += np.array([.1, .05, .15])
    data = element.integration_data(xyz)
    assert len({round(d[3], 12) for d in data}) > 1
    reference, mass = np.zeros((24, 24)), np.zeros((24, 24))
    displacement = np.arange(24, dtype=float)*1e-5
    nonlinear = Hex8Element(NonlinearSolidMaterial(1e7, .3, hardening=1e12, density=1.))
    internal, tangent = np.zeros(24), np.zeros((24, 24))
    for (point, weight, b_cached, det_cached) in data:
        b, det = element.b_matrix(xyz, point)
        np.testing.assert_array_equal(b_cached, b)
        assert det_cached == det
        reference += weight*det*(b.T @ element.material.elasticity_matrix @ b)
        shape = element.shape_functions(point)
        mass += element.material.density*weight*det*np.kron(np.outer(shape, shape), np.eye(3))
        stress, constitutive = nonlinear.material.stress_tangent(b@displacement)
        internal += weight*det*(b.T@stress)
        tangent += weight*det*(b.T@constitutive@b)
    np.testing.assert_array_equal(element.stiffness(xyz), .5*(reference+reference.T))
    np.testing.assert_array_equal(element.mass(xyz), .5*(mass+mass.T))
    actual_internal, actual_tangent = nonlinear.internal_force_and_tangent(xyz, displacement)
    np.testing.assert_array_equal(actual_internal, internal)
    np.testing.assert_array_equal(actual_tangent, .5*(tangent+tangent.T))
    changed = xyz.copy()
    changed[:, 0] *= -1
    with pytest.raises(ValueError, match="Jacobian"):
        element.stiffness(changed)
    np.testing.assert_allclose(element.stiffness(xyz), reference, rtol=1e-13, atol=1e-8)


def test_hex8_benchmark():
    # Disable the call profiler for timed measurements, preserving it afterwards.
    profile = sys.getprofile()
    sys.setprofile(None)
    try:
        mat = SolidMaterial(1e7, .3, density=1.)
        element = Hex8Element(mat)
        xyz, cells = hex_mesh(8)
        def run():
            return [element.stiffness(xyz[c]) for c in cells]
        run()
        times = []
        for _ in range(7):
            start = time.perf_counter()
            matrices = run()
            times.append(time.perf_counter()-start)
        assert all(np.isfinite(k).all() for k in matrices)
        print(f"8 elements, 1 warmup, 7 repeats, seconds={times}, median={np.median(times):.9g}")
    finally:
        sys.setprofile(profile)


def test_hex20_model():
    from solveur.core.model import FiniteElementModel
    from solveur.core.solvers.static import LinearStaticSolver
    corners = np.asarray(Hex20Element.node_signs, dtype=float)
    edges = [0.5*(corners[a]+corners[b]) for a, b in ((0,1),(0,3),(0,4),(1,2),(1,5),(2,3),(2,6),(3,7),(4,5),(4,7),(5,6),(6,7))]
    xyz = np.vstack((corners, edges))*np.array([25., .5, .5])
    fixed = np.flatnonzero(np.isclose(xyz[:, 0], -25.)).tolist()
    tip = np.flatnonzero(np.isclose(xyz[:, 0], 25.)).tolist()
    model = FiniteElementModel.from_raw(
        nodes=xyz.tolist(), elements=[{"type": "HEX20", "nodes": list(range(20)), "material": "solid"}],
        materials={"solid": {"type": "isotropic_3d", "E": 2.1e11, "nu": .3}},
        fixed_dofs=[{"node": i, "dofs": ["UX", "UY", "UZ"]} for i in fixed],
        loads=[{"node": i, "dof": "UY", "value": 1./len(tip)} for i in tip],
        analysis={"type": "linear_static", "method": "direct", "parameters": {"residual_failure_tolerance": 1e-8}},
    )
    result = LinearStaticSolver().solve(model, detail_level="summary")
    print(f"HEX20 status={result.status} relative={result.solver['relative_residual_norm']:.9g} quadrature={result.solver['hex20_quadrature_refinement']}")
    assert result.status == "PASS"
    assert result.solver["relative_residual_norm"] <= 1e-8
    correction = result.solver["hex20_quadrature_refinement"]
    assert correction["free_residual_after"] <= correction["free_residual_before"]


def test_modal_rigid_guard(monkeypatch):
    from solveur.core.model import FiniteElementModel
    from solveur.core.analyses.modal import ModalAnalysisSolver
    from solveur.core.errors import ModalResidualValidationError
    model = FiniteElementModel.from_raw(
        nodes=[[0., 0., 0.], [2., 0., 0.]],
        elements=[{"type": "BEAM2", "nodes": [0, 1], "material": "beam"}],
        materials={"beam": {"type": "beam_isotropic", "E": 2.1e11, "nu": .3, "A": .01,
                            "Iy": 2e-6, "Iz": 3e-6, "J": 1e-6, "density": 7800.}},
        fixed_dofs=[{"node": 0, "dofs": ["UX", "UY", "UZ", "RX", "RY", "RZ"]}],
        analysis={"type": "modal", "method": "eigh", "parameters": {"modes": 3}},
    )
    original = ModalAnalysisSolver._solve_eigenproblem
    def with_unclassified_rigid(*args, **kwargs):
        values, vectors, method = original(*args, **kwargs)
        values[0] = 0.
        return values, vectors, method
    monkeypatch.setattr(ModalAnalysisSolver, "_solve_eigenproblem", staticmethod(with_unclassified_rigid))
    with pytest.raises(ModalResidualValidationError, match="unclassified_nonpositive_or_rigid_modes"):
        ModalAnalysisSolver().solve(model)
