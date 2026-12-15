"""Extended-precision direct analytic and exact-discrete Newmark trajectories."""
import sys
from decimal import Decimal as D, localcontext
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import HERE, PI, read, save


def trig(angle, cosine=False):
    pi = D(PI)
    x = (angle % (2 * pi))
    if x > pi:
        x -= 2 * pi
    term = total = D(1) if cosine else x
    power = 0 if cosine else 1
    while abs(term) > D("1e-66"):
        power += 2
        term *= -x * x / (power * (power - 1))
        total += term
    return total


def atan(x):
    assert 0 < x < 1
    power, total, index = x, x, 1
    while abs(power) > D("1e-66"):
        power *= -x * x
        index += 2
        total += power / index
    return total


def exact(study):
    model = read(study / "TET4_L01.json")
    material = model["materials"]["solid"]
    with localcontext() as context:
        context.prec = 70
        E = D(str(material["E"]))
        nu = D(str(material["nu"]))
        rho = D(str(material["density"]))
        mu = E / (2 * (1 + nu))
        lame = E * nu / ((1 + nu) * (1 - 2*nu))
        m, k = rho / 60, (lame + 2*mu) / 6
        omega = (k/m).sqrt()
        u0 = D(str(model["analysis"]["initial_displacements"][0]["value"]))
        energy = k*u0*u0/2
        trajectories = {}
        for case in read(study / "CASES.json"):
            h, steps = D(case["time_step"]), case["steps"]
            theta = 2*atan(h*omega/2)
            records = []
            for n in range(steps + 1):
                def state(phase):
                    u = u0*trig(phase, cosine=True)
                    v = -u0*omega*trig(phase)
                    a = -(k/m)*u
                    return dict(u=str(u), v=str(v), a=str(a), phase=str(phase), kinetic=str(m*v*v/2),
                                potential=str(k*u*u/2))
                records.append(dict(step=n, t=str(n*h), continuous=state(n*h*omega), discrete=state(n*theta)))
            trajectories[case["case"]] = dict(theta_rad=str(theta), frequency_disc_Hz=str(theta/(2*D(PI)*h)), rows=records)
        return dict(m_kg=str(m), k_N_per_m=str(k), omega_rad_s=str(omega), frequency_Hz=str(omega/(2*D(PI))),
                    u0_m=str(u0), energy_J=str(energy), trajectories=trajectories)


if __name__ == "__main__":
    save(HERE / "ANALYTICAL_TRAJECTORIES.json", exact(HERE))
