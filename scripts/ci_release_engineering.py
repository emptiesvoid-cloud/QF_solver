"""CLI for the authenticated engineering complement. No standalone FEM launcher."""
from __future__ import annotations

import os
from pathlib import Path
import sys


def main(args):
    if args == ["checkout"]:
        from qf_cicd_release.complement_event import prepare_checkout

        prepare_checkout(Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True) / "science")
        return 0
    from qf_cicd_release import complement_run as runner

    if args in (["probe"], ["execute"]):
        runner.run(args == ["execute"])
    elif len(args) == 4 and args[0] == "worker":
        return runner.inner(int(args[1]), args[2], Path(args[3]).resolve(strict=True))
    elif len(args) > 3 and args[0] == "collect":
        runner.collect(Path.cwd(), Path(args[1]).resolve(strict=True) / "wp", args[2], args[3:])
    else:
        raise ValueError("invalid action")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except Exception as exc:
        # Keep service data, environment values and raw test output off the CI log.
        print("Complement refused:", type(exc).__name__, file=sys.stderr)
        raise SystemExit(1) from None
