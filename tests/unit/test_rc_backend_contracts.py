"""Backend protocol tests on three independent scalars. No PETSc, MPI or FE assembly."""

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from solveur.core.analyses.excitation_channels import ExcitationChannel, ExcitationChannelSet
from solveur.core.errors import InputValidationError, NumericalConvergenceError
from solveur.large import dynamic
from solveur.post.dynamic_stress import _select_exact_values
from test_reduced_harmonic import _channel


class _Buffer:
    """Three real entries, interpreted as a vector or a diagonal operator."""

    def __init__(self, diagonal=(0, 0, 0)):
        self.data = np.array(diagonal, dtype=float)
        self.closed = False

    def duplicate(self):
        return _Buffer()

    def copy(self):
        return _Buffer(self.data)

    def set(self, value):
        self.data.fill(value)

    def setValues(self, indices, values, addv):
        assert addv == "add"
        np.add.at(self.data, indices, values)

    def setValue(self, index, *values, addv):
        assert addv == "insert"
        if len(values) == 2:
            assert index == values[0]
        self.data[index] = values[-1]

    def getOwnershipRange(self):
        return 0, 3

    def assemble(self):
        assert not self.closed

    def scale(self, value):
        self.data *= value

    def axpy(self, value, other):
        self.data += value * other.data

    def mult(self, vector, result):
        result.data[:] = vector.data * self.data

    def createVecs(self):
        return self.duplicate(), self.duplicate()

    def dot(self, other):
        return self.data @ other.data

    def norm(self):
        return np.linalg.norm(self.data)

    def destroy(self):
        self.closed = True


@pytest.fixture
def backend(monkeypatch):
    # The first coordinate is fixed. Two loads add on the second coordinate.
    model = SimpleNamespace(ndof=3, element_count=0, materials={"sample": {"E": 10}},
                            fixed_nodes=np.array([0]), fixed_components=np.array([0]),
                            load_nodes=np.zeros(3, dtype=int), load_components=np.array([0, 1, 1]),
                            load_values=np.array([100., 1., 2.]))
    stiffness, mass = _Buffer([1, 4, 9]), _Buffer([1, 1, 1])
    for name, matrix in (("PetscTET4Assembler", stiffness), ("PetscTET4MassAssembler", mass)):
        factory = Mock()
        factory.return_value.assemble.return_value = matrix
        monkeypatch.setattr(dynamic, name, factory)
    petsc, slepc = Mock(), Mock()
    petsc.COMM_WORLD = SimpleNamespace(getSize=lambda: 1, getRank=lambda: 0)
    petsc.IntType = np.int32
    petsc.InsertMode = SimpleNamespace(ADD_VALUES="add", INSERT_VALUES="insert")
    petsc.Vec.return_value.createMPI.side_effect = lambda size, comm: _Buffer()
    eps = slepc.EPS.return_value.create.return_value
    eps.getConverged.return_value = 2
    eps.computeError.return_value = 0.0

    def mode(index, real, imaginary):
        real.data[:] = np.eye(3)[index + 1]
        imaginary.set(0)
        return (4.0, 0.0) if index == 0 else 9.0

    eps.getEigenpair.side_effect = mode
    ksp = petsc.KSP.return_value.create.return_value
    ksp.getConvergedReason.return_value = 2
    ksp.getIterationNumber.return_value = 1

    def solve(rhs, result):
        effective, = ksp.setOperators.call_args.args
        result.data[:] = rhs.data / effective.data

    ksp.solve.side_effect = solve
    monkeypatch.setattr(dynamic, "_optional_petsc", lambda: (petsc, None))
    monkeypatch.setattr(dynamic, "_optional_slepc", lambda: (petsc, slepc))
    return SimpleNamespace(model=model, eps=eps, ksp=ksp, k=stiffness, m=mass)


def test_modal_adapter_uses_shift_invert_and_measures_residual(backend):
    result = dynamic.solve_large_modal(backend.model, mode_count=2)
    assert result["converged_modes"] == 2 and result["relative_residuals"] == [0, 0]
    np.testing.assert_allclose(result["frequencies_hz"], np.array([2, 3]) / (2 * np.pi))
    assert backend.k.data[0] == 1e7 and result["fixed_dof_count"] == 1
    backend.eps.getST.return_value.setType.assert_called_once_with("sinvert")
    backend.eps.getST.return_value.setShift.assert_called_once_with(0.0)
    backend.eps.destroy.assert_called_once()
    assert backend.k.closed and backend.m.closed


