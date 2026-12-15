"""Arithmetic only. Restrict B3c replay to the four authorized MIXTE states."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "dproof/scripts"))
import common
import history
import readback
from evidence import load, save

H = Path.cwd()


def main():
    common.no_product()
    history.STATES = ("AC40", "DAM40", "AC80", "DAM80")
    history.main(H / "history")
    for tag in common.FINE:
        readback.run(tag)
        a, b = [load(p / "check" / tag / "check.json") for p in (H, H / "dproof")]
        a.pop("seconds")
        b.pop("seconds")
        assert a == b
    common.no_product()
    save(
        H / "reproduced.json",
        dict(
            history=load(H / "history/review.json"),
            corrected={k: load(H / "check" / k / "check.json") for k in common.FINE},
        ),
    )


if __name__ == "__main__":
    main()
