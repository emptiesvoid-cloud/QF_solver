"""Separate implementation using exact rational material constants and Cayley recurrence."""
import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import HERE, read, save


def recurrence(study):
    raw = read(study / "TET4_L01.json")
    material = raw["materials"]["solid"]
    E, nu, rho = (Fraction(str(material[name])) for name in ("E", "nu", "density"))
    k = E*(1-nu) / (6*(1+nu)*(1-2*nu))
    m = rho/60
    omega = math.sqrt(k/m)
    u0 = raw["analysis"]["initial_displacements"][0]["value"]
    out = {}
    for case in read(study / "CASES.json"):
        h = float(case["time_step"])
        r = omega*h/2
        c, s = (1-r*r)/(1+r*r), 2*r/(1+r*r)
        x, y = 1.0, 0.0
        data = []
        for n in range(case["steps"] + 1):
            t = n*h
            contin = omega*t
            data.append(dict(step=n, u=u0*x, v=u0*omega*y, a=-u0*omega**2*x,
                             continuous_u=u0*math.cos(contin), continuous_v=-u0*omega*math.sin(contin),
                             continuous_a=-u0*omega**2*math.cos(contin)))
            x, y = c*x+s*y, -s*x+c*y
        out[case["case"]] = data
    return dict(m_kg=str(m), k_N_per_m=str(k), trajectories=out)


if __name__ == "__main__":
    save(HERE / "INDEPENDENT_TRAJECTORIES.json", recurrence(HERE))
