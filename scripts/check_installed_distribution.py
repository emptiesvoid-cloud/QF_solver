"""Check a non-editable installed wheel without a global mechanical solve.

Run from outside the checkout with the installed environment's Python. This is
software evidence, not M2-J or a scientific qualification campaign.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.metadata as metadata
from importlib.resources import files
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from dataclasses import replace

import qf_solver as qf
import solveur
from solveur.compatibility import preflight as legacy_preflight
from solveur.core.assembly.assembler import GlobalAssembler
from solveur.core.router import AnalysisRouter
from solveur.experimental.shells import assembly as shell_assembly, solver as shell_solver
from solveur.experimental.shells.hct3 import q12, resources


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def forbidden(*args, **kwargs):
    raise AssertionError("Forbidden global assembly or solver entry")


def under_prefix(path: Path) -> bool:
    return path.resolve().is_relative_to(Path(sys.prefix).resolve())


def check_record(dist):
    checked = 0
    for item in dist.files or ():
        path = Path(dist.locate_file(item))
        if not under_prefix(path):
            raise AssertionError(f"Distribution entry outside environment: {path}")
        if item.hash is None:
            continue
        data = path.read_bytes()
        if item.size != len(data):
            raise AssertionError(f"RECORD size mismatch: {item}")
        digest = hashlib.new(item.hash.mode, data).digest()
        encoded = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
        if encoded != item.hash.value:
            raise AssertionError(f"RECORD hash mismatch: {item}")
        checked += 1
    if not checked:
        raise AssertionError("No hashed RECORD entries")
    return checked


def check_shells(examples: Path, temp: Path):
    identities = {
        "experimental_shell_hct3_inspect.json": "QF-HCT3",
        "experimental_shell_mitc4d_n_inspect.json": "QF-MITC4D-N",
        "experimental_shell_mitc4d_d_inspect.json": "QF-MITC4D-D",
    }
    results = {}
    for name, identity in identities.items():
        source = examples / name
        original = source.read_bytes()
        model = qf.load_experimental_model(source)
        assert model.source_bytes == original and model.source_sha256 == sha(original)
        try:
            qf.inspect_experimental_model(replace(model, source_bytes=original + b" "))
        except qf.ExperimentalShellError as exc:
            assert exc.code == "INTEGRITY"
        else:
            raise AssertionError("Altered source bytes were accepted")
        inspection = qf.inspect_experimental_model(model)
        assert inspection.resolved_id.value == identity
        assert inspection.maturity == ("EXPERIMENTAL" if identity == "QF-HCT3" else "RESEARCH")
        assert not inspection.available and not inspection.domain_verified
        assert inspection.qualification == "NONE"
        assert inspection.status.value == (
            "HCT_DOMAIN_NOT_ADMITTED" if identity == "QF-HCT3" else "MITC4D_PUBLIC_EXCLUDED"
        )
        copy = temp / name
        qf.save_experimental_model(model, copy)
        again = qf.load_experimental_model(copy)
        assert model.semantic_sha256 == again.semantic_sha256
        assert source.read_bytes() == original
        try:
            qf.solve_experimental_model(model, allow_experimental=True)
        except qf.ExperimentalShellError as exc:
            assert exc.code == inspection.status.value and exc.stage == "preflight"
        else:
            raise AssertionError("Closed public service unexpectedly executed")
        try:
            qf.preflight_model(model)
        except qf.ExperimentalShellError as exc:
            assert exc.code == "WRONG_INTERFACE"
        else:
            raise AssertionError("Experimental input entered legacy preflight")
        results[identity] = {"inspection": inspection.status.value, "maturity": inspection.maturity,
                             "semantic_sha256": model.semantic_sha256,
                             "source_sha256": sha(original), "public_solve": "REFUSED"}
        if identity != "QF-HCT3":
            from solveur.experimental.shells import campaign_authority
            untrusted = temp / (identity + "-untrusted-registry.json")
            untrusted.write_text("{}", encoding="utf-8")
            try:
                qf.solve_experimental_model(model, allow_experimental=True,
                                            campaign_registry=untrusted, attestation_id="not-approved")
            except qf.ExperimentalShellError as exc:
                assert exc.code == "MITC4D_PUBLIC_EXCLUDED" and exc.stage == "preflight"
            else:
                raise AssertionError("A registry argument opened the excluded route")
            try:
                campaign_authority.load_campaign_authority(model, untrusted, "not-approved")
            except qf.ExperimentalShellError as exc:
                assert exc.code == "CAMPAIGN_ATTESTATION_REFUSED"
            else:
                raise AssertionError("Unapproved registry unexpectedly accepted")
            results[identity]["untrusted_registry"] = "REFUSED"
            data = model.to_dict()
            data["materials"]["skin"]["t"] = 0.002
            data["loads"] = [{"node": 1, "dof": "UZ", "value": -1.0}]
            thin = qf.experimental_model_from_dict(data)
            try:
                qf.solve_experimental_model(thin, allow_experimental=True)
            except qf.ExperimentalShellError as exc:
                assert exc.code == "THIN_ROUTE_NOT_ADMITTED"
            else:
                raise AssertionError("Thin transverse model unexpectedly admitted")
            results[identity]["thin_guard"] = "THIN_ROUTE_NOT_ADMITTED"
    return results


def check_hct_engine_boundary(examples: Path):
    """Check public exclusion and the private technical preflight without assembly."""
    source = examples / "experimental_shell_hct3_b1.json"
    raw = source.read_bytes()
    assert sha(raw) == "e3e5cc55ccf17a16055e4d290e5674c01a1d5916389569a83b46dc05bd5c4ec6"
    model = qf.load_experimental_model(source)
    inspection = qf.inspect_experimental_model(model)
    assert inspection.status is qf.ShellAvailability.HCT_PUBLIC_EXCLUDED
    assert not inspection.available and not inspection.domain_verified and inspection.qualification == "NONE"
    for consent in (False, None, 1):
        try:
            qf.solve_experimental_model(model, allow_experimental=consent)
        except qf.ExperimentalShellError as exc:
            assert exc.code == "CONSENT_REQUIRED" and exc.stage == "consent"
        else:
            raise AssertionError("HCT3 execution must require explicit consent")
    try:
        qf.solve_experimental_model(model, allow_experimental=True)
    except qf.ExperimentalShellError as exc:
        assert exc.code == "HCT_PUBLIC_EXCLUDED" and exc.stage == "preflight"
    else:
        raise AssertionError("Excluded HCT3 public route unexpectedly executed")
    technical = shell_assembly.preflight_native(model)
    assert technical.status is qf.ShellAvailability.HCT_NATIVE_CANDIDATE
    assert technical.qualification == "NONE"
    assert hasattr(qf, "recover_experimental_shell") and hasattr(qf, "save_experimental_result")

    # The private integrator is exercised only against inert doubles. This is
    # a software wiring check, not an actual assembly, factorization or solve.
    from solveur.experimental.shells import constraints, results
    events = []

    class ReachedEngine(Exception):
        pass

    class Store:
        def abort(self):
            events.append("abort")

    class AssemblyDouble:
        store = Store()

    a = AssemblyDouble()
    a.model = model

    class ReductionDouble:
        assembly, decimal = a, False
        B, b = object(), object()

        def verify(self):
            events.append("reduction-verify-double")

    r = ReductionDouble()

    def assembly_double(actual, *, authority, q12, original):
        assert actual is model and authority is None and original == raw and sha(q12) == q12_digest
        events.append("assembly-double")
        return a

    def reduction_double(actual):
        assert actual is a
        events.append("reduction-double")
        return r

    def engine_double(store, matrix, rhs):
        assert store is a.store and matrix is r.B and rhs is r.b
        events.append("binary-engine-boundary")
        raise ReachedEngine

    q12_digest = q12.RULE_SHA
    saved = shell_assembly.assemble, constraints.reduce_system, shell_solver.binary_engine
    try:
        shell_assembly.assemble = assembly_double
        constraints.reduce_system = reduction_double
        shell_solver.binary_engine = engine_double
        try:
            results.execute_native(model, allow_experimental=True, q12=resources.sealed_q12_bytes(), original=raw)
        except ReachedEngine:
            pass
        else:
            raise AssertionError("Private doubled engine boundary was not reached")
    finally:
        shell_assembly.assemble, constraints.reduce_system, shell_solver.binary_engine = saved
    assert events == ["assembly-double", "reduction-double", "reduction-verify-double", "binary-engine-boundary", "abort"]
    return {"status": "PASS", "source_sha256": sha(raw), "public": "HCT_PUBLIC_EXCLUDED",
            "private_technical_preflight": technical.status.value, "private_events": events,
            "global_assembly": "DOUBLED", "solve": "NOT_RUN"}


def check_campaign_engine_boundaries(examples: Path, temp: Path):
    """A valid synthetic binding must never unlock N/D, even with consent."""
    from dataclasses import asdict
    from types import MappingProxyType
    from solveur.experimental.shells import campaign_authority, mitc4d, results
    from solveur.experimental.shells.contracts import DirectorBinding, Scope
    from solveur.experimental.shells.model_io import _canonical, verified_document

    approved_before = campaign_authority.APPROVED_REGISTRIES
    output = {}
    for variant in ("N", "D"):
        model = qf.load_experimental_model(examples / ("experimental_shell_mitc4d_" + variant.lower() + "_inspect.json"))
        doc = verified_document(model)
        local, origin = doc["nodes"], [0.0, 0.0, 0.0]
        source = _canonical(dict(mesh={k: doc[k] for k in ("units", "nodes", "elements")},
                                 atlas=doc["geometry"], axes="global", units="SI", map="translation",
                                 local=local, origin=origin, precision="source binary64", seam="one smooth sector"))
        binding = DirectorBinding.observed(model, source)
        scope = Scope(model.request.selection, model.semantic_sha256, mitc4d.KERNEL_REVISION,
                      shell_assembly.STORAGE, mitc4d.RECOVERY_REVISION)
        envelope = dict(scope=asdict(scope), binding=asdict(binding), local=local, origin=origin)
        entry = dict(id="synthetic", variant=variant, semantic_sha256=model.semantic_sha256,
                     kernel_revision=scope.kernel_revision, storage_revision=scope.storage_revision,
                     recovery_revision=scope.recovery_revision, domain_revision=scope.domain_revision,
                     binding=asdict(binding), source_record_b64=base64.b64encode(source).decode("ascii"),
                     local_nodes=local, origin=origin, authority_sha256=sha(_canonical(envelope)),
                     checks=["synthetic wiring test only"], provenance="not a D review or an Owner approval",
                     producer_evidence=[dict(description="synthetic fixture only", sha256="1" * 64)])
        registry = dict(schema="qf.m2j.director-registry/1", campaign="M2-J", issuer="M2-I1-BIS-D",
                        owner_approval="synthetic test pin only", entries=[entry])
        raw = _canonical(registry)
        path = temp / ("synthetic-registry-" + variant + ".json")
        path.write_bytes(raw)
        # main() has already made assembly and both engines fatal. Authenticate
        # the test input separately so rejection cannot hide a broken fixture.
        try:
            campaign_authority.APPROVED_REGISTRIES = MappingProxyType({sha(raw): "synthetic test pin only"})
            authority = campaign_authority.load_campaign_authority(model, path, "synthetic")
            assert authority.verify(model)["campaign_authority"]["registry_sha256"] == sha(raw)
            refusals = {}
            for route, call, options in (
                ("public", qf.solve_experimental_model, dict(campaign_registry=path, attestation_id="synthetic")),
                ("native", results.execute_native, dict(authority=authority, original=model.source_bytes)),
            ):
                try:
                    call(model, allow_experimental=True, **options)
                except qf.ExperimentalShellError as exc:
                    assert exc.code == "MITC4D_PUBLIC_EXCLUDED" and exc.stage == "preflight"
                    refusals[route] = exc.code
                else:
                    raise AssertionError(f"Excluded {variant} entered {route} execution")
        finally:
            campaign_authority.APPROVED_REGISTRIES = approved_before
        output[variant] = {"status": "PASS", "trust": "SYNTHETIC TEST ONLY", "refusals": refusals,
                           "assembly": "NOT_ENTERED", "solve": "NOT_RUN"}
    assert campaign_authority.APPROVED_REGISTRIES is approved_before
    return output


def check_existing_exact_options(examples: Path):
    """Check opt-in adapters and their bounds; stop before assembly."""
    from solveur.core.nonlinear.robustness import NonlinearRobustnessOptions
    from solveur.core.solvers.static import LinearStaticSolver
    from solveur.experimental.eas_residual import experimental_acceptance

    class BeforeAssembly(Exception):
        pass

    class Validator:
        def validate(self, model):
            raise BeforeAssembly

    model = qf.load_model(examples / "hex8_eas_inspect.json")
    model.analysis.parameters["experimental_eas_exact_residual_acceptance"] = True
    solver = object.__new__(LinearStaticSolver)
    solver.validator, solver.linear_solver = Validator(), object()
    events = []
    original = experimental_acceptance.ExperimentalExactLinearSolver
    try:
        experimental_acceptance.ExperimentalExactLinearSolver = lambda: events.append("eas-adapter") or object()
        try:
            solver.solve(model)
        except BeforeAssembly:
            pass
        else:
            raise AssertionError("Expected the pre-assembly boundary")
    finally:
        experimental_acceptance.ExperimentalExactLinearSolver = original
    assert events == ["eas-adapter"]
    options = NonlinearRobustnessOptions.from_parameters({"experimental_newton_exact_residual": True,
        "experimental_newton_exact_residual_profile": "f36_hammer4", "experimental_newton_exact_residual_max_checks": 48})
    assert options.exact_residual and options.exact_residual_profile == "f36_hammer4"
    return {"eas_adapter": "REACHED_BEFORE_ASSEMBLY", "newton_profile": options.exact_residual_profile,
            "solve": "NOT_RUN"}


def check_legacy(examples: Path, temp: Path):
    names = ("tet4_static.json", "tet10_static.json", "hex8_g06_static.json", "hex20_g06_static.json",
             "mitc3_shell_static.json", "mitc4_shell_static.json", "tet4_transient_dynamic.json",
             "tet4_harmonic_response.json", "tet4_nonlinear_static.json", "hex8_eas_inspect.json")
    report = {}
    for name in names:
        model = qf.load_model(examples / name)
        types = [item.type for item in model.elements]
        out = temp / ("legacy-" + name)
        qf.save_model(model, out)
        again = qf.load_model(out)
        assert [item.type for item in again.elements] == types
        assert (again.analysis.type, again.analysis.method) == (model.analysis.type, model.analysis.method)
        decision = qf.preflight_model(model)
        report[name] = {"types": sorted(set(types)), "analysis": model.analysis.type,
                        "method": model.analysis.method, "preflight": decision.status}
    frozen = examples / "j7_hex8_l1_16" / "model.json"
    assert sha(frozen.read_bytes()) == "827bd5cdad860fd9d52097f170b871be7a95a7c4d0e5d7f420769b8efb8a150a"
    model = qf.load_model(frozen)
    assert set(item.type for item in model.elements) == {"HEX8_L1_EXPERIMENTAL"}
    report["j7_hex8_l1_16/model.json"] = {"preflight": qf.preflight_model(model).status,
                                           "sha256": sha(frozen.read_bytes())}
    hex20 = examples / "hex20_regular_l2" / "regular-l2.json"
    assert sha(hex20.read_bytes()) == "97b589bd793697c5d6513cf390bb250459f66b0d4fa3f5fc8491ba436ba3eb78"
    assert set(item.type for item in qf.load_model(hex20).elements) == {"HEX20"}
    report["hex20_regular_l2/regular-l2.json"] = {"sha256": sha(hex20.read_bytes()), "loaded": True}
    mitc3 = examples / "mitc3_membrane_frozen.json"
    assert sha(mitc3.read_bytes()) == "a89ccd596e6fa8d5706cddb62dfea46011b2a1e15879bd79a570fb8dab016656"
    model = qf.load_model(mitc3)
    assert {element.type for element in model.elements} == {"MITC3"}
    report["mitc3_membrane_frozen.json"] = {"sha256": sha(mitc3.read_bytes()), "preflight": qf.preflight_model(model).status}
    for path, digest in {
        "mitc4_static_frozen/plate20mm/model.json": "94701babc23b3b51c15e8d034610d3daefb960f1af0467848d1c5dbe41805a46",
        "mitc4_static_frozen/plate2mm/model.json": "a20a5140cd2ec133d37efeb0a576c1af620ddd88a3e43ca2edb4c8c4c28db7e8",
        "mitc4_static_frozen/scordelis_lo/model.json": "effc99b2357b40b97fab58770d2c3d9ce9357471b17c7153e4d69b4b80dbe85e",
        "mitc4_harmonic_frozen/model.json": "656440ffd471a9ecb88ae0f68c012162d22594e4e89e9bf2f5962a334e946386",
        "mitc4_navier_modal_frozen.json": "8dfad2d189613679dcb83b966bd4b3f5a1295e632747e58a074f023b79f141e4",
    }.items():
        source = examples / path
        assert sha(source.read_bytes()) == digest
        model = qf.load_model(source)
        assert {element.type for element in model.elements} == {"MITC4"}
        report[path] = {"sha256": digest, "preflight": qf.preflight_model(model).status}
    return report


def main(expected_version="0.3.0"):
    if not __debug__:
        raise SystemExit("Distribution checks require enabled Python assertions")
    prefix = Path(sys.prefix).resolve()
    assert under_prefix(Path(qf.__file__)) and under_prefix(Path(solveur.__file__))
    dist = metadata.distribution("qf-solver")
    assert dist.version == qf.__version__ == expected_version
    record_count = check_record(dist)
    registry = Path(legacy_preflight.REGISTRY_PATH)
    assert under_prefix(registry) and registry.is_file()
    json.loads(registry.read_text(encoding="utf-8"))
    sealed = resources.sealed_q12_bytes()
    assert sha(sealed) == q12.RULE_SHA == "0b43be510d37c39b261c87ef1fe021573f8a45b084cf8dcfd2ad5b6ca50a339c"
    assert len(sealed) == 2385
    for name in ("experimental_shells.md", "candidate_examples.md"):
        assert files("qf_solver").joinpath("docs").joinpath(name).is_file()
    from qf_solver.archive_tools import f36_prefix, j10_geometry, j34c_archive
    assert all(under_prefix(Path(module.__file__)) for module in (f36_prefix, j10_geometry, j34c_archive))
    assert set(j34c_archive.CASES) == {"J33S-002", "J33U-003", "J33V-001"}
    assert "PYTEST_FAILED" in j34c_archive.CASES["J33U-003"]["official_status"]
    assert "RESULT_ARCHIVE_INCOMPLETE" in j34c_archive.CASES["J33V-001"]["official_status"]
    AnalysisRouter.solve = forbidden
    GlobalAssembler.__init__ = forbidden
    shell_assembly.assemble = forbidden
    shell_solver.binary_engine = shell_solver.decimal_engine = forbidden
    examples = prefix / "examples"
    with tempfile.TemporaryDirectory(prefix="qf-i6-inspect-") as tmp:
        temp = Path(tmp)
        shell = check_shells(examples, temp)
        legacy = check_legacy(examples, temp)
        hct_route = check_hct_engine_boundary(examples)
        campaign_routes = check_campaign_engine_boundaries(examples, temp)
        existing_options = check_existing_exact_options(examples)
    cli = prefix / ("Scripts/qf-solver.exe" if sys.platform == "win32" else "bin/qf-solver")
    version = subprocess.run([str(cli), "--version"], check=True, capture_output=True, text=True).stdout.strip()
    help_text = subprocess.run([str(cli), "--help"], check=True, capture_output=True, text=True).stdout
    assert expected_version in version and "check-mesh" in help_text
    for tool in ("j10_geometry", "f36_prefix", "j34c_archive"):
        subprocess.run([sys.executable, "-m", "qf_solver.archive_tools." + tool, "--help"],
                       check=True, capture_output=True, text=True)
    print(json.dumps({"status": "PASS", "python": sys.version, "prefix": str(prefix),
                      "qf_solver": qf.__file__, "solveur": solveur.__file__, "version": dist.version,
                      "record_entries_checked": record_count, "registry": str(registry),
                      "registry_sha256": sha(registry.read_bytes()), "q12_sha256": sha(sealed),
                      "cli_version": version, "archive_tool_help": "PASS", "shell_inputs": shell, "legacy_inputs": legacy,
                      "hct_engine_boundary": hct_route,
                      "campaign_engine_boundaries": campaign_routes,
                      "existing_exact_options": existing_options,
                      "global_solves": 0, "global_factorizations": 0}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-version", default="0.3.0")
    main(parser.parse_args().expected_version)
