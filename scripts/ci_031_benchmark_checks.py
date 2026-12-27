"""Executable regression checks for the two controlled 0.3.1 commands."""
from __future__ import annotations

import base64
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from unittest.mock import patch
import zipfile

import numpy as np
from scipy.linalg import eigh
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import spsolve

from ci_031_contract import require, sha


def read(path):
    return json.loads(path.read_bytes())


def identity(a):
    return hashlib.sha256(memoryview(a.toarray()).cast("B")).hexdigest()


@contextmanager
def observe(key, data):
    """Time the original solver without changing its arguments or returned pairs."""
    from solveur.core.analyses.modal import ModalAnalysisSolver
    from solveur.core.analyses.harmonic import HarmonicResponseSolver

    if key == "mesh12":
        original = ModalAnalysisSolver._solve_eigenproblem

        def timed(k, m, *args, **kwargs):
            data.update(K=identity(k), M=identity(m), k_nnz=int(k.nnz), m_nnz=int(m.nnz))
            start = time.perf_counter()
            result = original(k, m, *args, **kwargs)
            data["eigensolver_seconds"] = time.perf_counter() - start
            return result
        with patch.object(ModalAnalysisSolver, "_solve_eigenproblem", staticmethod(timed)):
            yield
    else:
        original = HarmonicResponseSolver.solve

        def timed(self, model):
            data["harmonic_calls"] = data.get("harmonic_calls", 0) + 1
            return original(self, model)
        with patch.object(HarmonicResponseSolver, "solve", timed):
            yield


def verify_files(root, name, revision):
    manifest = read(root / name)
    require(manifest["source"]["revision"] == revision and manifest["source"]["dirty"] is False, "source")
    entries = manifest["files"]
    require(len(entries) == len({row["path"] for row in entries})
            and {row["path"] for row in entries} == {p.name for p in root.iterdir() if p.name != name},
            "incomplete manifest")
    for row in entries:
        path = root / row["path"]
        require(path.is_file() and not path.is_symlink() and path.stat().st_size == row["size_bytes"] > 0
                and sha(path) == row["sha256"], "stale output " + path.name)
    return manifest


def assemble_tet4(model, dofs):
    """Isotropic tensor contraction and affine gradients, independent of the element class."""
    k = np.zeros((dofs.ndof, dofs.ndof))
    m = np.zeros_like(k)
    force = np.zeros(dofs.ndof)
    mu = 210e9 / 2.6
    lame = .3 * 210e9 / (1.3 * .4)
    for element in model.elements:
        nodes = list(element.nodes)
        xyz = model.nodes[nodes]
        affine = np.column_stack((np.ones(4), xyz))
        gradients = np.linalg.inv(affine)[1:].T
        volume = abs(np.linalg.det(affine)) / 6.
        face = [node for node in nodes if model.nodes[node, 0] == 4.]
        if len(face) == 3:
            u, v, w = model.nodes[face, 1:]
            for node in face:
                force[dofs.index(node, "UZ")] -= 4000. * abs(np.linalg.det([v-u, w-u])) / 6.
        indices = [[dofs.index(node, label) for label in ("UX", "UY", "UZ")] for node in nodes]
        for i, g in enumerate(gradients):
            for j, h in enumerate(gradients):
                block = np.ix_(indices[i], indices[j])
                k[block] += volume * (lame*np.outer(g, h) + mu*(np.eye(3)*(g@h) + np.outer(h, g)))
                m[block] += 7800.*volume*(1 + int(i == j))/20.*np.eye(3)
    return k, m, force


def norm_diff(a, b):
    return float(np.linalg.norm(a-b) / np.linalg.norm(b))


