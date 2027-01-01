"""Compile immutable native stage inputs, independent of the release and job provider.

This module carries no execution authority. A trusted outer controller must
authenticate every pin, reserve time and storage, supervise each process and
supply an independently anchored terminal receipt. Never import an observer
during collection.
"""
from pathlib import Path
import hashlib
import json

from .routes import instrument, load, require


def digest(b):
    return hashlib.sha256(b).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def pinned(path, expected):
    target = Path(path)
    require(target.is_file() and not target.is_symlink() and digest(target.read_bytes()) == expected,
            "missing or changed resource " + str(path))


def build(science, request, request_pin, *, head, tree, source, checkout, order):
    """Build the complete queue, never a convenience subset of the inventory."""
    pinned(request, request_pin)
    plan = load(request)
    require(plan["version"] == 1 and plan["source"] == source and plan["head"] == head and
            plan["tree"] == tree and plan["order"] == order and len(set(order)) == len(order)
            and set(order) == set(plan["rows"]) and order and plan["branch"], "scope")
    path = science/"contracts.json"
    pinned(path, plan["contracts"])
    pins = plan["pins"]
    for filename, pin in pins.items():
        pinned(filename, pin)
    contracts = load(path)
    require(set(order) == set(contracts), "incomplete catalogue")
    result = []
    for rank, cid in enumerate(order, 1):
        t = contracts[cid]
        cfg = plan["rows"][cid]
        original = t["historical"]
        name = original.get("case", cid)
        require(cid == t["family"] + "-" + str(t["rank"]) and
                t["rank"] == original.get("rank", original.get("order"))
                and t["input_sha"] == pins[t["input"]] and t["source_sha"] == pins[t["source"]]
                and t["manifest"] in pins.values() and t["units"] and t["oracle"] and
                t["keys"] and len(t["keys"]) == len(set(t["keys"])) and
                set(t["rules"]).issubset(t["keys"]), "scientific contract")
        support = cfg["support"]
        require(support["input"] == t["input_sha"] and support["rank"] == t["rank"]
                and support["observer"] == t["source_sha"] and support["mode"] in
                ("mesh", "generator", "discrete", "material", "deck")
                and (support["mode"] != "mesh" or support["meshes"]), "model or mesh")
        if t["kind"] in ("migrated", "generator"):
            node = original["nodeid"]
            rel = Path(node.split("::")[0])
            require(not rel.is_absolute() and ".." not in rel.parts and cfg["target"], "external test path")
            pinned(checkout/rel, cfg["target"])
            require(cfg["target"] == support["target"], "fixture")
        if t["kind"] == "generator":
            require(t["assertions"] and all(a["sha256"] == cfg["target"] for a in t["assertions"]),
                    "generator assertions")
            compile(Path(t["source"]).read_bytes(), t["source"], "exec", dont_inherit=True)
        else:
            instrument(t["source"], t["source_sha"], digest)
        limits = cfg["limits"]
        require(type(limits["outer"]) is int and type(limits["inner"]) is int and
                0 < limits["inner"] < limits["outer"] and limits["threads"] == 1 and
                type(limits["per_case"]) is int and limits["per_case"] > 0, "rank budget")
        row = dict(cid=cid, rank=rank, head=head, tree=tree, branch=plan["branch"], case=name, input=t["input"], sha256=t["input_sha"],
                   attempts=1, key="native", worktree=str(checkout), node=f"test_c2.py::test_ph_{rank}")
        result.append(dict(entry=row, limits=limits, model=digest(encode(support)), seal=digest(encode(t)),
                           oracle=digest(encode([t["oracle"],t["units"],t["rules"],t["thresholds"],t["keys"]])),
                           source=t["source_sha"], criteria=t["keys"]))
    seconds = sum(r["limits"]["outer"] for r in result)
    require(seconds == plan["seconds"], "total reservation")
    return dict(order=order, head=head, tree=tree, source=source, cases=[r["entry"] for r in result],
                instructions=result, seconds=seconds, request=request_pin,
                thresholds=dict(catalogue=plan["contracts"],
                                required={str(j):r["criteria"] for j,r in enumerate(result,1)}),
                qualification=False)


