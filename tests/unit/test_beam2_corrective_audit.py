"""Development regressions for BEAM2 orientation and section inputs."""

import json
import math
from dataclasses import replace

import numpy as np
import pytest

from solveur.api import check_mesh, load_model
from solveur.core.errors import InputValidationError
from solveur.core.model import FiniteElementModel
from solveur.elements.beam.beam2 import Beam2Element
from solveur.materials.beam import BeamSectionMaterial
from solveur.materials.factory import MaterialFactory
from solveur.post.stress import StressPostProcessor


SECTION = BeamSectionMaterial(E=210e9, G=210e9 / 2.6, A=0.001, Iy=8e-7, Iz=8e-9, J=3e-8)
WIDTH, HEIGHT = 0.01, 0.10
AUDIT_SECTION = replace(
    SECTION,
    A=WIDTH * HEIGHT,
    Iy=WIDTH * HEIGHT**3 / 12,
    Iz=HEIGHT * WIDTH**3 / 12,
    J=HEIGHT * WIDTH**3 * (1 / 3 - 0.21 * (WIDTH / HEIGHT) * (1 - (WIDTH / HEIGHT) ** 4 / 12)),
    density=7800.0,
)
AUDIT_AXIS = (math.sqrt(0.19), 0.9, 0.0)
SUBDIVISIONS = (1, 4, 5, 8, 16)
SCALES = (1.0, 1e4, 1e6, 1e-16, 1e-300, 1e300)
NEAR_SWITCH = (0.9 - 5e-9, math.nextafter(0.9, 0.0), 0.9, math.nextafter(0.9, 1.0), 0.9 + 5e-9)


def _coordinates(y: float) -> np.ndarray:
    return np.array([[0.0, 0.0, 0.0], [math.sqrt(1.0 - y**2), y, 0.0]])


def _assert_proper_rotation(frame: np.ndarray) -> None:
    np.testing.assert_allclose(frame @ frame.T, np.eye(3), rtol=0.0, atol=4e-15)
    assert np.linalg.det(frame) == pytest.approx(1.0, rel=0.0, abs=4e-15)


@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_beam2_preserves_historical_frames_outside_automatic_switch(sign):
    element = Beam2Element(SECTION)
    below = _coordinates(sign * (0.9 - 2e-8))
    above = _coordinates(sign * (0.9 + 2e-8))
    lower_frame = element.local_frame(below)
    upper_frame = element.local_frame(above)
    np.testing.assert_allclose(lower_frame[0], below[1], rtol=0.0, atol=4e-15)
    np.testing.assert_allclose(upper_frame[0], above[1], rtol=0.0, atol=4e-15)
    np.testing.assert_allclose(lower_frame[1], [-below[1, 1], below[1, 0], 0], rtol=0.0, atol=4e-15)
    np.testing.assert_allclose(upper_frame[1], [0, 0, 1], rtol=0.0, atol=4e-15)
    _assert_proper_rotation(lower_frame)
    _assert_proper_rotation(upper_frame)


@pytest.mark.parametrize("section", [SECTION, replace(SECTION, Iy=SECTION.Iz, kappa_z=0.91)])
@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_beam2_requires_section_orientation_near_automatic_switch(section, sign):
    for y in NEAR_SWITCH:
        coords = _coordinates(sign * y)
        with pytest.raises(ValueError, match="ambiguous.*reference_vector"):
            Beam2Element(section).local_frame(coords)
        for ref, expected in (((0, 1, 0), [-coords[1, 1], coords[1, 0], 0]), ((0, 0, 1), [0, 0, 1])):
            frame = Beam2Element(replace(section, reference_vector=ref)).local_frame(coords)
            np.testing.assert_allclose(frame[1], expected, rtol=0.0, atol=4e-15)
            _assert_proper_rotation(frame)


def test_beam2_symmetric_section_uses_stable_y_reference_near_automatic_switch():
    element = Beam2Element(replace(SECTION, Iz=SECTION.Iy))
    for y in (*NEAR_SWITCH, *(-y for y in NEAR_SWITCH)):
        coords = _coordinates(y)
        frame = element.local_frame(coords)
        np.testing.assert_allclose(frame[1], [-y, coords[1, 0], 0], rtol=0.0, atol=4e-15)
        _assert_proper_rotation(frame)


@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_beam2_parallel_rejection_is_angular_and_scale_independent(sign):
    axis = np.array([1.0, 2.0, 3.0])
    coords = np.array([[0.0, 0.0, 0.0], 10.0 * axis / math.sqrt(14.0)])
    for scale in SCALES:
        for collinear in (axis, axis + 1e-13 * np.array([2.0, -1.0, 0.0])):
            reference = tuple(sign * scale * collinear)
            element = Beam2Element(replace(SECTION, reference_vector=reference))
            with pytest.raises(ValueError, match="parallel"):
                element.local_frame(coords)


