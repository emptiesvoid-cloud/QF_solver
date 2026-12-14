"""Pure checks of the five exact registered remaining-case commands."""
from pathlib import Path
import sys

import pytest

pytest.importorskip("msvcrt", reason="Windows Job Object adapter")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import development_autonomous_l01_remaining as remaining
import development_autonomous_l01_restart as restart
import development_autonomous_l01_remeasured as remeasured


def test_five_commands_select_one_case_and_isolate_imports(tmp_path):
    manifest = {"source": {"root": str(tmp_path)}, "python": sys.executable,
                "temp_dir": str(tmp_path), "pytest_temp_collect": str(tmp_path), "pytest_temp_run": str(tmp_path)}
    assert len(set(remaining.NODES.values())) == 5
    for case, node in remaining.NODES.items():
        collected = remaining.command(manifest, tmp_path, case, True)
        run = remaining.command(manifest, tmp_path, case, False)
        assert collected[-1].endswith(node.split("/", 2)[-1])
        assert run[-1] == collected[-1] and "--collect-only" in collected
        assert "-I" in run and "pythonpath=" in run
        assert "ForbidSolver" in collected[4] and "CheckOrigins" in collected[4]


def test_unregistered_case_is_refused():
    with pytest.raises(ValueError, match="case or nodeid"):
        remaining.validate({"nodes": remaining.NODES}, None, "all")


def test_restart_is_one_exact_collected_node(tmp_path):
    manifest = {"source": {"root": str(tmp_path)}, "python": sys.executable,
                "temp_dir": str(tmp_path), "pytest_temp_collect": str(tmp_path), "pytest_temp_run": str(tmp_path)}
    command = restart.command(manifest, tmp_path, "tet4_restart", True)
    assert command[-1].endswith("test_restart_wheel.py::test_newmark_interruption_resume")
    assert "--collect-only" in command and "pythonpath=" in command


def test_remeasured_registration_uses_seven_exact_nodes(tmp_path):
    manifest = {"source": {"root": str(tmp_path)}, "python": sys.executable,
                "temp_dir": str(tmp_path), "pytest_temp_collect": str(tmp_path), "pytest_temp_run": str(tmp_path)}
    assert len(set(remeasured.NODES.values())) == 7
    for case, node in remeasured.NODES.items():
        collected = remeasured.command(manifest, tmp_path, case, True)
        assert collected[-1].endswith(node.split("/", 2)[-1])
        assert "--collect-only" in collected and "pythonpath=" in collected
