from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from solveur.elements.solid.hex20 import Hex20Element
from solveur.loads.integration import _hex20_body_vector, _solid_face_vector
from solveur.materials.solid import SolidMaterial
from solveur.mesh.topology import HEX20_FACES


NATURAL_NODES = np.asarray(
    [
        (-1, -1, -1),
        (1, -1, -1),
        (1, 1, -1),
        (-1, 1, -1),
        (-1, -1, 1),
        (1, -1, 1),
        (1, 1, 1),
        (-1, 1, 1),
        (0, -1, -1),
        (-1, 0, -1),
        (-1, -1, 0),
        (1, 0, -1),
        (1, -1, 0),
        (0, 1, -1),
        (1, 1, 0),
        (-1, 1, 0),
        (0, -1, 1),
        (-1, 0, 1),
        (1, 0, 1),
        (0, 1, 1),
    ],
    dtype=float,
)


def unit_hex20() -> np.ndarray:
    corners = np.asarray(
        [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [1.0, 1.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0],
            [1.0, 0.0, 1.0],
            [1.0, 1.0, 1.0],
            [0.0, 1.0, 1.0],
        ]
    )
    edges = ((0, 1), (0, 3), (0, 4), (1, 2), (1, 5), (2, 3), (2, 6), (3, 7), (4, 5), (4, 7), (5, 6), (6, 7))
    return np.vstack([corners, [(corners[first] + corners[second]) / 2.0 for first, second in edges]])


def element(*, density: float = 7800.0) -> Hex20Element:
    return Hex20Element(SolidMaterial(E=210.0e9, nu=0.3, density=density))


def test_hex20_shape_functions_match_gmsh_nodes_and_partition() -> None:
    interpolation = np.vstack([Hex20Element.shape_functions(point) for point in NATURAL_NODES])
    assert np.allclose(interpolation, np.eye(20))
    assert max(abs(float(np.sum(Hex20Element.shape_functions(point))) - 1.0) for point in Hex20Element.integration_points) < 1.0e-14


def test_hex20_jacobian_stiffness_mass_and_rigid_modes() -> None:
    coords = unit_hex20()
    determinants = [Hex20Element.jacobian_determinant(coords, point) for point in Hex20Element.integration_points]
    assert min(determinants) == pytest.approx(0.125)
    stiffness = element().stiffness(coords)
    mass = element().mass(coords)
    lumped = element().mass_lumped(coords)
    assert stiffness.shape == (60, 60)
    assert mass.shape == (60, 60)
    assert np.allclose(stiffness, stiffness.T)
    assert np.allclose(mass, mass.T)
    assert np.allclose(lumped, np.diag(np.diag(lumped)))
    assert np.sum(mass) == pytest.approx(3.0 * 7800.0)
    scale = max(np.linalg.norm(stiffness, ord=np.inf), 1.0)
    modes = []
    for axis in range(3):
        mode = np.zeros(60)
        mode[axis::3] = 1.0
        modes.append(mode)
    for axis in np.eye(3):
        modes.append(np.concatenate([np.cross(axis, point) for point in coords]))
    assert max(np.linalg.norm(stiffness @ mode, ord=np.inf) / scale for mode in modes) < 1.0e-10


@pytest.mark.parametrize("scale", [1.0e-5, 1.0, 1.0e5])
def test_hex20_geometry_acceptance_is_independent_of_length_units(scale: float) -> None:
    Hex20Element.validate_geometry(unit_hex20() * scale)


def test_hex20_rejects_underflowed_positive_geometry_before_stiffness() -> None:
    coordinates = unit_hex20() * 1.0e-108

    with pytest.raises(ValueError, match="Invalid HEX20 Jacobian determinant"):
        element().stiffness(coordinates)


def test_hex20_rejects_positive_subnormal_jacobian_determinant() -> None:
    coordinates = unit_hex20() * 1.0e-107

    with pytest.raises(ValueError, match="not representable with reliable precision"):
        element().stiffness(coordinates)


def test_hex20_rejects_nonfinite_stiffness_from_intermediate_overflow() -> None:
    extreme = Hex20Element(SolidMaterial(E=1.0e200, nu=0.3, density=1.0))
    with pytest.raises(ValueError, match="stiffness contains non-finite values"):
        extreme.stiffness(unit_hex20() * 1.0e-100)


def test_hex20_rejects_nonfinite_mass_from_overflow() -> None:
    extreme = Hex20Element(SolidMaterial(E=1.0e3, nu=0.3, density=1.0e200))
    with pytest.raises(ValueError, match="mass contains non-finite values"):
        extreme.mass(unit_hex20() * 1.0e40)


@pytest.mark.parametrize("scale", [1.0e-100, 1.0e100])
def test_hex20_stiffness_remains_finite_and_nonzero_at_small_and_large_scales(scale: float) -> None:
    stiffness = element().stiffness(unit_hex20() * scale)

    assert np.all(np.isfinite(stiffness))
    assert np.any(stiffness != 0.0)


def test_hex20_rejects_scale_whose_raw_jacobian_determinant_overflows() -> None:
    with pytest.raises(ValueError, match="Invalid HEX20 Jacobian determinant"):
        Hex20Element.validate_geometry(unit_hex20() * 1.0e104)


