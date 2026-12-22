"""Access the sealed quadrature resource shipped with the distribution.

Loading this resource does not admit a model or enable a mechanical route.
"""

from importlib.resources import files

from .q12 import Rule


def sealed_q12_bytes() -> bytes:
    """Return the original Q12 bytes after validating the archive and tables.

    ``Rule.load`` checks the sealed archive hash, both array hashes, shapes,
    dtype, ordering and positivity.  No regeneration or fallback is used.
    """
    data = files(__package__).joinpath("data").joinpath("q12.npz").read_bytes()
    Rule.load(data)
    return data
