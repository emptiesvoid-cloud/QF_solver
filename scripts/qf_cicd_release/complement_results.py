"""Validate bounded complementary receipts after external authentication.

This module checks consistency only. The caller must authenticate the plan,
source, supervisor, event and complete inventory independently.
"""
from collections import Counter
from decimal import Decimal
import json
import math
import re
from xml.etree import ElementTree as ET


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def parse(raw):
    require(type(raw) is bytes and bool(raw), "empty receipt")

    def pairs(items):
        require(len(items) == len(dict(items)), "duplicate JSON key")
        return dict(items)

    def invalid(_):
        raise ValueError("nonfinite JSON value")

    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid)


def seconds(value, *, positive=False):
    require(type(value) in (float, int) and math.isfinite(value)
            and value >= 0 and (not positive or value > 0), "invalid duration")
    return Decimal(str(value))


def supervision(receipt, limits):
    for key in ("exit_code", "remaining_processes", "pids_current", "memory_swap_limit_bytes"):
        require(type(receipt[key]) is int and receipt[key] == 0, "supervisor failure")
    for key in ("timed_out", "scratch_exhausted", "artifact_budget_exceeded"):
        require(receipt[key] is False, "resource limit")
    require(receipt["violation"] is None and receipt["omitted_artifacts"] == []
            and receipt["cgroup_cleanup"] == "removed", "supervision incomplete")
    for key in ("memory_bytes", "pids", "cpu_quota_us", "cpu_period_us", "scratch_bytes", "seconds"):
        require(type(limits[key]) is int and limits[key] > 0, "invalid limit")
    require(receipt["memory_limit_bytes"] == limits["memory_bytes"]
            and receipt["pids_limit"] == limits["pids"], "resource limits")
    require(receipt["cpu_max"].split() == [str(limits[k]) for k in ("cpu_quota_us", "cpu_period_us")],
            "CPU limit")
    require(type(receipt["scratch_limit_bytes"]) is int
            and 0 < receipt["scratch_limit_bytes"] <= limits["scratch_bytes"], "scratch limit")
    elapsed = seconds(receipt["elapsed_seconds"], positive=True)
    require(elapsed <= limits["seconds"], "time limit")
    return elapsed


def junit(raw, nodes):
    text = raw.decode("utf-8")
    require("<!" not in text, "unsupported XML declaration")
    root = ET.fromstring(text)
    require(root.tag in ("testsuite", "testsuites"), "invalid JUnit root")
    for element in root.iter():
        require(element.tag in {"testsuites", "testsuite", "testcase", "system-out", "system-err",
                                "properties", "property"}, "adverse or unknown JUnit entry")
        if element.tag == "testcase":
            require(set(element.attrib) <= {"classname", "name", "time", "line", "file", "assertions"},
                    "unexpected testcase metadata")
            seconds(float(element.get("time", "0")))
        if element.tag in ("testsuite", "testsuites"):
            require(all(element.get(k, "0") == "0" for k in ("errors", "failures", "skipped", "disabled")),
                    "JUnit failure or omission")
            require(int(element.get("tests", len(list(element.iter("testcase")))))
                    == len(list(element.iter("testcase"))), "JUnit count")
    expected = []
    for node in nodes:
        path, tail = node.split("::", 1)
        test, sep, params = tail.partition("[")
        *scope, method = test.split("::")
        require(path.endswith(".py"), "invalid module")
        expected.append((".".join([path[:-3].replace("/", "."), *scope]), method + sep + params))
    actual = [(entry.get("classname"), entry.get("name")) for entry in root.iter("testcase")]
    require(Counter(actual) == Counter(expected) and len(set(actual)) == len(actual), "JUnit selection")


