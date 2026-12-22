"""Experimental fixed-state HCT3 recovery into a separate evidence store."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math

import numpy as np

from .assembly import EvidenceStore, reference
from .catalog import require_release_family
from .contracts import DirectorBinding, NativeField, Scope, ShellResult, Site
from .hct3 import dofs, geometry, traces
from .mitc4d import MITC4DKernel
from .mitc4d.geometry import shape as quad_shape
from .model_io import _canonical
from .recovery_archive import ArchivedState


def hct3_integration_sites(run, parent):
    """Use stored quadrature barycentrics and weights, not a new integration rule."""
    from .results import NativeRun

    if not isinstance(run, NativeRun):
        raise TypeError("A NativeRun is required")
    run.verify()
    a = run.solution.reduction.assembly
    a.store.inventory()
    if a.plate is None or type(parent) is not int or not 0 <= parent < len(a.plan.cells):
        raise ValueError("An HCT3 parent is required")
    matches = [b for b in a.blocks if b.parent == parent and b.mechanism == "transverse"]
    if len(matches) != 1:
        raise ValueError("Missing transverse operator")
    detail = a.store.json(matches[0].operator)
    L = a.store.values(reference(detail["arrays"]["L"]))
    W = a.store.values(reference(detail["arrays"]["weights"]))
    if L.shape != (3, 64, 3) or W.shape != (3, 64) or np.any(W <= 0):
        raise ValueError("Invalid stored integration rule")
    result = []
    for k in range(3):
        vertices = a.plate.cells[parent].triangle.vertices(k)[[2, 0, 1]]
        determinant = abs(float(np.linalg.det(vertices[1:] - vertices[0])))
        if not math.isfinite(determinant) or determinant <= 0:
            raise ValueError("Invalid integration map")
        for i in range(64):
            physical = float(W[k, i])
            result.append(traces.physical_site(a.model, a.plan, a.plate, parent, 12 + k * 64 + i, k, L[k, i],
                                              kind="INTEGRATION_POINT", weights=(physical / determinant, physical)))
    return tuple(result)


def element_energies(run, *, campaign_registry=None, attestation_id=None):
    """Element energies in joules from I4 blocks, including stabilization.

    These are matrix work values, not pointwise energy-density integration.
    Each physical block is counted once with the signed local scatter.
    """
    from .results import NativeRun

    if not isinstance(run, NativeRun):
        raise TypeError("A NativeRun is required")
    from .public_results import _accepted_run
    a = _accepted_run(run, campaign_registry=campaign_registry, attestation_id=attestation_id)
    a.store.inventory()
    u = a.store.values(run.result.system.lifted_solution)
    # Read each verified contribution once, in the same order as the
    # producer. Cross-check the signed work against the canonical block
    # that supplied the triplets. CSR rounding is checked separately.
    rows = [[] for _ in a.plan.cells]
    for block in a.blocks:
        cell = a.plan.cells[block.parent]
        sl = slice(0, 9) if block.mechanism == "plane_drill" else slice(9, 27)
        state = u[np.asarray(cell.indices[sl])]
        local = state * np.asarray(cell.signs[sl])
        matrix = a.store.values(block.stiffness)
        canonical = a.store.values(reference(a.store.json(block.operator)["raw"]))
        value = _block_work(local, matrix)
        if value != _block_work(state, canonical):
            raise ValueError("HCT3 energy disagrees with assembled block")
        rows[cell.parent].append((block.mechanism, value))
    return tuple((i, tuple(items), math.fsum(value for _, value in items)) for i, items in enumerate(rows))


def _block_work(state, matrix):
    total = 0.5 * math.fsum(float(state[i]) * float(matrix[i, j]) * float(state[j])
                            for i in range(len(state)) for j in range(len(state)))
    if not math.isfinite(total):
        raise ArithmeticError("Nonfinite element work")
    return total


def _recovery_digest(source, fields):
    return hashlib.sha256(_canonical({"source_result": asdict(source.seal),
                                      "lifted_solution": asdict(source.result.system.lifted_solution),
                                      "fields": [asdict(field) for field in fields]})).hexdigest()


@dataclass(frozen=True)
class RecoveredNativeRun:
    """I4 result plus direct fields in a separate, committed transaction."""

    source: object
    result: ShellResult
    store: EvidenceStore
    digest: str
    requested: tuple
    approval: object | None

    def nodal_averages(self, mode="center", *, campaign_registry=None, attestation_id=None):
        """Return B2a-compatible means or explicit reasons for every node."""
        return nodal_averages(self, mode, campaign_registry=campaign_registry, attestation_id=attestation_id)

    def verify(self):
        self.source.verify()
        self.verify_fields()

    def verify_fields(self):
        """Check the field values against the verified solution, not just their new digest."""
        if not self.requested or not self.result.fields:
            raise ValueError("Missing recovery sites or fields")
        if self.source.decision != "PASS":
            raise ValueError("An adverse native decision cannot be recovered")
        original = self.source.result
        if (self.result.system, self.result.checks, self.result.reactions, self.result.warnings) != (
            original.system, original.checks, original.reactions, original.warnings
        ):
            raise ValueError("Changed native result")
        if self.store.scope != original.system.scope:
            raise ValueError("Mixed recovery scope")
        self.store.inventory()
        for field in self.result.fields:
            self.store.bytes(field.site.frame)
            if field.value is not None:
                self.store.bytes(field.value)
        if self.digest != _recovery_digest(self.source, self.result.fields):
            raise ValueError("Changed recovery evidence")
        a = self.source.solution.reduction.assembly
        require_release_family(a.model.request.selection, "recovery")
        lifted = original.system.lifted_solution
        args = (a.model, a.plan.scope, asdict(a.plan), lifted, a.store.bytes(lifted), self.requested)
        if a.plate is None:
            measured, _ = _sample_shell(self.approval, *args)
        else:
            if self.approval is not None:
                raise ValueError("Unexpected plate authority")
            _verify_archived_hct_sites(None, a.model, self.requested, verified_run=self.source)
            measured, _ = _sample_plate(*args)
        if self.result.fields != measured:
            raise ValueError("Fields differ from verified solution")


def recover_native(run, requested, *, campaign_registry=None, attestation_id=None):
    """Use the actual verified I4 run, never solve or mutate its store."""
    from .results import NativeRun

    if not isinstance(run, NativeRun):
        raise TypeError("A NativeRun is required")
    from .public_results import _accepted_run
    a = _accepted_run(run, campaign_registry=campaign_registry, attestation_id=attestation_id)
    approval = None
    if a.plate is None:
        from .campaign_authority import load_campaign_authority
        approval = load_campaign_authority(a.model, campaign_registry, attestation_id).approved
    requested = tuple(x if isinstance(x, Site) else tuple(x) for x in requested)
    if not requested:
        raise ValueError("No recovery sites")
    if a.plate is not None:
        validated = {}
        for item in requested:
            if isinstance(item, Site):
                if item.kind != "INTEGRATION_POINT":
                    raise ValueError("Use indexed I4 sites or archived integration points")
                if item.parent not in validated:
                    validated[item.parent] = hct3_integration_sites(run, item.parent)
                if item not in validated[item.parent]:
                    raise ValueError("Unrecognized integration site")
        # Do not keep the first 192-sites-per-parent cache alive during the
        # separate archive-bound comparison below.
        del validated
    inventory = a.store.inventory()  # Requires the original transaction to be committed.
    # Match the JSON representation used by the sealed I4 records (notably
    # array shapes are lists there, while OperandRef stores tuples).
    refs = {ref.role: json.loads(_canonical(asdict(ref))) for ref in inventory}
    if len(refs) != len(inventory):
        raise ValueError("Duplicate operand roles")
    payloads = {ref.sha256: a.store.bytes(ref) for ref in inventory}
    result_record = a.store.json(run.seal)
    solution_record = a.store.json(run.solution.seal)
    assembly_record = a.store.json(a.seal)
    lifted = run.result.system.lifted_solution
    state = ArchivedState(asdict(a.store.scope), result_record, solution_record, assembly_record,
                          asdict(lifted), a.store.bytes(lifted), refs, payloads)
    if a.plate is not None:
        fields, store = recover_hct3(state, a.model, requested, result_sha256=run.seal.sha256, _verified_run=run)
    else:
        fields, store = recover_mitc4d(state, a.model, requested, campaign_registry=campaign_registry,
                                       attestation_id=attestation_id, result_sha256=run.seal.sha256,
                                       _verified_run=run)
    original = run.result
    result = ShellResult(original.system, original.checks, original.reactions, fields, original.warnings)
    recovered = RecoveredNativeRun(run, result, store, _recovery_digest(run, fields), requested, approval)
    recovered.verify_fields()
    return recovered


def nodal_averages(recovered, mode="center", *, campaign_registry=None, attestation_id=None):
    """Average complete Q4 parent populations using the historical B2a frame.

    Only strains, curvatures, tied shear and face von Mises scalars are
    admissible. Center and corner populations are never mixed. Resultants and
    stress tensors are deliberately excluded.
    """
    from solveur.post.shell_nodal_frames import ShellRecoveryGeometry, _valid_frame, average_shell_contributions

    if not isinstance(recovered, RecoveredNativeRun):
        raise TypeError("A RecoveredNativeRun is required")
    from .public_results import _accepted_run
    _accepted_run(recovered.source, campaign_registry=campaign_registry, attestation_id=attestation_id)
    recovered.verify_fields()
    if mode not in ("center", "corner"):
        raise ValueError("Explicit center or corner sampling required")
    a = recovered.source.solution.reduction.assembly
    if a.plate is not None:
        raise ValueError("B2a averaging is not defined for HCT3")
    req = a.model.request
    index = {}
    for field in recovered.result.fields:
        site = field.site
        key = (site.parent, site.kind, site.index, site.face, field.name)
        if key in index:
            raise ValueError("Duplicate parent field")
        index[key] = field
    output = []
    for node, xyz in enumerate(req.nodes):
        parents = [i for i, element in enumerate(req.elements) if node in element.nodes]
        shell, locations, reasons = [], [], []
        sectors = {req.elements[p].sector for p in parents}
        if len(sectors) != 1:
            reasons.append("incompatible_sectors")
        for parent in parents:
            element = req.elements[parent]
            local = element.nodes.index(node)
            kind, site_index = ("ELEMENT_CENTER", 0) if mode == "center" else ("ELEMENT_CORNER", local)
            needed = [(None, "membrane_strain"), (None, "curvature"), (None, "shear_strain"),
                      ("+d", "face_von_mises"), ("-d", "face_von_mises")]
            selected = [index.get((parent, kind, site_index, face, name)) for face, name in needed]
            if any(field is None or field.value is None for field in selected):
                reasons.append("incomplete_parent_fields")
                continue
            center = selected[0].site
            if center.sector != element.sector or any(x.site.parent != parent for x in selected):
                reasons.append("incompatible_parent")
                continue
            frame = _valid_frame(recovered.store.json(center.frame).get("axes"))
            # The experimental model admits one homogeneous section per request.
            geo = ShellRecoveryGeometry(parent, req.selection.resolved_id.value, repr(req.material), frame,
                                        np.asarray([req.nodes[i] for i in element.nodes]), False)
            values = [recovered.store.values(x.value).tolist() for x in selected]
            contribution = dict(membrane_strain=values[0], curvature=values[1], shear_strain=values[2],
                                shell_top_von_mises=values[3], shell_bottom_von_mises=values[4])
            shell.append((geo, contribution))
            locations.append({"parent": parent, "kind": kind, "index": site_index,
                              "position_m": center.position, "weight": 1.0 / len(parents)})
        if reasons or len(shell) != len(parents) or not parents:
            output.append({"node": node, "kind": mode, "status": sorted(set(reasons or ["missing_parent"])),
                           "parents": parents, "locations": locations, "values": None})
            continue
        row = average_shell_contributions(node, np.asarray(xyz), shell, [])
        status = row["shell_recovery"]["status"]
        keys = ("membrane_strain", "curvature", "shear_strain", "shell_top_von_mises", "shell_bottom_von_mises")
        output.append({"node": node, "kind": mode, "status": status, "parents": parents,
                       "locations": locations, "axes": row["shell_recovery"].get("axes"),
                       "values": {key: row[key] for key in keys} if status == "defined" else None})
    return tuple(output)



def _verify_archive_chain(state, *, result_sha256, require_local192=False):
    """Follow authenticated result -> solution -> reduction -> assembly and lifted bytes."""
    if not isinstance(state, ArchivedState):
        raise TypeError("An archived state is required")
    def linked(ref, expected=None):
        if not isinstance(ref, dict) or state.refs.get(ref.get("role")) != ref:
            raise ValueError("Unbound archived reference")
        payload = state.payloads.get(ref.get("sha256"))
        if not isinstance(payload, bytes) or hashlib.sha256(payload).hexdigest() != ref["sha256"]:
            raise ValueError("Archived operand digest mismatch")
        if expected is not None and payload != _canonical(expected):
            raise ValueError("Archived record differs from linked bytes")
        return payload
    result_ref = state.refs.get("result")
    if (not isinstance(result_sha256, str) or len(result_sha256) != 64
            or not isinstance(result_ref, dict) or result_ref.get("sha256") != result_sha256):
        raise ValueError("An independently pinned result digest is required")
    linked(result_ref, state.result)
    if state.result.get("decision") != "PASS":
        raise ValueError("An adverse archived decision cannot be recovered")
    checks = state.result.get("checks")
    if not isinstance(checks, list) or any(not isinstance(c, dict) for c in checks):
        raise ValueError("Archived checks missing")
    from .guards import combine, required_names
    formulation = state.scope.get("selection", {}).get("formulation")
    if formulation not in ("QF-MITC4D", "QF-HCT3"):
        raise ValueError("Unknown archived formulation")
    required = required_names(plate=formulation == "QF-HCT3", local192=require_local192)
    if combine([(c.get("check"), c.get("decision")) for c in checks], required) != "PASS":
        raise ValueError("Archived PASS lacks required passing checks")
    reference_fields = {"role", "sha256", "shape", "representation", "unit", "frame"}
    for check in checks:
        operands = check.get("operands")
        if (not isinstance(operands, (list, tuple)) or not operands
                or any(not isinstance(ref, dict) or set(ref) != reference_fields for ref in operands)):
            raise ValueError("Archived check lacks valid operand evidence")
        name = check["check"]
        roles_in_check = [ref["role"] for ref in operands]
        if name in {"engine", "permuted", "reduced", "assembled", "strain"} and "guard/" + name not in roles_in_check:
            raise ValueError("Archived guard proof missing")
        if name == "balance" and "mechanics" not in roles_in_check:
            raise ValueError("Archived mechanics proof missing")
        if name in {"closed_f8", "local192"} and name not in roles_in_check:
            raise ValueError("Archived HCT proof missing")
        if name == "independent_Q12" and not any(role.endswith("/virtual/proof") for role in roles_in_check):
            raise ValueError("Archived Q12 proof missing")
    linked(state.result["solution"], state.solution)
    trace = state.solution.get("trace")
    trace_refs = ("raw", "stored", "load", "reduced", "reduced_load", "scaling", "engine_matrix",
                  "engine_rhs", "engine_options", "raw_solution", "lifted_solution")
    if (not isinstance(trace, dict) or any(not isinstance(trace.get(name), dict)
            or set(trace[name]) != reference_fields for name in trace_refs)
            or not isinstance(trace.get("factor_checks"), (list, tuple))):
        raise ValueError("Archived engine trace incomplete")
    options = json.loads(linked(trace["engine_options"]))
    if options.get("engine") == "scipy._superlu.gstrf":
        expected_factor_roles = ["engine/quality", "engine/L", "engine/U", "engine/perm_r", "engine/perm_c", "engine/pivots"]
    elif options.get("engine") == "P0 LDLt":
        expected_factor_roles = ["engine/quality", "engine/L", "engine/pivots"]
    else:
        raise ValueError("Archived engine is unrecognized")
    factors = trace["factor_checks"]
    if options.get("nrhs") != 1 or any(not isinstance(ref, dict) for ref in factors) or [ref.get("role") for ref in factors] != expected_factor_roles:
        raise ValueError("Archived factor evidence incomplete")
    factor_check = next(c for c in checks if c["check"] == "factorization")
    expected_operands = [trace["engine_options"], trace["engine_matrix"], trace["engine_rhs"], trace["raw_solution"], *factors]
    if _canonical(factor_check["operands"]) != _canonical(expected_operands):
        raise ValueError("Archived factor check operands differ")
    reduction = json.loads(linked(state.solution["reduction"]))
    if (not isinstance(reduction.get("operands"), list) or len(reduction["operands"]) != 8
            or any(not isinstance(ref, dict) or set(ref) != reference_fields for ref in reduction["operands"][:7])):
        raise ValueError("Archived reduction operands incomplete")
    linked(reduction["assembly"], state.assembly)
    inventory_ref = state.assembly["refs"][-1]
    inventory = json.loads(linked(inventory_ref))
    if not isinstance(inventory, list) or any(not isinstance(item, dict) for item in inventory):
        raise ValueError("Invalid producer inventory")
    roles = [item.get("role") for item in inventory]
    if len(set(roles)) != len(roles):
        raise ValueError("Duplicate producer inventory role")
    for item in inventory:
        linked(item)
    if state.scope.get("selection", {}).get("formulation") == "QF-MITC4D":
        for role in ("authority", "director_source"):
            ref = state.refs.get(role)
            if ref is None or sum(item == ref for item in inventory) != 1:
                raise ValueError(f"{role} is not in the sealed producer inventory")
            linked(ref)
    lifted = state.solution["trace"]["lifted_solution"]
    if _canonical(lifted) != _canonical(state.lifted_ref):
        raise ValueError("Archived lifted reference differs from solution")
    if linked(lifted) != state.lifted_bytes:
        raise ValueError("Archived lifted bytes differ from solution")
    # Guards and factorization evidence are produced after the producer
    # inventory. Follow all structured operand references, including nested
    # sparse-matrix components and JSON evidence, without copying their bytes.
    visited = set()
    role_set = set(roles)
    def visit(value):
        if isinstance(value, dict):
            if set(value) == reference_fields:
                role = value.get("role")
                if role in visited:
                    if state.refs.get(role) != value:
                        raise ValueError("Inconsistent archived reference")
                    return
                visited.add(role)
                payload = linked(value)
                # Every producer payload was already checked above. Avoid
                # decoding large model/source JSON merely to visit it again.
                if (role not in role_set and role != "producer/inventory"
                        and value.get("representation") in ("json/1", "json-utf8", "i4/json")):
                    visit(json.loads(payload))
                return
            for child in value.values():
                visit(child)
        elif isinstance(value, (list, tuple)):
            for child in value:
                visit(child)
    for record in (state.result, state.solution, reduction, state.assembly):
        visit(record)




def _verified_archive_run(state, model, result_sha256, existing=None):
    """Use native seal/operand verification and bind each guard to its system."""
    from .recovery_archive import restore_native_run
    from .results import NativeRun, _factor_check
    run = restore_native_run(state, model) if existing is None else existing
    if type(run) is not NativeRun or run.seal.sha256 != result_sha256:
        raise ValueError("Archived native result does not match trusted pin")
    run.verify()
    solution = run.solution
    r, t = solution.reduction, solution.trace
    a = r.assembly
    if a.model.semantic_sha256 != model.semantic_sha256 or run.decision != "PASS":
        raise ValueError("Archived native model or decision differs")
    if (t.raw != a.raw or t.stored != a.stored or t.load != a.load
            or t.reduced != r.kr or t.reduced_load != r.fr or t.scaling != r.scale):
        raise ValueError("Archived trace differs from assembly or reduction")
    checks = {check.check: check for check in run.result.checks}
    if len(checks) != len(run.result.checks) or checks.get("factorization") != _factor_check(solution):
        raise ValueError("Archived factorization evidence differs from the native engine")
    prefixes = {
        "engine": (t.engine_matrix, t.engine_rhs, t.raw_solution),
        "permuted": (r.kp, r.fp, solution.permuted),
        "reduced": (r.kr, r.fr, solution.free),
        "assembled": (a.stored, t.lifted_solution, a.load, r.seal),
        "balance": (t.lifted_solution, a.load),
    }
    if a.plate is None:
        prefixes["strain"] = (a.seal, t.lifted_solution, a.load)
    else:
        prefixes["independent_Q12"] = (t.lifted_solution, a.f12, a.rule)
        q12 = checks.get("independent_Q12")
        if q12 is None or len(q12.operands) != 5 or q12.operands[4].role != "virtual/reads":
            raise ValueError("Archived Q12 read evidence missing")
        prefixes["closed_f8"] = (t.lifted_solution, a.load, q12.operands[3])
        if a.plate.nx == 80:
            prefixes["local192"] = (t.lifted_solution, a.load, a.seal)
    for name, prefix in prefixes.items():
        check = checks.get(name)
        if check is None or check.decision != "PASS" or tuple(check.operands[:len(prefix)]) != prefix:
            raise ValueError("Archived guard operands differ from the native system: " + name)
    balance = checks["balance"].operands
    if len(balance) != 4 or balance[2].role != "reactions" or balance[3].role != "mechanics":
        raise ValueError("Archived balance operands incomplete")
    from fractions import Fraction
    def compare_bounds(check, bounds):
        try:
            lower = None if bounds["lower"] is None else Fraction(bounds["lower"])
            upper = None if bounds["upper"] is None else Fraction(bounds["upper"])
            if (bounds["status"] != check.decision or lower != check.lower or upper != check.upper
                    or check.limit != Fraction(1, 100000000) or lower is None or upper is None
                    or lower < 0 or lower > upper or upper > check.limit):
                raise ValueError("Archived guard bounds differ: " + check.check)
        except (KeyError, TypeError, ZeroDivisionError) as exc:
            raise ValueError("Archived guard bounds missing: " + check.check) from exc
    for name in ("engine", "permuted", "reduced", "assembled", "strain", "closed_f8", "local192"):
        if name in checks:
            compare_bounds(checks[name], a.store.json(checks[name].operands[-1])["bounds"])
    metrics = a.store.json(balance[-1])["metrics"]
    gaps = metrics.get("gaps", {})
    if (metrics.get("status") != "PASS" or not gaps or any(value is None for value in gaps.values())
            or max(Fraction(value) for value in gaps.values()) != checks["balance"].upper
            or checks["balance"].lower != checks["balance"].upper
            or checks["balance"].limit != Fraction(1, 100000000)
            or checks["balance"].upper < 0 or checks["balance"].upper > checks["balance"].limit):
        raise ValueError("Archived balance evidence differs")
    if a.plate is not None:
        q12 = checks["independent_Q12"]
        proof = a.store.json(q12.operands[3])
        readings = proof.get("readings", {})
        if (set(readings) != {"q12", "closed", "split"}
                or any(x.get("status") != "PASS" or x.get("lower") is None or x.get("upper") is None
                       or Fraction(x["lower"]) < 0 or Fraction(x["lower"]) > Fraction(x["upper"])
                       or Fraction(x["upper"]) > Fraction(1, 100000000) for x in readings.values())):
            raise ValueError("Archived Q12 readings incomplete")
        compare_bounds(q12, readings["q12"])
        reads = a.store.json(q12.operands[4])
        expected = {_canonical(asdict(ref)) for ref in (t.lifted_solution, a.f12, a.rule)}
        if not isinstance(reads, list) or len(reads) != 3 or {_canonical(item) for item in reads} != expected:
            raise ValueError("Archived Q12 read set differs")
    return run


def _verify_archived_hct_sites(state, model, requested, verified_run=None):
    """Accept only integration sites reconstructed from the verified native archive."""
    explicit = [site for site in requested if isinstance(site, Site)]
    if not explicit:
        return
    if any(site.kind != "INTEGRATION_POINT" for site in explicit):
        raise ValueError("Use indexed I4 sites or archived integration points")
    from .recovery_archive import restore_native_run
    restored = restore_native_run(state, model) if verified_run is None else verified_run
    admitted = {}
    for site in explicit:
        if site.parent not in admitted:
            admitted[site.parent] = hct3_integration_sites(restored, site.parent)
        if site not in admitted[site.parent]:
            raise ValueError("Unrecognized integration site")


def recover_hct3(state: ArchivedState, model, requested, *, result_sha256=None, _verified_run=None):
    """Recover specific (parent, site-index) pairs from an authenticated I4 state.

    The producer plan is rebuilt and compared to the sealed I4 plan before
    evaluating any field. Results are staged in a separate store; the I4 store
    and its result decision are never modified. No smoothing is performed.
    """
    if not isinstance(state, ArchivedState) or not model.request.selection.plate:
        raise ValueError("An HCT3 archived state and model are required")
    _verify_archive_chain(state, result_sha256=result_sha256, require_local192=geometry.certify(model).nx == 80)
    verified = _verified_archive_run(state, model, result_sha256, existing=_verified_run)
    requested = tuple(requested)
    _verify_archived_hct_sites(state, model, requested, verified_run=verified)
    s = state.scope
    if model.semantic_sha256 != s["semantic_sha256"]:
        raise ValueError("Request differs from archived state")
    scope = Scope(model.request.selection, s["semantic_sha256"], s["kernel_revision"],
                  s["storage_revision"], s["recovery_revision"], s["domain_revision"])
    if _canonical(asdict(scope)) != _canonical(s):
        raise ValueError("Scope mismatch")
    return _sample_plate(model, scope, state.assembly["plan"], reference(state.lifted_ref), state.lifted_bytes, requested)


def _sample_plate(model, scope, recorded_plan, lifted, data, requested):
    store = EvidenceStore(scope)
    port = dofs.Port(scope, store.write, store)
    plate = geometry.certify(model)
    plan = dofs.make_plan(model, plate, port)
    if _canonical(asdict(plan)) != _canonical(recorded_plan):
        raise ValueError("Rebuilt plan differs from I4")
    store.write(lifted, data)
    sites = []
    for item in requested:
        if isinstance(item, Site):
            sites.append(item)
            continue
        parent, index = item
        if type(parent) is not int or type(index) is not int or not 0 <= parent < len(plan.cells):
            raise ValueError("Unknown parent")
        cell = plan.cells[parent]
        if not 0 <= index < len(cell.sites):
            raise ValueError("Unknown site")
        sites.append(cell.sites[index])
    fields = tuple(traces.Recovery(port, plate).sample(model, plan, lifted, tuple(sites)))
    store.commit()
    return fields, store


def recover_mitc4d(state: ArchivedState, model, requested, *, campaign_registry=None, attestation_id=None, result_sha256=None, _verified_run=None):
    """Recover specified I4 Q4 sites with the sealed source and explicit N/D."""
    if not isinstance(state, ArchivedState) or model.request.selection.plate:
        raise ValueError("An MITC4D archived state and model are required")
    _verify_archive_chain(state, result_sha256=result_sha256)
    require_release_family(model.request.selection, "archive")
    _verified_archive_run(state, model, result_sha256, existing=_verified_run)
    s = state.scope
    if model.semantic_sha256 != s["semantic_sha256"]:
        raise ValueError("Request differs from archived state")
    scope = Scope(model.request.selection, s["semantic_sha256"], s["kernel_revision"],
                  s["storage_revision"], s["recovery_revision"], s["domain_revision"])
    if _canonical(asdict(scope)) != _canonical(s):
        raise ValueError("Scope mismatch")
    src_ref = state.refs["director_source"]
    src = state.payloads[src_ref["sha256"]]
    chart_ref = state.assembly["plan"]["cells"][0]["reference_coordinates"]
    if state.refs.get(chart_ref["role"]) != chart_ref:
        raise ValueError("Unbound source chart")
    chart = json.loads(state.payloads[chart_ref["sha256"]])
    from .campaign_authority import load_campaign_authority
    authority = load_campaign_authority(model, campaign_registry, attestation_id)
    approval = authority.approved
    authority_ref = state.refs.get("authority")
    if (approval.scope != scope or approval.expected != DirectorBinding(**chart["source"])
            or approval.source_record != src or authority_ref is None
            or state.payloads.get(authority_ref["sha256"]) != _canonical(authority.verify(model))):
        raise ValueError("Archived authority does not match approved registry")
    return _sample_shell(approval, model, scope, state.assembly["plan"], reference(state.lifted_ref),
                         state.lifted_bytes, requested)


def _sample_shell(approval, model, scope, recorded_plan, lifted, data, requested):
    store = EvidenceStore(scope)
    kernel = MITC4DKernel(approval, store.write, store)
    plan = kernel.plan(model)
    if _canonical(asdict(plan)) != _canonical(recorded_plan):
        raise ValueError("Rebuilt plan differs from I4")
    store.write(lifted, data)
    sites = []
    for parent, index in requested:
        if type(parent) is not int or type(index) is not int or not 0 <= parent < len(plan.cells):
            raise ValueError("Unknown parent")
        if not 0 <= index < len(plan.cells[parent].sites):
            raise ValueError("Unknown site")
        sites.append(plan.cells[parent].sites[index])
    fields = list(kernel.sample(model, plan, lifted, tuple(sites)))
    q = np.frombuffer(data, dtype="<f8")
    for site in sites:
        interpolation = quad_shape(np.asarray([site.natural]))[0][0]
        local = q[np.asarray(plan.cells[site.parent].indices)].reshape(4, 6)
        sampled = interpolation @ local
        for name, value, unit in (("displacement", sampled[:3], "m"), ("rotation", sampled[3:], "rad")):
            ref = store.array(f"kinematics/{site.parent}/{site.kind}/{site.index}/{name}",
                              np.asarray(value, dtype="<f8"), unit)
            fields.append(NativeField(scope, name, site, ref, None, site.kind != "ELEMENT_CENTER"))
    store.commit()
    return tuple(fields), store
