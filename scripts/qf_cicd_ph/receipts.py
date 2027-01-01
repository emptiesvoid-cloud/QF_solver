"""Verify supervised native route receipts. No provider actions or scientific execution."""
from __future__ import annotations

import hashlib
from pathlib import Path
import sqlite3
from xml.etree import ElementTree

from .routes import control, load, require


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def tree(report):
    t = report["timing"]
    require(report["code"] == report["active_processes"] == 0 and report["timed_out"] is False
            and report["containment"] == "windows-job" and t["status"] == "completed-in-window"
            and 0 < t["resume_checked_ns"] <= t["resume_returned_ns"] <= t["observed_ns"]
            < min(t["mandate_ns"], t["command_ns"]) and t["observed_utc_ns"] < t["mandate_utc_ns"],
            "guard or descendant")


def admission(root, manifest, pin, rank, intent, claim, cost, reviewer):
    reviews = root.parent / "reviews"
    first = reviews / "prerequisites.json"
    initial = load(first)
    passage = reviews / "passage.json"
    check = load(passage)
    require(initial["decision"] == "FAVORABLE" and initial["manifest"] == pin and
            initial["thread"] == initial["reviewer"] == reviewer and reviewer and
            initial["sha256"] == sha(reviews/"avis1.md") and claim["review"] == sha(first),
            "initial reviewer")
    require(check["approved"] is True and check["ranks"] == [1] and type(check["ranks"][0]) is int
            and check["manifest"] == pin and check["review"] == sha(first)
            and check["stop"] == manifest["previous"], "initial release")
    refs = dict(prerequisites=sha(first), passage=sha(passage))
    for j in range(1, 2 if rank == 1 else 3):
        decision = reviews / f"decision{j}.json"
        text = reviews / f"avis{j}.md"
        proof = load(decision)
        prior = None if j == 1 else sha(root/"P1/verified.json")
        scope = [1] if j == 1 else list(range(2, len(manifest["cases"])+1))
        require(proof == dict(verdict="FAVORABLE", reviewer=reviewer, manifest=pin,
                              previous=prior, ranks=scope, sha256=sha(text))
                and all(type(n) is int for n in proof["ranks"]), "independent decision")
        refs["initial" if j == 1 else "release"] = sha(decision)
        if j == 2:
            vote = reviews / "continue.json"
            release = load(vote)
            require(release["approved"] is True and release["manifest"] == pin and
                    release["previous"] == prior and release["review"] == sha(text), "pilot release")
            refs.update(pilot=prior, decision=sha(vote))
    clear = reviews / f"clear-P{rank}.json"
    op = load(clear)
    require(sha(clear) == intent["operator"] and op["reviews"] == refs == intent["approvals"]
            and op["sequence"] == rank and op["prior"] == intent["previous"]
            and op["verified_by_operator"] is True and op["conflict_free"] is True
            and op["registration"] == intent["reservation"] and op["manifest"] == pin and op["paid"] == cost,
            "operator")


def check_generator(folder, identity, spec):
    """Correlate the admitted test, trace and secondary evidence outside the worker."""
    import numpy as np
    rank = spec["rank"]
    base = folder/"fixture"
    [suite] = ElementTree.parse(base/"unit.xml").findall(".//testsuite")
    [node] = suite.findall("testcase")
    name = spec["historical"]["nodeid"].split("::")[-1]
    require(node.get("name") == name and not len(node) and suite.get("tests") == "1"
            and all(suite.get(k) == "0" for k in ("errors", "failures", "skipped")), "fixture JUnit")
    trace = load(base/"observations.json")
    require(trace["identity"] == identity and not trace["errors"] and trace["frames"] == [name], "trace")
    with np.load(folder/"raw.npz", allow_pickle=False) as raw:
        require(raw["trace_bytes"].tobytes() == (base/"observations.json").read_bytes(), "trace copy")
        if rank == 1:
            require(len(trace["rational"]) == 45 and all(len(r) == 45 for r in trace["rational"])
                    and (base/"p1.json").is_file(), "kernel evidence")
            return
        secondary = load(base/"secondary.json")
        require(secondary["identity"] == identity, "secondary identity")
        events = trace["events"]
        if rank == 2:
            refusals = [e for e in events if "exc" in e]
            require([e["exc"] for e in refusals] == ["TypeError"]+10*["ValueError"] and
                    [e["message"] for e in refusals] == secondary["checks"]["refusals"] and
                    not any(e["fn"] == "stiffness" and "returned" in e for e in events), "negative fixture")
            return
        if rank in (4, 5):
            n = 12 if rank == 4 else 1
            fields = [e["returned"] for e in events if e["fn"] == "integration_point_results" and "returned" in e]
            require(len(fields) == len(secondary["checks"]["fields"]) == n
                    and all(len(points) == 18 for points in fields), "missing integration field")
            return
        require(rank == 3 and len(events) == len(secondary["checks"]["balances"]) == 11, "load sequence")
        forces = raw["loads"]
        require(forces.shape == (11,45) and np.array_equal(forces, [e["returned"] for e in events]),
                "load trace mismatch")
        b = np.array([1., -2., 3.])
        area = np.array([[0,0,-.5], [0,0,.5], [0,-2.,0], [2.,2.,0], [-2.,0,0]])
        centers = [[1/3,1/3,-1], [1/3,1/3,1], [.5,0,0], [.5,.5,0], [0,.5,0]]
        x = np.array(events[0]["inputs"]["coords"])
        require(x.shape == (15,3) and np.isfinite(x).all(), "fixture geometry")
        for j, event in enumerate(events):
            i = (j-1)//2
            inputs = event["inputs"]
            require(np.array_equal(inputs["coords"], x), "geometry substitution")
            if j:
                require(event["fn"] == "face_load_vector" and type(inputs["face_index"]) is int
                        and inputs["face_index"] == i and inputs["pressure"] == (3. if j%2 else None)
                        and inputs["traction"] == (None if j%2 else b.tolist()), "surface load")
                target = -3*area[i] if j%2 else b*np.linalg.norm(area[i])
                center = centers[i]
            else:
                require(event["fn"] == "body_force_vector" and inputs["force_density"] == b.tolist(), "volume load")
                target, center = b, [1/3,1/3,0]
            nodal = forces[j].reshape(15,3)
            force_error = nodal.sum(axis=0)-target
            moment_error = np.cross(x, nodal).sum(axis=0)-np.cross(center, target)
            reported = secondary["checks"]["balances"][j]
            require(np.array_equal(force_error, reported["force_error"])
                    and np.array_equal(moment_error, reported["moment_error"])
                    and max(abs(force_error).max(), abs(moment_error).max()) <= 1e-11, "load balance")