def _batch(batch, files, limits):
    require(batch["obligatory"] is True and batch["omissions"] == []
            and batch["separate_scratch"] is True, "invalid batch policy")
    require(all(type(raw) is bytes and raw for raw in files.values()), "empty receipt")
    require(sum(map(len, files.values())) <= limits["artifact_bytes"], "artifact limit")
    selection = batch["selected"]
    require(type(selection) is list and selection, "empty selection")
    require(limits["seconds"] <= batch["group_shared_s"], "batch time limit")
    elapsed = supervision(parse(files["supervisor.json"]), limits)
    log = files["pytest.log"]
    if batch["unit"] == "pytest":
        require(not batch["expected_observables"], "unexpected observables")
        require(set(files) == {"supervisor.json", "pytest.log", "node-results.jsonl", "junit.xml"},
                "pytest inventory")
        rows = [parse(line) for line in files["node-results.jsonl"].splitlines()]
        require(len(set(selection)) == len(selection) and Counter(row["nodeid"] for row in rows) == Counter(selection),
                "pytest selection")
        for row in rows:
            require(set(row) == {"nodeid", "outcome", "seconds"} and row["outcome"] == "PASS",
                    "mandatory test failed or omitted")
            seconds(row["seconds"])
        junit(files["junit.xml"], selection)
    else:
        require(batch["unit"] == "argv" and set(files) == {"supervisor.json", "pytest.log", "coverage.json"},
                "command inventory")
        rows = parse(files["coverage.json"])
        require(rows == [{"argv": argv, "code": 0} for argv in selection]
                and all(type(row["code"]) is int for row in rows), "command failure")
        if batch["expected_observables"]:
            lines = log.decode("utf-8").strip().splitlines()
            require(lines and lines[-1] == "GLOBAL STATUS: PASS"
                    and sum("GLOBAL STATUS:" in line for line in lines) == 1, "MITC4 global status")
            observed = [(line[:38].strip(), match[1]) for line in lines
                        if (match := re.fullmatch(r".{38}\s+\S+\s+\S+\s+(PASS|FAIL|SKIP|ERROR|XFAIL)\s+.*", line))]
            require(Counter(observed) == Counter((name, "PASS") for name in batch["expected_observables"]),
                    "MITC4 observables")
    return elapsed


def validate_batch(batch, files, limits):
    """Return supervised seconds for one exact batch or raise ValueError."""
    try:
        return float(_batch(batch, files, limits))
    except (KeyError, TypeError, UnicodeError, ET.ParseError, OverflowError) as exc:
        raise ValueError("invalid batch receipt") from exc


def validate_all(batches, files, constraints):
    """Validate all batches and shared group budgets. The plan is caller-authenticated."""
    try:
        require(type(batches) is list and bool(batches), "empty plan")
        require(all(type(raw) is bytes and raw for raw in files.values()), "empty receipt")
        require(sum(map(len, files.values())) <= constraints["artifact_bytes"], "total artifact limit")
        counts, totals, caps, used, nodes = Counter(), {}, {}, set(), set()
        for batch in batches:
            group, ordinal = batch["group"], batch["ordinal"]
            require(type(group) is str and re.fullmatch(r"[a-z][a-z0-9]*", group)
                    and type(ordinal) is int and ordinal == counts[group] + 1, "batch order")
            counts[group] += 1
            cap = batch["group_shared_s"]
            require(type(cap) is int and cap > 0 and caps.setdefault(group, cap) == cap, "group cap")
            prefix = f"{group}-{ordinal}/"
            local = {key[len(prefix):]: raw for key, raw in files.items() if key.startswith(prefix)}
            used.update(prefix + key for key in local)
            if batch["unit"] == "pytest":
                selected = set(batch["selected"])
                require(not nodes.intersection(selected), "duplicate test")
                nodes.update(selected)
            limits = dict(constraints, seconds=cap)
            elapsed = _batch(batch, local, limits)
            totals[group] = totals.get(group, Decimal(0)) + elapsed
            require(totals[group] <= cap, "shared time limit")
        require(used == set(files), "unexpected receipt")
        return {"status": "CONSISTENT", "cases": len(nodes), "batches": sum(counts.values()),
                "seconds": float(sum(totals.values())), "group_seconds": {k: float(v) for k, v in totals.items()},
                "execution_credit": 0, "authorization": False, "promotion": False}
    except (KeyError, TypeError, UnicodeError, ET.ParseError, OverflowError) as exc:
        raise ValueError("invalid composition receipt") from exc
