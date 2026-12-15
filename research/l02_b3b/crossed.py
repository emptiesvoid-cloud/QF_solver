"""Three fixed connectivities x available equilibrium vectors. No factorization or global solve."""

import sys
from pathlib import Path

import numpy as np
from scipy.sparse import load_npz

sys.path.insert(0, str(Path(__file__).parent))
from diagnostic import CHOICE, CORNERS, EXACT2, MASKS, conn, decomposition, dot, inf, state
from evidence import save
from mechanics import mv


def overlay(x, key, F):
    # Four sectors in CCW order AB, BC, CD, DA. Each sector lies entirely in one facet.
    cell = x[CORNERS, :2]
    centre = cell.mean(1)
    group = np.arange(len(CORNERS))
    corners = conn(key)
    vals = []
    for edge in range(4):
        half = np.where(MASKS[CHOICE[key]] > 0, [0, 0, 1, 1][edge], [0, 1, 1, 0][edge])
        face = 2 * group + half
        assert np.all((corners[face] == CORNERS[:, edge, None]).any(1))
        assert np.all((corners[face] == CORNERS[:, (edge + 1) % 4, None]).any(1))
        triangle = np.stack([centre, cell[:, edge], cell[:, (edge + 1) % 4]], axis=1)
        for node in range(3):
            bary = np.full(3, 1 / 6)
            bary[node] = 2 / 3
            pos = bary @ triangle
            uv = mv(F.inv[face].transpose(0, 2, 1), pos - F.x[face, 0])
            assert uv.min() > 0 and uv.sum(1).max() < 1
            g = np.c_[uv[:, 1] - 1 / 3, 1 / 3 - uv[:, 0]]
            vals.append(F.mean[face] + F.S * F.tw[face, None] * mv(F.inv[face], g))
    return np.stack(vals, axis=1)


def ip(x, y):
    # Uniform square areas, 4 equal sectors, each rule has 3 equal weights.
    return 0.8 * dot(x, y).mean() / EXACT2


def vector_contrast(q00, q10, q01, q11):
    D = q10 - q00
    U = q01 - q00
    G = q11 - q10
    interaction = G - U
    net = q11 - q00
    fields = dict(D=D, U=U, I=interaction, G=G, net=net)
    gram = {i: {j: ip(v, z) for j, z in fields.items()} for i, v in fields.items()}
    closure = abs(ip(net, net) - ip(D, D) - ip(G, G) - 2 * ip(D, G)) / ip(net, net)
    return dict(
        norms={k: np.sqrt(ip(v, v)) for k, v in fields.items()},
        gram=gram,
        cos_DG=ip(D, G) / np.sqrt(ip(D, D) * ip(G, G)),
        closure=closure,
    )


def matrix_contrast(old, new):
    a, b = [dict(np.load(p / "primary.npz")) for p in (old, new)]
    K0, K1 = [load_npz(p / "K.npz").tocsr() for p in (old, new)]
    for k in ("xyz", "fixed", "free", "dofs"):
        assert np.array_equal(a[k], b[k])
    df = b["f"] - a["f"]
    du = b["u"] - a["u"]
    dr = (K1 @ b["u"] - b["f"]) - (K0 @ a["u"] - a["f"])
    dK = K1 - K0
    lhs = K1 @ du
    action = dK @ a["u"]
    free = a["free"]
    rhs = df - action + dr

    def norm(v):
        return inf(v[free])

    def relative(y, x):
        return np.linalg.norm(y - x) / np.linalg.norm(x)

    u0 = a["u"][a["dofs"]]
    u1 = b["u"][b["dofs"]]
    support = a["fixed"]
    return dict(
        K0_nnz=K0.nnz,
        K1_nnz=K1.nnz,
        dK_nnz=dK.nnz,
        rel_K_F=np.linalg.norm(dK.data) / np.linalg.norm(K0.data),
        rel_load_inf=norm(df) / norm(a["f"]),
        delta_f=norm(df),
        delta_K_u0=norm(action),
        K1_delta_u=norm(lhs),
        delta_residual=norm(dr),
        identity=norm(lhs - rhs) / max(norm(lhs), norm(rhs)),
        old_residual_new_model=norm(K1 @ a["u"] - b["f"]) / norm(b["f"]),
        relative_w_nodes=relative(u1[:, 2], u0[:, 2]),
        relative_R_nodes=relative(u1[:, 3:5], u0[:, 3:5]),
        relative_support_reactions=relative(b["reactions"][support], a["reactions"][support]),
        max_delta_w=inf(u1[:, 2] - u0[:, 2]),
        max_delta_R=inf(u1[:, 3:5] - u0[:, 3:5]),
    )


def compare(old, paths, out):
    overlayQ = {}
    table = {}
    data = {}
    for v, path in paths.items():
        x, c, u = state(path)
        assert np.array_equal(c, conn(v))
        for mesh in CHOICE:
            tag = mesh + "_" + v
            row, F, d = decomposition(x, conn(mesh), u, mesh, tag)
            row["kind"] = "equilibrium" if v == mesh else "off_equilibrium"
            q = overlay(x, mesh, F)
            row["sector_energy_gap"] = abs(ip(q, q) * EXACT2 / (2 * F.S * row["Us"]) - 1)
            assert row["sector_energy_gap"] < 1e-10
            overlayQ[mesh, v] = q
            table[tag] = row
            data[mesh, v] = d
    comparisons = {}
    for key in paths:
        if key == "DAM":
            continue
        pairs = [("DAM", "DAM"), (key, "DAM"), ("DAM", key), (key, key)]
        q = [overlayQ[k] for k in pairs]
        e00, e10, e01, e11 = [data[k]["ET"] / EXACT2 for k in pairs]
        normalized = e11 - e00
        effect = dict(
            direct=(e10 - e00).sum(),
            u_original=(e01 - e00).sum(),
            interaction=(e11 - e10 - e01 + e00).sum(),
            response=(e11 - e10).sum(),
            net=normalized.sum(),
            improved_cells=int(np.sum(normalized < 0)),
            improved=-normalized[normalized < 0].sum(),
            worse=normalized[normalized > 0].sum(),
        )
        delta = {}
        for name in ["p", "r"]:
            y0 = data["DAM", "DAM"][name]
            y1 = data[key, key][name]
            delta[name] = np.linalg.norm(y1 - y0) / np.linalg.norm(y0)
        comparisons[key] = dict(
            vector=vector_contrast(*q), squared=effect, delta=delta, global_action=matrix_contrast(old, paths[key])
        )
        np.savez_compressed(
            out / (key + "-contrast.npz"),
            sector_D=q[1] - q[0],
            sector_U=q[2] - q[0],
            sector_G=q[3] - q[1],
            direct=e10 - e00,
            response=e11 - e10,
            interaction=e11 - e10 - e01 + e00,
            net=normalized,
        )
    save(out / "crossed.json", dict(fields=table, effects=comparisons))
    return table, comparisons
