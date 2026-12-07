"""Verify that the recorded Owner decision is limited to the sealed R2 witness."""

import json
from zipfile import ZipFile

from replay import BANK, GRID, HERE, MODEL, ZIP, digest, replay, require


def check_decision():
    result = replay()
    record = json.loads((HERE / "owner-review.json").read_bytes())
    receipt = json.loads((HERE / "receipt.json").read_bytes())
    with ZipFile(ZIP) as archive:
        manifest_bytes = archive.read("native/manifest.json")
        manifest = json.loads(manifest_bytes)
        model = json.loads(archive.read("native/model.json"))
        start = json.loads(archive.read("native/qf_start.json"))
        aster_log = archive.read("native/code_aster_stdout.log")
        aster_deck = archive.read("native/cantilever.comm")

    expected = {
        "case": "MITC3-FRF-030-24x6",
        "evidence_case": manifest["case"],
        "lot": receipt["receipt_id"],
        "review_status": "OWNER_DECISION_RECORDED",
        "owner_decision": "ACCEPT_ARCHIVED_WITNESS",
        "applies_to": "archived_witness_only",
        "product_promotion_applied": False,
        "public_route_status": "EXPERIMENTAL_ROUTE",
        "scientific_head": BANK,
        "manifest_sha256": digest(manifest_bytes),
        "model_sha256": MODEL,
        "method": model["analysis"]["method"],
        "activation": "experimental_exact_mitc3_guard=True",
        "internal_limit": manifest["internal_residual_limit"],
        "frequency_Hz": GRID,
        "observable": "signed complex mean global UZ at QF nodes 168 through 174",
        "reference": "Code_Aster 18.1.0 DKT/TRIA3",
        "comparison_limit": 0.01,
        "normalized_complex_rms": result["ratio"],
        "archived_mechanical_verdict": result["verdict"],
        "exact_residual_evidence": {
            "recalculable_from_r1_capture_Hz": GRID[0],
            "r1_capture_sha256": manifest["capture_sha256"],
            "sealed_r2_logs_only_Hz": GRID[1:],
        },
        "historical_outcomes": dict.fromkeys(manifest["historical_technical_stops"], "TECHNICAL_STOP"),
    }
    require(start["tip"] == list(range(168, 175)), "Tip observation nodes")
    require(b"Version 18.1.0" in aster_log and b'MODELISATION="DKT"' in aster_deck, "Reference identity")
    for key, value in expected.items():
        require(record[key] == value, f"Owner decision differs for {key}")
    return {
        "decision_check": "PASS",
        "owner_decision": record["owner_decision"],
        "scientific_head": record["scientific_head"],
        "public_route_status": record["public_route_status"],
        "FRF_percent": 100 * result["ratio"],
    }


if __name__ == "__main__":
    print(json.dumps(check_decision(), indent=2))