def dynamics(root, data):
    import pytest
    from solveur.core.analyses.settings import AnalysisSettings
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.errors import NumericalConvergenceError
    from solveur.core.solvers.exact_residual import exact_complex_residual
    from solveur.core.solvers.linear import LinearSystemSolver
    from solveur.mesh.gmsh_importer import GmshModelImporter
    from solveur.benchmarks.dynamic import _CantileverSweep

    model = GmshModelImporter().import_model(root/"dynamic_cantilever_tet4.msh", root/"static.setup.json").model
    dofs = model.dof_manager()
    assembler = GlobalAssembler()
    k0, m0, _, _ = assembler.assemble_stiffness_and_mass(model, dofs)
    fixed = assembler.fixed_indices(model, dofs)
    free = np.setdiff1d(np.arange(dofs.ndof), fixed)
    ka, ma, load = assemble_tet4(model, dofs)
    errors = [norm_diff(k0.toarray(), ka), norm_diff(m0.toarray(), ma),
              norm_diff(assembler.assemble_loads(model, dofs), load)]
    require(max(errors) < 1e-12 and abs(load.sum()+1000) < 1e-9 and len(free) == 240, "assembly")
    k, m = (a[free][:, free].tocsr() for a in (k0, m0))
    values, phi = eigh(ka[np.ix_(free, free)], ma[np.ix_(free, free)])
    natural = np.sqrt(values) / (2*np.pi)
    harmonic = read(root/"harmonic.json")
    rows = harmonic["frequency_response"]
    solver = harmonic["solver"]
    f = rows[3]["frequency_hz"]
    alpha = solver["rayleigh_alpha"]
    require(len(rows) == 6 and abs(f/natural[0]-1.) < 1e-8 and solver["rayleigh_beta"] == 0.
            and alpha == .02*2.*np.pi*f and np.all(values > 0), "physical sweep")
    tip = dofs.index(int(np.argmax(model.nodes[:, 0])), "UZ")
    rhs = load[free].astype(complex)
    forces = assembler.assemble_loads(model, dofs)[free].astype(complex)
    table = []
    for i, freq in enumerate([r["frequency_hz"] for r in rows] + [f*(1.-1e-4), f*(1.+1e-4)]):
        w = 2*np.pi*freq
        z = (k + (1j*w)*(alpha*m) - w**2*m).tocsr()
        ref = phi @ ((phi.T @ rhs)/(values - w*w + 1j*w*alpha))
        if i < 6:
            u = np.zeros(dofs.ndof, complex)
            for entry in rows[i]["displacements"]:
                for label, item in entry["dofs"].items():
                    u[dofs.index(entry["node"], label)] = complex(item["real"], item["imag"])
            require(not np.any(u[fixed]), "clamp")
            x = u[free]
        else:
            x = spsolve(z.tocsc(), forces)
        ok, ratio = exact_complex_residual(z, forces, x, 1e-7, deadline=time.perf_counter()+5)
        product = k@x - w*w*(m@x) + 1j*w*alpha*(m@x)
        balance = norm_diff(product, forces)
        j = int(np.flatnonzero(free == tip)[0])
        distance = norm_diff(x, ref)
        phase_error = float(np.angle(x[j] / ref[j]))
        amp_error = abs(abs(x[j])/abs(ref[j])-1.)
        require(ok and max(balance, distance, abs(phase_error), amp_error) < 1e-7, "complex response")
        table.append(dict(hz=freq, command=i < 6, condition=float(np.linalg.cond(z.toarray())),
                          exact=float(ratio), balance=balance, complex_relative=distance,
                          tip=[x[j].real, x[j].imag], reference=[ref[j].real, ref[j].imag],
                          amplitude=abs(x[j]), phase_rad=float(np.angle(x[j])), phase_error=phase_error,
                          amplitude_error=amp_error, inertia=np.linalg.norm(w*w*(m@x)),
                          damping=np.linalg.norm(w*alpha*(m@x)), elastic=np.linalg.norm(k@x)))
    require(np.argmax([v["amplitude"] for v in table[:6]]) == 3, "missing response peak")
    params = dict(type="harmonic_response", method="direct_frequency", rayleigh_alpha=alpha, rayleigh_beta=0.,
                  frequencies_hz=[r["frequency_hz"] for r in rows])
    model.analysis = AnalysisSettings.from_raw(params)
    sweep = _CantileverSweep(model, f)
    with pytest.raises(NumericalConvergenceError):
        sweep.solve_complex(k.astype(complex), -forces, parameters={})
    with pytest.raises(NumericalConvergenceError):
        sweep.solve_complex(k.astype(complex)*2, forces, parameters={})
    for change in (dict(rayleigh_alpha=0.), dict(frequencies_hz=[f]*6)):
        model.analysis = AnalysisSettings.from_raw(params | change)
        with pytest.raises(NumericalConvergenceError):
            _CantileverSweep(model, f)
    with pytest.raises(NumericalConvergenceError):
        LinearSystemSolver().solve_complex(csr_matrix((2, 2), dtype=complex), np.ones(2, complex))
    with pytest.raises(TimeoutError):
        exact_complex_residual(z, forces, x, 1e-7, deadline=0.)
    require(not exact_complex_residual(z, forces, -x, 1e-7, deadline=time.perf_counter()+5)[0], "bad x")
    with pytest.raises(ValueError):
        exact_complex_residual(z, forces, x*np.nan, 1e-7)
    guards = solver["cantilever_residual_checks"]
    require(guards["operators"]["K"]["sha256"] == identity(k)
            and guards["operators"]["M"]["sha256"] == identity(m), "clamped operators")
    require(guards["points"][3]["decision"] == "ACCEPT_EXACT" and len(guards["points"]) == 6, "guard")
    data.update(assembly=errors, force_norm=np.linalg.norm(rhs), total_load=load.sum(), alpha=alpha,
                K=identity(k), M=identity(m), eigen_hz=natural[:6].tolist(), points=table, guards=guards,
                negatives=["load", "operator", "damping", "grid", "singular", "timeout", "wrong", "nonfinite"])

