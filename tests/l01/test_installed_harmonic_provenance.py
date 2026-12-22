"""Check harmonic implementation provenance without any mechanical solve."""

from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

from solveur.compatibility import preflight
from solveur.core.analyses import reduced_harmonic


def test_reduced_harmonic_hashes_packaged_preflight():
    """The distribution check runs this probe in an isolated wheel environment."""
    prepared = SimpleNamespace(
        source_sha="a" * 40,
        physical_identity="physical",
        operator_identity="operators",
        dof_signature=((0, ("UX",)),),
    )
    basis = SimpleNamespace(basis_identity="basis")
    damping = SimpleNamespace(identity="damping", source="rayleigh_physical_projected")

    identity, provenance = reduced_harmonic._execution_identity(
        prepared=prepared,
        basis=basis,
        damping=damping,
        frequencies=[1.0],
        excitation_by_frequency=[],
        response_probes=None,
        preparation_seconds=0.0,
        basis_seconds=0.0,
        source_sha_origin="CALLER_DECLARED",
    )

    imported_preflight = Path(preflight.__file__).resolve()
    expected = sha256(imported_preflight.read_bytes()).hexdigest()
    assert identity["implementation_sha256"]["preflight.py"] == expected
    assert provenance["implementation_sha256"]["preflight.py"] == expected
