"""Targeted QF-AUDIT-005 tests. Element tests require the G0.1 FEM mandate."""
from fractions import Fraction
from math import pi, sqrt

import numpy as np
import pytest

from solveur.elements.shell.mitc3 import Mitc3ShellElement
from solveur.elements.shell.mitc3_condensation import condensation_transform
from solveur.elements.shell.mitc4.element import MITC4Element
from solveur.materials import ClassicalLaminate, LaminaPly, LaminateShellMaterial, OrthotropicLamina


def material(densities=(1000.0, 3000.0), heights=(0.01, 0.01)):
    return LaminateShellMaterial(ClassicalLaminate(tuple(
        LaminaPly(OrthotropicLamina(70e9, 70e9, 0.25, 28e9, density=rho,
                                    G13=28e9, G23=28e9), h, 0.0)
        for rho, h in zip(densities, heights)
    )))


def independent_moments(densities, heights):
    h = [Fraction(str(x)) for x in heights]
    rho = [Fraction(str(x)) for x in densities]
    z = -sum(h) / 2
    moments = [Fraction(0)] * 3
    for thickness, density in zip(h, rho):
        end = z + thickness
        for power in range(3):
            moments[power] += density * (end**(power+1)-z**(power+1))/(power+1)
        z = end
    return tuple(map(float, moments))


@pytest.mark.parametrize("densities,heights", [
    ((2000., 2000.), (.01, .01)),
    ((1000., 3000.), (.01, .01)),
    ((3000., 1000.), (.01, .01)),
    ((1000., 3000., 1000.), (.003, .007, .003)),
    ((1000., 3000.), (.006, .014)),
    ((3000., 1000.), (.014, .006)),
])
def test_material_moments_and_positivity(densities, heights):
    m = material(densities, heights)
    expected = independent_moments(densities, heights)
    actual = (m.surface_density, m.first_moment_density, m.rotary_density)
    np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-14)
    assert actual[0]*actual[2]-actual[1]**2 > 0


def test_material_elastic_symmetry_does_not_imply_mass_symmetry():
    m = material()
    assert m.laminate.is_symmetric()
    assert m.first_moment_density == pytest.approx(.1)
    reverse = material((3000., 1000.))
    assert reverse.first_moment_density == pytest.approx(-.1)
    np.testing.assert_allclose(m.coupling_matrix, reverse.coupling_matrix, atol=1e-12)


def test_material_rigid_reference_direction_preserves_moments():
    m = material()
    oriented = LaminateShellMaterial(m.laminate, reference_direction=np.array([1., 1., 0.]))
    rotated = oriented.oriented_for_frame(np.eye(3))
    assert rotated.first_moment_density == pytest.approx(m.first_moment_density)
    assert rotated.rotary_density == pytest.approx(m.rotary_density)

def test_exact_zero_for_split_and_mirrored_mass():
    uniform = material((1550.,)*4, (.001, .002, .004, .008))
    mirror = material((1000., 3000., 4000., 3000., 1000.),
                      (.001, .003, .007, .003, .001))
    assert uniform.first_moment_density == 0.0
    assert mirror.first_moment_density == 0.0


def test_small_real_asymmetry_is_not_discarded():
    m = material((2000., 2000.0000001), (.01, .01))
    assert m.first_moment_density > 0.0


QUAD = np.array([[0., 0.], [.2, 0.], [.2, .1], [0., .1]])
TRI = np.array([[0., 0.], [.2, 0.], [0., .1]])


@pytest.mark.parametrize("densities,i1", [((1000., 3000.), .1),
                                            ((3000., 1000.), -.1),
                                            ((2000., 2000.), 0.)])
