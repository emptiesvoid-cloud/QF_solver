"""Bounded diagnostic of the TET4 cantilever frequency discrepancy."""
from pathlib import Path
import json
import math
import time

import numpy as np
from scipy.sparse.linalg import eigsh
from solveur.benchmarks.gmsh_factory import BenchmarkMeshFactory
from solveur.core.assembly.assembler import GlobalAssembler
from solveur.mesh.gmsh_importer import GmshModelImporter

SIZES = (0.48, 0.24, 0.14)
MAX_FREE = 5000
SECONDS = 180.0
TOL = 1e-10
MODES = 6


def run(output: Path):
    output.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()

    def check_time():
        if time.monotonic() - start > SECONDS:
            raise TimeoutError("refinement time budget")

    setup = {
        "schema_version": 1, "mesh_scale_to_m": 1.0, "units": {"system": "SI"},
        "analysis": {"type": "linear_static", "method": "direct"},
        "materials": {"steel": {"type": "isotropic_3d", "E": 210e9, "nu": .3, "density": 7800.}},
        "groups": [
            {"name": "domain", "dimension": 3, "actions": [{"type": "elements", "element_type": "TET4", "material": "steel"}]},
            {"name": "x_min", "dimension": 2, "actions": [{"type": "fixed_dofs", "dofs": ["UX", "UY", "UZ"]}]},
            {"name": "x_max", "dimension": 2, "actions": [{"type": "surface_traction", "value": [0., 0., -4000.]}]},
        ],
    }
    setup_path = output / "setup.json"
    setup_path.write_text(json.dumps(setup), encoding="utf-8")
    reference = 1.875104068711961**2 / (2*math.pi*4**2) * math.sqrt(210e9 * (.5**4/12)/(7800*.5**2))
    rows = []
    for h in SIZES:
        check_time()
        tick = time.monotonic()
        mesh = BenchmarkMeshFactory().box_tetra(output / f"mesh-{h}.msh", length=4., width=.5, height=.5, mesh_size=h)
        model = GmshModelImporter().import_model(mesh, setup_path).model
        dofs = model.dof_manager()
        assembler = GlobalAssembler()
        fixed = assembler.fixed_indices(model, dofs)
        expected = {dofs.index(int(i), label) for i in np.flatnonzero(np.abs(model.nodes[:, 0]) < 1e-12)
                    for label in ("UX", "UY", "UZ")}
        if set(fixed) != expected:
            raise ValueError("clamp mismatch")
        free = np.setdiff1d(np.arange(dofs.ndof), fixed)
        if not MODES < len(free) <= MAX_FREE:
            raise ValueError("free DOF budget")
        k, m, _, _ = assembler.assemble_stiffness_and_mass(model, dofs)
        physical_mass = float(m.sum()/3)
        if abs(physical_mass/7800. - 1.) > 1e-10:
            raise ValueError("mass mismatch")
        k, m = (a[free][:, free].tocsr() for a in (k, m))
        check_time()
        values, vectors = eigsh(k, k=MODES, M=m, sigma=0., which="LM", tol=TOL,
                                maxiter=1000, v0=np.linspace(1., 2., len(free)))
        check_time()
        idx = np.argsort(values)
        values, vectors = values[idx], vectors[:, idx]
        if np.any(values <= 0) or not np.isfinite(values).all():
            raise ValueError("invalid eigenvalues")
        gram = vectors.T @ (m @ vectors)
        if np.max(np.abs(gram - np.eye(MODES))) > 1e-8:
            raise ValueError("mass orthogonality")
        # Euler-Bernoulli first bending shape, transverse displacement only.
        beta = 1.875104068711961
        x = model.nodes[:, 0] / 4.
        shape = np.cosh(beta*x) - np.cos(beta*x) - (
            (math.cosh(beta)+math.cos(beta))/(math.sinh(beta)+math.sin(beta))) * (np.sinh(beta*x)-np.sin(beta*x))
        trial = np.zeros((dofs.ndof, 2))
        for i, val in enumerate(shape):
            trial[dofs.index(i, "UY"), 0] = val
            trial[dofs.index(i, "UZ"), 1] = val
        trial = trial[free]
        trial /= np.sqrt(np.diag(trial.T @ (m @ trial)))
        mac = (trial.T @ (m @ vectors))**2
        modes = []
        for j, value in enumerate(values):
            v = vectors[:, j]
            kv, mv = k@v, value*(m@v)
            residual = float(np.linalg.norm(kv-mv)/max(np.linalg.norm(kv), np.linalg.norm(mv)))
            if not 0 <= residual <= 1e-8:
                raise ValueError("eigenpair residual")
            modes.append(dict(value=float(value), hz=float(np.sqrt(value)/(2*np.pi)),
                              residual=residual, mass=float(gram[j,j]),
                              bending_projection=float(mac[:,j].sum())))
        # The two nearly degenerate bending directions may rotate within their subspace.
        selected = sorted(range(MODES), key=lambda j: modes[j]["bending_projection"], reverse=True)[:2]
        selected.sort(key=lambda j: modes[j]["hz"])
        if any(modes[j]["bending_projection"] < .5 for j in selected):
            raise ValueError("first bending pair ambiguous")
        hz = sum(modes[j]["hz"] for j in selected)/2
        rows.append(dict(h=h, physical_mass=physical_mass, nodes=model.node_count, elements=len(model.elements), free=len(free),
                         modes=modes, bending_indices=selected, bending_hz=hz,
                         relative_beam_error=hz/reference-1, seconds=time.monotonic()-tick))
    for a,b in zip(rows, rows[1:]):
        b["observed_order"] = (math.log(abs(a["relative_beam_error"]/b["relative_beam_error"])) /
                               math.log(a["h"]/b["h"]))
    result = dict(scope="TET4_DIAGNOSTIC_ONLY", reference_hz=reference, levels=rows,
                  limits=dict(seconds=SECONDS, free_dofs=MAX_FREE, modes=MODES, eigsh_tol=TOL),
                  elapsed_seconds=time.monotonic()-start,
                  limitations=["Three unstructured meshes do not establish an asymptotic order.",
                               "Euler-Bernoulli neglects shear and rotary inertia.",
                               "Projection identifies the first bending subspace, without general spectral certification."])
    check_time()
    validate(result)
    (output / "audit.json").write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    return result


def validate(result):
    if result["scope"] != "TET4_DIAGNOSTIC_ONLY" or len(result["levels"]) != len(SIZES):
        raise ValueError("invalid scope")
    if result["elapsed_seconds"] > SECONDS or result["reference_hz"] <= 0:
        raise ValueError("invalid budget or reference")
    for h, row in zip(SIZES, result["levels"], strict=True):
        if row["h"] != h or not MODES < row["free"] <= MAX_FREE or len(row["modes"]) != MODES:
            raise ValueError("invalid level")
        if any(not 0 <= m["residual"] <= 1e-8 for m in row["modes"]):
            raise ValueError("invalid residual")
        if len(set(row["bending_indices"])) != 2 or not math.isfinite(row["relative_beam_error"]):
            raise ValueError("invalid bending identification")
