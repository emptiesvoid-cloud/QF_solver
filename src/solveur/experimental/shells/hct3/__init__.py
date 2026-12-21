"""Internal HCT3 producer for the frozen shell ports. No dispatch or public solver."""

from __future__ import annotations

from dataclasses import asdict

from .dofs import Port, check_plan, constraint_set, constraints, make_plan
from .geometry import certify, gauss
from .loads import checked_loads, emit_loads
from .operators import construct, emit
from .q12 import IndependentAction, Rule
from .traces import Recovery


class HCTKernel:
    """One validated request and externally provisioned byte transport per instance."""

    def __init__(self, port: Port, rule):
        self.port = port
        self.rule_ref = rule
        self._plan = None

    def plan(self, model):
        if self._plan is not None:
            self._require(model, self._plan)
            return self._plan
        plate = certify(model)
        plan = make_plan(model, plate, self.port)
        affine = constraints(model.request, plate, plan.addresses)
        # Seal reference rules before any contribution. I6 supplies the Q12 resource.
        self._rule()
        for order in (3, 8, 12):
            for label, arr in zip(("abscissae", "weights"), gauss(order)):
                self.port.array(f"line/{order}/{label}", arr, "1")
        self._plate = plate
        self._affine = affine
        self._plan = plan
        return plan

    def _rule(self):
        return Rule.load(self.port.read(self.rule_ref, "Q12", (), "npz", "1"))

    def _require(self, model, plan):
        check_plan(model, plan, self.port)
        if plan != self._plan:
            raise ValueError("Unbound or modified kinematic plan")

    def constraints(self, model, plan):
        self._require(model, plan)
        return constraint_set(plan, self._plate, self._affine, self.port, model.request.hct3_free_order)

    def contributions(self, model, plan):
        self._require(model, plan)
        rule = self._rule()
        plate = self._plate
        groups = {}
        for i, geo in enumerate(plate.cells):
            groups.setdefault(geo.category, []).append(i)
        sequence = 0
        for category in sorted(groups):
            group = groups[category]
            for block in (0, 1):
                for i in group:
                    geo = plate.cells[i]
                    if block == 0:
                        checked_loads(geo, plate.law, rule)
                    matrices = construct(geo.triangle, model.request.material.t, plate.p0)
                    yield emit(self.port, i, plan.cells[i], geo, matrices, block, sequence)
                    sequence += 1

    def loads(self, model, plan):
        self._require(model, plan)
        rule = self._rule()
        for i, geo in enumerate(self._plate.cells):
            pair = checked_loads(geo, self._plate.law, rule)
            pts, W = rule.mapped(geo.triangle)
            data = [self.port.array(f"load/{i}/Q12/points", pts, "m"), self.port.array(f"load/{i}/Q12/W", W, "m2")]
            self.port.record(
                f"load/{i}/Q12", dict(rule=asdict(self.rule_ref), operands=[asdict(x) for x in data], offset=geo.offset)
            )
            yield from emit_loads(self.port, i, geo, self._plate.law, pair)

    def sample(self, model, plan, lifted_solution, sites):
        self._require(model, plan)
        return Recovery(self.port, self._plate).sample(model, plan, lifted_solution, sites)

    def independent(self, solution, external):
        return IndependentAction(self.port, solution, external)
