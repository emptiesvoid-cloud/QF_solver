"""Model transfer and native reaction recovery inside Code_Aster."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from code_aster import CA
from code_aster.Cata.Syntax import _F
from code_aster.Commands import (
    AFFE_CHAR_MECA, AFFE_MATERIAU, AFFE_MODELE, ASSE_MATRICE, ASSE_VECTEUR,
    CALC_MATR_ELEM, CALC_VECT_ELEM, DEFI_FONCTION, DEFI_LIST_REEL, DEFI_MATERIAU,
    LIRE_MAILLAGE, NUME_DDL,
)

CASE = Path("/case")
RESULTS = Path("/results")
AXES = ("DX", "DY", "DZ")


def build_model():
    data = json.loads((CASE / "model.json").read_bytes())
    with np.load(CASE / "transfer.npz", allow_pickle=False) as expected:
        mesh = LIRE_MAILLAGE(UNITE=20, FORMAT="ASTER", VERI_MAIL=_F(VERIF="OUI"))
        xyz = np.asarray(mesh.getCoordinates().getValues()).reshape((-1, 3))
        coordinate_delta = float(np.max(np.abs(xyz - expected["coordinates"])))
        np.testing.assert_allclose(xyz, expected["coordinates"], atol=2e-15, rtol=0)
        connectivity = np.asarray(mesh.getConnectivity())
        np.testing.assert_array_equal(connectivity, expected["connectivity"])
        force = expected["nodal_force_n"][:, 2]
    assert mesh.getNumberOfNodes() == 1377 and mesh.getNumberOfCells() == 768
    clamp = list(mesh.getNodes("CLAMP"))
    assert clamp == data["clamp_qf_indices"] and len(clamp) == 81
    probes = [data["probe_qf_indices"][name] for name in ("MIDSPAN", "TIP")]
    assert [list(mesh.getNodes(group)) for group in ("MIDSPAN", "TIP")] == [[index] for index in probes]

    model = AFFE_MODELE(MAILLAGE=mesh, AFFE=_F(TOUT="OUI", PHENOMENE="MECANIQUE", MODELISATION="3D"))
    material = DEFI_MATERIAU(ELAS=_F(E=data["young_pa"], NU=data["poisson"], RHO=data["density_kg_m3"]))
    field = AFFE_MATERIAU(MAILLAGE=mesh, AFFE=_F(TOUT="OUI", MATER=material))
    boundary = AFFE_CHAR_MECA(MODELE=model, DDL_IMPO=_F(GROUP_NO="CLAMP", DX=0., DY=0., DZ=0.))
    nodal = []
    for index in np.flatnonzero(force):
        group = f"F{index + 1}"
        assert list(mesh.getNodes(group)) == [index]
        nodal.append(_F(GROUP_NO=group, FZ=float(force[index])))
    load = AFFE_CHAR_MECA(MODELE=model, FORCE_NODALE=tuple(nodal))
    common = dict(MODELE=model, CHAM_MATER=field, CHARGE=(boundary, load))
    rigidity_e = CALC_MATR_ELEM(OPTION="RIGI_MECA", **common)
    mass_e = CALC_MATR_ELEM(OPTION="MASS_MECA", **common)
    dofs = NUME_DDL(MATR_RIGI=rigidity_e)
    rigidity = ASSE_MATRICE(MATR_ELEM=rigidity_e, NUME_DDL=dofs)
    mass = ASSE_MATRICE(MATR_ELEM=mass_e, NUME_DDL=dofs)
    load_e = CALC_VECT_ELEM(OPTION="CHAR_MECA", CHAM_MATER=field, CHARGE=(boundary, load))
    rhs = ASSE_VECTEUR(VECT_ELEM=load_e, NUME_DDL=dofs)

    nodes_and_components = list(dofs.getNodeAndComponentFromDOF())
    dof_ids = {
        (node, component): index
        for index, (node, component) in enumerate(nodes_and_components) if component in AXES
    }
    idx = np.array([[dof_ids[node, component] for component in AXES] for node in range(len(xyz))])
    assert len(dof_ids) == idx.size
    native_rhs = np.asarray(rhs.getValues())
    target = np.zeros_like(native_rhs)
    target[idx[:, 2]] = force
    np.testing.assert_allclose(native_rhs, target, atol=1e-14, rtol=0)
    with (CASE / "expected-displacement-times.csv").open(newline="", encoding="ascii") as stream:
        positive_times = tuple(float(row["expected_time_s"]) for row in csv.DictReader(stream))
    assert len(positive_times) == 800
    time_list = DEFI_LIST_REEL(VALE=(0., *positive_times))
    knots = data["pulse_seconds_factor"]
    amplitude = DEFI_FONCTION(
        NOM_PARA="INST", INTERPOL="LIN", PROL_GAUCHE="CONSTANT", PROL_DROITE="CONSTANT",
        VALE=tuple(value for knot in knots for value in knot),
    )
    zero = CA.FieldOnNodesReal(dofs)
    zero.setValues(0.)
    keywords = dict(
        TYPE_CALCUL="TRAN", BASE_CALCUL="PHYS", MATR_RIGI=rigidity, MATR_MASS=mass,
        EXCIT=_F(VECT_ASSE=rhs, FONC_MULT=amplitude),
        ETAT_INIT=_F(DEPL=zero, VITE=zero, ACCE=zero),
        INCREMENT=_F(LIST_INST=time_list), ARCHIVAGE=_F(PAS_ARCH=1),
        SCHEMA_TEMPS=_F(SCHEMA="NEWMARK", BETA=0.25, GAMMA=0.5),
    )
    return dict(mesh=mesh, xyz=xyz, clamp=clamp, probes=probes, idx=idx, dofs=dofs,
                rigidity=rigidity, mass=mass, rhs=native_rhs, keywords=keywords,
                positive_times=positive_times, data=data,
                coordinate_delta=coordinate_delta, cells=connectivity, amplitude=amplitude)


def field_from_vector(case, values):
    field = CA.FieldOnNodesReal(case["dofs"])
    field.setValues(np.asarray(values).tolist())
    return field


def physical_vector(case, field):
    simple = field.toSimpleFieldOnNodes()
    values, mask = simple.getValues()
    columns = [list(simple.getComponents()).index(axis) for axis in AXES]
    physical = values[:, columns]
    if physical.shape != case["idx"].shape or not mask[:, columns].all() or not np.isfinite(physical).all():
        raise ValueError(f"{field.getName()}: incomplete or non-finite physical nodal field")
    vector = np.zeros_like(case["rhs"])
    vector[case["idx"]] = physical
    return vector


def matrix_action(matrix, field):
    return np.asarray((matrix * field).getValues())


def recover(case, time, displacement, acceleration):
    u = physical_vector(case, displacement)
    a = physical_vector(case, acceleration)
    factor = case["amplitude"](time)
    residual = (
        matrix_action(case["rigidity"], field_from_vector(case, u))
        + matrix_action(case["mass"], field_from_vector(case, a))
        - factor * case["rhs"]
    )
    return u[case["idx"][case["probes"], 2]], residual[case["idx"][case["clamp"]]]


def result_frames(response):
    access = response.getAccessParameters()
    for time, order in zip(access["INST"], access["NUME_ORDRE"], strict=True):
        yield time, response.getField("DEPL", order), response.getField("ACCE", order)


def write_native(case, frames, origin):
    with (RESULTS / "native-uz.csv").open("x", encoding="ascii", newline="") as uz_file, (
        RESULTS / "native-rf.csv"
    ).open("x", encoding="ascii", newline="") as rf_file:
        uz = csv.writer(uz_file, lineterminator="\n")
        rf = csv.writer(rf_file, lineterminator="\n")
        uz.writerow(("time_s", "midspan_uz_m", "tip_uz_m"))
        rf.writerow(("time_s", "aster_node", "fx_n", "fy_n", "fz_n"))
        for time, displacement, acceleration in frames:
            probes, reactions = recover(case, time, displacement, acceleration)
            stamp = f"{time:.17g}"
            uz.writerow((stamp, *(f"{value:.17g}" for value in probes)))
            for node, force in zip(case["clamp"], reactions):
                rf.writerow((stamp, f"N{node + 1}", *(f"{value:.17g}" for value in force)))
    record = {
        "sample_origin": origin,
        "input_manifest_sha256": hashlib.sha256((CASE / "manifest.json").read_bytes()).hexdigest(),
    }
    with (RESULTS / "native-origin.json").open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
