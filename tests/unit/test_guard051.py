"""Pure laminate recovery sentinels. No mesh, solver or FEM execution."""

import numpy as np
import pytest

from solveur.materials.composite import OrthotropicLamina
from solveur.materials.laminate import ClassicalLaminate, LaminaPly, LaminateShellMaterial
from solveur.post.shell_results import laminate_ply_results, laminate_section_results


def _material(thicknesses):
    lamina = OrthotropicLamina(E1=140e9, E2=10e9, nu12=0.25, G12=5e9, G13=5e9, G23=4e9)
    plies = tuple(
        LaminaPly(lamina, thickness, 30.0 * index, f"ply-{index}")
        for index, thickness in enumerate(thicknesses)
    )
    return LaminateShellMaterial(ClassicalLaminate(plies))


@pytest.mark.parametrize(
    ("thicknesses", "indices", "locations"),
    [
        ((0.014, 0.006), [0], ["midplane"]),
        ((0.004, 0.008, 0.008), [1], ["midplane"]),
        ((0.0098, 0.0102), [1], ["midplane"]),
        ((0.01, 0.01), [0, 1], ["upper", "lower"]),
        ((0.02,), [0], ["midplane"]),
    ],
)
def test_shell_middle_is_geometric_plane(thicknesses, indices, locations):
    material = _material(thicknesses)
    epsilon = np.array([0.0, 0.0, 0.0])
    curvature = np.array([0.1, -0.02, 0.03])
    rows = laminate_ply_results(material, epsilon, curvature)
    sections = laminate_section_results(rows, material, epsilon, curvature)
    middle = sections["shell_middle"]
    assert [row["ply_index"] for row in middle] == indices
    assert [row["location"] for row in middle] == locations
    assert all(row["z"] == 0.0 for row in middle)
    assert all(np.array_equal(row["stress"], np.zeros(3)) for row in middle)
    assert sections["middle_is_interface"] == (len(indices) == 2)
    assert len(rows) == 3 * len(thicknesses)
    assert sections["shell_down"]["z"] == pytest.approx(-sum(thicknesses) / 2)
    assert sections["shell_up"]["z"] == pytest.approx(sum(thicknesses) / 2)


def test_midplane_uses_oriented_ply_with_membrane_strain():
    material = _material((0.004, 0.008, 0.008))
    epsilon = np.array([0.001, -0.0002, 0.0004])
    curvature = np.array([0.1, 0.2, -0.3])
    rows = laminate_ply_results(material, epsilon, curvature)
    before = repr(rows)
    middle = laminate_section_results(rows, material, epsilon, curvature)["shell_middle"][0]
    ply = material.laminate.plies[1]
    np.testing.assert_allclose(middle["stress"], ply.transformed_stiffness @ epsilon)
    np.testing.assert_allclose(
        middle["material_strain"], ply.material.strain_in_material_axes(epsilon, ply.angle_deg)
    )
    assert repr(rows) == before


def test_nearby_interface_is_not_exact_interface():
    material = _material((1.0, np.nextafter(1.0, 2.0)))
    epsilon, curvature = np.ones(3), np.zeros(3)
    rows = laminate_ply_results(material, epsilon, curvature)
    sections = laminate_section_results(rows, material, epsilon, curvature)
    assert not sections["middle_is_interface"]
    assert [row["ply_index"] for row in sections["shell_middle"]] == [1]
