"""Additional independent controls for the C preparation receipt."""
import csv
from fractions import Fraction
from xml.etree import ElementTree

import numpy as np

from .native import read, sha, require


def inspect_guards(folder, limits):
    intent = read(folder / "intent.json")
    outer, inner = [read(folder / (k + ".json")) for k in ("outer", "inner")]
    child = read(folder / "inner-intent.json")
    stamps = [read(folder / (k + ".json")) for k in ("outer-start", "inner-start", "child")]
    require(len({i["pid"] for i in stamps}) == 3 and
            all(i["intent"] == sha(folder / "intent.json") for i in stamps), "process identities")
    require(stamps[0]["argv"] == intent["argv"] and stamps[1]["argv"] == child["argv"] and
            stamps[2]["argv"] == read(folder / "child-intent.json")["argv"], "command roles")
    require(outer["total_processes"] > inner["total_processes"] >= 4
            and outer["timing"]["command_ns"] == stamps[0]["end"] == intent["wall_end"]
            and inner["timing"]["command_ns"] == stamps[1]["end"] == stamps[2]["end"] == child["end"]
            and intent["start_ns"] <= child["start"] < inner["timing"]["observed_ns"]
            <= outer["timing"]["observed_ns"] < child["end"] + limits["outer"] * 10**9
            and child["end"] < intent["wall_end"]
            and child["end"] - child["start"] <= limits["inner"] * 10**9
            and intent["wall_end"] - intent["start_ns"] == limits["outer"] * 10**9, "job layers")


def inspect_fields(folder, ref):
    data = read(folder / "result.json")
    [cell] = data["element_results"]
    [point] = cell["integration_points"]
    require(cell["element"] == point["index"] == 0 and cell["type"] == "TET4_NEO_HOOKEAN"
            and data["solver"]["constitutive_law"] == "compressible_neo_hookean", "cell")
    errors = {}

    def same(k, a, b, tol):
        a, b = np.asarray(a), np.asarray(b)
        require(a.shape == b.shape and a.dtype.kind in "fiu", k)
        error = float(np.max(np.abs(a - b)))
        require(error <= tol, k)
        errors[k] = [error, tol]

    def array(key):
        return np.array([[float(Fraction(x)) for x in row] for row in ref[key]])

    F = array("F")
    same("gradient", point["deformation_gradient"], F, 1e-10)
    same("green", point["green_lagrange_strain"], (F.T @ F - np.eye(3))/2, 1e-10)
    for k, label in (("P_Pa", "first_piola_stress"), ("S_Pa", "second_piola_stress"),
                     ("sigma_Pa", "cauchy_stress")):
        same(k, point[label], array(k), 3.)
    same("free_N", data["solver"]["free_residual_inf"], 0., .00625)
    with np.load(folder / "raw.npz", allow_pickle=False) as raw:
        e0, e1 = raw["fd_errors"]
        require(0 <= e1 < 1e-8 and e0 >= 0 and e1 <= e0 + 1e-9, "finite difference")
        for a,b in (("step_K_1","tangent"), ("step_r_1","force"), ("step_u_1","u")):
            same(a, raw[a], raw[b], 0.)
    [piece] = ElementTree.parse(folder / "result.vtu").findall(".//Piece")

    def values(path):
        [node] = piece.findall(path)
        return [float(x) for x in node.text.split()]

    same("XYZ", values("Points/DataArray"), array("x_m").ravel(), 1e-10)
    for name, target in (("connectivity",[0,1,2,3]), ("offsets",[4]), ("types",[10])):
        same(name, values(f"Cells/DataArray[@Name='{name}']"), target, 0)
    same("VTU_m", values("PointData/DataArray[@Name='Displacement']"), array("u_m").ravel(), 1e-10)
    same("trace_Pa", values("CellData/DataArray[@Name='StressTrace']"), [cell["stress_trace"]], 3.)
    with (folder / "csv/nodal_displacements.csv").open(newline="", encoding="utf8") as file:
        rows = list(csv.DictReader(file))
    require([int(r["node"]) for r in rows] == list(range(4)), "CSV nodes")
    for label, keys in (("x_m",["x","y","z"]),("u_m",["UX","UY","UZ"])):
        same("csv_"+label, [[float(r[k]) for k in keys] for r in rows], array(label), 1e-10)
    return errors
