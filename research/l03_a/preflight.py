"""Sparse preflight, without a linear solve, global factorization or dense conversion."""

import sys, math, itertools, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import H, I, load, save, arr, peak, norm, np, check
from seal import installed, verify
import qf_solver
from scipy import sparse
from solveur.compatibility.preflight import preflight_model
from solveur.mesh.validation import MeshValidator
from solveur.core.assembly.assembler import GlobalAssembler
from solveur.core.analyses.dynamic_history import validated_history_probes
from solveur.core.analyses.dynamic_checkpoint import DynamicCheckpointSettings
from solveur.core.analyses.dynamic import _validated_newmark_parameters, NewmarkDynamicSolver
from solveur.core.analyses.dynamic_reduction import DynamicDofReducer
from solveur.elements.solid.tet10 import Tet10Element as T
from solveur.elements.solid.quadrature import tetra_duffy_rule
from solveur.core.solvers.policy import LinearSolverPolicy
from solveur.core.solvers.backend import select_backend
from solveur.core.solvers.linear import validate_residual_failure_tolerance

verify(H / "design02.json")
save(H / "preflight-origin.json", installed())
begin = time.perf_counter()
info = {}
model = qf_solver.load_model(H / "J23_MODEL.json")
model.analysis.validate()
assert model.analysis.type == "transient_dynamic" and model.analysis.method == "newmark"
dofs = model.dof_manager()
P = model.analysis.parameters
assert _validated_newmark_parameters(P) == (0.0001, 800, 0.25, 0.5)
assert P["rayleigh_alpha"] == P["rayleigh_beta"] == 0 and P["postprocess_mode"] == "summary"
assert not any(
    k in P
    for k in ("initial_displacements", "initial_velocities", "restart_from", "assume_spd", "spd_dense_check_max_dofs")
)
assert (
    validate_residual_failure_tolerance(P, "dynamic_residual_failure_tolerance")
    == validate_residual_failure_tolerance(P)
    == 1e-7
)
s = DynamicCheckpointSettings.from_parameters(P, 800)
assert s.requires_store and s.restart_from is None and all(s.should_save(i, 800) for i in range(1, 801))
assert len(validated_history_probes(dofs, P["history_probes"])) == 58 and P["checkpoint_keep_steps"]
assert all(dofs.index(i, l) == 3 * i + j for i in range(1377) for j, l in enumerate(("UX", "UY", "UZ")))
assert dofs.ndof == 4131
times = np.arange(801) * 0.0001
factors = np.array([NewmarkDynamicSolver._load_factor(P, i, t, 800, 0.0001) for i, t in enumerate(times)])
assert peak(factors - np.maximum(0.0, 1 - np.abs(times - 0.01) / 0.01)) < 1e-14
assert factors[0] == factors[200] == factors[-1] == 0.0 and factors[100] == 1.0
info["impulse_Ns"] = float(0.0001 * 100 * factors.sum())
rep = preflight_model(model)
rep.raise_for_error()
mesh = MeshValidator().validate(model)
info.update(compatibility=rep.status, mesh=mesh.status, mesh_errors=mesh.errors, mesh_warnings=mesh.warnings)
assert mesh.status != "FAIL" and not mesh.details["mechanical_rank"]["checked"]
t = arr(I / "transfer.npz")
x, c, f = [t[k] for k in ("coordinates", "connectivity", "nodal_force_n")]
assert np.array_equal(model.nodes, x) and np.array_equal([a.nodes for a in model.elements], c)
asm = GlobalAssembler()
fixed = asm.fixed_indices(model, dofs)
free = np.setdiff1d(np.arange(dofs.ndof), fixed)
assert np.array_equal(np.sort(fixed), np.flatnonzero(np.repeat(x[:, 0] == 0, 3))) and len(free) == 3888
assert min(dofs.ndof, len(free)) > 256 > 200
force = sum(asm.assemble_load_vectors(model, dofs), np.zeros(dofs.ndof))
assert np.array_equal(force, f.ravel())
# Check all six slots, recover the quadratic surface traction using only the faces.
edges = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]
v = x[c[:, :4]]
dist = max(peak(x[c[:, i + 4]] - (v[:, a] + v[:, b]) * 0.5) for i, (a, b) in enumerate(edges))
assert dist < 1e-14
det = np.linalg.det(v[:, 1:] - v[:, 0:1])
vol = det / 6
assert min(det) > 0 and abs(vol.sum() - 0.02) < 1e-14
assert peak(vol - arr(I / "j13_tet10_8x4x4_model_inputs.npz")["corner_volumes_nx8_ny4_nz4_m3"]) < 1e-16
sampled = []
face = np.zeros_like(f)
area = 0.0
faces = 0
for conn in c:
    coords = x[conn]
    assert T.stiffness_integration_rule(coords) == T.hammer_integration_rule()
    sampled.append(T.geometry_diagnostics(coords)["sampled_jacobian_min"])
    ids = np.flatnonzero(coords[:4, 0] == 2.0)
    if len(ids) != 3:
        continue
    faces += 1
    a, b, d = coords[ids]
    triangle = norm(np.cross(b - a, d - a)) / 2
    area += triangle
    for i, (j, k) in enumerate(edges):
        if j in ids and k in ids:
            face[conn[i + 4], 2] += 1e4 * triangle / 3