def test_beam2_valid_reference_scales_preserve_orientation():
    axis = np.array([1.0, 2.0, 3.0])
    coords = np.array([[0.0, 0.0, 0.0], axis])
    transverse = np.array([2.0, -1.0, 0.0]) / math.sqrt(5.0)
    for scale in SCALES:
        element = Beam2Element(replace(SECTION, reference_vector=tuple(scale * transverse)))
        frame = element.local_frame(coords)
        _assert_proper_rotation(frame)
        np.testing.assert_allclose(frame[1], transverse, rtol=0.0, atol=4e-15)

        almost_parallel = axis + 1e-11 * transverse
        element = Beam2Element(replace(SECTION, reference_vector=tuple(scale * almost_parallel)))
        frame = element.local_frame(coords)
        _assert_proper_rotation(frame)
        assert frame[1] @ transverse > 1.0 - 1e-8


def _model_input(**elastic):
    return {
        "nodes": [[0, 0, 0], [1, 0, 0]],
        "elements": [{"type": "BEAM2", "nodes": [0, 1], "material": "beam"}],
        "materials": {
            "beam": {
                "type": "beam_isotropic",
                "E": SECTION.E,
                "A": SECTION.A,
                "Iy": SECTION.Iy,
                "Iz": SECTION.Iz,
                "J": SECTION.J,
                **elastic,
            }
        },
        "fixed_dofs": [{"node": 0, "dofs": ["UX", "UY", "UZ", "RX", "RY", "RZ"]}],
    }


@pytest.mark.parametrize("count", SUBDIVISIONS)
def test_beam2_audit_cantilever_requires_reference_before_assembly(count):
    data = _model_input(nu=0.3, Iy=AUDIT_SECTION.Iy, Iz=AUDIT_SECTION.Iz, J=AUDIT_SECTION.J, density=7800)
    data["nodes"] = (np.linspace(0.0, 1.0, count + 1)[:, None] * AUDIT_AXIS).tolist()
    data["elements"] = [{"type": "BEAM2", "nodes": [i, i + 1], "material": "beam"} for i in range(count)]
    report = check_mesh(FiniteElementModel.from_raw(**data))
    assert report.status == "FAIL"
    assert sum("ambiguous" in error and "reference_vector" in error for error in report.errors) == count


@pytest.mark.parametrize("count", SUBDIVISIONS)
def test_beam2_audit_cantilever_compliance_with_a_prescribed_reference(count):
    abscissae = np.linspace(0.0, 1.0, count + 1)
    nodes = abscissae[:, None] * AUDIT_AXIS
    for reference, inertia in (((0, 1, 0), AUDIT_SECTION.Iy), ((0, 0, 1), AUDIT_SECTION.Iz)):
        section = replace(AUDIT_SECTION, reference_vector=reference)
        element = Beam2Element(section)
        tip_compliance = 0.0
        shear_rigidity = section.kappa_y * section.G * section.A
        for i in range(count):
            _, y, z = element.local_frame(nodes[i : i + 2])
            # Unit global Z load and virtual work on this interval.
            moment_integral = ((1 - abscissae[i]) ** 3 - (1 - abscissae[i + 1]) ** 3) / 3
            tip_compliance += moment_integral * (y[2] ** 2 / section.Iz + z[2] ** 2 / section.Iy) / section.E
            tip_compliance += (abscissae[i + 1] - abscissae[i]) * (y[2] ** 2 + z[2] ** 2) / shear_rigidity
        assert tip_compliance == pytest.approx(1 / (3 * section.E * inertia) + 1 / shear_rigidity, rel=1e-13, abs=0)


@pytest.mark.parametrize(
    "elastic, message",
    [
        ({}, "requires G or nu"),
        ({"nu": 0.8}, "-1 < nu < 0.5"),
        ({"nu": -1.0}, "-1 < nu < 0.5"),
        ({"nu": 0.5}, "-1 < nu < 0.5"),
        ({"G": SECTION.G, "nu": 0.8}, "-1 < nu < 0.5"),
        ({"nu": float("nan")}, "finite|must satisfy"),
        ({"nu": float("inf")}, "finite|must satisfy"),
        ({"G": 55e9, "nu": 0.3}, "inconsistent"),
        ({"G": SECTION.G * (1 + 2e-6), "nu": 0.3}, "inconsistent"),
        ({"G": 0.0, "nu": 0.3}, "positive"),
        ({"nu": -0.75, "E": 1.5e308}, "finite"),
    ],
)
def test_beam2_invalid_elastic_constants_fail_in_python_and_json(tmp_path, elastic, message):
    data = _model_input(**elastic)
    material = data["materials"]["beam"]
    path = tmp_path / "beam.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        MaterialFactory.create(material)
    report = check_mesh(FiniteElementModel.from_raw(**data))
    assert report.status == "FAIL"
    assert any("invalid BEAM2 section" in error for error in report.errors)
    with pytest.raises(InputValidationError, match=message):
        load_model(path)