def test_mitc4_rectangle_cross_mass_and_inertial_load(densities, i1):
    m = MITC4Element(material(densities))
    mass = m.mass_local(QUAD)
    # Exact Q1 shape products on a rectangle, corner order 1,2,3,4.
    pattern = np.array([[4,2,1,2],[2,4,2,1],[1,2,4,2],[2,1,2,4]]) * (.02/36)
    ux, uy, rx, ry = (np.arange(i,24,6) for i in (0,1,3,4))
    np.testing.assert_allclose(mass[np.ix_(ux,ry)], i1*pattern, rtol=1e-10, atol=1e-13)
    np.testing.assert_allclose(mass[np.ix_(uy,rx)], -i1*pattern, rtol=1e-10, atol=1e-13)
    np.testing.assert_allclose(mass, mass.T, rtol=0, atol=1e-13)
    influence = np.zeros(24)
    influence[ux] = 1.
    load = -(mass @ influence)
    np.testing.assert_allclose(load[ry], -i1*.02/4, rtol=1e-10, atol=1e-13)
    assert np.sum(mass[np.ix_(ux,ux)]) == pytest.approx(40*.02, rel=1e-10)


@pytest.mark.parametrize("densities,i1", [((1000., 3000.), .1),
                                            ((3000., 1000.), -.1),
                                            ((2000., 2000.), 0.)])
def test_mitc3_expanded_cross_mass_and_condensation(densities, i1):
    mat = material(densities)
    e = Mitc3ShellElement(mat)
    expanded = e._expanded_mass_local(TRI, mat)
    # Integrals of Ni times the enriched rotation functions [Nj-b/3,b].
    cross = np.array([[7/60,1/30,1/30,3/20],
                      [1/30,7/60,1/30,3/20],
                      [1/30,1/30,7/60,3/20]]) * (.01*i1)
    ux, uy = [0,6,12], [1,7,13]
    rx, ry = [3,9,15,18], [4,10,16,19]
    np.testing.assert_allclose(expanded[np.ix_(ux,ry)], cross, rtol=1e-10, atol=1e-13)
    np.testing.assert_allclose(expanded[np.ix_(uy,rx)], -cross, rtol=1e-10, atol=1e-13)
    components = e._expanded_stiffness_components(TRI, mat)
    k = sum(components.values(), start=np.zeros((20,20)))
    t = condensation_transform(k, 18)
    np.testing.assert_allclose(e.mass_local(TRI), t.T @ expanded @ t, rtol=1e-10, atol=1e-13)


@pytest.mark.parametrize("family", ["MITC3", "MITC4"])
def test_rigid_rotation_covariance_and_stiffness_unchanged(family):
    xy = TRI if family == "MITC3" else QUAD
    xyz = np.column_stack((xy, np.zeros(len(xy))))
    cls = Mitc3ShellElement if family == "MITC3" else MITC4Element
    top = cls(material())
    bottom = cls(material((3000.,1000.)))
    # Different densities leave identical elastic constitutive data.
    np.testing.assert_allclose(top.stiffness(xyz), bottom.stiffness(xyz), rtol=1e-12, atol=1e-5)
    rotation = np.array([[0.,0.,1.],[1.,0.,0.],[0.,1.,0.]])
    transform = np.kron(np.eye(2*len(xyz)), rotation)
    rotated_mass = top.mass(xyz @ rotation.T)
    np.testing.assert_allclose(rotated_mass, transform @ top.mass(xyz) @ transform.T,
                               rtol=1e-10, atol=1e-13)
    mass = top.mass(xyz)
    assert np.linalg.eigvalsh(mass).min() >= -1e-12*np.linalg.norm(mass, 2)
    for axis in range(3):
        rigid = np.zeros(6*len(xyz))
        rigid[axis::6] = 1.
        assert rigid @ mass @ rigid == pytest.approx(40*(.01 if family=="MITC3" else .02), rel=1e-9)