assert faces == 32 and abs(area - 0.01) < 1e-14 and peak(face - f) < 1e-13
info.update(
    nodes=len(x),
    elements=len(c),
    clamp=len(fixed) // 3,
    free=len(free),
    total=dofs.ndof,
    min_det=det.min(),
    max_det=det.max(),
    sampled_min=min(sampled),
    volume_m3=vol.sum(),
    max_midpoint_m=dist,
    end_faces=faces,
    area_m2=area,
    load_max_N=peak(face - f),
    load_N=f.sum(0),
    moment_Nm=np.cross(x, f).sum(0),
    probes=58,
)


def integral(index):
    return math.prod(math.factorial(p) for p in index) / math.factorial(3 + sum(index))


def rule_check(rule, degree):
    a, w = map(np.asarray, zip(*rule))
    assert peak(a.sum(1) - 1) < 1e-14
    errors = []
    for p in itertools.product(range(degree + 1), repeat=4):
        if sum(p) > degree:
            continue
        ref = integral(p)
        errors.append(abs(math.fsum(w * np.prod(a**p, axis=1)) / ref - 1))
    print("order", degree, "points", len(w), "max", max(errors), flush=True)
    assert max(errors) < 1e-12
    return dict(points=len(w), degree=degree, count=len(errors), relative_max=max(errors))


def orbit(v, w):
    return [(x, w) for x in sorted(set(itertools.permutations(v)))]


fpg5 = [((0.25,) * 4, -2 / 15)] + orbit((0.5, 1 / 6, 1 / 6, 1 / 6), 3 / 40)
fpg15 = [((0.25,) * 4, 8 / 405)]
for q in (-math.sqrt(15), math.sqrt(15)):
    b = (7 + q) / 34
    fpg15 += orbit((b, b, b, 1 - 3 * b), (2665 - 14 * q) / 226800)
