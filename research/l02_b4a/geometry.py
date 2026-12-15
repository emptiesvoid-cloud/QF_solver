"""Bilinear surface diagnostics and native planar strain operators."""

from itertools import product
import numpy as np
from numpy.linalg import norm


def unit(v):
    return v / norm(v)


def geometry(el, w, store):
    x, xy, R, c, h = [w[k] for k in ("x", "xy", "frame", "centroid", "h")]
    samples = []
    tying = el.shear_tying_vectors(xy)
    points = el.gauss_pts + [(0.0, 0.0)] + [p for p in product((-1.0, 0.0, 1.0), repeat=2) if p != (0.0, 0.0)]
    strains = []
    for i, (xi, eta) in enumerate(points):
        _, dN = el.shape_functions(xi, eta)
        J = dN.T @ xy
        J3 = dN.T @ x
        n = np.cross(*J3)
        B = el.strain_matrices_local(xy, xi, eta, tying)
        samples.append(
            dict(
                natural=[xi, eta],
                J_m=J,
                J3_m=J3,
                normal=unit(n),
                det_m2=B.detJ,
                jac_surface_m2=norm(n),
                condition=np.linalg.cond(J),
            )
        )
        strains.append(np.vstack([B.Bm, B.Bb, B.Bs, B.Bd]))
    store["strain"] = np.stack(strains)
    store["tying_ABCD"] = np.stack([tying[k] for k in "ABCD"])

    def triangle(i, j, k):
        return np.cross(x[j] - x[i], x[k] - x[i])

    def split(a, b):
        return dict(
            normals=[unit(a), unit(b)],
            area_m2=0.5 * (norm(a) + norm(b)),
            angle_deg=np.degrees(np.arctan2(norm(np.cross(a, b)), a @ b)),
        )

    distances = (x - c) @ R[2]
    fourth = (x[3] - x[0]) @ unit(triangle(0, 1, 2))
    return dict(
        x=x,
        xp=w["xp"],
        xy=xy,
        d=w["d"],
        frame=R,
        conn=w["conn"],
        h=h,
        centroid=c,
        signed_heights_m=distances,
        max_height_over_h=max(abs(distances)) / h,
        fourth_from_ABC_m=fourth,
        normal=R[2],
        AC=split(triangle(0, 1, 2), triangle(0, 2, 3)),
        BD=split(triangle(0, 1, 3), triangle(1, 2, 3)),
        area_surface_gauss_m2=sum(s["jac_surface_m2"] for s in samples[:4]),
        area_plane_m2=sum(s["det_m2"] for s in samples[:4]),
        samples=samples,
        projection_gap_m=np.max(abs(x - w["xp"] - np.outer(distances, R[2]))),
        frame_gap=norm(R @ R.T - np.eye(3)),
        det_R=np.linalg.det(R),
    )