def test_mitc4_distorted_planar_energy_polarization():
    xy = np.array([[0.,0.],[.2,0.],[.17,.12],[-.01,.1]])
    e = MITC4Element(material())
    m = e.mass_local(xy)
    vx = np.zeros(24)
    vx[0::6] = 1.
    wy = np.zeros(24)
    wy[4::6] = 1.
    vy = np.zeros(24)
    vy[1::6] = 1.
    wx = np.zeros(24)
    wx[3::6] = 1.
    # Shoelace area is independent of the element quadrature.
    area = .5*abs(sum(xy[i,0]*xy[(i+1)%4,1]-xy[(i+1)%4,0]*xy[i,1] for i in range(4)))
    assert vx @ m @ wy == pytest.approx(.1*area, rel=1e-10)
    assert vy @ m @ wx == pytest.approx(-.1*area, rel=1e-10)
    assert vx @ m @ vx == pytest.approx(40*area, rel=1e-10)
    assert wy @ m @ wy == pytest.approx((.0013333333333333333)*area, rel=1e-10)


def test_mitc4_two_dof_modal_fixed_stiffness():
    mass = MITC4Element(material()).mass_local(QUAD)[np.ix_([0,4],[0,4])]
    # Archived two-DOF stiffness held fixed to isolate the mass change.
    stiffness = np.array([[622245555.5555557, 0.], [0., 798518.5185185185]])
    a,b,d = mass[0,0], mass[0,1], mass[1,1]
    x,y,z = stiffness[0,0], stiffness[0,1], stiffness[1,1]
    aa,bb,cc = a*d-b*b, x*d+z*a-2*y*b, x*z-y*y
    q = (bb+sqrt(bb*bb-4*aa*cc))/2
    frequencies = np.sqrt(np.sort([cc/q,q/aa]))/(2*pi)
    np.testing.assert_allclose(frequencies, [13283.108253749226,91889.39963649349],
                               rtol=2e-8, atol=1e-12)



@pytest.mark.parametrize("family", ["MITC3", "MITC4"])
def test_assembled_laminate_mass_and_translation(family):
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.model import FiniteElementModel
    nodes = [[0.,0.,0.],[.2,0.,0.],[.4,0.,0.],
             [0.,.1,0.],[.2,.1,0.],[.4,.1,0.]]
    cells = ([[0,1,4],[0,4,3],[1,2,5],[1,5,4]] if family == "MITC3"
             else [[0,1,4,3],[1,2,5,4]])
    plies = [dict(E1=70e9, E2=70e9, nu12=.25, G12=28e9, G13=28e9,
                  G23=28e9, density=rho, thickness=.01, angle_deg=0.)
             for rho in (1000.,3000.)]
    model = FiniteElementModel.from_raw(nodes=nodes, materials={"lam": {
        "type":"shell_laminate", "plies":plies}},
        elements=[dict(type=family, nodes=cell, material="lam") for cell in cells])
    dofs = model.dof_manager()
    assembled = GlobalAssembler().assemble_mass(model, dofs).toarray()
    expected = np.zeros_like(assembled)
    element = (Mitc3ShellElement if family == "MITC3" else MITC4Element)(material())
    names = ("UX","UY","UZ","RX","RY","RZ")
    for cell in cells:
        ids = [dofs.index(node, name) for node in cell for name in names]
        expected[np.ix_(ids,ids)] += element.mass(np.asarray(nodes)[cell])
    np.testing.assert_allclose(assembled, expected, rtol=1e-10, atol=1e-13)
    rigid = np.zeros(dofs.ndof)
    for node in range(len(nodes)):
        rigid[dofs.index(node, "UX")] = 1.
    assert rigid @ assembled @ rigid == pytest.approx(40*.04, rel=1e-9)
    assert np.linalg.norm(assembled @ rigid) > 0.
    np.testing.assert_allclose(assembled, assembled.T, rtol=0, atol=1e-13)


@pytest.mark.parametrize("family", ["MITC3", "MITC4"])
def test_mass_cyclic_node_permutation(family):
    xy = TRI if family == "MITC3" else QUAD
    xyz = np.column_stack((xy, np.zeros(len(xy))))
    cls = Mitc3ShellElement if family == "MITC3" else MITC4Element
    element = cls(material())
    permutation = list(range(1, len(xyz))) + [0]
    indices = np.concatenate([np.arange(6*i,6*i+6) for i in permutation])
    expected = element.mass(xyz)[np.ix_(indices,indices)]
    np.testing.assert_allclose(element.mass(xyz[permutation]), expected,
                               rtol=1e-9, atol=1e-12)


