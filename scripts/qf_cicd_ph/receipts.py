"""Verify supervised native route receipts. No provider actions or scientific execution."""
from __future__ import annotations

import hashlib
from pathlib import Path
import sqlite3
from xml.etree import ElementTree

from .routes import control, load, require
from .support import check_points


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


def prism_coordinates(affine):
    import numpy as np
    x = np.array([[0,0,-1],[1,0,-1],[0,1,-1],[0,0,1],[1,0,1],[0,1,1],
                  [.5,0,-1],[.5,.5,-1],[0,.5,-1],[.5,0,1],[.5,.5,1],
                  [0,.5,1],[0,0,0],[1,0,0],[0,1,0]])
    return x @ [[2,0,0],[1,1,0],[1,0,1]] + [2,-4,8] if affine else x


def kernel_evidence(base, identity, trace):
    """Reconcile the rational row-major oracle, kernel, coefficient table and P1 checks."""
    import csv
    from fractions import Fraction
    import numpy as np

    p = load(base/"p1.json")
    keys = ("sol_exact_2025 entries raw_sym rebuilt sym symmetrization rigid geometry_q zero "
            "gap rank projection orthogonality eigen_residual positive energy energy_matrix").split()
    require(p["identity"] == identity and p["units"] == dict(x="mm", E="N/mm^2", K="N/mm", energy="N mm")
            and set(p["checks"]) == set(keys) and all(p["checks"][k] is True for k in keys)
            and p["rank"] == 39, "P1 identity or decision")
    q = trace["rational"]
    require(len(q) == 45 and all(len(row) == 45 for row in q), "oracle dimension")
    fractions = [str(Fraction(v)) for row in q for v in row]
    # SHA-256 of reduced fractions joined by |, from the independently pinned P1 CSV.
    require(hashlib.sha256("|".join(fractions).encode()).hexdigest() ==
            "633a4d86e83fd500ccd6f1eb58ec4ef3a67ad12806ac2111765271003ec8b100", "rational oracle")
    want = np.array([float(Fraction(v)) for v in fractions]).reshape(45,45)
    a = trace["arrays"]
    k = np.asarray(a["k"])
    x = prism_coordinates(True)
    [event] = [e for e in trace["events"] if e["fn"] == "stiffness"]
    require(np.array_equal(event["returned"], k) and np.array_equal(a["want"], want)
            and np.array_equal(event["coords"], x) and np.array_equal(a["x"], x)
            and np.array_equal(event["pre_symmetry"], a["unsym"])
            and k.shape == (45,45) and k.dtype.kind == "f", "kernel or support substitution")
    delta = k-want
    limit = 1e-11 + 1e-10*np.abs(want)
    require(np.all(np.abs(delta) <= limit) and p["max_abs"] == np.max(np.abs(delta))
            and p["max_ratio"] == np.max(np.abs(delta)/limit), "coefficient bound")
    with (base/"coefficients.csv").open(encoding="utf-8-sig", newline="") as stream:
        coeff = list(csv.DictReader(stream))
    labels = [str(i)+"."+d for i in range(1,16) for d in "xyz"]
    require(len(coeff) == 2025, "coefficient inventory")
    for n, row in enumerate(coeff):
        i,j = divmod(n,45)
        require((row["row"],row["column"]) == (labels[i],labels[j])
                and str(Fraction(row["rational"])) == fractions[n]
                and [float(row[z]) for z in ("kernel_N_per_mm","rounded","signed_delta","limit","raw","rebuilt_raw")]
                == [k[i,j],want[i,j],delta[i,j],limit[i,j],a["unsym"][i][j],a["raw"][i][j]],
                "coefficient record")
    u = .001*(x-x.mean(0)).ravel()
    energy = float(.5*(u @ k @ u))
    require(p["reference_energy"] == .5*2*(9*48+6*48)*1e-6 and
            max(abs(v-p["reference_energy"]) for v in (energy,p["strain_energy"])) <=
            1e-11+1e-10*abs(p["reference_energy"]), "energy mismatch")


