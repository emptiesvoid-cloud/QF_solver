import os
import json
from pathlib import Path

import pytest

from research.j22.archive_provenance import main

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "research/j22/contracts/nafems13h_public_replay.json"
J19 = Path("research/j19/results/harmonic_replay_003/replay.json")


@pytest.fixture
def archive_root() -> Path:
    root = os.environ.get("QF_RESEARCH_ARCHIVE_ROOT")
    if not root:
        pytest.skip("optional QF research archive is not configured")
    return Path(root)


def test_j22_preflight_accepts_a_byte_identical_j19_copy(tmp_path: Path, archive_root: Path) -> None:
    copy = tmp_path / "j19.json"
    copy.write_bytes((archive_root / J19).read_bytes())
    output = tmp_path / "output"

    assert main([
        "--contract", str(CONTRACT), "--input-root", str(archive_root), "--j19-result", str(copy),
        "--stage", "preflight", "--output", str(output),
    ]) == 0

    result = json.loads((output / "preflight.json").read_bytes())
    assert result["state"] == "PREFLIGHT_PASS_NO_EVALUATION_STARTED"
    assert len(result["identities"]) == 3


def test_j22_preflight_rejects_modified_j19_input(tmp_path: Path, archive_root: Path) -> None:
    altered = tmp_path / "j19.json"
    result = json.loads((archive_root / J19).read_bytes())
    row = next(row for row in result["results"] if row["frequency_hz"] == 2.417)
    row["current_guard_diagnostics"]["relative_residual_upper_bound"] = 0.125
    altered.write_text(json.dumps(result), encoding="utf-8")
    output = tmp_path / "output"

    with pytest.raises(ValueError, match="J19 result SHA-256 mismatch"):
        main([
            "--contract", str(CONTRACT), "--input-root", str(archive_root), "--j19-result", str(altered),
            "--stage", "preflight", "--output", str(output),
        ])

    assert not (output / "preflight.json").exists()
