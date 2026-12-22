"""Opt-in binary64 displacement expansion for fixed, stateless TET10 Newton."""
from dataclasses import dataclass

import numpy as np


OPTION = "experimental_tet10_compensated_update"
LOW = "tet10_displacement_low_v1"


def two_sum(left, right):
    high = left + right
    right_part = high - left
    low = (left - (high - right_part)) + (right - right_part)
    return high, low


@dataclass(frozen=True)
class DisplacementPair:
    high: np.ndarray
    low: np.ndarray

    def __post_init__(self):
        if (not isinstance(self.high, np.ndarray) or not isinstance(self.low, np.ndarray)
                or self.high.ndim != 1 or self.low.shape != self.high.shape
                or self.high.dtype != np.float64 or self.low.dtype != np.float64
                or not np.isfinite(self.high).all() or not np.isfinite(self.low).all()):
            raise ValueError("Invalid binary64 displacement expansion.")
        if not np.array_equal(self.high + self.low, self.high):
            raise ValueError("Unnormalized displacement expansion.")

    @classmethod
    def from_state(cls, state):
        if set(state.continuation_state) != {LOW} or state.material_state or state.contact_state:
            raise ValueError("Expected a complete stateless TET10 displacement expansion.")
        return cls(state.displacement, state.continuation_state[LOW])

    def advance(self, increment):
        if increment.shape != self.high.shape:
            raise ValueError("Mismatched displacement increment.")
        high, error = two_sum(self.high, increment)
        high, low = two_sum(high, self.low + error)
        return DisplacementPair(high, low)

    def difference(self, other):
        high, error = two_sum(self.high, -other.high)
        return high + ((self.low - other.low) + error)

    def local(self, dofs):
        high = self.high[dofs].reshape(-1, 3)
        low = self.low[dofs].reshape(-1, 3)
        # Accumulate relative components before rounding the local kinematics.
        relative, error = two_sum(high, -high[0])
        return (relative + ((low - low[0]) + error)).ravel()

    def copy_to(self, state):
        state.displacement = self.high.copy()
        state.continuation_state = {LOW: self.low.copy()}


def validate_checkpoint_representation(model, state):
    enabled = model is not None and model.analysis.parameters.get(OPTION) is True
    if LOW in state.continuation_state or enabled:
        if model is not None and not enabled:
            raise ValueError("Displacement expansion requires its enabled solver option.")
        pair = DisplacementPair.from_state(state)
        if model is None:
            return
        dofs = model.dof_manager()
        for boundary in model.fixed_dofs:
            for component in boundary.dofs:
                index = dofs.index(boundary.node, component)
                if pair.high[index] != 0 or pair.low[index] != 0:
                    raise ValueError("Displacement expansion violates a fixed degree of freedom.")
