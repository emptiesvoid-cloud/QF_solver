"""Persist the represented element operator and both displacement words together."""

from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from .operator import assemble, check_mesh, load_and_supports
from .words import Words, cross, matvec


def fingerprint(fields):
    h = sha256(b"qf-distorted-j7-v1")
    for name in sorted(fields):
        a = np.asarray(fields[name])
        h.update(f"{name}:{a.dtype.str}:{a.shape}:".encode())
        h.update(a.tobytes())
    return h.hexdigest()


def vector_sum(rows):
    return Words(rows.hi.T, rows.lo.T).sum_last()


def wrench(x, rows):
    return vector_sum(rows), vector_sum(cross(x, rows))


@dataclass
class DistortedResult:
    coordinates: np.ndarray
    cells: np.ndarray
    arm: str
    blocks: Words
    u: Words
    single_word_assembly: bool = False

    def __post_init__(self):
        check_mesh(self.coordinates, self.cells, self.arm)
        for data, shape in ((self.blocks, (16, 24, 24)), (self.u, (135,))):
            for word in (data.hi, data.lo):
                if word.dtype != np.float64 or word.shape != shape or not np.isfinite(word).all():
                    raise ValueError("invalid distorted J7 words")
        _, fixed = load_and_supports(self.coordinates)
        if np.any(self.u.hi[fixed]) or np.any(self.u.lo[fixed]):
            raise ValueError("invalid prescribed displacement")

    def save(self, path):
        fields = dict(
            coordinates=self.coordinates,
            cells=self.cells,
            arm=np.array(self.arm),
            single=np.array(self.single_word_assembly),
            k_hi=self.blocks.hi,
            k_lo=self.blocks.lo,
            u_hi=self.u.hi,
            u_lo=self.u.lo,
        )
        path = Path(path)
        # Publish only a closed archive, preserving an earlier result on collision.
        with NamedTemporaryFile(dir=path.parent, delete=False) as out:
            temporary = Path(out.name)
        try:
            with temporary.open("wb") as stream:
                np.savez_compressed(stream, **fields, checksum=np.array(fingerprint(fields)))
            os.link(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    @classmethod
    def load(cls, path):
        with np.load(path, allow_pickle=False) as a:
            fields = {k: a[k] for k in a.files if k != "checksum"}
            expected = {"coordinates", "cells", "arm", "single", "k_hi", "k_lo", "u_hi", "u_lo"}
            if (
                set(fields) != expected
                or fields["single"].dtype != np.bool_
                or fields["single"].shape != ()
                or fingerprint(fields) != str(a["checksum"])
            ):
                raise ValueError("distorted J7 payload checksum")
        return cls(
            fields["coordinates"],
            fields["cells"],
            str(fields["arm"]),
            Words(fields["k_hi"], fields["k_lo"]),
            Words(fields["u_hi"], fields["u_lo"]),
            bool(fields["single"]),
        )

    def observables(self):
        x = Words.of(self.coordinates)
        f, fixed = load_and_supports(self.coordinates)
        k = assemble(self.cells, self.blocks, single_word=self.single_word_assembly)
        ku = matvec(k, self.u)
        raw = ku - Words.of(f)
        reaction = Words.of(np.zeros(135))
        reaction[fixed] = raw[fixed]
        net = (reaction + Words.of(f)).reshape(45, 3)
        closure_f, closure_m = wrench(x, net)
        support_f, support_m = wrench(x, reaction.reshape(45, 3))
        half = Words.of(0.5)
        work = (self.u * Words.of(f)).sum_last() * half
        energy = (self.u * ku).sum_last() * half
        scale = np.linalg.norm(f)
        numerator = [
            abs(float((energy - work).hi)),
            np.linalg.norm(raw.hi[~fixed]),
            np.linalg.norm(closure_f.hi),
            np.linalg.norm(closure_m.hi),
        ]
        denominator = [max(1.0, abs(float(work.hi))), max(1.0, scale), max(1.0, scale), max(1.0, 20 * scale)]
        names = (
            "energy_identity_relative",
            "dof_equilibrium_residual_relative",
            "force_resultant_closure_relative",
            "moment_balance_force_length_relative",
        )
        criteria = {
            name: dict(numerator=n, denominator=d, ratio=n / d, status="PASS" if n / d <= 1e-10 else "FAIL")
            for name, n, d in zip(names, numerator, denominator)
        }
        cuts = {}
        for station in (5, 10, 15):
            nodal = Words.of(np.zeros((45, 3)))
            for cell, block in zip(self.cells, self.blocks):
                xx = self.coordinates[cell, 0]
                if xx.min() == station:
                    on = xx == station
                    ids = cell[on]
                    dofs = (3 * cell[:, None] + np.arange(3)).ravel()
                    fe = matvec(block, self.u[dofs]).reshape(8, 3)
                    nodal[ids] = nodal[ids] + fe[on]
            cf, cm = wrench(x - Words.of([station, 0.5, 0.02]), nodal)
            cuts[str(station)] = dict(
                force_N=cf.hi.tolist(),
                moment_Nm=cm.hi.tolist(),
                force_error_N=(cf - Words.of([0, 0, 1])).hi.tolist(),
                moment_error_Nm=(cm - Words.of([0, station - 20, 0])).hi.tolist(),
            )
        tip = self.u.reshape(45, 3)[self.coordinates[:, 0] == 20, 2]
        avg = tip.sum_last() / Words.of(9.0)
        return dict(
            criteria=criteria,
            cuts=cuts,
            clamp_force_N=support_f.hi.tolist(),
            clamp_moment_Nm=support_m.hi.tolist(),
            closure_force_N=closure_f.hi.tolist(),
            closure_moment_Nm=closure_m.hi.tolist(),
            reaction_hi_N=reaction.hi[fixed].tolist(),
            reaction_lo_N=reaction.lo[fixed].tolist(),
            signed_tip_uz_m=tip.hi.tolist(),
            signed_tip_mean_words_m=[float(avg.hi), float(avg.lo)],
        )