def inspect_native(root, manifest_pin, last_pin, *, expected, head, git_tree, reviewer):
    """Supply order, head, tree and both anchors independently of the payload."""
    root = Path(root)
    manifest = root / "manifest.json"
    contract_file = root.parent / "science/contracts.json"
    require(sha(manifest) == manifest_pin, "authority")
    m = load(manifest)
    limit = m["limits"]
    require(m["mode"] == "ROUTES033" and m["retries"] == 0 and m["stop_after_first"] is True
            and m["independent_reviews"] == 2 and m["base"] == head
            and sha(contract_file) == m["thresholds"]["catalogue"], "protocol")
    entries = m["cases"]
    budgets = m.get("rank_limits", [limit] * len(entries))
    require(len(budgets) == len(entries), "limit cardinality")
    require([e["cid"] for e in entries] == list(expected) and len(set(expected)) == len(entries)
            and 0 < len(entries) <= limit["attempts"], "selection")
    folders = {f"P{i}" for i in range(1, len(entries)+1)}
    require({p.name for p in root.glob("P*")} == folders, "omitted or extra rank")
    reserve = root / "reservation.json"
    claim = load(reserve)
    require(claim["manifest"] == manifest_pin and claim["limits"] == limit and claim["mandate"] == m["mandate"]
            and claim["no_renewal"] is True and claim["charged_before"] == claim["attempts_before"] == 0
            and len(claim["recipes"]) == len(entries), "reservation")
    spec = load(contract_file)
    prior = m["previous"]
    attempts, debits, products = set(), set(), set()
    results, cost = [], 0
    for i, entry in enumerate(entries, 1):
        cid = entry["cid"]
        bounds = budgets[i-1]
        require(type(bounds["outer"]) is int and type(bounds["inner"]) is int and
                0 < bounds["inner"] < bounds["outer"] <= limit["outer"]
                and 0 < bounds["per_case"] <= limit["per_case"], "per-rank limits")
        folder = root / f"P{i}"
        tag = folder / "verified.json"
        proof = load(tag)
        pins = proof["hashes"]
        inventory = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file() and p != tag}
        require(not (folder/"hold.json").exists() and not folder.is_symlink()
                and {p.replace(chr(92), "/") for p in pins} == inventory and len(inventory) == len(pins),
                "failed or incomplete inventory")
        for path, digest in pins.items():
            f = folder / path.replace(chr(92), "/")
            require(f.resolve(strict=True).is_relative_to(folder.resolve()) and not f.is_symlink()
                    and sha(f) == digest, "artifact")
        intent = load(folder/"intent.json")
        admission(root, m, manifest_pin, i, intent, claim, cost, reviewer)
        ident = proof["identity"]
        require(entry["rank"] == i and entry["head"] == head and entry["tree"] == git_tree
                and entry["attempts"] == 1 and ident == dict(case=i, node=entry["node"], head=head,
                manifest=manifest_pin, attempt=pins["intent.json"], test_sha256=m["test_hash"],
                worktree=entry["worktree"]), "source or case")
        require(proof["previous"] == intent["previous"] == prior and intent["entry"] == entry
                and intent["stage"] == i and intent["manifest"] == manifest_pin and intent["paid"] == cost
                and intent["argv"] == claim["recipes"][i-1] and intent["reservation"] == sha(reserve),
                "unbound intent")
        require(ident["attempt"] not in attempts and pins["charge.json"] not in debits
                and pins["observations.json"] not in products, "duplicate evidence")
        attempts.add(ident["attempt"])
        debits.add(pins["charge.json"])
        products.add(pins["observations.json"])
        outer, inner = (load(folder/(level+".json")) for level in ("outer", "inner"))
        tree(outer)
        tree(inner)
        require(0 < inner["elapsed_ns"] <= outer["elapsed_ns"] and
                inner["timing"]["command_ns"] < outer["timing"]["command_ns"] and
                inner["timing"]["observed_ns"] <= outer["timing"]["observed_ns"] and
                outer["total_processes"] > inner["total_processes"] >= 4, "nested supervision")
        require(sum((folder / p.replace(chr(92), "/")).stat().st_size for p in pins)
                <= bounds["per_case"] and inner["elapsed_ns"] <= bounds["inner"]*10**9,
                "rank resource cap")
        charge = load(folder/"charge.json")
        elapsed = outer["elapsed_ns"]
        seconds = (elapsed+999999999)//1000000000
        require(type(elapsed) is int and charge["elapsed_ns"] == elapsed and
                charge["attempt"] == ident["attempt"] and charge["outer"] == pins["outer.json"] and
                0 < seconds == proof["charge"] == charge["seconds"] <= bounds["outer"] and
                charge["attempts"] == i and cost+bounds["outer"] <= limit["total"] and
                charge["ci"] == charge["m2j"] == 0, "charge or provision")
        cost += seconds
        require(charge["cumulative"] == cost and charge["remaining"] == limit["total"]-cost, "ledger")
        for key in ("admitted-item", "unit", "entered", "outcomes", "observations"):
            require(load(folder/(key+".json"))["identity"] == ident, "identity " + key)
        unit, terminal = load(folder/"unit.json"), load(folder/"terminal.json")
        require(unit["accepted"] is True and terminal["accepted"] is True and terminal["reason"] is None
                and terminal["code"] == 0 and terminal["peak_rss"] <= limit["rss"]
                and terminal["peak_processes"] <= limit["processes"] and
                terminal["files"] == {k:v for k,v in pins.items() if k not in {
                    "outer.json","inner.json","charge.json","terminal.json"}}, "terminal receipts")
        for key, path in (("original","observations.json"),("outcomes","outcomes.json"),
                          ("origin","origin.json"),("matrix_map","raw.npz"),("report","unit.xml")):
            require(unit[key] == pins[path], "unit digest")
        outcome = load(folder/"outcomes.json")
        require(outcome["code"] == 0 and outcome["nodes"] == [ident["node"]] and not outcome["warnings"]
                and [x[:3] for x in outcome["phases"]] == [[ident["node"], step,"passed"]
                for step in ("setup","call","teardown")], "native test")
        [suite] = ElementTree.parse(folder/"unit.xml").findall(".//testsuite")
        [item] = suite.findall("testcase")
        require(suite.get("tests") == "1" and all(suite.get(k) == "0" for k in ("failures","errors","skipped"))
                and item.get("name") == ident["node"].split("::")[-1] and len(item) == 0, "JUnit")
        contract = spec[cid]
        require(entry["sha256"] == contract["input_sha"] and entry["input"] == contract["input"]
                and contract["keys"] == m["thresholds"]["required"][str(i)] and
                load(folder/"origin.json")["head"] == head, "model and mandatory criteria")
        if contract["kind"] == "generator":
            check_generator(folder, ident, contract)
        observed = control(folder, ident, contract, load(folder/"binding.json"), sha)
        observed["receipt"] = pins["binding.json"]
        require(observed == load(folder/"independent.json"), "contradiction")
        prior = sha(tag)
        results.append(dict(id=cid, attempt=ident["attempt"], receipt=prior, seconds=seconds,
                            evidence=observed, qualification=False))
    require(prior == last_pin, "untrusted chain tip")
    return dict(results=results, seconds=cost, manifest=manifest_pin, head=head,
                tree=git_tree, qualification=False, mode="PREPARATION")


def index_once(path, report):
    """Local uniqueness index, never a second charge on the supervisor ledger."""
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS routes (attempt TEXT PRIMARY KEY, receipt TEXT UNIQUE, "
                   "manifest TEXT, proposal TEXT, UNIQUE(manifest,proposal))")
        db.executemany("INSERT INTO routes VALUES (?,?,?,?)", [
            (v["attempt"], v["receipt"], report["manifest"], v["id"]) for v in report["results"]])
