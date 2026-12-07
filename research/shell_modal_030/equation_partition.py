"""Diagnose which equations carry the archived mode-one defect. No linear solve."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix


def digest(a):
    s = hashlib.sha256()
    s.update(str(a.dtype).encode("ascii"))
    s.update(repr(a.shape).encode("ascii"))
    s.update(a.tobytes(order="C"))
    return s.hexdigest()


def compare(path):
    from solveur.core.analyses.modal_residual_validation import _modal_eigenpair_preflight
    from solveur.verification.mitc4_modal import Mitc4ModalCantileverStudy
    from solveur.api import preflight_model

    root = Path(__file__).resolve().parents[2]
    base = root / "qualification/0_2_8/wp13_08_mitc4_modal_diagnostic"
    doc = json.loads(next(base.glob("*evidence.json")).read_text())
    point = next(row for row in doc["campaign"]["points"] if row["mesh"] == [16, 4])
    with np.load(path, allow_pickle=False) as data, np.load(next(base.glob("*.npz")), allow_pickle=False) as archived:
        k, m = data["K_r"], data["M_r"]
        if any(digest(a) != point["matrix_digests"][name] for a, name in [(k, "reduced_stiffness"), (m, "reduced_mass")]):
            raise ValueError("matrix identity mismatch")
        idx = data["reduced_global_dof_indices"]
        np.testing.assert_array_equal(idx, [i for i in range(30,510) if i % 6 != 5])
        coords = archived["main_m16x4_nodes"]
        phi = archived["main_m16x4_runtime_modes"]
        lam = archived["main_m16x4_runtime_eigenvalues"]
    vector = phi[:,0]
    value = lam[0]
    axes = ["UX","UY","UZ","RX","RY"]
    in_plane = (idx % 6) < 2
    # y -> -y mirrors polar translations by diag(1,-1,1) and axial rotations by diag(-1,1,-1).
    lookup = {tuple(p): j for j,p in enumerate(np.round(coords,12))}
    partners = [lookup[(x,-y,z)] for x,y,z in np.round(coords,12)]
    local = {int(global_id): j for j,global_id in enumerate(idx)}
    perm = np.array([local[6*partners[i//6] + i%6] for i in idx])
    sign = np.array([1,-1,1,-1,1])[idx%6]
    np.testing.assert_allclose(coords, np.array([(x,y,0) for x in np.linspace(0,1,17) for y in np.linspace(-.1,.1,5)]), atol=1e-15, rtol=0)
    bending = vector.copy()
    bending[in_plane] = 0
    even = (bending + sign*bending[perm])/2
    kz, mz = k@vector, m@vector
    residual = kz-value*mz
    denom = max(np.linalg.norm(kz), abs(value)*np.linalg.norm(mz), 1.)
    def ratio(v, vlam):
        kv, mv = k@v, m@v
        return float(np.linalg.norm(kv-vlam*mv)/max(np.linalg.norm(kv), abs(vlam)*np.linalg.norm(mv), 1.))
    quotient = float((vector@kz)/(vector@mz))
    least_squares = float((kz@mz)/(mz@mz))
    reason, ops = _modal_eigenpair_preflight(csr_matrix(k), csr_matrix(m), lam, phi)
    model,_ = Mitc4ModalCantileverStudy().build_model(16,4)
    scope = preflight_model(model)
    return {
        "definition": "unweighted norm on mixed reduced equations as prescribed by WP13; percentages are numerical shares, not physical energies",
        "model_preflight": {"status": scope.status, "qualified_scope": scope.qualified_scope},
        "certifier_metadata_on_archived_pairs": {"reason":reason, "count_at_exit":ops, "default_validation_policy":"strict"},
        "operator_cross_blocks_abs_max": [float(np.max(abs(a[np.ix_(in_plane,~in_plane)]))) for a in (k,m)],
        "operator_mirror_relative_F": [float(np.linalg.norm(a - a[np.ix_(perm,perm)]*sign[:,None]*sign[None,:])/np.linalg.norm(a)) for a in (k,m)],
        "actual_archived_vector_ratio": ratio(vector,value),
        "relative_norm_removed_inplane": float(np.linalg.norm(vector[in_plane])/np.linalg.norm(vector)),
        "squared_residual_share_percent_by_dof": {name: float(100*np.sum(residual[idx%6==j]**2)/np.sum(residual**2)) for j,name in enumerate(axes)},
        "diagnostic_counterfactuals": {"zero_inplane_only":ratio(bending,value),"also_mirror_project":ratio(even,value),
                                      "same_vector_rayleigh":ratio(vector,quotient),"same_vector_minimum_numerator":ratio(vector,least_squares)},
        "least_squares_eigenvalue_change_relative":float((least_squares-value)/value),
        "residual_parallel_to_Mphi_over_denominator":float(abs((residual@mz)/np.linalg.norm(mz))/denom),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operators", type=Path)
    print(json.dumps(compare(parser.parse_args().operators), indent=2, allow_nan=False))
