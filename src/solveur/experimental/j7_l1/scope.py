"""Fail closed outside the single J7 model. No L1 alias for ordinary HEX8 or EAS6."""

from solveur.compatibility.mitc3_public_scope import model_sha256
from solveur.core.model import FiniteElementModel

FAMILY = "HEX8_L1_EXPERIMENTAL"
MODEL_SHA256 = "852a2b35f6909fd87f7500438a579114a84f35305859f298174c3ff39f70757e"


def matches_witness(model: object) -> bool:
    if not isinstance(model, FiniteElementModel):
        return False
    try:
        return model_sha256(model) == MODEL_SHA256
    except (TypeError, ValueError, AttributeError):
        return False
