"""Independent preflight, serial bounded work and fail-closed evidence replay."""
from __future__ import annotations

from collections import Counter
import importlib.metadata
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from ci_031_r6_contract import ROOT, canonical, clean, digest, equal, require, save, sha
from ci_031_r6_serial import linux_args
from ci_release_catalogue import identity
from qf_cicd_release.complement import ENTRY, TEST_GROUPS, check_window, load
from qf_cicd_release.complement_event import authenticated, identify, live, service_token, utc
from qf_cicd_release.complement_results import parse, supervision, validate_all, validate_batch
from qf_cicd_release.complement_worker import scope_guard
from qf_cicd_release.contract import decode


def child_environment():
    return {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "LANG": "C.UTF-8",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1"}


def runtime(source):
    require(sys.platform == "linux" and sys.version_info[:2] == (3, 13), "unsupported platform")
    versions = {}
    for name in ("standard", "docs"):
        for line in (source / f"requirements/baseline-{name}.txt").read_text("utf-8").splitlines():
            line = line.partition("#")[0].strip()
            if not line:
                continue
            from packaging.requirements import Requirement

            spec = Requirement(line)
            if spec.marker and not spec.marker.evaluate():
                continue
            version = importlib.metadata.version(spec.name)
            require(version in spec.specifier, "runtime lock mismatch")
            versions[spec.name] = version
    require({"numpy", "scipy", "gmsh", "pytest", "coverage"} <= versions.keys(), "runtime inventory")
    return dict(python=sys.version.split()[0], libraries=versions, platform=sys.platform)


def fetch_resource(source, folder):
    """Reuse the frozen locator without emitting it in logs or subprocess arguments."""
    legacy = source / ".github/workflows/release-engineering-030.yml"
    found = re.findall(rb"https://drive\.google\.com/uc\?export=download&id=[a-zA-Z0-9_-]+", legacy.read_bytes())
    require(len(found) == 1 and digest(found[0]) ==
            "5975853d8b1db53491c4d8896a8a0515ec6613c1beeb2a7524bceed9996776e9", "resource locator")
    result = subprocess.run(["curl", "--disable", "--fail", "--silent", "--proto", "=https",
                             "--proto-redir", "=https", "--location", "--max-time", "90",
                             "--max-filesize", "1000000", "--config", "-"],
                            input=b'url = "' + found[0] + b'"\n', capture_output=True,
                            env=child_environment(), timeout=100, check=False)
    require(result.returncode == 0 and digest(result.stdout) ==
            "0393475ea1e78dcae2725b4dfcd649a6353c7094a6735efbfe16033a5df58a42", "resource identity")
    with (folder / "wp.zip").open("xb") as archive:
        archive.write(result.stdout)


def recover(source, folder):
    # Use the frozen source's own verified seven-member extraction procedure.
    subprocess.run([sys.executable, "-B", "scripts/prepare_wp14_recovered_evidence.py",
                    "--archive", str(folder / "wp.zip"), "--archive-root", str(folder / "wp")],
                   cwd=source, env=child_environment(), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)


def collect(source, recovered, group, nodes):
    """Collection only. No campaign or fixture is executed in this operation."""
    import pytest

    require(group in TEST_GROUPS and os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1"
            and Path.cwd() == source, "collection context")
    sys.path[:0] = [str(source / "src"), str(source)]
    if group == "wp14":
        os.environ.update(QF_SOLVER_RUN_RECOVERED_EVIDENCE="1", QF_SOLVER_EVIDENCE_ARCHIVE_ROOT=str(recovered))
    selected = []

    class Observe:
        def pytest_collection_finish(self, session):
            for item in session.items:
                require(not any(item.get_closest_marker(mark) is not None
                                for mark in ("native_vv", "skip", "xfail")), "ineligible case")
                selected.append(item.nodeid)

    with scope_guard():
        code = pytest.main([*nodes, "--collect-only", "-q", "-p", "no:cacheprovider"], plugins=[Observe()])
    require(code == 0 and Counter(selected) == Counter(nodes), "incomplete collection")


def collect_all(source, folder, plan):
    observed = {}
    for group in sorted(TEST_GROUPS):
        nodes = [node for b in plan["batches"] if b["group"] == group for node in b["selected"]]
        cmd = [sys.executable, "-B", str(ROOT / ENTRY), "collect", str(folder), group, *nodes]
        target = folder / ("collection-" + group)
        limits = dict(plan["limits"], seconds=90)
        wrapped = linux_args(dict(stage="collection-"+group, limits=limits), target, cmd)
        status = subprocess.run(wrapped, cwd=source, env=child_environment(),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120).returncode
        require(status == 0, "preflight collection rejected: " + group)
        supervision(parse((target / "supervisor.json").read_bytes()), limits)
        observed[group] = digest(canonical(sorted(nodes)))
    return observed


def summary(plan, identity_digest, environment, collected):
    return dict(schema="qf-complement-probe/1", event_sha256=identity_digest,
                plan_sha256=digest(canonical(plan)), runtime=environment, collection=collected,
                source=plan["source"], m2j_credits=0, execution_credit=0)


def selected_proof(plan, event_digest, probe_digest, files):
    result = validate_all(plan["batches"], files, plan["limits"])
    require(result["seconds"] <= plan["budget"]["max_work_s"], "cumulative duration")
    return dict(schema="qf-complement-receipt/1", scope=plan["scope"], event_sha256=event_digest,
                probe_sha256=probe_digest, plan_sha256=digest(canonical(plan)), source=plan["source"],
                reference_receipt=plan["reference"]["receipt_sha256"], summary=result,
                files={k: digest(v) for k, v in files.items()}, m2j_credits=0, publication_authorized=False)


def verify(plan, event_digest, expected_probe, files):
    """For the off-runner verifier after independent service and archive authentication."""
    require(sum(map(len, files.values())) <= plan["limits"]["artifact_bytes"], "proof size")
    payload = {k: v for k, v in files.items() if k != "receipt.json"}
    expected = selected_proof(plan, event_digest, expected_probe, payload)
    equal(parse(files["receipt.json"]), expected, "altered or incomplete terminal receipt")
    return expected


def inner(index, pin, folder):
    from qf_cicd_release.complement_worker import worker

    source = Path.cwd()
    plan = decode((folder / "work.json").read_bytes())
    equal(identity(source), plan["source"], "worker checkout")
    require(digest(canonical(plan)) == pin and 0 <= index < len(plan["batches"]), "worker plan mismatch")
    check_window(plan["window"], utc())
    return worker(plan["batches"][index], source, folder / "wp")


def execute(source, folder, plan, signed, get, probe_digest):
    proof = folder / "proof"
    proof.mkdir()
    # The digest passed to the bounded worker comes from the authenticated event.
    # Keep the plan and all recovered material outside the exported evidence.
    save(folder / "work.json", plan)
    started = time.monotonic()
    files, seconds = {}, Counter()
    end = check_window(plan["window"], utc())
    for i, batch in enumerate(plan["batches"]):
        group = batch["group"]
        equal(live(get, signed, utc()), {key: signed[key] for key in ("ready", "review")}, "approval changed")
        equal(identity(source), plan["source"], "source changed")
        clean(ROOT)
        remaining = min(batch["group_shared_s"] - seconds[group],
                        plan["budget"]["max_work_s"] - (time.monotonic() - started),
                        (end - utc()).total_seconds())
        require(remaining >= 1, "no remaining time")
        prefix = f"{group}-{batch['ordinal']}"
        target = proof / prefix
        lim = dict(plan["limits"], seconds=math.floor(remaining))
        lim["artifact_bytes"] -= sum(map(len, files.values()))
        require(lim["artifact_bytes"] > 0, "no remaining artifact space")
        cmd = [sys.executable, "-B", str(ROOT / ENTRY), "worker", str(i), signed["plan_sha256"], str(folder)]
        status = subprocess.run(linux_args(dict(stage=prefix, limits=lim), target, cmd), cwd=source,
                                env=child_environment(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False).returncode
        require(status == 0, "supervised batch failed: " + prefix)
        require(all(p.is_file() and not p.is_symlink() for p in target.iterdir()), "unexpected artifact type")
        rows = {p.name: p.read_bytes() for p in target.iterdir()}
        seconds[group] += validate_batch(batch, rows, lim)
        files.update({prefix + "/" + k: v for k, v in rows.items()})
        print("Verified", prefix, flush=True)
    require(time.monotonic() - started <= plan["budget"]["max_work_s"], "elapsed budget")
    equal(live(get, signed, utc()), {key: signed[key] for key in ("ready", "review")}, "end review")
    equal(identity(source), plan["source"], "final checkout")
    clean(ROOT)
    receipt = selected_proof(plan, digest(canonical(signed)), probe_digest, files)
    require(sum(map(len, files.values())) + len(canonical(receipt)) + 1 <= plan["limits"]["artifact_bytes"],
            "receipt size")
    save(proof / "receipt.json", receipt)


def run(protected):
    values = ()
    if protected:
        values = (os.environ.pop("QF_APPROVED_IDENTITY_MANIFEST_JSON").encode(),
                  os.environ.pop("QF_MANIFEST_AUTH_SECRET"), os.environ.pop("QF_MANIFEST_SIGNATURE"))
    get = service_token()
    source = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True) / "science"
    folder = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True) / "qf-complement"
    fetch_resource(source, folder)
    plan, pin = load(source, folder / "wp.zip")
    event = decode(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    signed = identify(plan, pin, event, os.environ, get, utc())
    event_digest = digest(canonical(signed))
    if protected:
        signed = dict(signed, probe_sha256=os.environ["QF_PROBE_SHA256"])
        require(authenticated(values, signed) == digest(canonical(signed)), "binding")
        del values
    environment = runtime(source)
    recover(source, folder)
    observed = collect_all(source, folder, plan)
    probe = summary(plan, event_digest, environment, observed)
    if not protected:
        save(folder / "probe.json", probe)
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
            out.write("probe=" + sha(folder / "probe.json") + "\n")
        return
    probe_digest = digest(canonical(probe) + b"\n")
    require(probe_digest == os.environ["QF_PROBE_SHA256"], "probe or runtime mismatch")
    execute(source, folder, plan, signed, get, probe_digest)
