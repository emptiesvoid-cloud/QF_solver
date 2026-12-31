"""Inspect plans without invoking any element operator."""
from dataclasses import replace

import numpy as np
import pytest

from solveur.core.assembly.nonlinear import build_nonlinear_assembly_plan
from solveur.core.assembly.plan import AssemblyPlan
from solveur.core.model import ElementDefinition, FiniteElementModel


@pytest.fixture(params=[0.1, 0.2, 100.])
def plan_case(request):
    def make(kind, nonlinear):
        x = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]]
        if kind == "HEX8":
            x = [[i, j, k] for k in (0, 1) for i, j in [(0, 0), (1, 0), (1, 1), (0, 1)]]
        model = FiniteElementModel(
            request.param * np.array(x), [ElementDefinition(kind, tuple(range(len(x))), "m")],
            {"m": {"type": "isotropic_3d", "E": 70e9, "nu": .3, "density": 2700.}},
            analysis={"type": "nonlinear_static" if nonlinear else "linear_static"},
        )
        dofs = model.dof_manager()
        plan = (build_nonlinear_assembly_plan if nonlinear else AssemblyPlan.build)(model, dofs)
        assert plan.matches(model, dofs)
        return model, dofs, plan
    return make


@pytest.mark.parametrize("kind", ["TET4", "HEX8"])
@pytest.mark.parametrize("nonlinear", [False, True])
@pytest.mark.parametrize("change", ["coordinates", "global_dofs", "E", "geometry", "shape", "dtype"])
def test_cache_contract(plan_case, kind, nonlinear, change):
    model, dofs, plan = plan_case(kind, nonlinear)
    entry = plan.elements[0]
    if change == "E":
        model.materials["m"]["E"] *= 1.5
    elif change == "geometry":
        model.nodes[:] *= 2
    else:
        a = getattr(entry, change if change in {"coordinates", "global_dofs"} else "global_dofs")
        altered = a.copy()
        if change == "coordinates":
            altered *= 2
        elif change == "global_dofs":
            altered[:2] = altered[1::-1]
        elif change == "shape":
            altered = altered[:, None]
        else:
            altered = altered.astype(float)
        key = "coordinates" if change == "coordinates" else "global_dofs"
        plan = replace(plan, elements=(replace(entry, **{key: altered}),))
    assert not plan.matches(model, dofs)


@pytest.mark.parametrize("nonlinear", [True, False])
def test_immutable_arrays(plan_case, nonlinear):
    model, dofs, plan = plan_case("TET4", nonlinear)
    entry = plan.elements[0]
    for a in (entry.coordinates, entry.global_dofs):
        with pytest.raises(ValueError):
            a.flat[0] = 123
        with pytest.raises(ValueError):
            a.setflags(write=True)
    assert plan.matches(model, dofs)


@pytest.mark.parametrize("change", ["constitutive", "quadrature", "scatter"])
def test_material_and_dispatch_integrity(plan_case, change):
    model, dofs, plan = plan_case("TET4", True)
    kernel = plan.elements[0].element
    if change == "constitutive":
        tensor = kernel.material.elasticity_matrix
        assert plan.matches(model, dofs)
        tensor[0, 0] *= 2.
    elif change == "quadrature":
        kernel.nonlinear_quadrature = "other"
    else:
        dofs._indices[(0, "UX")], dofs._indices[(0, "UY")] = 1, 0
    assert not plan.matches(model, dofs)
