"""Paired raw evidence for supervised observers. No execution entry point."""
import ast
from pathlib import Path

import numpy as np

from .contracts import compare_pair
from .producer import digest, encode, require


def instrument(source, source_sha):
    """Add one copy call without changing a comparison or importing the model.

    The isolated observer controller must supply _record_pair. The derivative
    is a new identity and requires independent review before execution.
    """
    require(digest(source) == source_sha, "observer substitution")
    text = source.decode("utf-8-sig")
    [perform] = [n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef)
                 and n.name == "perform"]
    [near] = [n for n in perform.body if isinstance(n, ast.FunctionDef) and n.name == "near"]
    key, lhs, rhs = [n.arg for n in near.args.args[:3]]
    require("_record_pair" not in text and not near.decorator_list, "ambiguous recorder")
    lines = text.splitlines(keepends=True)
    loc = near.body[0]
    lines.insert(loc.lineno - 1, " " * loc.col_offset + f"_record_pair({key}, {lhs}, {rhs})\n")
    output = "".join(lines).encode()
    compile(output, "<observer>", "exec")
    return output


class PairedEvidence:
    def __init__(self, path, identity, rules):
        self.path = Path(path)
        self.identity = identity
        self.rules = rules
        self.taken = {}

    def record(self, name, actual, reference):
        require(name in self.rules and name not in self.taken, "unknown or repeated operand")
        rule = self.rules[name]
        # Capture failures before any decision. The controller retains failed attempts.
        tag = digest(encode([self.identity, name, rule]))
        path = self.path / (tag + ".npz")
        a, b = np.asarray(actual), np.asarray(reference)
        require(a.dtype.kind in "fiu" and b.dtype.kind in "fiu", "non-numerical pair")
        with path.open("xb") as f:
            np.savez(f, actual=a, reference=b)
        if isinstance(actual, (list, tuple)) or isinstance(reference, (list, tuple)):
            compare_pair(actual, reference, rule["atol"], rule["rtol"])
        self.taken[name] = digest(path.read_bytes())

    def index(self):
        require(set(self.rules) == set(self.taken) and self.rules, "missing operands")
        return dict(identity=self.identity, files=self.taken.copy())


def verify(directory, identity, rules, index, attested):
    require(digest(encode(index)) == attested and index["identity"] == identity
            and set(index["files"]) == set(rules) and rules, "operand inventory")
    verdicts = {}
    for key, rule in rules.items():
        path = Path(directory) / (digest(encode([identity, key, rule])) + ".npz")
        require(digest(path.read_bytes()) == index["files"][key], "operand drift")
        with np.load(path, allow_pickle=False) as data:
            require(sorted(data.files) == ["actual", "reference"], "archive")
            verdicts[key] = compare_pair(data["actual"], data["reference"], rule["atol"], rule["rtol"])
    return verdicts
