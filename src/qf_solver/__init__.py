"""Supported public Python facade for QF Solver.

Application code should import documented symbols from this namespace.
The implementation is packaged under ``solveur`` for internal use.
"""

from solveur.api import *  # noqa: F403 - explicit facade defined by solveur.api.__all__
from solveur.api import __all__ as _PUBLIC_API
from solveur.api import shells as _shells
from solveur.version import __version__


__all__ = ["__version__", *_PUBLIC_API]

# Explicit imports only: the historical wildcard contract stays unchanged.
ExperimentalShellError = _shells.ExperimentalShellError
ExperimentalShellModel = _shells.ExperimentalShellModel
ShellIdentity = _shells.ShellIdentity
ShellAvailability = _shells.Availability
ShellInspection = _shells.ShellInspection
experimental_model_from_dict = _shells.experimental_model_from_dict
load_experimental_model = _shells.load_experimental_model
save_experimental_model = _shells.save_experimental_model
inspect_experimental_model = _shells.inspect_experimental_model
solve_experimental_model = _shells.solve_experimental_model
recover_experimental_shell = _shells.recover_experimental_shell
save_experimental_result = _shells.save_experimental_result