def tet10_reference(model, dofs, fixed, k0, m0):
    """Integrate the quadratic basis by barycentric moments on the affine box mesh."""
    from math import factorial, prod

    xyz = model.nodes
    require(np.max(np.abs(xyz.min(axis=0))) < 1e-12
            and np.max(np.abs(xyz.max(axis=0) - [8., 1., 1.])) < 1e-12, "box bounds")
    labels = ("UX", "UY", "UZ")
    clamp = {dofs.index(int(i), label) for i in np.flatnonzero(xyz[:, 0] == 0.) for label in labels}
    require(clamp == set(fixed), "box clamp")
    unit = np.eye(4, dtype=int)
    edges = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]
    polys = [[(2, 2*u), (-1, u)] for u in unit] + [[(4, unit[i]+unit[j])] for i, j in edges]

    def moment(powers):
        return 6 * prod(factorial(int(v)) for v in powers) / factorial(int(sum(powers)) + 3)

    mass = np.array([[sum(a*b*moment(i+j) for a, i in p for b, j in q)
                      for q in polys] for p in polys])
    second = (np.ones((4, 4)) + np.eye(4)) / 20.
    mu, lame = 70e9/2.6, .3*70e9/(1.3*.4)
    ka = np.zeros((dofs.ndof, dofs.ndof))
    ma = np.zeros_like(ka)
    volume = 0.
    for e in model.elements:
        nodes = list(e.nodes)
        points = xyz[nodes]
        affine = np.column_stack((np.ones(4), points[:4]))
        vol = np.linalg.det(affine) / 6.
        require(vol > 0., "orientation")
        volume += vol
        g = np.linalg.inv(affine)[1:].T
        grad = np.zeros((10, 4, 3))
        for i in range(4):
            grad[i] = (4*unit[i, :, None]-1)*g[i]
        for r, (i, j) in enumerate(edges, 4):
            require(np.max(np.abs(2*points[r]-points[i]-points[j])) < 1e-11, "non-affine edge")
            grad[r, i], grad[r, j] = 4*g[j], 4*g[i]
        t = np.einsum("ira,rs,jsb->iajb", grad, second, grad)
        trace = np.einsum("iaja->ij", t)
        block = lame*t + mu*(t.transpose(0, 3, 2, 1) + np.einsum("ij,ab->iajb", trace, np.eye(3)))
        indices = [dofs.index(i, label) for i in nodes for label in labels]
        where = np.ix_(indices, indices)
        ka[where] += vol*block.reshape(30, 30)
        ma[where] += vol*2700.*np.kron(mass, np.eye(3))
    errors = [norm_diff(k0.toarray(), ka), norm_diff(m0.toarray(), ma)]
    require(abs(volume - 8.) < 1e-10 and max(errors) < 1e-11, "TET10 assembly")
    return dict(relative=errors, volume=volume, mass=ma.sum()/3, elements=len(model.elements))



