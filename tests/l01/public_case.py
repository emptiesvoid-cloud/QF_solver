"""One public-API static solve; run only inside an authorized supervisor."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
from pathlib import Path
import sys

import qf_solver
import solveur


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--identity", type=Path, required=True)
    args = parser.parse_args()

    prefix = Path(sys.prefix).resolve()
    if sys.prefix == sys.base_prefix:
        raise RuntimeError("An isolated virtual environment is required")
    origins = {module.__name__: str(Path(module.__file__).resolve()) for module in (qf_solver, solveur)}
    if not all(Path(path).is_relative_to(prefix) for path in origins.values()):
        raise RuntimeError("Solver imports must come from the virtual environment")
    if qf_solver.__version__ != "0.3.0" or importlib.metadata.version("qf-solver") != "0.3.0":
        raise RuntimeError("Unexpected installed distribution version")
    if args.result.exists() or args.identity.exists():
        raise FileExistsError("Result and identity paths must be new")
    args.identity.write_text(json.dumps({"version": qf_solver.__version__, "prefix": str(prefix),
                                         "origins": origins, "python": sys.version}, indent=2) + "\n", encoding="utf-8")
    model = qf_solver.load_model(args.model)
    result = qf_solver.solve_model(model)
    qf_solver.save_result(result, args.result)


if __name__ == "__main__":
    main()
