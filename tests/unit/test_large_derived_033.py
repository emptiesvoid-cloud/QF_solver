"""Audit only. No assembly, MPI process or solve."""
import json
from types import SimpleNamespace
import numpy as np
import pytest
from solveur.large.audit import inspect_large_model
from solveur.large import distributed_model as dist
from solveur.large.model import LargeModel


class Local:
    rank = 0
    size = 1

    def allreduce(self, value, op=None):
        return value

    def allgather(self, value):
        return [value]


def sample(scales):
    n = len(scales)
    nodes = np.vstack([np.vstack((np.zeros(3), np.eye(3))) * s for s in scales])
    return LargeModel(
        nodes=nodes, tet4=np.arange(4*n).reshape(n, 4), material_ids=np.zeros(n, dtype=int),
        materials={"m": dict(type="isotropic_3d", E=1000.0, nu=0.25, density=10.0)},
        material_names=("m",), fixed_nodes=np.array([0]), fixed_components=np.array([0]),
        load_nodes=np.array([3]), load_components=np.array([0]), load_values=np.ones(1),
        analysis={"type": "linear_static", "method": "cg"},
    )


def partition(m):
    return SimpleNamespace(
        **vars(m), node_count=m.node_count, ndof=m.ndof, element_count=m.element_count,
        global_node_count=m.node_count, global_node_ids=np.arange(m.node_count),
        local_node_count=m.node_count, local_element_count=m.element_count,
        global_load_count=1, global_fixed_dof_count=1, partition_details={},
        partition_strategy="contiguous",
    )


@pytest.mark.parametrize("scale", [1., 1e110, 1e170, -1., 0.])
@pytest.mark.parametrize("mixed", [False, True])
@pytest.mark.parametrize("parallel", [False, True])
def test_derived_geometry(scale, mixed, parallel, monkeypatch):
    monkeypatch.setattr(dist, "_mpi_op", lambda _: None)
    model = sample(([1.] if mixed else []) + [scale])
    with np.errstate(over="raise", invalid="raise"):
        if parallel:
            report = dist.inspect_distributed_large_model(partition(model), Local())
            values = report.details
        else:
            report = inspect_large_model(model, sample_size=1 if mixed else 32)
            values = report.details["tet4_quality"]
    assert report.status == ("PASS" if scale == 1 else "FAIL")
    assert values["invalid_volume_count"] == int(scale != 1)
    if abs(scale) > 1:
        assert values["nonfinite_volume_count"] == 1
        assert values["minimum_signed_volume" if parallel else "signed_volume"] is None
    if scale == 1:
        v = values["minimum_signed_volume"] if parallel else values["signed_volume"]["mean"]
        assert v == pytest.approx(1/6)
    json.dumps(report.to_dict(), allow_nan=False)

def test_remote_overflow_reaches_global_verdict(monkeypatch):
    monkeypatch.setattr(dist, "_mpi_op", lambda _: "MIN")

    class OtherRank(Local):
        size = 2

        def allgather(self, value):
            return [value, value]

        def allreduce(self, value, op=None):
            return value if op == "MIN" else value + 1

    report = dist.inspect_distributed_large_model(partition(sample([1.])), OtherRank())
    assert report.status == "FAIL"
    assert report.details["nonfinite_volume_count"] == 1
    assert report.details["minimum_signed_volume"] is None
    json.dumps(report.to_dict(), allow_nan=False)


def test_overflow_without_invalid_volume():
    model = sample([1.])
    model.nodes[1, 0] = 1e160
    model.nodes[2, 1] = 1e-80
    model.nodes[3, 2] = 1e-80
    report = inspect_large_model(model, sample_size=0)
    assert report.status == "FAIL"
    q = report.details["tet4_quality"]
    assert q["invalid_volume_count"] == 0
    assert q["nonfinite_geometry_count"] == 1
    json.dumps(report.to_dict(), allow_nan=False)