d = (5 - math.sqrt(15)) / 20
fpg15 += orbit((d, d, 0.5 - d, 0.5 - d), 5 / 567)
info["rules"] = dict(
    Hammer4=rule_check(T.hammer_integration_rule(), 2),
    Duffy=rule_check(tetra_duffy_rule(5), 4),
    FPG5=rule_check(fpg5, 3),
    FPG15=rule_check(fpg15, 5),
)
info["model_seconds"] = time.perf_counter() - begin
print("Pre-assembly", info, flush=True)
tic = time.perf_counter()
K, M, ka, ma = asm.assemble_stiffness_and_mass(model, dofs)
info["assembly_seconds"] = time.perf_counter() - tic
assert all(sparse.isspmatrix_csr(a) and a.shape == (4131, 4131) and np.isfinite(a.data).all() for a in [K, M])
# Solids have no drilling DOF. No call to a factorization or a solver in this process.
red = DynamicDofReducer.from_system(model, dofs, M, K, fixed)
assert not red.has_condensation and red.reduced_size == 3888 and np.array_equal(free, red.free)
assert all((a[free][:, free] - b).nnz == 0 for a, b in [(K, red.stiffness), (M, red.mass)])
eff = red.stiffness + (1 / (0.25 * 0.0001**2)) * red.mass
selection = LinearSolverPolicy.assess(eff, "direct", P)
LinearSolverPolicy.enforce_method_contract(selection, P)
backend = select_backend(P.get("backend", "auto"), problem_size=len(free), parameters=P)
assert backend.selected == "scipy"
info.update(backend=backend.selected, selection=selection.to_dict(used_method="direct"), K_nnz=K.nnz, M_nnz=M.nnz)
rigid = [np.tile(a, len(x)) for a in np.eye(3)]
info["masses_kg"] = [float(u @ (M @ u)) for u in rigid]
assert all(abs(m - 156) < 1e-9 for m in info["masses_kg"])
assert (M - sparse.diags(M.diagonal())).nnz > 0
tic = time.perf_counter()
# Exact polynomial reference in barycentric coordinates. Only element blocks are dense.
eye = np.eye(4, dtype=int)
N = [[(2, 2 * e), (-1, e)] for e in eye] + [[(4, eye[j] + eye[k])] for j, k in edges]
moment = np.array([[sum(z * y * integral(p + q) for z, p in l for y, q in r) for r in N] for l in N])
Mref = 7800 * np.kron(moment, np.eye(3))
gram = (np.eye(4) + 1) / 120
mu = 210e9 / 2.6
lam = 210e9 * 0.3 / (1.3 * 0.4)
ks = []
for node, J in zip(v, det):
    X, Y, Z = node[1:] - node[0]
    g = np.array([np.cross(Y, Z), np.cross(Z, X), np.cross(X, Y)]) / J
    g = np.vstack([-g.sum(0), g])
    corner = (4 * eye - 1)[:, :, None] * g[None, :, :]
    sides = np.stack([4 * (eye[:, a, None] * g[b] + eye[:, b, None] * g[a]) for a, b in edges], axis=1)
    D = np.concatenate([corner, sides], axis=1).reshape(4, 30)
    A = (D.T @ gram @ D).reshape(10, 3, 10, 3)
    B = lam * A + mu * A.transpose(0, 3, 2, 1) + mu * np.einsum("ij,ab->iajb", np.trace(A, axis1=1, axis2=3), np.eye(3))
    ks.append(J * B.reshape(30, 30))
ids = (3 * c[:, :, None] + np.arange(3)).reshape(len(c), 30)
rr = np.repeat(ids, 30, axis=1).ravel()
cc = np.tile(ids, (1, 30)).ravel()
for a, name, blocks in [(M, "mass", det[:, None, None] * Mref), (K, "stiffness", np.asarray(ks))]:
    ref = sparse.coo_matrix((blocks.ravel(), (rr, cc)), shape=a.shape).tocsr()
    diff = a - ref
    rel = norm(diff.data) / norm(ref.data)
    print(name, rel, flush=True)
    assert rel <= 1e-10
    info[name] = dict(relative_frobenius=rel, max_abs=peak(diff.data), symmetry=norm((a - a.T).data) / norm(a.data))
info["independent_seconds"] = time.perf_counter() - tic
check()
sparse.save_npz(H / "K.npz", K)
sparse.save_npz(H / "M.npz", M)
np.savez(H / "forces.npz", reference=force, free=free, fixed=fixed, time=times, factor=factors)
info.update(gate="PASS", elapsed=time.perf_counter() - begin)
save(H / "preflight.json", info)
print("Gate", info["gate"], info["masses_kg"], info["elapsed"])

