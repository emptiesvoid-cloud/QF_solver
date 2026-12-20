"""Private I4 execution and sealed results. Public BIS preflight remains closed."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from fractions import Fraction

from . import assembly, constraints, guards, solver
from .assembly import require
from .catalog import ExperimentalShellError
from .contracts import CheckEvidence, Decision, OperandRef, Reaction, ShellResult
from .factor_attestation import measured_quality
from .model_io import _canonical


def _factor_check(solution):
    t = solution.trace
    r = solution.reduction
    s = r.assembly.store
    options = s.json(t.engine_options)
    operands = (t.engine_options, t.engine_matrix, t.engine_rhs, t.raw_solution, *t.factor_checks)
    # A missing factorization cannot validate even an exact imposed solution.
    if not t.factor_checks:
        return CheckEvidence(
            s.scope, "factorization", operands, "NOT_RUN", None, None, None, None, ("NO_FACTOR_CAPTURE",)
        )
    roles = ["engine/quality", "engine/L"]
    if not r.decimal:
        roles += ["engine/U", "engine/perm_r", "engine/perm_c"]
    roles.append("engine/pivots")
    require([ref.role for ref in t.factor_checks] == roles, "Incomplete factor evidence")
    expected = "P0 LDLt" if r.decimal else "scipy._superlu.gstrf"
    require(options["engine"] == expected and options["nrhs"] == 1, "Unexpected engine")
    quality = s.json(t.factor_checks[0])
    require(Fraction(quality["pivot_min"]) > 0, "Invalid minimum pivot")
    peak = max(Fraction(quality[k]) for k in ("factor_defect", "structure_defect"))
    limit = Fraction(1, 10**10)
    measured = measured_quality(solution)
    # A recorded adverse result must stay adverse. No favorable summary
    # can attest its own factors, even with freshly recomputed links.
    if peak <= limit:
        require(_canonical(quality) == _canonical(measured), "Factor summary mismatch")
    return CheckEvidence(
        s.scope, "factorization", operands, "PASS" if peak <= limit else "FAIL", peak, peak, limit, None, ()
    )


def _reactions(r, values):
    a = r.assembly
    s = a.store
    support = sorted({i for row in r.affine.equations for i, _ in row})
    origin = a.model.request.geometry.origin if a.plate else (0.0, 0.0, 0.0)
    for i in support:
        addr = a.plan.addresses[i]
        unit = "N" if addr.dof in ("UX", "UY", "UZ", "w") else "N*m"
        ref = s.array(f"reaction/{i}", values[i : i + 1], unit)
        yield Reaction(s.scope, addr, ref, origin)


def _record(solution, result, decision):
    checks = []
    for check in result.checks:
        row = asdict(check)
        for k in ("lower", "upper", "limit"):
            if row[k] is not None:
                row[k] = str(row[k])
        checks.append(row)
    return dict(
        solution=asdict(solution.seal),
        checks=checks,
        reactions=[asdict(x) for x in result.reactions],
        warnings=result.warnings,
        decision=decision,
    )


@dataclass(frozen=True)
class NativeRun:
    solution: solver.Solution
    result: ShellResult
    decision: Decision
    seal: OperandRef

    def verify(self):
        self.solution.verify()
        a = self.solution.reduction.assembly
        require(self.result.system == self.solution.trace and not self.result.fields, "Different result system")
        factors = [item for item in self.result.checks if item.check == "factorization"]
        require(factors == [_factor_check(self.solution)], "Unverified factor decision")
        require(self.decision == guards.aggregate(self.result.checks, _required(a)), "Inconsistent guard decision")
        if a.plate is None:
            from .mitc4d.balance import verify_record
            from .mitc4d.projection import verify_system

            verify_system(self.solution)
            verify_record(a, self.result)
        for item in self.result.checks:
            for ref in item.operands:
                a.store.bytes(ref)
        for reaction in self.result.reactions:
            a.store.bytes(reaction.value)
        require(
            a.store.bytes(self.seal) == _canonical(_record(self.solution, self.result, self.decision)),
            "Result evidence mismatch",
        )

    def recover(self, sites, *, campaign_registry=None, attestation_id=None):
        """Recover specified (parent, site index) pairs from this sealed run.

        The original transaction and its decision remain unchanged. The returned
        object holds a separate committed recovery transaction and a ShellResult
        that retains the original trace, checks, reactions and warnings.
        """
        from .recovery import recover_native

        return recover_native(self, sites, campaign_registry=campaign_registry, attestation_id=attestation_id)

    def element_energies(self, *, campaign_registry=None, attestation_id=None):
        """Return work-conjugate element block energies from the sealed I4 state."""
        from .recovery import element_energies

        return element_energies(self, campaign_registry=campaign_registry, attestation_id=attestation_id)

    def hct3_integration_sites(self, parent):
        """Return the archived Q8 transverse integration sites of one parent."""
        from .recovery import hct3_integration_sites

        return hct3_integration_sites(self, parent)


def _required(a):
    names = ["factorization", "engine", "permuted", "reduced", "assembled", "balance"]
    if a.plate:
        names.extend(["independent_Q12", "closed_f8"])
        if a.plate.nx == 80:
            names.append("local192")
    else:
        names.append("strain")
    return names


def _finish(solution):
    r = solution.reduction
    a = r.assembly
    s = a.store
    t = solution.trace
    solution.verify()
    algebraic = guards.algebraic(solution)
    checks = [_factor_check(solution), *algebraic]
    physical = guards.physical(r, t.lifted_solution)
    checks.extend(physical.checks)
    history = guards.HISTORY if a.plate else guards.SHELL_HISTORY
    decision = guards.aggregate(checks, _required(a))
    warnings = history + tuple(x for c in checks for x in c.warnings)
    reactions = tuple(_reactions(r, s.values(physical.reactions)))
    result = ShellResult(t, tuple(checks), reactions, (), warnings)
    seal = s.record("result", _record(solution, result, decision))
    run = NativeRun(solution, result, decision, seal)
    run.verify()
    return run


def execute_native(model, *, allow_experimental, authority=None, q12=None, original=None):
    """Integrator entry only. One transaction, one selected kernel and one RHS."""
    if allow_experimental is not True:
        raise ExperimentalShellError(
            "CONSENT_REQUIRED", "allow_experimental", "Explicit True required", stage="consent"
        )
    assembly.preflight_native(model)
    a = assembly.assemble(model, authority=authority, q12=q12, original=original)
    try:
        r = constraints.reduce_system(a)
        run = _finish(solver.solve_reduced(r))
        # Commit preserves a complete adverse decision too. It is not approval.
        a.store.commit()
        return run
    except BaseException:
        a.store.abort()
        raise