@pytest.mark.parametrize(
    "elastic, expected",
    [
        ({"nu": 0.3}, SECTION.G),
        ({"G": 55e9}, 55e9),
        ({"G": SECTION.G, "nu": 0.3}, SECTION.G),
        ({"G": 80.76923e9, "nu": 0.3}, 80.76923e9),
        ({"nu": -0.25}, SECTION.E / 1.5),
    ],
)
def test_beam2_valid_elastic_constants_agree_in_python_and_json(tmp_path, elastic, expected):
    data = _model_input(**elastic)
    path = tmp_path / "beam.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    python_material = MaterialFactory.create(data["materials"]["beam"])
    json_material = MaterialFactory.create(load_model(path).materials["beam"])
    assert python_material == json_material
    assert python_material.G == expected


@pytest.mark.parametrize("scale", [0.0, 1e-300, 1e300])
def test_beam2_json_reference_is_a_nonzero_direction(tmp_path, scale):
    data = _model_input(G=SECTION.G, reference_vector=[0.0, scale, 0.0])
    path = tmp_path / "beam.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    if scale == 0.0:
        with pytest.raises(InputValidationError, match="reference_vector must be non-zero"):
            load_model(path)
        with pytest.raises(ValueError, match="reference_vector must be non-zero"):
            MaterialFactory.create(data["materials"]["beam"])
    else:
        assert check_mesh(load_model(path)).status == "PASS"


def test_beam2_rectangular_section_torsion_uses_polar_mass_and_saint_venant_stiffness():
    section = replace(SECTION, density=7800.0)
    element = Beam2Element(section)
    length = 2.0
    polar_moment = section.Iy + section.Iz
    reference_frequency = math.sqrt(section.G * section.J / (section.density * polar_moment)) / (4 * length)
    errors = []
    for count in (1, 4, 16):
        pitch = length / count
        coords = np.array([[0, 0, 0], [pitch, 0, 0]])
        mass = element.local_mass(coords)[np.ix_([3, 9], [3, 9])]
        stiffness = element.local_stiffness(coords)[np.ix_([3, 9], [3, 9])]
        expected_mass = section.density * polar_moment * pitch / 6 * np.array([[2, 1], [1, 2]])
        expected_stiffness = section.G * section.J / pitch * np.array([[1, -1], [-1, 1]])
        np.testing.assert_allclose(mass, expected_mass, rtol=1e-14)
        np.testing.assert_allclose(stiffness, expected_stiffness, rtol=1e-14)

        # Half-wave of the uniform linear torsion stencil with a free tip.
        cosine = math.cos(math.pi / (2 * count))
        omega_squared = stiffness[0, 0] * (1 - cosine) / (mass[0, 0] + mass[0, 1] * cosine)
        frequency = math.sqrt(omega_squared) / (2 * math.pi)
        errors.append(abs(frequency / reference_frequency - 1))
    assert errors[2] < 5e-4
    assert errors[2] < errors[1] < errors[0]


@pytest.mark.parametrize("translation, rotation, sign", [(1, 5, 1.0), (2, 4, -1.0)])
def test_beam2_shear_export_recovers_analytical_timoshenko_shear(translation, rotation, sign):
    section = replace(SECTION, kappa_y=0.72, kappa_z=0.91)
    length, force = 2.0, 100.0
    coords = np.array([[0, 0, 0], [length, 0, 0]])
    inertia, kappa = (section.Iz, section.kappa_y) if translation == 1 else (section.Iy, section.kappa_z)
    shear = force / (kappa * section.G * section.A)
    displacement = np.zeros(12)
    displacement[6 + translation] = force * length**3 / (3 * section.E * inertia) + length * shear
    displacement[6 + rotation] = sign * force * length**2 / (2 * section.E * inertia)
    recovered = StressPostProcessor._beam2_result(0, "BEAM2", (0, 1), section, coords, displacement)
    assert recovered["effective_shear_strain_local_yz"][translation - 1] == pytest.approx(shear, rel=2e-7, abs=0)
    assert recovered["elastic_shear_force_local_yz"][translation - 1] == pytest.approx(force, rel=2e-7)
    assert recovered["generalized_strain"][translation] == pytest.approx(shear, rel=2e-7, abs=0)
    assert recovered["local_end_forces"]["node_1"][translation] == pytest.approx(-force, rel=2e-7)
    assert recovered["local_end_forces"]["node_2"][translation] == pytest.approx(force, rel=2e-7)