def receive(queue, pin, rank, identity, folder, window):
    """Consume one already-admitted native-controller slot. Never spawn or retry."""
    from .routes import perform

    pinned(queue, pin)
    plan = load(queue)
    require(type(rank) is int and 1 <= rank <= len(plan["order"]), "rank")
    row = plan["cases"][rank-1]
    require(row["cid"] == plan["order"][rank-1] and row["rank"] == rank == identity["case"]
            and row["head"] == identity["head"] == plan["head"] and row["node"] == identity["node"]
            and plan["instructions"][rank-1]["entry"] == row, "launch identity")
    intent = load(folder/"intent.json")
    require(intent["entry"] == row and digest((folder/"intent.json").read_bytes()) == identity["attempt"]
            and intent["manifest"] == identity["manifest"] and
            load(folder.parent/"manifest.json")["queue"] == pin, "admitted execution only")
    pinned(folder.parent/"manifest.json", identity["manifest"])
    require(identity["worktree"] == row["worktree"] and
            identity["test_sha256"] == digest(selectors(len(plan["cases"]))), "checkout or wrapper")
    require(not any((folder/f).exists() for f in ("raw.npz","binding.json","observations.json","verified.json",
                                                  "hold.json","route-entry.json")), "consumed")
    with (folder/"route-entry.json").open("xb") as stream:
        stream.write(encode(dict(queue=pin, identity=identity, rank=rank)))
    perform(folder, identity, row, plan["thresholds"], window)


def selectors(count):
    """Emit only predeclared item wrappers. A missing controller fails closed."""
    require(type(count) is int and count > 0, "selection size")
    return "".join(
        f"def test_ph_{i}(request):\n"
        "    request.config.pluginmanager.getplugin('qf_g02_admitted_session').consume("
        f"request.node.nodeid,{i})\n\n"
        for i in range(1, count+1)
    ).encode()


def replay(queue, pin, channel, expected, *, allowance, dependencies, head, tree, source):
    """Run the queue handshake only through a separately trusted controller.

    The provider must reserve compute before start(), supervise each item, stop
    the tree on interruption and durably retain unsuccessful attempts. The
    verifier supplies identities and independent observations out of band.
    """
    pinned(queue, pin)
    plan = load(queue)
    require(expected and plan["order"] == expected and len(set(expected)) == len(expected)
            and plan["head"] == head and plan["tree"] == tree and plan["source"] == source
            and len(plan["instructions"]) == len(plan["cases"]) == len(expected)
            and type(allowance) is int and allowance >= plan["seconds"] ==
            sum(v["limits"]["outer"] for v in plan["instructions"]), "authority or provision")
    authority = dict(protocol=1, queue=pin, head=head, tree=tree, source=source,
                     dependencies=dependencies, selector_sha256=digest(selectors(len(expected))),
                     allowance=allowance)
    batch = channel.start(encode(authority))
    require(type(batch) is str and batch, "controller did not admit request")
    receipts, attempts, seen = [], set(), set()
    prior, spent = digest(encode(authority)), 0
    for rank, (name, spec) in enumerate(zip(expected, plan["instructions"], strict=True), 1):
        entry = spec["entry"]
        maximum = spec["limits"]["outer"]
        require(entry == plan["cases"][rank-1] and entry["cid"] == name and entry["rank"] == rank
                and spent+maximum <= allowance, "order or shortage")
        ticket = encode(dict(batch=batch, rank=rank, name=name, queue=pin, previous=prior,
                             spec=digest(encode(spec)), paid=spent, reservation=maximum))
        # The authenticated channel returns a verified receipt and independent evidence.
        receipt = channel.execute(ticket)
        require(type(receipt) is bytes and receipt, "missing receipt")
        verdict = channel.verify(ticket, receipt)
        require(verdict["intent"] == digest(ticket) and verdict["receipt"] == digest(receipt)
                and verdict["verified"] is True and verdict["inner_closed"] is True
                and verdict["outer_closed"] is True and verdict["all_observed"] is True
                and verdict["proposal"] == name and verdict["model"] == spec["model"]
                and verdict["oracle"] == spec["oracle"] and verdict["contract"] == spec["seal"]
                and verdict["keys"] == spec["criteria"], "unverified observation")
        attempt = verdict["attempt"]
        seconds = verdict["seconds"]
        require(type(attempt) is str and attempt and attempt not in attempts
                and digest(receipt) not in seen and type(seconds) is int and 0 < seconds <= maximum,
                "duplicate or invalid charge")
        seen.add(digest(receipt))
        attempts.add(attempt)
        spent += seconds
        prior = digest(encode(verdict))
        receipts.append(verdict)
    output = dict(batch=batch, authority=authority, records=receipts, seconds=spent,
                  qualified=False, decision="COMPLETE_FOR_REVIEW")
    require(channel.close(digest(encode(output))) == encode(dict(tip=prior, count=len(expected),
                                                               seconds=spent, report=digest(encode(output)))),
            "inconsistent closing receipt")
    return output


