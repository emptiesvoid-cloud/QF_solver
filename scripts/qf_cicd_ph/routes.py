"""Supervised bridge to pinned PH observers. No standalone scientific entry point."""
import ast
import json
import sys
import math
from pathlib import Path
from types import ModuleType

import numpy as np


def require(condition, label):
    if not condition:
        raise ValueError(label)


def unique(pairs):
    require(len(pairs) == len(dict(pairs)), "duplicate evidence key")
    return dict(pairs)


def load(path):
    def invalid(value):
        raise ValueError(value)
    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique, parse_constant=invalid)


def instrument(path, pin, digest):
    """Preserve native decisions. Copy the operands of *all* near functions."""
    data = Path(path).read_bytes()
    require(digest(data) == pin, "observer drift")
    tree = ast.parse(data, str(path))
    require(b"_record_pair" not in data, "recorder conflict")
    for item in ast.walk(tree):
        if isinstance(item, ast.FunctionDef) and item.name == "near":
            names = [arg.arg for arg in item.args.args[:3]]
            require(len(names) == 3 and not item.decorator_list, "pair binding")
            hook = ast.parse("_record_pair(" + ",".join(names) + ")").body[0]
            item.body.insert(0, ast.copy_location(hook, item.body[0]))
    return compile(ast.fix_missing_locations(tree), str(path), "exec", dont_inherit=True)


def compare(a, b, rule):
    require(a.dtype.kind in "ifuc" and b.dtype.kind in "ifuc" and a.shape == b.shape and a.size, "shape or type")
    require(set(rule) == {"atol", "rtol"} and all(
        type(x) in (float, int) and math.isfinite(x) and x >= 0 for x in rule.values()), "thresholds")
    require(np.isfinite(a).all() and np.isfinite(b).all(), "nonfinite")
    if a.dtype.kind in "iu" or b.dtype.kind in "iu":
        require(all(abs(int(x)) <= 2**52 for z in (a, b) if z.dtype.kind in "iu" for x in z.flat), "integer comparison range")
    promoted = np.result_type(a.dtype, b.dtype, np.float64)
    with np.errstate(over="raise", invalid="raise"):
        error = np.abs(a.astype(promoted) - b.astype(promoted))
        bound = rule["atol"] + rule["rtol"] * np.abs(b.astype(promoted))
        require(np.isfinite(error).all() and np.isfinite(bound).all() and np.all(error <= bound), "pointwise tolerance")
    return float(np.max(error))


def control(f, identity, contract, record, sha):
    require(record["proposal"] == contract["family"] + "-" + str(contract["rank"]) and record["identity"] == identity and record["units"] == contract["units"]
            and record["source"] == contract["source_sha"] and record["input"] == contract["input_sha"]
            and record["oracle"] == contract["oracle"] and record["units"] and record["oracle"], "science binding")
    require(record["names"] == sorted(contract["rules"]), "missing operands")
    require(record["files"] == {p: sha(f / p) for p in ["raw.npz", "observations.json", "pairs.npz"]}, "evidence drift")
    observation = load(f / "observations.json")
    require(observation["identity"] == identity and observation["operational"] is True, "raw identity")
    checks = observation["checks"]
    require(observation["scalars"]["case"] == contract["historical"].get("case", record["proposal"]), "case substitution")
    require(sorted(checks) == sorted(contract["keys"]) and checks and all(
        check["ok"] is True for check in checks.values()), "incomplete or unsuccessful predicates")
    with np.load(f / "raw.npz", allow_pickle=False) as raw:
        require(sorted(raw.files) == observation["arrays"] and len(raw.files) == len(set(raw.files)) and raw.files, "array inventory")
        for name in raw.files:
            value = raw[name]
            require(value.dtype.kind in "bfiuc" and np.isfinite(value).all(), "nonfinite evidence")
    errors = {}
    with np.load(f / "pairs.npz", allow_pickle=False) as pairs:
        names = record["names"]
        require(sorted(pairs.files) == sorted(s + str(i) for i in range(len(names)) for s in ("a", "b")), "pair inventory")
        for i, name in enumerate(names):
            actual, expected = pairs["a"+str(i)], pairs["b"+str(i)]
            rule = contract["rules"][name]
            if record["proposal"] == "g1pre033-6" and name == "condensed":
                with np.load(f/"raw.npz", allow_pickle=False) as raw:
                    require(np.array_equal(raw["K"], actual), "unbound stiffness scale")
                    rule = dict(atol=1e-10*float(np.max(np.abs(raw["K"]))), rtol=1e-10)
            elif contract["family"] == "nativeph033" and name == "free_balance":
                rule = dict(atol=1e-11*float(np.max(np.abs(expected))), rtol=0.)
            elif contract["family"] == "nativeph033" and name in ("energy","work","shear_energy_work") and "energy" in names:
                energy = pairs["b"+str(names.index("energy"))]
                require(energy.ndim == 0 and energy > 0, "positive reference energy")
                rule = dict(atol=1e-10*float(energy), rtol=0.)
            errors[name] = compare(actual, expected, rule)
    return dict(identity=identity, numeric=errors, native_predicates=sorted(set(checks)-set(errors)),
                raw=record["files"], units=record["units"], qualification=False)


