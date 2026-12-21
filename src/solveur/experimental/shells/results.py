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
        """Recompute all mandatory guards even when the sealed status is adverse."""
        from .validation import checked_solution

        expected = _derive(checked_solution(self.solution), reading=True)
        require(self.result == expected.result and self.decision == expected.decision
                and self.seal == expected.seal, "Native result differs from mechanical replay")
        store = self.solution.reduction.assembly.store
        require(store.bytes(self.seal) == _canonical(_record(self.solution, self.result, self.decision)),
                "Result evidence mismatch")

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
    return guards.required_names(plate=a.plate is not None, local192=bool(a.plate and a.plate.nx == 80))


def _derive(solution, *, reading):
    """The sole decision path for production and immutable readback."""
    from .validation import legacy_work, verify_inputs

    r = solution.reduction
    a = r.assembly
    s = a.store
    t = solution.trace
    solution.verify()
    algebraic = guards.algebraic(solution)
    checks = [_factor_check(solution), *algebraic]
    physical = guards.physical(r, t.lifted_solution, legacy=reading and legacy_work(a))
    # No result can be sealed until the full load and constraints are proven,
    # including components invisible to the free-space residual and work.
    verify_inputs(solution)
    checks.extend(physical.checks)
    history = guards.HISTORY if a.plate else guards.SHELL_HISTORY
    decision = guards.aggregate(checks, _required(a))
    warnings = history + tuple(x for c in checks for x in c.warnings)
    reactions = tuple(_reactions(r, s.values(physical.reactions)))
    result = ShellResult(t, tuple(checks), reactions, (), warnings)
    seal = s.record("result", _record(solution, result, decision))
    return NativeRun(solution, result, decision, seal)


def _finish(solution):
    run = _derive(solution, reading=False)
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
