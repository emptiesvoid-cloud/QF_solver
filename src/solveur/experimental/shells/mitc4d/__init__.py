"""Internal MITC4D producer for the frozen shell ports. No registry entry or solve path."""

from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
from typing import Callable, Iterable

import numpy as np

from ..contracts import (
    CellMap,
    ConstraintSet,
    Contribution,
    GeneralizedLoad,
    KinematicPlan,
    NativeField,
    OperandRef,
    OperandStore,
    Site,
)
from ..model import Address, ExperimentalShellModel
from . import loads as actions
from . import recovery, work
from .directors import ApprovedInput
from .geometry import SITES, require
from .operators import BLOCKS, Element, material

KERNEL_REVISION = "mitc4d-m2g/1"
RECOVERY_REVISION = "mitc4d-native/1"
FLOAT64 = "binary64-le-C"


def read_bytes(store: OperandStore, ref: OperandRef) -> bytes:
    payload = b"".join(store.read(ref))
    require(hashlib.sha256(payload).hexdigest() == ref.sha256, "OPERAND_DIGEST")
    return payload


class MITC4DKernel:
    """One scope per instance. A supplies approval and scope-bound write/read callbacks.

    Only the integrator may approve a physical domain and the correspondence of
    the source record with that domain. No implicit file access or fallback.
    """

    def __init__(self, approval: ApprovedInput, emit: Callable[[OperandRef, bytes], None], store: OperandStore):
        require(isinstance(approval, ApprovedInput), "UNAPPROVED_REQUEST")
        self._approval = approval
        self._emit = emit
        self._store = store
        self._plan: KinematicPlan | None = None

    def _send(self, role, payload, shape, representation, unit, frame):
        ref = OperandRef(role, hashlib.sha256(payload).hexdigest(), shape, representation, unit, frame)
        self._emit(ref, payload)
        require(read_bytes(self._store, ref) == payload, "OPERAND_CONTENT")
        return ref

    def _array(self, role, values, unit, frame):
        data = np.asarray(values, dtype="<f8")
        require(np.isfinite(data).all(), "NONFINITE")
        return self._send(role, data.tobytes(order="C"), data.shape, FLOAT64, unit, frame)

    def _record(self, role, value, unit="1"):
        payload = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
        return self._send(role, payload, (), "json-utf8", unit, "global")

    def plan(self, model: ExperimentalShellModel) -> KinematicPlan:
        self._plan = None
        approval = self._approval
        scope = approval.scope
        require(
            scope.kernel_revision == KERNEL_REVISION and scope.recovery_revision == RECOVERY_REVISION, "KERNEL_REVISION"
        )
        from ..campaign_authority import require_campaign_input
        require_campaign_input(model, approval)
        d = approval.incidences(model)
        req = model.request
        section = req.material
        law = material(section.t, section.E, section.nu)
        choice = req.selection.stabilization
        nodes = np.asarray(req.nodes)
        local = np.asarray(approval.local_nodes)
        # Complete numerical checks on every cell before any contribution is made available.
        largest = 0.0
        spectra = []
        for cell, side in zip(req.elements, d):
            ids = list(cell.nodes)
            parent = Element(nodes[ids], side)
            spectrum = parent.spectrum(choice, law)
            spectrum.require_separation()
            spectra.append(asdict(spectrum))
            largest = max(largest, parent.size)
            if not np.array_equal(nodes[ids], local[ids]):
                reference = Element(local[ids], side)
                for block, baseline in zip(parent.stiffness(choice, law), reference.stiffness(choice, law)):
                    require(np.linalg.norm(block - baseline) <= 1e-10 * np.linalg.norm(baseline), "ORIGIN_INVARIANCE")
        addresses = tuple(Address(dof, node=i) for i in range(len(nodes)) for dof in req.selection.nodal_dofs)
        scales = (1.0, 1.0, 1.0, largest, largest, largest) * len(nodes)
        cells = []
        self._source = self._send("director_source", approval.source_record, (), "source-bytes", "1", "global")
        for i, cell in enumerate(req.elements):
            indices = tuple(6 * node + j for node in cell.nodes for j in range(6))
            element = Element(nodes[list(cell.nodes)], d[i], SITES)
            coords = self._record(
                f"chart/{i}",
                {
                    "scope": asdict(scope),
                    "source": asdict(approval.expected),
                    "nodes": cell.nodes,
                    "sector": cell.sector,
                    "X_m": element.nodes.tolist(),
                    "D": d[i].tolist(),
                    "local_m": local[list(cell.nodes)].tolist(),
                    "origin_m": approval.origin,
                    "margin": element.margins.tolist(),
                    "law_SI": law.tolist(),
                    "spectrum": spectra[i],
                    "actions": actions.action_records(model, i),
                    "source_bytes": asdict(self._source),
                    "d": element.d.tolist(),
                    "ds": element.ds.tolist(),
                },
                "SI",
            )
            sites = recovery.sites(element, i, cell.sector, self._record)
            cells.append(CellMap(i, indices, (1,) * 24, coords, sites))
        plan = KinematicPlan(scope, addresses, scales, tuple(cells))
        plan.require_model(model)
        # Even the loads must be representable before an operator stream can escape.
        self._loads = actions.load_stream(model, scope, self._array)
        self._plan = plan
        return plan

    def _check(self, model, plan):
        from ..campaign_authority import require_campaign_input
        require_campaign_input(model, self._approval)
        plan.require_model(model)
        require(self._plan is not None and plan == self._plan and plan.scope == self._approval.scope, "PLAN_MISMATCH")
        directors = self._approval.incidences(model)
        require(read_bytes(self._store, self._source) == self._approval.source_record, "MISSING_DIRECTOR")
        for mapping in plan.cells:
            read_bytes(self._store, mapping.reference_coordinates)
            for site in mapping.sites:
                read_bytes(self._store, site.frame)
        for load in self._loads:
            read_bytes(self._store, load.values)
        return directors

    def contributions(self, model: ExperimentalShellModel, plan: KinematicPlan) -> Iterable[Contribution]:
        directors = self._check(model, plan)
        req = model.request
        section = req.material
        law = material(section.t, section.E, section.nu)
        choice = req.selection.stabilization
        for parent, cell in enumerate(req.elements):
            element = Element([req.nodes[i] for i in cell.nodes], directors[parent])
            b = element.rows(choice)
            k = element.stiffness(choice, law)
            for sequence, (name, columns) in enumerate(BLOCKS):
                label = f"{parent}/{name}"
                frame = plan.cells[parent].reference_coordinates.sha256
                unit = "1/m" if name in ("bending", "torsion") else "1"
                op = self._array("operator/" + label, b[..., columns], unit + "/(m,rad)", frame)
                stiffness = self._array("stiffness/" + label, k[sequence], "(N,N*m)/(m,rad)", "global")
                # Diagnostic expansion, sealed in producer/inventory before reduction.
                # Only the original high block is a mechanical contribution.
                low = work.low_coefficients(b[..., columns], law[columns, columns], element.W, k[sequence])
                self._array(work.PREFIX + label, low, stiffness.unit, stiffness.sha256)
                yield Contribution(plan.scope, parent, name, sequence, op, stiffness)

    def loads(self, model: ExperimentalShellModel, plan: KinematicPlan) -> Iterable[GeneralizedLoad]:
        self._check(model, plan)
        return self._loads

    def constraints(self, model: ExperimentalShellModel, plan: KinematicPlan) -> ConstraintSet:
        self._check(model, plan)
        return actions.constraints(model, plan, self._record)

    def sample(
        self, model: ExperimentalShellModel, plan: KinematicPlan, lifted_solution: OperandRef, sites: tuple[Site, ...]
    ) -> Iterable[NativeField]:
        directors = self._check(model, plan)
        ref = lifted_solution
        require(
            (ref.role, ref.shape, ref.representation, ref.unit, ref.frame)
            == ("lifted_solution", (len(plan.addresses),), FLOAT64, "m,rad", "global"),
            "SOLUTION_METADATA",
        )
        data = read_bytes(self._store, ref)
        require(len(data) == 8 * len(plan.addresses), "SOLUTION_LENGTH")
        q = np.frombuffer(data, dtype="<f8")
        require(np.isfinite(q).all(), "NONFINITE")
        return recovery.sample(model, plan, q, sites, directors, self._array, self._record)
