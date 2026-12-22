import numpy as np
import pytest
from scipy.sparse import eye

from solveur.core.errors import NumericalConvergenceError
from solveur.core.nonlinear.iteration import solve_full_newton
from solveur.core.nonlinear.linear_solver import NonlinearLinearSolverAdapter
from solveur.core.nonlinear.state import NonlinearState
from solveur.core.nonlinear.secant import secant_trial
from solveur.elements.solid.total_lagrangian_j2 import TotalLagrangianJ2Tet10Element
from solveur.materials.solid import SolidMaterial
from solveur.experimental.tet10_update import DisplacementPair, LOW


class AlgebraicDouble:
    """Three scalar DOFs, no element and no FEM solve."""
    ndof = 3
    compensated_update = True

    def assemble(self, pair, *, tangent_required=True):
        assert isinstance(pair, DisplacementPair)
        return ((pair.high-1.)+pair.low)*2.**55, eye(3,format="csr")*2.**55


def test_newton_promotion_next_correction_and_guard_failure(monkeypatch):
    state=NonlinearState(np.ones(3),continuation_state={LOW:np.zeros(3)})
    initial_digest=state.digest
    seen=[]
    accepted=[]
    def archived(self,matrix,rhs):
        seen.append(rhs.copy())
        return rhs*2.**-55*(.5 if len(seen)==1 else 1.),{}
    monkeypatch.setattr(NonlinearLinearSolverAdapter,"solve",archived)
    kwargs=dict(increments=2,tolerance=1e-9,max_iterations=5,initial_state=state,
                target_load_factors=(1.,2.),accepted_state_callback=lambda _,s:accepted.append(s))
    pair,stats=solve_full_newton(AlgebraicDouble(),np.array([0.,1.,1.]),np.array([0]),**kwargs)
    assert stats["converged"] and len(seen)==3
    np.testing.assert_array_equal(seen[1],[.5,.5])
    np.testing.assert_array_equal(pair.high,np.ones(3))
    np.testing.assert_array_equal(pair.low,np.array([0.,2.**-54,2.**-54]))
    assert len(accepted)==2 and accepted[0].digest!=accepted[1].digest
    assert state.digest==initial_digest
    def reject(*args):
        raise ValueError("synthetic guard rejected")
    monkeypatch.setattr(NonlinearLinearSolverAdapter,"solve",reject)
    with pytest.raises(NumericalConvergenceError,match="synthetic guard rejected"):
        solve_full_newton(AlgebraicDouble(),np.array([0.,1.,1.]),np.array([0]),**kwargs)
    assert state.digest==initial_digest and len(accepted)==2
    def interrupt(*args):
        raise KeyboardInterrupt()
    monkeypatch.setattr(NonlinearLinearSolverAdapter,"solve",interrupt)
    with pytest.raises(KeyboardInterrupt):
        solve_full_newton(AlgebraicDouble(),np.array([0.,1.,1.]),np.array([0]),**kwargs)
    assert state.digest==initial_digest and len(accepted)==2


def test_secant_low_and_fixed_dofs():
    old=NonlinearState(np.ones(3),load_factor=1,continuation_state={LOW:np.zeros(3)})
    now=old.detached_copy()
    now.load_factor=2
    now.continuation_state[LOW][2]=2.**-55
    trial,ratio=secant_trial(old,now,4.,np.array([0]))
    assert ratio==2 and trial.continuation_state[LOW][2]==3*2.**-55
    assert now.continuation_state[LOW][2]==2.**-55
    del now.continuation_state[LOW]
    with pytest.raises(ValueError):
        secant_trial(old,now,4.,np.array([0]))


def test_pair_cancellation_and_invalid_low():
    pair=DisplacementPair(np.ones(1),np.array([2.**-56])).advance(-np.ones(1))
    assert pair.high[0]==2.**-56 and pair.low[0]==0.
    with pytest.raises(ValueError):
        DisplacementPair(np.ones(1),np.array([1.]))
    with pytest.raises(ValueError):
        DisplacementPair(np.ones(1),np.array([np.nan]))


@pytest.mark.parametrize("kind",["rigid","affine","nonaffine"])
def test_element_fields_and_tangent(kind):
    vertices=np.array([[0.,0.,0.],[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]])
    edges=((0,1),(1,2),(2,0),(0,3),(1,3),(2,3))
    coords=np.vstack([vertices,*[(vertices[i]+vertices[j])/2 for i,j in edges]])
    kernel=TotalLagrangianJ2Tet10Element(SolidMaterial(E=1e6,nu=.25),nonlinear_quadrature="hammer4")
    # Large common translation would destroy the small relative field in one vector.
    pair=DisplacementPair(np.full(30,2.**40),np.zeros(30))
    offset=coords@np.diag([.01,-.02,.03])
    if kind=="rigid":
        offset=np.full_like(coords,.023)
    if kind=="nonaffine":
        offset[5,2]+=.011
    pair=pair.advance(offset.ravel())
    dofs=np.arange(30)
    def eval_at(state):
        return kernel.internal_force_tangent_state(coords,state.local(dofs))[:2]
    force,tangent=eval_at(pair)
    expected_force,_=kernel.internal_force_tangent_state(coords,offset.ravel())[:2]
    np.testing.assert_allclose(force,expected_force,atol=1.e-10,rtol=1.e-13)
    for field in kernel.integration_point_results(coords,pair.local(dofs)):
        if kind=="rigid":
            np.testing.assert_array_equal(field["green_lagrange_strain"],np.zeros((3,3)))
        if kind=="affine":
            np.testing.assert_allclose(field["deformation_gradient"],np.diag([1.01,.98,1.03]),atol=2e-15)
    direction=np.random.default_rng(42).normal(size=30)
    relative_errors=[]
    for h in (1e-4,1e-5,1e-6):
        fd=(eval_at(pair.advance(h*direction))[0]-eval_at(pair.advance(-h*direction))[0])/(2*h)
        relative_errors.append(np.linalg.norm(fd-tangent@direction)/np.linalg.norm(tangent@direction))
    assert relative_errors[2]<1e-8 and relative_errors[1]<relative_errors[0]/30