def test_modal_adapter_releases_buffers_after_incomplete_convergence(backend):
    backend.eps.getConverged.return_value = 1
    with pytest.raises(NumericalConvergenceError, match="only 1 of 2"):
        dynamic.solve_large_modal(backend.model, mode_count=2)
    backend.eps.destroy.assert_called_once()
    assert backend.k.closed and backend.m.closed


def test_newmark_adapter_reuses_operator_and_preserves_equilibrium(backend):
    result = dynamic.solve_large_newmark(backend.model, steps=2, time_step=1.0)
    # F = (1.5, 3), K = 4, M = 1. Average-acceleration recurrence gives
    # (u1,v1,a1)=(3/16,3/8,3/4) and (u2,v2,a2)=(3/4,3/4,0).
    assert result["force_norm"] == 3.0
    assert result["step_iterations"] == [1, 1]
    assert result["step_residuals"] == [0.0, 0.0]
    assert result["energy_final"] == pytest.approx(0.5 * (4 + 1) * 0.75**2)
    backend.ksp.setUp.assert_called_once()
    backend.ksp.setOperators.assert_called_once()
    assert backend.ksp.solve.call_count == 2
    assert backend.k.closed and backend.m.closed
    backend.ksp.destroy.assert_called_once()


def test_newmark_adapter_stops_on_first_divergence(backend):
    backend.ksp.getConvergedReason.return_value = -3
    with pytest.raises(NumericalConvergenceError, match="step 1.*reason=-3"):
        dynamic.solve_large_newmark(backend.model, steps=2)
    assert backend.ksp.solve.call_count == 1


@pytest.mark.parametrize("options", [dict(steps=0), dict(time_step=0), dict(beta=0), dict(gamma=-1)])
def test_bad_integration_options_rejected_before_backend(options):
    with pytest.raises(ValueError):
        dynamic.solve_large_newmark(None, **options)


@pytest.mark.parametrize("options", [dict(mode_count=0), dict(tolerance=0)])
def test_bad_modal_options_rejected_before_backend(options):
    with pytest.raises(ValueError):
        dynamic.solve_large_modal(None, **options)


def test_signal_round_trip_separates_phase_and_time():
    harmonic = _channel("spin", 3, 0, 2)
    time = replace(harmonic, channel_id="pulse", harmonic=None, time_history=((0.0, 2.0), (1.0, -2.0)))
    constant = replace(harmonic, channel_id="off", harmonic=None, constant_amplitude=0.0)
    signals = ExcitationChannelSet([harmonic, time, constant])
    restored = ExcitationChannelSet.from_dict(signals.to_dict())
    assert restored.identity == signals.identity
    assert restored.zero_channel_ids == ("off",)
    assert restored.memory_estimate_bytes > 0
    assert [time.amplitude_at(t) for t in (0, 0.25, 2)] == [2, 1, -2]
    with pytest.raises(InputValidationError):
        harmonic.amplitude_at(0.25)
    assert ExcitationChannel.from_dict(time.to_dict()).to_dict() == time.to_dict()
    assert constant.amplitude_at(10) == 0


def test_channel_identity_rejects_mixed_conventions_and_ambiguous_binding():
    channel = _channel("spin", 3, 0, 2)
    for changes in (dict(spatial_units="kN"), dict(frame_convention="local"), dict(sign_convention="reverse")):
        with pytest.raises(InputValidationError):
            ExcitationChannelSet([channel, replace(channel, channel_id="other", **changes)])
    with pytest.raises(InputValidationError):
        ExcitationChannelSet([channel], source_mode="legacy_adapter")
    with pytest.raises(InputValidationError):
        ExcitationChannelSet([channel], legacy_controls={"amplitude": 2})


@pytest.mark.parametrize("selection", [[], "1", [True], [np.nan], [1, 1], [np.nextafter(1., 2.)]])
def test_postprocessing_only_accepts_exact_unique_samples(selection):
    assert _select_exact_values([2, 1], [1, 2], "frequency") == [2, 1]
    with pytest.raises(InputValidationError):
        _select_exact_values(selection, [1, 2], "frequency")
