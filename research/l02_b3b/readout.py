"""Tabulate the frozen contrasts from the archived arrays, without a model or solver import."""

import json
import sys
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info


def read(file):
    return json.loads(file.read_bytes())


def tables(base):
    results = base / "results"
    summary = read(results / "summary.json")
    cross = read(results / "crossed.json")
    scale = 0.8 / (4 * (np.pi**2 + (np.pi / 0.8) ** 2))
    names = ("DAM", "AC", "COL")
    fields = {k: dict(np.load(results / k / "fields.npz", allow_pickle=False)) for k in names}
    i, j = np.indices((40, 32)).reshape(2, -1)
    edge = (i == 0) | (i == 39) | (j == 0) | (j == 31)
    masks = dict(all=np.ones_like(edge), edge=edge, interior=~edge, core=(i >= 10) & (i < 30) & (j >= 8) & (j < 24))
    areas = fields["DAM"]["area"]
    assert areas.shape == (1280,) and abs(sum(areas) - 0.8) < 1e-12
    old = fields["DAM"]
    output = {}

    def prod(x, y):
        return np.sum(areas[:, None] * x * y) / scale

    def norm(x):
        return np.sqrt(prod(x, x))

    def cells(x):
        return x.reshape(1280, 12, 2).mean(axis=1)

    for k in names:
        z = fields[k]
        row = summary["details"][k]
        y = z["cell_error"]
        assert np.allclose(z["area"], areas, rtol=1e-13, atol=0)
        pairs = {}
        for d in (0, 1):
            ids = np.arange(1280).reshape(40, 32)
            x1, x2 = [np.take(ids, range(q, ids.shape[d], 2), axis=d).ravel() for q in (0, 1)]
            a, b = areas[x1], areas[x2]
            mu = (a[:, None] * y[x1] + b[:, None] * y[x2]) / (a + b)[:, None]
            rem = a * np.sum((y[x1] - mu) ** 2, axis=1) + b * np.sum((y[x2] - mu) ** 2, axis=1)
            total = z["cell_total2"][x1] + z["cell_total2"][x2]
            retained = (a + b) * np.sum(mu**2, axis=1)
            check = retained + rem + z["cell_variance2"][x1] + z["cell_variance2"][x2]
            gap = np.max(abs(total - check) / total)
            assert gap <= 1e-10
            assert abs(retained.sum() / total.sum() - row["groups"]["xy"[d]]["total_fraction"]) <= 1e-10
            pairs["xy"[d]] = dict(
                max_relative_closure=gap,
                compensated_over_total=rem.sum() / total.sum(),
                retained_over_total=retained.sum() / total.sum(),
            )
        regions = {}
        for name, mask in masks.items():
            e = z["cell_total2"][mask]
            before = old["cell_total2"][mask]
            delta = (e - before) / scale
            regions[name] = dict(
                count=int(mask.sum()),
                better=int((delta < 0).sum()),
                worse=int((delta > 0).sum()),
                total_over_exact_global=e.sum() / scale,
                net=delta.sum(),
                rms_N_per_m=np.sqrt(e.sum() / areas[mask].sum()),
                mean_over_exact_global=z["cell_mean2"][mask].sum() / scale,
                between_over_exact_global=z["cell_between2"][mask].sum() / scale,
                within_over_exact_global=z["cell_within2"][mask].sum() / scale,
            )
        output[k] = dict(regions=regions, pairs=pairs)
        if k == "DAM":
            continue
        overlay = dict(np.load(results / (k + "-contrast.npz"), allow_pickle=False))
        sign = (z["sigma"] * old["sigma"])[:, None]
        # At fixed corners only the sign of the two crossed terms changes.
        direct = (sign - 1) * (old["p_cross"] + old["r_cross"])
        dp = z["p_iso"] + z["p_cross"] - (old["p_iso"] + sign * old["p_cross"])
        dr = z["r_exchange"] + z["r_cross"] - (old["r_exchange"] + sign * old["r_cross"])
        g = cells(overlay["sector_G"])
        d = cells(overlay["sector_D"])
        identity = dict(
            mean_D=norm(d - direct), mean_G=norm(g - dp - dr), mean_net=norm(y - old["cell_error"] - direct - dp - dr)
        )
        assert max(identity.values()) <= 1e-10
        assert abs(regions["all"]["net"] - cross["effects"][k]["squared"]["net"]) < 1e-10
        assert np.max(abs(overlay["net"] - (z["cell_total2"] - old["cell_total2"]) / scale)) < 1e-12
        output[k]["mean_effect"] = dict(
            identity=identity,
            D=norm(d),
            G=norm(g),
            p=norm(dp),
            r=norm(dr),
            p_signed=prod(dp, g) / prod(g, g),
            r_signed=prod(dr, g) / prod(g, g),
            unchanged_diagonals=int(np.sum(sign > 0)),
            net=norm(y - old["cell_error"]),
        )
    assert all(pool["num_threads"] == 1 for pool in threadpool_info())
    return output


if __name__ == "__main__":
    with Path(sys.argv[2]).open("x", encoding="utf-8", newline="\n") as f:
        json.dump(tables(Path(sys.argv[1])), f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
