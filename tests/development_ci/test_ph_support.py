"""Software-only checks. Never import or execute the mechanical fixture."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from qf_cicd_ph import reference, support  # noqa: E402


def stage(nodes):
    fingerprint = hashlib.sha256(json.dumps(nodes, separators=(",", ":")).encode()).hexdigest()
    return dict(stage="approved-fem", selection=dict(
        partition="approved-fem", profile="quality-reference",
        count=len(nodes), ordered_json_sha256=fingerprint))


def sentinel(directory):
    """Use the production hooks with a synthetic module in a private pytest root."""
    import types
    import pytest
    from ci_main_reviewed_suite import ExactSuite

    def audit(event, args):
        if event == "import" and args[0].split(".")[0] in {"solveur", "qf_solver", "numpy"}:
            raise RuntimeError("mechanical import forbidden")
        if event in {"subprocess.Popen", "socket.connect", "os.system"}:
            raise RuntimeError("external command forbidden")

    sys.addaudithook(audit)
    os.chdir(directory)
    source = directory / reference.MODULE
    source.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / reference.MODULE, source)
    nodes = sorted(reference.NODES)
    fixture = reference.Fixture(directory, stage(nodes), nodes, {})
    observed = []

    class Synthetic(pytest.Module):
        def _getobj(self):
            module = types.ModuleType("inert")
            module.__file__ = str(source)
            for node in nodes:
                name = node.split("::")[1]
                # Only the location metadata comes from the registered path.
                code = observe.__code__.replace(co_name=name, co_filename=str(source))
                module.__dict__[name] = types.FunctionType(
                    code, observe.__globals__, name, closure=observe.__closure__)
            return module

    def observe(request):
        permit = request.config.pluginmanager.getplugin("qf_innovation033_admission")
        node = permit.authorized_node()
        if node != request.node.nodeid:
            pytest.fail("wrong route")
        with pytest.raises(ValueError, match="repeated"):
            permit.authorized_node()
        observed.append(node)

    class Intercept:
        @pytest.hookimpl(tryfirst=True)
        def pytest_pycollect_makemodule(self, module_path, parent):
            if module_path != source:
                raise RuntimeError("foreign path")
            return Synthetic.from_parent(parent, path=module_path)

    code = pytest.main(["--noconftest", "-p", "no:cacheprovider", "-q", *nodes],
                       plugins=[Intercept(), ExactSuite(nodes), fixture])
    if code or fixture.active is not None or observed != nodes or fixture.seen != set(nodes):
        raise RuntimeError("incomplete or misrouted sentinel")
    print("SYNTHETIC_PH_ROUTE", sys.platform, sys.version.split()[0], len(observed))


class EvidenceSupport(unittest.TestCase):
    def test_locations(self):
        for rank in (4, 5):
            samples = [dict(index=i, location="gauss", natural_coordinates=p,
                            coordinates=x, weight=w)
                       for i, (p, x, w) in enumerate(support.points(rank))]
            support.check_points(samples, rank)
            self.assertEqual(len({tuple(z["coordinates"]) for z in samples}), 18)
            for key, value in (("coordinates", samples[1]["coordinates"]),
                               ("natural_coordinates", samples[1]["natural_coordinates"]),
                               ("coordinates", [0, 0, float("nan")]),
                               ("index", False), ("weight", samples[1]["weight"])):
                bad = copy.deepcopy(samples)
                bad[0][key] = value
                with self.assertRaises(ValueError):
                    support.check_points(bad, rank)
            with self.assertRaises(ValueError):
                support.check_points(samples[:-1], rank)

    def test_route_failures(self):
        nodes = sorted(reference.NODES)
        for bad in (nodes[:-1], nodes + nodes[:1], nodes[:-1] + [reference.MODULE + "::test_other"]):
            with self.assertRaises(ValueError):
                reference.Fixture(ROOT, stage(bad), bad, {})
        with self.assertRaises(ValueError):
            reference.Fixture(ROOT, stage(nodes), nodes, {nodes[0]: "skip"})

    def test_fixture_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "-I", "-B", __file__, tmp],
                env=dict(os.environ, PYTEST_ADDOPTS="", PYTEST_PLUGINS="", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1"),
                capture_output=True, text=True, timeout=40)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("SYNTHETIC_PH_ROUTE", result.stdout)
            print(result.stdout.strip().splitlines()[-1])


if __name__ == "__main__":
    sentinel(Path(sys.argv[1]).resolve())