def modes(root, data):
    from solveur.core.analyses import bounded_modal_exact as exact
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.mesh.gmsh_importer import GmshModelImporter
    from solveur.verification.tet10_mass_modal_loads import _certify_pairs, _mode_vector

    result = read(root/"modal_tet10.result.json")
    s = result["solver"]
    cert = s["modal_residual_validation"]
    require(result["status"] == "PASS" and s["initial_modal_validation"]["reason"] == "sparse_work_budget"
            and s["modal_validation_status"] == cert["status"] == "PASS_CERTIFIED"
            and s["modal_use_policy"] == "CERTIFIED_ONLY" and s["spectral_completeness"] == "NOT_VERIFIED"
            and cert["tolerance"] == 1e-8 and len(cert["checks"]) == 6 and cert["elapsed_seconds"] < 40.,
            "modal certificate")
    model = GmshModelImporter().import_model(root/"modal_tet10.msh", root/"modal_tet10.setup.json").model
    dofs = model.dof_manager()
    assembler = GlobalAssembler()
    k0, m0, _, _ = assembler.assemble_stiffness_and_mass(model, dofs)
    fixed = assembler.fixed_indices(model, dofs)
    free = np.setdiff1d(np.arange(dofs.ndof), fixed)
    k, m = (a[free][:, free].tocsr() for a in (k0, m0))
    require(data["K"] == identity(k) and data["M"] == identity(m), "different operators")
    require(cert["stiffness_sha256"] == data["K"] and cert["mass_sha256"] == data["M"]
            and cert["stored_terms"] == data["k_nnz"] + data["m_nnz"], "operator pin")
    data["assembly"] = tet10_reference(model, dofs, fixed, k0, m0)
    full = np.column_stack([_mode_vector(row["shape"], model) for row in result["modes"]])
    x = full[free]
    lam = np.array([row["eigenvalue"] for row in result["modes"]])
    require(not np.any(full[fixed]) and np.all(np.diff(lam) > 0) and np.linalg.matrix_rank(x) == 6, "rank")
    gram, stiff = x.T@(m@x), x.T@(k@x)
    require(np.max(np.abs(gram - np.eye(6))) < 1e-8 and norm_diff(stiff, np.diag(lam)) < 1e-8, "Gram")
    start = time.perf_counter()
    # Full dense generalized eigensystem (LAPACK divide-and-conquer), distinct from shift-invert.
    ref, basis = eigh(k.toarray(), m.toarray(), driver="gvd")
    data["dense_seconds"] = time.perf_counter()-start
    require(len(ref) == 2382 and np.all(ref > 0) and ref[6] > lam[-1], "spectral selection")
    mac = np.abs(basis[:, :6].T @ (m @ x))**2
    table = []
    for i, value in enumerate(lam):
        a, b = k@x[:, i], value*(m@x[:, i])
        ratio = np.linalg.norm(a-b)/max(np.linalg.norm(a), np.linalg.norm(b))
        check = cert["checks"][i]
        exact_ratio = float(Fraction(check["residual_ratio_squared"]))**.5
        require(check["status"] == "PASS_CERTIFIED" and max(ratio, exact_ratio) <= 1e-8
                and abs(value/ref[i]-1.) < 1e-7 and mac[i, i] > .999, "mode "+str(i+1))
        table.append(dict(value=value, reference=ref[i], frequency=result["modes"][i]["frequency_hz"],
                          absolute=np.linalg.norm(a-b), relative=ratio, exact=exact_ratio,
                          mass=gram[i, i], mac=mac[i, i], shape_sha256=hashlib.sha256(x[:, i].tobytes()).hexdigest()))
    negatives = {}

    def reject(key, target, values=lam, vectors=x, stiffness=k, mass=m, seconds=40.):
        outcome = _certify_pairs(stiffness, mass, values, vectors, time.perf_counter()+seconds,
                                 operator_hashes=(data["K"], data["M"]))
        negatives[key] = [outcome.status, outcome.reason]
        require(outcome.status == target, "negative " + key)

    bad = x.copy()
    bad[:, 1] = x[:, 0]
    reject("duplicate", "FAIL", vectors=bad)
    bad = x.copy()
    bad[:, 1] += x[:, 0]*.01
    reject("orthogonality", "FAIL", vectors=bad)
    reject("normalization", "FAIL", vectors=x*2)
    wrong = lam.copy()
    wrong[0] *= .9
    reject("residual", "FAIL", values=wrong)
    require(negatives["residual"][1] == "one_or_more_represented_residuals_fail", "false negative")
    reject("budget", "INCONCLUSIVE", seconds=-1.)
    reject("identity", "INCONCLUSIVE", stiffness=k*2.)
    reject("mass", "INCONCLUSIVE", mass=-m)
    reject("nonfinite", "INCONCLUSIVE", vectors=x*np.nan)
    reject("storage", "INCONCLUSIVE", mass=k)
    clock = [time.perf_counter()]
    original = exact._pair_check

    def expire_after_pair(*args):
        check = original(*args)
        clock[0] += 60.
        return check
    with patch.object(exact, "_pair_check", expire_after_pair), patch.object(exact, "perf_counter", lambda: clock[0]):
        reject("failure_then_expiry", "FAIL", values=wrong)
        clock[0] = time.perf_counter()
        reject("expiry_after_first_success", "INCONCLUSIVE")
    data.update(gram=gram.tolist(), stiff=stiff.tolist(), mac=mac.tolist(), pairs=table,
                next_lambda=ref[6], count_positive=int(np.sum(ref > 0)), validation=cert,
                original=s["initial_modal_validation"], arpack=s["arpack"], negatives=negatives,
                initial_seconds=s["initial_analysis_seconds"], spectral_completeness=s["spectral_completeness"])


