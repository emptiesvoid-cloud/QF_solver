"""Read the two captured stages of the proposed trial, or check the comparator on WP13."""
import argparse
from fractions import Fraction
import json
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

from research.shell_modal_030.monitored_case import CAMPAIGN, verify_operators


def exact_rows(a):
    return [[(j, Fraction(float(row[j]))) for j in np.flatnonzero(row)] for row in a]


def action(rows, phi):
    return [sum((a*phi[j] for j,a in row), Fraction()) for row in rows]


def assess(k, m, values, modes, oracle, nodes):
    verify_operators(k, m)
    if modes.shape != (400,4) or values.shape != (4,):
        raise ValueError("incomplete coverage")
    if not np.all(np.isfinite(modes)) or not np.all(np.isfinite(values)) or not np.all(np.diff(values)>0) or not np.all(values>0):
        raise ValueError("invalid or unordered eigenpairs")
    kr, mr = exact_rows(k), exact_rows(m)
    exact = []
    for value, vector in zip(values, modes.T):
        phi = [Fraction(float(x)) for x in vector]
        kv, mv = action(kr, phi), action(mr, phi)
        lm = [Fraction(float(value))*v for v in mv]
        num = sum((x-y)**2 for x,y in zip(kv,lm))
        den = max(sum(x*x for x in kv), sum(y*y for y in lm), 1)
        frac = num/den
        exact.append({"ratio":float(frac)**.5, "within_1e-8":frac <= Fraction(1,10**16)})
    gram = modes.T@m@modes
    mac = (modes.T@m@oracle)**2 / np.outer(gram.diagonal(), (oracle.T@m@oracle).diagonal())
    rows, cols = linear_sum_assignment(-mac)
    offdiag = np.linalg.norm(gram-np.diag(gram.diagonal()))/max(np.linalg.norm(gram),1)
    masserr = max(abs(gram.diagonal()-1))
    first_hz = float(np.sqrt(values[0])/(2*np.pi))
    beta = 1.875104068711961
    reference_hz = beta**2/(2*np.pi)*np.sqrt(70e9*.01**2/(12*2700))
    x = nodes[:,0]*beta
    ref = np.cosh(x)-np.cos(x)-(np.cosh(beta)+np.cos(beta))/(np.sinh(beta)+np.sin(beta))*(np.sinh(x)-np.sin(x))
    uz = np.zeros(len(x))
    uz[nodes[:,0]>0] = modes[2::5,0]
    shape_mac = (uz@ref)**2 / ((uz@uz)*(ref@ref))
    local_checks = {
        "residuals":all(r["within_1e-8"] for r in exact),
        "first_frequency_error":abs(first_hz/reference_hz-1)<=.02,
        "first_UZ_shape":shape_mac>=.999,
        "orthogonality": offdiag<=1e-8, "normalization":masserr<=1e-8,
        "same_mode_identities":np.array_equal(cols,range(4)) and min(mac[rows,cols])>=.999,
    }
    return {"precise_residuals":exact, "frequencies_Hz":(np.sqrt(values)/(2*np.pi)).tolist(),
            "mass_norm_error":masserr, "gram_offdiagonal":offdiag,"first_UZ_MAC":shape_mac,
            "first_frequency_error":abs(first_hz/reference_hz-1),"assigned_oracle_modes":(cols+1).tolist(),
            "matched_mass_MAC":mac[rows,cols].tolist(),
            "criteria_16x4":{key:bool(passed) for key,passed in local_checks.items()},
            "all_16x4":bool(all(local_checks.values()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--historical-operators", type=Path)
    source.add_argument("--trial-directory", type=Path)
    args = parser.parse_args()
    with np.load(next(CAMPAIGN.glob("*.npz")),allow_pickle=False) as archive:
        oracle, nodes = archive["main_m16x4_oracle_modes"], archive["main_m16x4_nodes"]
        if args.historical_operators:
            with np.load(args.historical_operators,allow_pickle=False) as data:
                output = assess(data["K_r"],data["M_r"],archive["main_m16x4_runtime_eigenvalues"],
                                archive["main_m16x4_runtime_modes"],oracle,nodes)
            if output["all_16x4"] or [r["within_1e-8"] for r in output["precise_residuals"]] != [False,True,True,True]:
                raise ValueError("historical negative control")
        else:
            folder = args.trial_directory
            native = json.loads((folder/"native.json").read_text())
            with np.load(folder/"before.npz",allow_pickle=False) as first, np.load(folder/"after.npz",allow_pickle=False) as second:
                if int(second["performed"]) != 1:
                    raise ValueError("missing refinement")
                output = {key:assess(first["K"],first["M"],state["values"],state["modes"],oracle,nodes)
                          for key,state in [("before",first),("after",second)]}
                # The frozen strict 400-coordinate route currently exports a retained partial result.
                retained = native.get("computed_result")
                if retained is None:
                    raise ValueError("unexpected native result path on frozen strict route")
                if (retained["method"] != "eigh" or retained["analysis"] != "modal"
                        or native.get("modal_validation_status") != "INCONCLUSIVE"
                        or native["diagnostics"].get("reason") != "dimension_budget"):
                    raise ValueError("unrecognized native outcome")
                emitted = np.asarray(retained["modes"])
                if emitted.shape != (510,4):
                    raise ValueError("native mode coverage")
                np.testing.assert_array_equal(emitted[:30],0.)
                physical = [i for i in range(30,510) if i%6 != 5]
                np.testing.assert_array_equal(emitted[physical],second["modes"])
                np.testing.assert_array_equal(retained["eigenvalues"],second["values"])
                np.testing.assert_allclose(retained["frequencies_hz"],np.sqrt(second["values"])/(2*np.pi), rtol=2e-15, atol=0.)
            output["native_status"] = native["modal_validation_status"]
            output["native_diagnostics"] = native.get("diagnostics",{})
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
