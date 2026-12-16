"""Cross the installed compatibility API with route-specific restrictions. No FEM."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import H, R, C, check, sha, load, save, table
from solveur.compatibility.descriptors import DESCRIPTORS
from solveur.compatibility.preflight import check_compatibility, REGISTRY_PATH
from solveur.core.analyses.prepared_dynamic_system import _SUPPORTED_ELEMENTS
from solveur.post.dynamic_stress import SUPPORTED_SOLID_TYPES

check()
assert _SUPPORTED_ELEMENTS == {"TET4", "TET10", "HEX8", "HEX20", "BEAM2"}
assert SUPPORTED_SOLID_TYPES == _SUPPORTED_ELEMENTS - {"BEAM2"}
matrix = load(R / "qualification/element_analysis_matrix.json")["families"]
scope = []
for f in sorted((R / "src/solveur/compatibility").glob("*030_owner_promotion*.json")):
    d = load(f)
    for t in d.get("cases", [d]):
        if t.get("analysis") in ("modal", "transient_dynamic", "harmonic_response"):
            scope.append((t["analysis"], t["scope_id"], t["status"], f.name))
out = []
for element, desc in [*DESCRIPTORS.items(), ("PYRAMID5", None), ("HEX8_SRI", None)]:
    material = desc.supported_material_families[0] if desc else "isotropic_3d"
    for typ, method, legacy in [
        ("modal", "eigsh", "modal"),
        ("harmonic_response", "direct_frequency", "harmonic"),
        ("harmonic_response", "modal_superposition", "harmonic"),
        ("transient_dynamic", "newmark", "transient_newmark"),
        ("transient_dynamic", "modal_newmark", "transient_newmark"),
    ]:
        result = check_compatibility(element, typ, material, formulation_or_route=method)
        reduced = method in ("modal_superposition", "modal_newmark")
        trans = typ == "transient_dynamic"
        shell = element in {"MITC3", "MITC4"}
        discrete = element == "DISCRETE"
        code = result.status
        explanation = result.reason
        if reduced and element not in _SUPPORTED_ELEMENTS:
            code = "UNSUPPORTED_ROUTE"
            explanation = "adjunct_only" if discrete else "outside PreparedDynamicSystem"
        if element == "WEDGE6" and typ != "modal" and not reduced:
            if code != "UNSUPPORTED_ROUTE":
                code = "EXPERIMENTAL_ROUTE"
            explanation = "internal candidate WP13-02B"
        status = {"SUPPORTED_ROUTE": "IMPLEMENTED", "UNSUPPORTED_ROUTE": "NOT_IMPLEMENTED"}.get(
            code, "EXPERIMENTAL_ROUTE"
        )
        ok = status != "NOT_IMPLEMENTED"
        legacy_item = matrix.get("SPRING_MASS" if discrete else element, {}).get(legacy, {})
        inherited = [s for a, s, v, f in scope if a == typ and element in s and not reduced]
        hist = " / ".join(inherited)
        if element == "TET4" and method == "newmark":
            hist = "L01 restart paired WARNING"
        if element == "TET10" and method == "newmark":
            hist = "J13 / J23 exploratory"
        if reduced and ok:
            hist = "tests/unit/test_" + ("modal_newmark" if trans else "reduced_harmonic") + ".py (source only)"
        if not hist and legacy_item and not reduced:
            hist = legacy_item.get("scope", "")
        recovery = "none in this audit"
        if not ok:
            recovery = "n/a"
        elif typ == "modal":
            recovery = "eigenpairs"
        elif element in SUPPORTED_SOLID_TYPES:
            recovery = (
                "selected reduced states WP / dynamic_stress"
                if reduced
                else "solid field from u, not automatic history"
            )
        elif shell:
            recovery = "surface probes, final full" if trans else "complex face stresses"
        elif element == "BEAM2" and not reduced and trans:
            recovery = "final full beam resultants"
        out.append(
            dict(
                element=element,
                material_sample=material,
                analysis=typ,
                method=method,
                implementation=status,
                installed_check=result.status,
                reason=explanation,
                registry=result.registry_maturity or "no match",
                historical_matrix_unreduced=legacy_item.get("status", "no entry") if not reduced else "not inherited",
                bounded_030_only="|".join(inherited) or "none identified",
                evidence_pointer_not_rerun=hist or "not established",
                mass=desc.mass_availability if ok else "n/a",
                FE_lumping="NOT_IMPLEMENTED",
                nodal_inertia="explicit on eligible DOF" if ok or discrete else "n/a",
                Rayleigh=("alpha only if drilling condensed" if shell and trans else "alpha/beta")
                if ok and typ != "modal"
                else "n/a",
                uniform_base="EXPERIMENTAL_ROUTE WP07" if reduced and ok else "NOT_IMPLEMENTED",
                recovery=recovery,
                checkpoint=("modal identity" if reduced else "physical v2") if trans and ok else "n/a",
                baseline_transfer="J23 only: see REPORT"
                if element == "TET10" and method == "newmark"
                else ("archived re-evaluation only" if element == "TET4" and method == "newmark" else "NOT_RUN"),
            )
        )
table(C / "DYNAMIC_CAPABILITY_MATRIX.csv", out)
print("Registry", REGISTRY_PATH.exists(), len(out))
for e in DESCRIPTORS:
    print(e, [q["implementation"] for q in out if q["element"] == e])