@pytest.mark.parametrize("frequency", [1000., 13000., 50000.])
def test_mitc4_two_dof_harmonic_energy(frequency):
    mass = MITC4Element(material()).mass_local(QUAD)[np.ix_([0,4],[0,4])]
    stiffness = np.diag([622245555.5555557, 798518.5185185185])
    damping = 2e-8 * stiffness
    omega = 2*pi*frequency
    impedance = stiffness - omega**2*mass + 1j*omega*damping
    force = np.array([1.,0.])
    response = np.linalg.solve(impedance, force)
    # Independent 2x2 inverse, with analytic rectangle shape integrals.
    factor = .02/9
    d00 = stiffness[0,0]*(1+1j*omega*2e-8) - omega**2*40*factor
    d11 = stiffness[1,1]*(1+1j*omega*2e-8) - omega**2*(.0013333333333333333)*factor
    d01 = -omega**2*.1*factor
    determinant = d00*d11-d01*d01
    oracle = np.array([d11,-d01])/determinant
    np.testing.assert_allclose(response, oracle, rtol=1e-9, atol=1e-20)
    dissipated = .5*omega**2*float(np.real(response.conj() @ damping @ response))
    supplied = .5*float(np.real(force.conj() @ (1j*omega*response)))
    assert dissipated > 0.
    assert supplied == pytest.approx(dissipated, rel=1e-9, abs=1e-18)



@pytest.mark.parametrize("densities,i1", [((1000.,3000.), .1), ((3000.,1000.), -.1),
                                            ((2000.,2000.), 0.)])
def test_rigid_velocity_polarization_both_shells(densities, i1):
    for family in ("MITC3", "MITC4"):
        mat = material(densities)
        if family == "MITC3":
            m = Mitc3ShellElement(mat)._expanded_mass_local(TRI, mat)
            area = .01
            # Constant physical rotation requires unit bubble coefficient.
            def vector(v, w):
                q = np.zeros(20)
                for n in range(3):
                    q[6*n:6*n+3] = v
                    q[6*n+3:6*n+5] = w
                q[18:20] = w
                return q
        else:
            m = MITC4Element(mat).mass_local(QUAD)
            area = .02
            def vector(v, w):
                q = np.zeros(24)
                for n in range(4):
                    q[6*n:6*n+3] = v
                    q[6*n+3:6*n+5] = w
                return q
        v, w = np.array([.7,-.4,.3]), np.array([.2,-.6])
        trans, rot = vector(v, np.zeros(2)), vector(np.zeros(3), w)
        # 2T(v+w)-2T(v)-2T(w) = 2 I1 A (vx*wy-vy*wx).
        combined = trans+rot
        cross = combined @ m @ combined - trans @ m @ trans - rot @ m @ rot
        assert cross == pytest.approx(2*i1*area*(v[0]*w[1]-v[1]*w[0]), rel=1e-10, abs=1e-13)
        assert trans @ m @ trans == pytest.approx(40*area*(v @ v), rel=1e-10)
        assert rot @ m @ rot == pytest.approx((.0013333333333333333)*area*(w @ w), rel=1e-10)


@pytest.mark.parametrize("densities,i1", [((1000.,3000.), .1), ((3000.,1000.), -.1),
                                            ((2000.,2000.), 0.)])
