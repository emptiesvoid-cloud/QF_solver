"""Compile immutable preparation routes. Never import or execute a worker."""
import ast
from pathlib import Path

import numpy as np

from .native import read, sha, require
from .producer import digest


def compare_pair(actual, expected, atol, rtol):
    """Match the historical, asymmetric absolute plus relative tolerance."""
    def checked(value):
        if type(value) is np.ndarray:
            require(value.dtype.kind in "fiu" and value.dtype.itemsize <= 8, "array type")
        elif type(value) in (tuple, list):
            for item in value:
                checked(item)
        else:
            require(type(value) in (int, float) and (type(value) is float or abs(value) <= 2**52),
                    "untyped operand")

    checked(actual)
    checked(expected)
    a, b = np.asarray(actual), np.asarray(expected)
    require(a.shape == b.shape and a.size > 0 and a.dtype.kind in "fiu"
            and b.dtype.kind in "fiu" and np.isfinite(a).all() and np.isfinite(b).all(), "pair")
    require(all(type(x) in (float, int) and np.isfinite(x) and x >= 0 for x in (atol, rtol)), "tolerance")
    if a.dtype.kind in "iu" or b.dtype.kind in "iu":
        require(all(x.dtype.kind == "f" or all(abs(int(n)) <= 2**52 for n in x.flat)
                    for x in (a, b)), "lossy integer")
    a, b = a.astype(float), b.astype(float)
    with np.errstate(over="raise", invalid="raise"):
        delta = np.abs(a - b)
        bound = atol + rtol * np.abs(b)
        require(np.isfinite(bound).all() and np.all(delta <= bound), "pointwise difference")
    return float(np.max(delta))


def add_pair_capture(source, historical_sha):
    """Prepare a separate derivative of G1 first.inc, with both symmetry tests."""
    require(digest(source) == historical_sha, "unidentified observer")
    text = source.decode("utf-8-sig")
    before = 'near("symmetry",state.tangent,state.tangent.T,1e-4,1e-10)'
    after = before.replace('"symmetry"', '"symmetry_strict"')
    capture = "        d = np.abs(a-b)"
    require(text.count(before) == text.count(capture) == 1, "unexpected G1 sites")
    text = text.replace(before, after).replace(capture, '''        for name, value in (("lhs_",a), ("rhs_",b)):
            check(name+k not in arrays, "repeated comparison "+k)
            arrays[name+k] = value.copy()
        d = np.abs(a-b)''')
    ast.parse(text)
    return text.encode()


def compile_routes(catalog_file, bridge_file, catalog_hash, bridge_hash):
    require(sha(catalog_file) == catalog_hash and sha(bridge_file) == bridge_hash, "source pins")
    catalog, bridge = read(catalog_file), read(bridge_file)
    require(bridge["catalog"] == catalog_hash, "wrong bridge")
    routes, attempts, criteria = {}, set(), set()
    for entry, row in zip(catalog["cases"], bridge["rows"], strict=True):
        cid = entry["id"]
        identity = entry["historical_identity"]
        require(cid == row["id"] and cid not in routes and identity["attempt"] not in attempts, "alias")
        attempts.add(identity["attempt"])
        for name in ("historical_manifest", "input", "terminal", "observations"):
            item = entry[name]
            require(sha(Path(item["path"])) == item["sha256"], name)
        require(identity["manifest"] == entry["historical_manifest"]["sha256"], "manifest")
        sites = entry["historical_product"]["source_role_inventory"]
        for site in sites:
            require(sha(Path(site["path"])) == site["sha256"] == site["historical_pin"], "observer")
        observations = read(Path(entry["observations"]["path"]))
        require(observations["identity"] == identity, "raw identity")
        labels = {}
        for key in row["criteria"]:
            rule = bridge["criteria"][key]
            label = rule["label"]
            require(rule["case"] == cid and key not in criteria and label not in labels, "duplicate")
            criteria.add(key)
            check = observations["checks"][label]
            require(check["ok"] is True, "negative historical criterion")
            bounds = rule["archived_limits"]
            for field, value in bounds.items():
                require(check[field] == value and type(value) in (float, int)
                        and np.isfinite(value) and value >= 0, "bound")
            if "limit" in bounds:
                require(0 <= check["maximum"] <= bounds["limit"], "absolute")
                role = "scalar"
            elif "scale" in bounds:
                [factor] = set(bounds) - {"scale"}
                observed = check["error"] if "error" in check else check["max_abs"]
                require(0 <= observed <= bounds["scale"] * bounds[factor], "scaled")
                role = "scalar"
            elif "atol" in bounds:
                role = "pair"
                if bounds["rtol"] == 0:
                    require(0 <= check["max_abs"] <= bounds["atol"], "absolute pair")
            else:
                role = "predicate"
            labels[label] = dict(key=key, role=role, limits=bounds)
        require(set(labels) == set(observations.get("checks", {})), "criteria coverage")
        routes[cid] = dict(identity=identity, input=entry["input"]["sha256"], sites=sites,
                           selector=entry["historical_product"]["selector"],
                           meshes=row["embedded_mesh_digests"], aliases=row["aliases_A"],
                           limits=labels, assertions=entry["generator_assertions"],
                           units=entry["units"], oracle=row["oracle"], original=entry["historical_result"],
                           missing=entry["minimum_required_keys_missing"], transfer=row["transfer"],
                           launch=False, official=False)
    require(criteria == set(bridge["criteria"]), "missing key")
    return routes