def reconcile(root, plan_path, plan_pin, *, authority, dependencies, expected, head, tree, source,
              manifest_pin, last_pin, reviewer, ledger, pilot=False):
    """Check original native records against an independently supplied queue.

    A preparatory subset keeps its own identity, guards and limits. It can never
    satisfy the full-queue check. This verifier has no dispatch capability.
    """
    from .receipts import inspect_native, index_once, sha

    root = Path(root)
    pinned(plan_path, plan_pin)
    plan = load(plan_path)
    pinned(root/"manifest.json", manifest_pin)
    m = load(root/"manifest.json")
    require(type(pilot) is bool and plan["order"] == expected and expected
            and len(expected) == len(set(expected)) == len(plan["instructions"]) == len(plan["cases"])
            and plan["head"] == m["base"] == head and plan["tree"] == tree
            and plan["source"] == source and m["mandate"] == authority
            and m["thresholds"]["catalogue"] == plan["thresholds"]["catalogue"]
            and m["test_hash"] == digest(selectors(len(m["cases"]))), "campaign authority")
    deps = root.parent/"pinset/dependencies.json"
    pinned(deps, dependencies)
    require(m["pins"][str(deps)] == dependencies and
            m["source"] == sha(root.parent/"pinset/sources.json"), "source or runtime")
    scope = [v["cid"] for v in m["cases"]]
    require(set(scope) <= set(expected) and len(scope) == len(set(scope)), "selection")
    if pilot:
        require("queue" not in m and len(scope) < len(expected), "pilot separation")
    else:
        require(m["queue"] == plan_pin and m["cases"] == plan["cases"] and scope == expected
                and m["thresholds"] == plan["thresholds"]
                and m["rank_limits"] == [x["limits"] for x in plan["instructions"]]
                and m["limits"]["attempts"] == len(expected)
                and m["limits"]["total"] == plan["seconds"], "incomplete or different plan")
    science = load(root.parent/"science/contracts.json")
    report = inspect_native(root, manifest_pin, last_pin, expected=scope, head=head,
                            git_tree=tree, reviewer=reviewer)
    for i, record in enumerate(report["results"], 1):
        name = record["id"]
        slot = expected.index(name)
        instruction = plan["instructions"][slot]
        actual = m["cases"][i-1]
        entry = instruction["entry"]
        contract = science[name]
        evidence = record["evidence"]
        require(entry == plan["cases"][slot] and actual == dict(entry, rank=i,
                node=f"test_c2.py::test_ph_{i}") and actual["cid"] == name
                and contract["keys"] == instruction["criteria"]
                and digest(encode(contract)) == instruction["seal"]
                and digest(encode([contract["oracle"], contract["units"], contract["rules"],
                                   contract["thresholds"], contract["keys"]])) == instruction["oracle"]
                and set(evidence["numeric"]) | set(evidence["native_predicates"]) == set(contract["keys"])
                and evidence["units"] == contract["units"], "native contract or rank")
        if not pilot:
            folder = root/f"P{i}"
            require(load(folder/"route-entry.json") == dict(queue=plan_pin, rank=i,
                    identity=evidence["identity"]), "receiver binding")
    report.update(queue=plan_pin, pilot=pilot, missing=[x for x in expected if x not in scope],
                  status="PILOT_ONLY" if pilot else "COMPLETE_FOR_REVIEW")
    index_once(ledger, report)
    return report
