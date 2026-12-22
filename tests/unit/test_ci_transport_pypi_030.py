"""Software-only checks for the sealed PyPI transport gate."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts import ci_transport_pypi_030 as transport


class TransportTests(unittest.TestCase):
    def identities(self):
        repository = {"id": 123, "full_name": transport.REPOSITORY}
        run = {"id": 11, "path": transport.WORKFLOW, "event": "pull_request",
               "run_attempt": 1, "status": "completed", "conclusion": "success",
               "head_sha": transport.SOURCE, "repository": repository, "head_repository": repository}
        artifact = {"id": 22, "name": transport.ARTIFACT, "expired": False,
                    "digest": "sha256:" + "a" * 64,
                    "workflow_run": {"id": 11, "head_sha": transport.SOURCE,
                                     "repository_id": 123, "head_repository_id": 123}}
        return run, artifact

    def test_provenance(self):
        run, artifact = self.identities()
        transport.verify_provenance(run, artifact, "11", "22")
        for field, value in (("path", "other.yml"), ("head_sha", "a" * 40), ("run_attempt", 2),
                             ("event", "workflow_dispatch"), ("conclusion", "failure")):
            altered = copy.deepcopy(run)
            altered[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                transport.verify_provenance(altered, artifact, "11", "22")
        for field, value in (("id", 23), ("expired", True), ("name", "other"), ("digest", "")):
            altered = copy.deepcopy(artifact)
            altered[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                transport.verify_provenance(run, altered, "11", "22")
        artifact["workflow_run"]["id"] = 12
        with self.assertRaises(ValueError):
            transport.verify_provenance(run, artifact, "11", "22")

    def test_selection_rejects_changed_bytes_and_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            upstream = root / "upstream"
            direct = upstream / "direct"
            direct.mkdir(parents=True)
            assets, reports, sums = {}, [], ""
            for name in (transport.WHEEL, transport.SDIST):
                data = name.encode()
                (direct / name).write_bytes(data)
                digest = hashlib.sha256(data).hexdigest()
                assets[name] = {"bytes": len(data), "sha256": digest}
                reports.append({"path": f"C:/direct/{name}", **assets[name]})
                sums += f"{digest}  {name}\n"
            assets["SHA256SUMS"] = {"bytes": len(sums), "sha256": hashlib.sha256(sums.encode()).hexdigest()}
            contract = {"source_sha": transport.SOURCE, "source_tree": transport.TREE,
                        "publish": False, "assets": assets}
            report = {"source_sha": transport.SOURCE, "source_tree": transport.TREE, "artifacts": reports}
            (upstream / "report.json").write_text(json.dumps(report), encoding="utf-8")
            output = root / "output"
            transport.select(upstream, output, contract)
            self.assertEqual((output / "SHA256SUMS").read_text(), sums)
            (direct / transport.WHEEL).write_bytes(b"x" * len(transport.WHEEL))
            with self.assertRaises(ValueError):
                transport.select(upstream, root / "rejected", contract)
            report["source_sha"] = "b" * 40
            (upstream / "report.json").write_text(json.dumps(report), encoding="utf-8")
            with self.assertRaises(ValueError):
                transport.select(upstream, root / "rejected", contract)
            self.assertFalse((root / "rejected").exists())


if __name__ == "__main__":
    unittest.main()
