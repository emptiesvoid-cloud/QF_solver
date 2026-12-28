"""Reference producer for a protected data-only review. Local plans have no execution authority."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys


def software_nodes(source, selections, collection):
    from ci_031_r6_contract import node_digest, read, require
    from ci_main_reviewed_suite import SCOPE

    history = read(source / SCOPE)["profiles"]
    packages = history["docs-packaging"]["partitions"]["packaging-software"]
    require(packages == selections["packaging-software"] and len(packages) == 12
            and all(n.startswith("tests/integration/test_packaging.py::") and "check_mesh_and_solve_run" not in n
                    for n in packages), "unexpected packaging selection")
    modules = {"tests/unit/test_" + n + ".py" for n in (
        "f3_public_claims", "pp04_public_documentation", "pp05_release_metadata",
        "pp06_packaging_surface", "public_document_audit", "publication_metadata_gate")}
    metadata = sorted(n for n in history["quality-reference"]["nodeids"] if n.split("::")[0] in modules)
    require(node_digest(metadata) == "884c4a44f900ec892972f09ec08d50b8dbcaf5b793cad1086658816bbd528944",
            "software preflight inventory changed")
    additional = [
        "tests/unit/test_release_resource_contract.py::test_resource_inventory_rejects_mutations",
        "tests/unit/test_publication_metadata_gate.py::test_candidate_content_requires_scoped_warnings_and_exact_working_links",
        "tests/unit/test_publication_metadata_gate.py::test_current_and_future_candidates_preserve_publication_boundaries",
        "tests/unit/test_release_readiness.py::test_license_contract_follows_distributed_notices_not_version",
    ]
    separate = collection["separate_profiles"]
    require(node_digest(separate["fast-ci"]) == "28cd190b1bcf1a634a52c1460d1adda2b0f9f44e03cfabcf028b955d9b03ddd3"
            and node_digest(separate["development-ci"]) == "5f37e37b272f767963fc70ef271924e4b79e256971bfdde276564303bb4dc889",
            "separate CI selection drift")
    return {"packaging-software": packages, "metadata": metadata, "mutations": additional,
            "fast-ci": separate["fast-ci"], "development-ci": separate["development-ci"]}


def software_preflight(source, output, local=None):
    """Run only the previous closed software leaves and the named new refusal contracts."""
    from ci_031_r6_contract import require, save, sha
    from ci_031_r6_evidence import junit_results
    from ci_release_catalogue import identity
    from qf_cicd_release.contract import ROOT, assemble, data_file, decode, load_request, project

    if local is None:
        (plan, selections, _), _ = load_request(source)
        collection = decode((ROOT / data_file(plan["version"])).read_bytes())["collection"]
    else:
        collection, decisions = local
        plan, selections, _ = assemble(source, collection, decisions)
    require(not output.resolve().is_relative_to(source) and not any(
        k.startswith(("QF_APPROVED_", "QF_MANIFEST_")) for k in os.environ), "unsafe preflight context")
    groups = software_nodes(source, selections, collection)
    output.mkdir()
    sys.path[:0] = [str(source / "src"), str(source)]
    os.chdir(source)
    os.environ.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONDONTWRITEBYTECODE="1")
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "GH_TOKEN", "GITHUB_TOKEN"):
        os.environ.pop(key, None)
    os.environ["PYTHONPATH"] = os.pathsep.join([str(source / "src"), str(source)])
    from scripts.check_publication_metadata import check_publication_metadata
    from scripts.release_readiness import _license_selected
    from scripts.validate_release_resources import resolve_distribution_resources

    config = project(source)
    require(not check_publication_metadata(source, "v" + plan["version"], "PRE_PUBLICATION")
            and _license_selected(source, config["project"]), "real metadata or licence refused")
    resources = resolve_distribution_resources(source, config["tool"]["setuptools"], plan["version"])
    checks = {}
    for name, nodes in groups.items():
        folder = output / name
        folder.mkdir()
        checks[name] = []
        for i, node in enumerate(nodes):
            report, log = folder / f"{i}.xml", folder / f"{i}.log"
            print("Software preflight", name, i + 1, node, flush=True)
            with log.open("xb") as stream:
                status = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "--tb=short",
                                         "-p", "no:cacheprovider", "--junitxml=" + str(report), node],
                                        stdout=stream, stderr=subprocess.STDOUT, cwd=source, timeout=780).returncode
            require(status == 0, "software preflight failed: " + node)
            junit_results(report.read_bytes(), [dict(nodeid=node, outcome="PASS")])
            checks[name].append(dict(node=node, junit_sha256=sha(report), log_sha256=sha(log)))
    require(identity(source) == plan["source"], "source drift during software preflight")
    save(output / "preflight.json", dict(source=plan["source"], checks=checks, resources=list(map(len, resources)),
                                        qualification="NOT_RUN"))


def main():
    from ci_031_r6_contract import canonical, digest, save
    from qf_cicd_release.contract import assemble, decode, request_for, review_files

    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="action", required=True)
    for action in ("plan", "request"):
        p = modes.add_parser(action)
        for option in ("source", "collection", "dispositions", "output"):
            p.add_argument("--" + option, type=Path, required=True)
        if action == "request":
            p.add_argument("--reviewed-inputs", type=Path, required=True)
    modes.add_parser("probe")
    preflight = modes.add_parser("preflight")
    for option in ("source", "collection", "dispositions", "output"):
        preflight.add_argument("--" + option, type=Path)
    modes.add_parser("segment").add_argument("group")
    work = modes.add_parser("worker")
    work.add_argument("name")
    work.add_argument("plan_hash")
    verify = modes.add_parser("verify")
    verify.add_argument("--source", type=Path, required=True)
    verify.add_argument("--artifacts", type=Path, required=True)
    verify.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.action in ("plan", "request"):
        collection = decode(args.collection.read_bytes())
        dispositions = decode(args.dispositions.read_bytes())
        plan, _, _ = assemble(args.source.resolve(strict=True), collection, dispositions)
        result = dict(status="UNSIGNED_PLAN_ONLY", qualification="NOT_RUN", plan=plan,
                      plan_sha256=digest(canonical(plan)))
        if args.action == "request":
            result = request_for(plan, collection, dispositions, review_files(args.reviewed_inputs, plan))
        save(args.output, result)
    elif args.action == "probe":
        from qf_cicd_release.probe import probe

        probe()
    elif args.action == "preflight":
        if any((args.source, args.output, args.collection, args.dispositions)):
            if not all((args.source, args.output, args.collection, args.dispositions)):
                parser.error("local preflight requires source, output, collection and dispositions")
            return software_preflight(args.source.resolve(strict=True), args.output.resolve(),
                                      (decode(args.collection.read_bytes()), decode(args.dispositions.read_bytes())))
        workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
        output = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True) / "qf-reference-probe/packaging"
        software_preflight(workspace / "science", output)
    elif args.action == "verify":
        from qf_cicd_release.receipts import verify

        save(args.output, verify(args.source.resolve(strict=True), decode(args.artifacts.read_bytes())))
    else:
        from qf_cicd_release.runner import segment, worker

        return segment(args.group) if args.action == "segment" else worker(args.name, args.plan_hash)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