def test_public_mitc4_archived_modal_witness(densities, i1):
    from qf_solver import solve_model
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.model import FiniteElementModel
    nodes = np.column_stack((QUAD, np.zeros(4))).tolist()
    plies = [dict(E1=70e9, E2=70e9, nu12=.25, G12=28e9, G13=28e9,
                  G23=28e9, density=rho, thickness=.01, angle_deg=0.)
             for rho in densities]
    fixed = [dict(node=n, dofs=["UX","UY","UZ","RX","RY","RZ"]) for n in (0,2,3)]
    fixed.append(dict(node=1, dofs=["UY","UZ","RX","RZ"]))
    model = FiniteElementModel.from_raw(nodes=nodes, materials={"lam":{
        "type":"shell_laminate", "plies":plies}},
        elements=[dict(type="MITC4",nodes=[0,1,2,3],material="lam")],
        fixed_dofs=fixed, analysis=dict(type="modal",method="eigh",modes=2))
    dofs = model.dof_manager()
    ids = [dofs.index(1, name) for name in ("UX","RY")]
    assembler = GlobalAssembler()
    k = assembler.assemble_stiffness(model, dofs).toarray()[np.ix_(ids,ids)]
    m = assembler.assemble_mass(model, dofs).toarray()[np.ix_(ids,ids)]
    # Archived stiffness held fixed and exact rectangle corner integrals.
    kref = np.diag([622245555.5555557, 798518.5185185185])
    mref = (.02/9)*np.array([[40.,i1],[i1,.0013333333333333333]])
    np.testing.assert_allclose(k, kref, rtol=1e-12, atol=1e-5)
    np.testing.assert_allclose(m, mref, rtol=1e-10, atol=1e-13)
    a,b,d = mref[0,0],mref[0,1],mref[1,1]
    x,y,z = kref[0,0],kref[0,1],kref[1,1]
    aa,bb,cc = a*d-b*b, x*d+z*a-2*y*b, x*z-y*y
    q = (bb+sqrt(bb*bb-4*aa*cc))/2
    frequencies = np.sqrt(np.sort([cc/q,q/aa]))/(2*pi)
    result = solve_model(model)
    np.testing.assert_allclose(result.frequencies_hz, frequencies, rtol=2e-8, atol=1e-12)
    for j, frequency in enumerate(result.frequencies_hz):
        mode = result.modes[ids,j]
        lam = (2*pi*frequency)**2
        residual = kref @ mode - lam*(mref @ mode)
        assert np.linalg.norm(residual) <= 1e-8 * (
            np.linalg.norm(kref @ mode) + lam*np.linalg.norm(mref @ mode))
        assert mode @ mref @ mode > 0.
        other = np.setdiff1d(np.arange(dofs.ndof), ids)
        np.testing.assert_allclose(result.modes[other,j], 0., rtol=0, atol=1e-12)



@pytest.mark.parametrize("family", ["MITC3", "MITC4"])
@pytest.mark.parametrize("densities,i1", [((1000.,3000.), .1), ((3000.,1000.), -.1),
                                            ((2000.,2000.), 0.)])
def test_rigid_body_velocity_condensed_energy(family, densities, i1):
    xy = TRI if family == "MITC3" else QUAD
    xyz = np.column_stack((xy, np.zeros(len(xy))))
    cls = Mitc3ShellElement if family == "MITC3" else MITC4Element
    mass = cls(material(densities)).mass(xyz)
    area = .01 if family == "MITC3" else .02
    variance_x = .2**2 / (18 if family == "MITC3" else 12)
    centroid_x = .2/3 if family == "MITC3" else .1
    vx = .01
    def energy(omega):
        q = np.zeros(6*len(xy))
        q[0::6] = vx
        q[2::6] = -(xy[:,0]-centroid_x)*omega
        q[4::6] = omega
        return .5 * (q @ mass @ q)
    plus, minus = energy(1.), energy(-1.)
    # UZ represents the rigid velocity of the midsurface about its centroid.
    base = .5*area*(40*(vx**2+variance_x) + .0013333333333333333)
    assert plus == pytest.approx(base + area*i1*vx, rel=1e-10, abs=1e-22)
    assert minus == pytest.approx(base - area*i1*vx, rel=1e-10, abs=1e-22)
    assert plus-minus == pytest.approx(2*area*i1*vx, rel=1e-10, abs=1e-10*(2*area*.1*vx))
