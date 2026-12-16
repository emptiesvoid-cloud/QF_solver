"""Select matched historical squares using geometry only, export signed input slices."""

import hashlib
import json
import zipfile
from pathlib import Path
import numpy as np

H = Path.cwd()
HERE = Path(__file__).parent
T = H / "source"
T.mkdir(exist_ok=True)
intake = json.loads((H / "intake.json").read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(tag, k):
    src = H / "data" / tag / (k + ".npz")
    assert sha(src) == intake["input"][tag + "/" + src.name]["sha256"]
    return np.load(src, allow_pickle=False)


def emit(p, rows):
    p.write_bytes((json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode())


def pick():
    cells = []
    owner = H.parent / "qf_l02_b3e_20261215/L02-B3e-Owner.zip"
    with zipfile.ZipFile(owner) as archive:
        reg = {r[66:]: r[:64] for r in archive.read("L02-B3e/SHA256SUMS.txt").decode().splitlines()}
        assert (
            hashlib.sha256(archive.read("L02-B3e/SHA256SUMS.txt")).hexdigest()
            == "adcce7b171c8f3a14d6684386865748bd88afe7d13f8d51eb4f87b8a7fcf7f5c"
        )
        for nx in (40, 80):
            ny = 4 * nx // 5
            for key, sign in [("AC", 1), ("DAM", -1)]:
                tag = key + str(nx)
                source = "L02-B3e/input/campaign/phase" + ("A" if nx == 40 else "B") + f"/{tag}/element_matrices.npz"
                target = H / "data" / tag / "elements.npz"
                target.write_bytes(archive.read(source))
                assert sha(target) == reg[source]
                p = read(tag, "input-primary")
                coords = p["xyz"]
                for zone in ("south", "inner"):
                    candidates = [
                        ((3 * (2 * i + 1) - 2 * nx) ** 2 + (3 * (2 * j + 1) - 2 * ny) ** 2, i, j)
                        for i in range(1, nx - 1)
                        for j in ([0] if zone == "south" else range(1, ny - 1))
                        if (i + j) % 2 == 1
                    ]
                    _, i, j = min(candidates)
                    pos = i * ny + j
                    a = i * (ny + 1) + j
                    corners = [a, a + ny + 1, a + ny + 2, a + 1]
                    el = [2 * pos, 2 * pos + 1]
                    cc = p["conn"][el]
                    order = [[corners.index(k) for k in row] for row in cc]
                    assert set(order[0]) & set(order[1]) == ({0, 2} if sign == 1 else {1, 3})
                    c = coords[corners, :2]
                    assert np.max(abs(c - (np.array([[0, 0], [1, 0], [1, 1], [0, 1]]) + [i, j]) / nx)) < 1e-14
                    cells.append(
                        dict(
                            name=tag + "-" + zone,
                            tag=tag,
                            zone=zone,
                            nx=nx,
                            ny=ny,
                            i=i,
                            j=j,
                            h=1 / nx,
                            position=pos,
                            centre=c.mean(0).tolist(),
                            vertices=c.tolist(),
                            nodes=corners,
                            rows=el,
                            conn=cc.tolist(),
                            order=order,
                            sigma=sign,
                            diagonal="AC" if sign == 1 else "BD",
                            archive=source,
                            archive_sha256=reg[source],
                        )
                    )
    emit(HERE / "SELECTION.json", cells)
    for r in cells:
        print(r["name"], r["i"], r["j"], r["rows"], r["order"], r["centre"])
    return cells


def slices(cells):
    for tag in ("AC40", "DAM40", "AC80", "DAM80"):
        p = read(tag, "input-primary")
        t = read(tag, "campaign-primary")
        z = read(tag, "imposed01-fields")
        b = read(tag, "imposed01-blocks")
        q = read(tag, "imposed01-probe")
        u = read(tag, "imposed01-consistency")["I"]
        k = np.load(H / "data" / tag / "elements.npz", allow_pickle=False)
        if tag == "AC40":
            print("input", p.files, "fields", z.files, "blocks", b.files, flush=True)
        for cell in [e for e in cells if e["tag"] == tag]:
            ii = cell["rows"]
            dofs = p["dofs"][p["conn"][ii]]
            assert np.array_equal(dofs.reshape(2, -1), b["edofs"][ii])
            np.savez_compressed(
                T / (cell["name"] + ".npz"),
                xyz=p["xyz"][p["conn"][ii]],
                dofs=dofs,
                ui=u[dofs],
                um=p["u"][dofs],
                ut=t["u"][dofs],
                K=k["blocks"][k["which"][ii]],
                parts=b["components"][:, b["group"][ii]],
                actionI=b["I_archive"][ii],
                actionM=b["MIXTE_archive"][ii],
                weakI=b["weak_element"][ii],
                qI=q["Q"][ii],
                internalI=q["internal"][ii],
                weights=q["weights"][ii],
            )
        f = {"I": z, "M": read(tag, "history-fields"), "T": read(tag, "results-fields")}
        # No model is reconstructed on the rest of the grids.
        np.savez_compressed(
            T / (tag + "-mean.npz"),
            **{
                family + "_" + v: z[v]
                for family, z in f.items()
                for v in ["sigma", "cell_error", "cell_total2", "cell_mean2", "area", "Qref_mean"]
            },
        )
    emit(T / "sha.json", {p.name: sha(p) for p in T.glob("*.npz")})


if __name__ == "__main__":
    slices(pick())