def generator(f, identity, row, contract, w, common):
    """Single exact fixture, plus independent trace checks from the historical observer."""
    import pytest
    sub = f / "fixture"
    sub.mkdir()
    t = Path(row["worktree"])
    node = contract["historical"]["nodeid"]
    common.T, common.TEST = t, node.split("::")[0]
    source = Path(contract["source"])
    require("codec45" not in sys.modules and common.sha(source) == contract["source_sha"], "generator observer")
    for name, script in [("codec45", source.with_name("codec45.py")), ("probe", source)]:
        mod = ModuleType(name)
        mod.__file__ = str(script)
        sys.modules[name] = mod
        exec(compile(script.read_bytes(), str(script), "exec"), vars(mod))
    probe = mod.Probe(sub, contract["rank"], identity, False)
    nodes, phases, used = [], [], []
    class Fixture:
        def authorized_node(self):
            require(nodes == [node] and not used, "admitted node")
            w.admit()
            used.append(node)
            return node

    class Reporter:
        def pytest_configure(self, config):
            config.pluginmanager.register(Fixture(), "qf_innovation033_admission")

        def pytest_collection_finish(self, session):
            nodes.extend(it.nodeid for it in session.items)
            require(nodes == [node] and Path(session.items[0].path).resolve() == t / common.TEST, "fixture identity")

        @pytest.hookimpl(hookwrapper=True)
        def pytest_runtest_call(self, item):
            require(item.nodeid == node and sys.gettrace() is None and used == [node], "trace guard")
            sys.settrace(probe.trace)
            try:
                yield
            finally:
                sys.settrace(None)

        def pytest_runtest_logreport(self, report):
            phases.append([report.nodeid, report.when, report.outcome])

    import os
    before = Path.cwd()
    os.chdir(t)
    try:
        code = pytest.main([node, "--rootdir", str(t), "--confcutdir", str(t), "--import-mode=importlib",
                            "-p", "no:cacheprovider", "--junitxml=" + str(sub/"unit.xml"), "-q", "-W", "error"],
                           plugins=[Reporter()])
    finally:
        os.chdir(before)
    probe.store()
    require(code == 0 and used == [node] and phases == [[node, x, "passed"] for x in ("setup", "call", "teardown")], "native fixture")
    if contract["rank"] == 1:
        mod.p1(probe)
    else:
        mod.secondary(probe)
    raw = {"trace_bytes": np.frombuffer((sub/"observations.json").read_bytes(), dtype=np.uint8)}
    if contract["rank"] == 3:
        loads = [e["returned"] for e in probe.events if e["fn"] in ("body_force_vector","face_load_vector") and "returned" in e]
        raw["loads"] = np.asarray(loads).reshape(11,45)
    np.savez(f/"raw.npz", **raw)
    common.save(f/"observations.json", dict(identity=identity, operational=True, scalars=dict(case=row["case"], fixture=node),
                arrays=sorted(raw), checks={key:dict(ok=True) for key in ["exact_node","fixture","trace","witness"]}))


def perform(f, identity, row, thresholds, w):
    import common
    path = common.A / "science/contracts.json"
    require(common.sha(path) == thresholds["catalogue"], "catalogue")
    contract = load(path)[row["cid"]]
    require(common.sha(row["input"]) == row["sha256"] == contract["input_sha"] and
            row["input"] == contract["input"] and row["head"] == identity["head"] and
            row["node"] == identity["node"] and row["rank"] == identity["case"] and
            contract["keys"] == thresholds["required"][str(row["rank"])], "receiver")
    copies = {}
    def capture(k, a, b):
        require(k not in copies and k in contract["rules"], "unregistered pair " + k)
        copies[k] = (np.array(a, copy=True), np.array(b, copy=True))
    w.admit()
    if contract["kind"] == "generator":
        generator(f, identity, row, contract, w, common)
    else:
        source = contract["source"]
        scope = dict(vars(common), __file__=source, __name__="sealed_observer", _record_pair=capture)
        exec(instrument(source, contract["source_sha"], common.digest), scope)
        native = dict(row, rank=contract["rank"])
        scope["perform"](f, identity, native, contract["thresholds"], w)
    w.admit()
    names = sorted(copies)
    np.savez(f/"pairs.npz", **{p+str(i): z for i, k in enumerate(names) for p,z in zip(("a","b"),copies[k])})
    record = dict(identity=identity, names=names, proposal=row["cid"], source=contract["source_sha"],
                  input=contract["input_sha"], oracle=contract["oracle"], units=contract["units"],
                  files={k:common.sha(f/k) for k in ["raw.npz","observations.json","pairs.npz"]})
    common.save(f/"binding.json", record)
    result = control(f, identity, contract, load(f/"binding.json"), common.sha)
    result["receipt"] = common.sha(f/"binding.json")
    common.save(f/"independent.json", result)
