"""Current configuration of legacy total-Lagrangian solids."""
import numpy as np

from solveur.elements.solid.hex_jacobian import require_positive_jacobian as hex_positive
from solveur.elements.solid.tet10_jacobian import require_positive_jacobian as tet_positive


def require_current_geometry(reference: np.ndarray, displacement: np.ndarray) -> None:
    """Certify the represented map, independent of the quadrature samples."""
    if len(reference) == 4:
        return  # Affine map, the existing constant det F check applies.
    if len(reference) not in (8, 10, 20) or displacement.shape != reference.shape:
        raise ValueError("Unsupported current geometry.")
    with np.errstate(over="ignore", invalid="ignore"):
        current = (reference - reference[0]) + (displacement - displacement[0])
    if not np.isfinite(current).all():
        raise ValueError("Non-finite current geometry.")
    try:
        if len(reference) == 10:
            tet_positive(current)
        else:
            hex_positive(current)
    except ValueError as exc:
        raise ValueError(f"Invalid finite deformation gradient in current geometry. {exc}") from exc