def test_hex20_rejects_extremely_distorted_positive_geometry() -> None:
    distorted = unit_hex20()
    distorted[:, 2] *= 1.0e-15

    with pytest.raises(ValueError, match="Invalid HEX20 Jacobian determinant") as caught:
        Hex20Element.validate_geometry(distorted)
    message = str(caught.value)
    assert "1.250000e-16" in message and "m^3 in SI" in message
    assert "det(J / ||J||_2) must be finite and > 1e-14" in message
    assert "dimensionless, observed minimum 1.000000e-15" in message


def test_hex20_geometry_still_rejects_degenerate_and_inverted_elements() -> None:
    degenerate = unit_hex20()
    degenerate[:, 2] = 0.0
    inverted = unit_hex20().copy()
    inverted[:, 0] *= -1.0

    with pytest.raises(ValueError, match="Invalid HEX20 Jacobian determinant"):
        Hex20Element.validate_geometry(degenerate)
    with pytest.raises(ValueError, match="Invalid HEX20 Jacobian determinant"):
        Hex20Element.validate_geometry(inverted)


@pytest.mark.parametrize(
    ("scale", "warp", "expected", "undefined_metric"),
    [
        ((1.0, 1.0, 0.0), False, "det(J) must be finite and > 0", "sampled_jacobian_ratio"),
        ((-1.0, 1.0, 1.0), False, "determinant -1.250000e-01", "sampled_jacobian_ratio"),
        ((1.0, 1.0, 1.0e-15), False, "observed minimum 1.000000e-15", None),
        ((1.0e-108,) * 3, False, "determinant 0.000000e+00", "sampled_jacobian_ratio"),
        ((1.0e-107,) * 3, False, "det(J) must be >= 2.22507385850720138e-308", None),
        ((1.1e103,) * 3, True, "non-finite Gauss value(s), first inf", "sampled_jacobian_max"),
    ],
    ids=("collapsed", "inverted", "normalized", "underflow", "subnormal", "partial-overflow"),
)
def test_hex20_rejection_diagnostic_matches_api_and_cli(tmp_path, capsys, scale, warp, expected, undefined_metric):
    from qf_solver import check_mesh, load_model
    from solveur.cli.main import main

    example = Path(__file__).resolve().parents[2] / "examples/hex20_g06_static.json"
    raw = json.loads(example.read_bytes())
    coords = unit_hex20()
    if warp:
        coords[:, 0] *= 1 + 0.25 * (2 * coords[:, 1] - 1)
    raw["nodes"] = (coords * scale).tolist()
    src = tmp_path / "model.json"
    dst = tmp_path / "report.json"
    src.write_text(json.dumps(raw), encoding="utf-8")

    with np.errstate(over="ignore"):
        report = check_mesh(load_model(src)).to_dict()
        assert main(["check-mesh", "--input", str(src), "--json-report", str(dst)]) == 2

    assert report["status"] == "FAIL"
    diagnostic = next(message for message in report["errors"] if "HEX20 Jacobian determinant" in message)
    assert expected in diagnostic and "m^3 in SI" in diagnostic
    assert f"ERROR: {diagnostic}" in capsys.readouterr().out
    assert json.loads(dst.read_bytes()) == report
    if undefined_metric:
        assert report["details"]["element_quality"][0][undefined_metric] is None


def test_hex20_integration_validates_geometry_once(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    original = Hex20Element.validate_geometry

    def wrapped(cls: type[Hex20Element], coords: np.ndarray) -> None:
        calls.append(1)
        original(coords)

    monkeypatch.setattr(Hex20Element, "validate_geometry", classmethod(wrapped))
    Hex20Element.integration_data(unit_hex20())
    assert len(calls) == 1


def test_hex20_affine_field_is_exact_at_all_gauss_points() -> None:
    gradient = np.asarray([[0.01, 0.02, 0.03], [0.04, 0.05, 0.06], [0.07, 0.08, 0.09]])
    coords = unit_hex20()
    displacement = np.concatenate([gradient @ point for point in coords])
    expected = np.asarray(
        [
            gradient[0, 0],
            gradient[1, 1],
            gradient[2, 2],
            gradient[0, 1] + gradient[1, 0],
            gradient[1, 2] + gradient[2, 1],
            gradient[0, 2] + gradient[2, 0],
        ]
    )
    strains = [element(density=0.0).strain_at(coords, displacement, point) for point in Hex20Element.integration_points]
    assert all(np.allclose(strain, expected, atol=1.0e-12) for strain in strains)


def test_hex20_body_and_quad8_face_loads_preserve_resultants() -> None:
    coords = unit_hex20()
    body = _hex20_body_vector(coords, np.asarray([1.0, 2.0, 3.0]))
    traction = _solid_face_vector(coords, HEX20_FACES[1], np.asarray([0.0, 0.0, 2.0]), None, "global")
    pressure = _solid_face_vector(coords, HEX20_FACES[1], None, 2.0, "global")
    assert np.sum(body.reshape((-1, 3)), axis=0) == pytest.approx([1.0, 2.0, 3.0])
    assert np.sum(traction.reshape((-1, 3)), axis=0) == pytest.approx([0.0, 0.0, 2.0])
    assert np.sum(pressure.reshape((-1, 3)), axis=0) == pytest.approx([0.0, 0.0, -2.0])


def test_hex20_rejects_inverted_geometry() -> None:
    with pytest.raises(ValueError, match="Invalid HEX20 Jacobian"):
        element().stiffness(unit_hex20()[[0, 3, 2, 1, 4, 7, 6, 5, 9, 13, 11, 8, 10, 15, 19, 17, 16, 18, 14, 12]])
