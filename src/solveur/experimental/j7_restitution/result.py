"""Experimental SolveResult extension and strict standalone reader for regular J7."""

from __future__ import annotations

import base64
from dataclasses import dataclass, fields
from io import BytesIO
import json
from pathlib import Path
from zipfile import BadZipFile

import numpy as np

from solveur.core.dofs import DofManager
from solveur.core.result_serialization import nodal_state
from solveur.core.results import SolveResult
from solveur.io.json_reader import _reject_duplicate_keys
from solveur.mesh.validation import MeshReport
from .mechanics import AXES, CASE, NDOF, Mechanics, fingerprint, immutable


EXTENSION = "experimental_hex8_sri_j7"
SCHEMA = "qf-j7-regular-two-word-v1"
R2_SHA256 = "cac04ca6575389cc612eb354f8cd06ad4534c78cd47f0aef8974f7c74c0ce63f"


def nodal_words(rows):
    if not isinstance(rows, list) or len(rows) != NDOF // 3:
        raise ValueError("incomplete nodal displacement field")
    values = []
    for node, row in enumerate(rows):
        if not isinstance(row, dict) or type(row.get("node")) is not int or row["node"] != node:
            raise ValueError("nodal displacement ordering mismatch")
        dofs = row.get("dofs")
        if not isinstance(dofs, dict) or set(dofs) != set(AXES):
            raise ValueError("nodal displacement DOFs mismatch")
        for axis in AXES:
            value = dofs[axis]
            if type(value) not in (int, float) or not np.isfinite(value):
                raise ValueError("invalid displacement word")
            values.append(value)
    return np.asarray(values, dtype=float)


@dataclass(frozen=True, kw_only=True, eq=False)
class RegularJ7Result(SolveResult):
    mechanics: Mechanics
    displacements_low: np.ndarray
    origin: str
    seed_sha256: str

    def __post_init__(self):
        if self.origin not in (
            "injected_offline_R2",
            "computed_direct",
            "computed_refined_exact",
            "computed_refined_historical",
        ):
            raise ValueError("unknown candidate origin")
        if len(self.seed_sha256) != 64 or any(c not in "0123456789abcdef" for c in self.seed_sha256):
            raise ValueError("invalid seed identity")
        if self.origin == "injected_offline_R2" and self.seed_sha256 != R2_SHA256:
            raise ValueError("injected seed identity differs from archived R2")
        for name in ("displacements", "displacements_low"):
            word = np.asarray(getattr(self, name))
            if word.dtype != np.float64 or word.shape != (NDOF,) or not np.isfinite(word).all():
                raise ValueError(f"expected a finite full binary64 field for {name}")
            if np.any(word[self.mechanics.fixed] != 0.0):
                raise ValueError(f"prescribed DOF changed in {name}")
            object.__setattr__(self, name, immutable(word, "<f8"))
        if not np.array_equal(self.displacements + self.displacements_low, self.displacements):
            raise ValueError("the low word overlaps the rounded public displacement")

    @classmethod
    def from_words(cls, mechanics, high, low, origin, seed_sha256):
        replay = origin == "injected_offline_R2"
        return cls(
            status="REPLAY" if replay else "PASS",
            method="replay" if replay else origin.removeprefix("computed_"),
            displacements=high,
            displacements_low=low,
            mechanics=mechanics,
            origin=origin,
            seed_sha256=seed_sha256,
            node_count=NDOF // 3,
            element_count=64,
            dofs=DofManager.from_node_requirements({i: set(AXES) for i in range(NDOF // 3)}),
            mesh_report=MeshReport(
                status="ARCHIVED_INPUT" if replay else "PREASSEMBLED",
                details={"case": CASE, "scope": "regular J7 restitution"},
            ),
            solver={"candidate_origin": origin, "seed_sha256": seed_sha256},
        )

    def observables(self):
        return self.mechanics.observables(self.displacements, self.displacements_low)

    def state_digest(self):
        header = "/".join((SCHEMA, self.mechanics.digest(), self.origin, self.seed_sha256))
        return fingerprint(header, (("high", self.displacements), ("low", self.displacements_low)))

    def to_dict(self):
        data = super().to_dict()
        stream = BytesIO()
        np.savez_compressed(stream, **self.mechanics.arrays())
        data[EXTENSION] = {
            "schema": SCHEMA,
            "case": CASE,
            "origin": self.origin,
            "seed_sha256": self.seed_sha256,
            "displacements_low": nodal_state(self.dofs, self.displacements_low),
            "mechanics_npz_base64": base64.b64encode(stream.getvalue()).decode("ascii"),
            "mechanics_sha256": self.mechanics.digest(),
            "state_sha256": self.state_digest(),
            "observables": self.observables(),
        }
        return data


def load_regular_result(path: str | Path) -> RegularJ7Result:
    """Read both public displacement fields and the mechanical operands from one result JSON."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_reject_duplicate_keys)
    if not isinstance(payload, dict) or not isinstance(payload.get(EXTENSION), dict):
        raise ValueError("missing experimental two-word extension")
    item = payload[EXTENSION]
    if item.get("schema") != SCHEMA or item.get("case") != CASE:
        raise ValueError("wrong regular J7 schema or case")
    required = (
        "mechanics_npz_base64",
        "mechanics_sha256",
        "displacements_low",
        "state_sha256",
        "origin",
        "seed_sha256",
        "observables",
    )
    for name in required:
        if name not in item:
            raise ValueError(f"missing two-word result field: {name}")
    try:
        raw = base64.b64decode(item["mechanics_npz_base64"], validate=True)
        with np.load(BytesIO(raw), allow_pickle=False) as archive:
            names = [f.name for f in fields(Mechanics)]
            if sorted(archive.files) != sorted(names):
                raise ValueError("incomplete mechanical operands")
            mechanics = Mechanics(**{name: archive[name] for name in names})
    except (ValueError, BadZipFile, EOFError, TypeError) as exc:
        raise ValueError(f"invalid mechanical operands: {exc}") from exc
    if mechanics.digest() != item["mechanics_sha256"]:
        raise ValueError("mechanical fingerprint mismatch")
    state = RegularJ7Result.from_words(
        mechanics,
        nodal_words(payload.get("displacements")),
        nodal_words(item["displacements_low"]),
        item["origin"],
        item["seed_sha256"],
    )
    if state.state_digest() != item["state_sha256"]:
        raise ValueError("displacement/operator fingerprint mismatch")
    if {key: value for key, value in payload.items() if key != EXTENSION} != SolveResult.to_dict(state):
        raise ValueError("public result metadata mismatch")
    if state.observables() != item["observables"]:
        raise ValueError("stored observables disagree with the restored mechanical state")
    return state
