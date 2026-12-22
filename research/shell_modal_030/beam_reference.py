"""Independent beam-limit shape and frequency comparison on the archived WP13 nodes."""
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, linear_sum_assignment


ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "qualification/0_2_8/wp13_08_mitc4_modal_diagnostic"


def compare():
    manifest = json.loads((CAMPAIGN / "manifest.json").read_text())
    path = CAMPAIGN / manifest["arrays_file"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != manifest["arrays_sha256"]:
        raise ValueError("WP13 NPZ identity")
    with np.load(path, allow_pickle=False) as archive:
        nodes = archive["main_m16x4_nodes"]
        phi = archive["main_m16x4_runtime_modes"]
        frequencies = archive["main_m16x4_runtime_frequencies"]
    x, y = nodes[:, 0], nodes[:, 1]
    clamp = x == 0
    assert np.array_equal(np.flatnonzero(clamp), np.arange(5))
    assert phi.shape == (400, 4)
    # WP13 retained UX, UY, UZ and two tangential rotations in node-major order.
    uz = np.zeros((len(nodes), 4))
    uz[~clamp] = phi[2::5, :]
    length, width, thickness = 1., .2, .01
    young, poisson, rho = 70e9, .3, 2700.
    shapes, reference_hz, labels = [], [], []
    for order, interval in enumerate([(1., 2.), (4., 5.), (7., 8.)], 1):
        beta = brentq(lambda z: np.cos(z)*np.cosh(z) + 1, *interval)
        c = (np.cosh(beta) + np.cos(beta)) / (np.sinh(beta) + np.sin(beta))
        s = beta*x/length
        shapes.append(np.cosh(s) - np.cos(s) - c*(np.sinh(s) - np.sin(s)))
        reference_hz.append(beta**2 / (2*np.pi*length**2) * thickness * np.sqrt(young/(12*rho)))
        labels.append(f"Euler-Bernoulli bending {order}")
    # Thin-strip limit J ~ b*t^3/3. Free-end torque vanishes. Ig is the polar area moment.
    shear = young / (2*(1+poisson))
    polar_inertia = width*thickness*(width**2 + thickness**2) / 12
    shapes.append(y*np.sin(np.pi*x/(2*length)))
    reference_hz.append(np.sqrt(shear * width*thickness**3/(3*rho*polar_inertia))/(4*length))
    labels.append("Saint-Venant torsion 1 (thin-strip J)")
    a = uz / np.linalg.norm(uz, axis=0)
    b = np.column_stack(shapes)
    b /= np.linalg.norm(b, axis=0)
    mac = (a.T @ b)**2
    rows, cols = linear_sum_assignment(-mac)
    return {
        "source_npz_sha256": manifest["arrays_sha256"],
        "observable": "signed global nodal UZ, unweighted spatial inner product",
        "scope": "WP13 gate applies to bending 1 only; other beam limits are diagnostic",
        "mac_columns": labels, "mac_matrix": mac.tolist(),
        "matched": [
            {"mode": int(i)+1, "reference": labels[j], "qf_Hz": frequencies[i],
             "reference_Hz": reference_hz[j],
             "frequency_difference_percent": 100*(frequencies[i]/reference_hz[j]-1),
             "MAC_UZ": mac[i,j]} for i,j in zip(rows, cols)
        ],
    }


def repeated_pair(folder):
    """The J5B square plate has an actual repeated Navier pair, unlike the WP13 cantilever."""
    manifest = (folder / "archive_manifest.json").read_bytes()
    if hashlib.sha256(manifest).hexdigest() != "3db7254e550881658d448c89c3520e0ef8aa26904d7baa09e1e2406e2d13cde7":
        raise ValueError("J5B manifest identity")
    hashes = {item["path"]: item["sha256"] for item in json.loads(manifest)["files"]}
    for name in ("attempt-0001.json", "checkpoints/mesh-0016.npz"):
        if hashlib.sha256((folder/name).read_bytes()).hexdigest() != hashes[name]:
            raise ValueError("J5B member identity")
    record = json.loads((folder/"attempt-0001.json").read_text())
    with np.load(folder/"checkpoints/mesh-0016.npz", allow_pickle=False) as archive:
        x, y, _ = archive["nodes"].T
        y = y + .5
        a = archive["translations"][:,2,1:3]
        np.testing.assert_array_equal(a,archive["modes_full_dof"][2::6,1:3])
        f = archive["frequencies_hz"][1:3]
    b = np.column_stack([np.sin(m*np.pi*x)*np.sin(n*np.pi*y) for m,n in [(1,2),(2,1)]])
    an = a/np.linalg.norm(a,axis=0)
    bn = b/np.linalg.norm(b,axis=0)
    q, r = np.linalg.qr(a)[0], np.linalg.qr(b)[0]
    sv = np.linalg.svd(q.T@r,compute_uv=False)
    rigidity = 70e9*.01**3 / (12*(1-.3**2))
    reference_hz = 5*np.pi/2*np.sqrt(rigidity/(2700*.01))
    return {"case":record["case_id"],"attempt":record["attempt_id"],"source_sha":record["source_commit"],
            "historical_status":record["campaign_status"],"mesh":"16x16","UZ_MAC_pairs":((an.T@bn)**2).tolist(),
            "min_squared_principal_cosine":float(min(sv)**2), "max_angle_rad": float(np.arccos(np.clip(min(sv),0,1))),
            "frequency_Hz":f.tolist(),"navier_frequency_Hz":reference_hz,"frequency_error_percent":(100*(f/reference_hz-1)).tolist()}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--j5b", type=Path, help="directory with the original J5B attempt-0001")
    args = parser.parse_args()
    print(json.dumps(repeated_pair(args.j5b) if args.j5b else compare(), indent=2, allow_nan=False))