def check_cli(key, out, data, revision):
    from PIL import Image

    program = "scripts/run_tet10_mass_modal_loads_vnv.py"
    dynamic = key == "mesh02"
    if dynamic:
        command = ["-m", "solveur.cli.main", "benchmark", "--case", "BM-DYN-CANTILEVER-001"]
        name, summary = "benchmark_manifest.json", "benchmark_summary.json"
    else:
        # This command copies its outputs relative to __file__. Isolate the exact script.
        copy = out/"cli"/program
        copy.parent.mkdir(parents=True)
        shutil.copyfile(program, copy)
        require(sha(copy) == sha(Path(program)), "CLI bytes")
        command = [str(copy)]
        name, summary = "vnv_manifest.json", "summary.json"
    api_root, = [p.parent for p in out.rglob(name)]
    meta = verify_files(api_root, name, revision)
    dest = out/"cli-output"
    when = time.perf_counter()
    proc = subprocess.run([sys.executable, "-B", *command, "--output", str(dest)], capture_output=True,
                          env=dict(os.environ, PYTHONPATH=str(Path.cwd()/"src")), timeout=160)
    data.update(cli_seconds=time.perf_counter()-when, code=proc.returncode,
                stdout=proc.stdout.decode()[-1500:], stderr=proc.stderr.decode()[-1500:])
    require(proc.returncode == 0, "CLI failure")
    root = dest/"BM-DYN-CANTILEVER-001" if dynamic else dest
    cli_meta = verify_files(root, name, revision)
    api, cli = read(api_root/summary), read(root/summary)
    for result in (api, cli):
        require(len(result["checks"]) == (3 if dynamic else 12)
                and all(check["status"] == "PASS" for check in result["checks"]), "mandatory checks")
    if dynamic:
        require(cli["status"] == api["status"] == "PASS" and cli_meta["solver"] == meta["solver"]
                and cli_meta["benchmark_id"] == meta["benchmark_id"] == "BM-DYN-CANTILEVER-001"
                and set(api["files"].values()) == {p.name for p in api_root.iterdir()}, "benchmark files")
        np.testing.assert_allclose(cli["metrics"]["harmonic_tip_amplitudes"],
                                   api["metrics"]["harmonic_tip_amplitudes"], rtol=1e-7, atol=0.)
        require(read(root/"harmonic.json")["solver"]["max_relative_residual_norm"] <= 1e-7, "CLI balance")
    else:
        require(cli["status"] == api["status"] == "PASS_TECHNICAL_VERIFICATION"
                and cli_meta["study_id"] == meta["study_id"] == "VNV-TET10-MASS-MODAL-LOADS-013", "study")
        np.testing.assert_allclose(cli["modal"]["frequencies_hz"], api["modal"]["frequencies_hz"],
                                   rtol=1e-8, atol=0.)
        require(read(root/"modal_tet10.result.json")["solver"]["modal_validation_status"] == "PASS_CERTIFIED",
                "CLI modes")
        for file in ("summary.json", "report.md", "tet10_modal_mode1.png", "vnv_manifest.json"):
            require(sha(root/file) == sha(out/"cli/qualification/vnv/tet10_mass_modal_loads/reference"/file),
                    "report copy")
        png = root/"tet10_modal_mode1.png"
        require(png.name in (root/"report.md").read_text() and
                sha(png) == sha(out/"cli/docs/assets/reviews"/png.name), "image link")
        with Image.open(png).convert("RGB") as image:
            require(sum(max(p)-min(p) > 20 for p in image.getdata()) > 5000, "empty image")
    data.update(summary=cli, api_manifest=meta, cli_manifest=cli_meta)
    data["cli_numerics"] = read(root/("harmonic.json" if dynamic else "modal_tet10.result.json"))["solver"]
    # Retain exactly the command outputs, outside the ephemeral mount. No caches or environment.
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for folder, label in ((api_root, "api"), (root, "cli")):
            for file in sorted(folder.iterdir()):
                require(file.is_file() and not file.is_symlink(), "output type")
                z.write(file, label+"/"+file.name)
    require(stream.tell() < 24*1024**2, "command archive limit")
    data["outputs_zip_sha256"] = hashlib.sha256(stream.getvalue()).hexdigest()
    data["outputs_zip_base64"] = base64.b64encode(stream.getvalue()).decode()
    (dynamics if dynamic else modes)(api_root, data)