def field_evidence(trace, checks, rank):
    """Check all archived incidence samples, without invoking the element."""
    import numpy as np
    events = trace["events"]
    [body] = [e for e in events if e["fn"] == "stiffness" and "returned" in e]
    k = np.asarray(body["returned"])
    x = prism_coordinates(rank == 4)
    require(k.shape == (45,45) and np.isfinite(k).all()
            and np.array_equal(body["coords"],x), "field support")
    records = [e for e in events if e["fn"] == "integration_point_results" and "returned" in e]
    require(len(records) == len(checks["fields"]) == (12 if rank == 4 else 1), "field count")
    for j,item in enumerate(records):
        rows = item["returned"]
        require(len(rows) == 18 and np.array_equal(item["inputs"]["coords"],x)
                and [z["index"] for z in rows] == list(range(18))
                and all(z["location"] == "gauss" for z in rows), "field sample substitution")
        check_points(rows, rank)
        u = np.asarray(item["inputs"]["local_displacement"])
        if rank == 4:
            g = np.zeros((3,3))
            g[((0,0),(1,1),(2,2),(0,1),(1,2),(0,2))[j//2]] = .001*(-1 if j%2 == 0 else 1)
            eps = (g+g.T)/2
            stress = 48*np.trace(eps)*np.eye(3)+96*eps
            sigma = stress[[0,1,2,0,1,0],[0,1,2,1,2,2]]
            strain = [eps[0,0],eps[1,1],eps[2,2],2*eps[0,1],2*eps[1,2],2*eps[0,2]]
            require(np.array_equal(u,(x @ g.T+[.1,.2,-.25]).ravel())
                    and abs(sum(z["weight"] for z in rows)-2) < 1e-11
                    and all(np.asarray(z["strain"]).shape == (6,)
                            and np.max(np.abs(np.asarray(z["strain"])-strain)) <= 1e-11 for z in rows),
                    "affine field")
            reference = 2*np.sum(eps*stress)
        else:
            a,_,z = x.T
            require(np.array_equal(u,np.column_stack((-.005*z*z,np.zeros(15),.01*(a-1/3)*z)).ravel()),
                    "bending displacement")
            loads = [e for e in events if e["fn"] == "face_load_vector" and "returned" in e]
            require(len(loads) == 2 and [e["inputs"]["face_index"] for e in loads] == [0,1],
                    "bending faces")
            force = sum(np.asarray(e["returned"]) for e in loads)
            reference = 1200*.01**2*2/36
            require(force.shape == (45,) and np.allclose(k@u,force,rtol=1e-10,atol=1e-11)
                    and abs(force@u-reference)<1e-11 and abs(checks["work"]-reference)<1e-11
                    and np.allclose(checks["nodal_residual"],k@u-force,atol=1e-11,rtol=1e-10)
                    and np.array_equal(checks["force"],force.reshape(15,3).sum(0)), "bending load")
        for r in rows:
            if rank == 5:
                sigma = [0,0,12*(r["coordinates"][0]-1/3),0,0,0]
            require(np.asarray(r["stress"]).shape == (6,)
                    and np.allclose(r["stress"],sigma,atol=1e-11,rtol=1e-10), "stress field")
        item = checks["fields"][j]
        require(item["reference"] == reference and abs(item["twice_energy"]-reference)<1e-11
                and abs(u@k@u-reference)<1e-11, "field work")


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
            kernel_evidence(base, identity, trace)
            return
        secondary = load(base/"secondary.json")
        require(secondary["identity"] == identity, "secondary identity")
        events = trace["events"]
        if rank == 2:
            refusals = [e for e in events if "exc" in e]
            require([e["fn"] for e in events] == ["__init__"]+6*["stiffness"]+4*["face_load_vector"]
                    and all(pattern in e["message"] for pattern,e in zip(
                        ["linear isotropic","WEDGE15","JACOBIAN_ORIENTATION","JACOBIAN_ORIENTATION",
                         "ILL_CONDITIONED","MIDPOINT","NON_AFFINE"]+4*["WEDGE15"], refusals, strict=True))
                    and [e["exc"] for e in refusals] == ["TypeError"]+10*["ValueError"] and
                    [e["message"] for e in refusals] == secondary["checks"]["refusals"] and
                    not any(e["fn"] == "stiffness" and "returned" in e for e in events), "negative fixture")
            return
        if rank in (4, 5):
            field_evidence(trace, secondary["checks"], rank)
            return
        require(rank == 3 and len(events) == len(secondary["checks"]["balances"]) == 11, "load sequence")
        forces = raw["loads"]
        require(forces.shape == (11,45) and np.array_equal(forces, [e["returned"] for e in events]),
                "load trace mismatch")
        b = np.array([1., -2., 3.])
        area = np.array([[0,0,-.5], [0,0,.5], [0,-2.,0], [2.,2.,0], [-2.,0,0]])
        centers = [[1/3,1/3,-1], [1/3,1/3,1], [.5,0,0], [.5,.5,0], [0,.5,0]]
        x = np.array(events[0]["inputs"]["coords"])
        require(np.array_equal(x,prism_coordinates(False)), "fixture geometry")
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
            weights = np.array([-1/9]*6+[1/6]*6+[2/9]*3)
            if j:
                weights[:] = 0
                face = [[0,2,1,8,7,6],[3,4,5,9,10,11],[0,1,4,3,6,13,9,12],
                        [1,2,5,4,7,14,10,13],[2,0,3,5,8,12,11,14]][i]
                weights[face] = [0]*3+[1/3]*3 if i < 2 else [-1/12]*4+[1/3]*4
            require(np.allclose(nodal,weights[:,None]*target,atol=1e-11,rtol=1e-10),"consistent loads")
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
