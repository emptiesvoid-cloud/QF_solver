"""Recover the historical J5B input blobs without starting a calculation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from urllib.request import urlopen


SOURCE = "65925d0ff4fae1114c858a77ad024b9c5123a42a"
CONTRACT = Path(__file__).with_name("contracts") / "independent_modal_postprocess.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output.resolve()
    checkout = Path(__file__).resolve().parents[2]
    if output == checkout or checkout in output.parents:
        raise ValueError("Output must be outside the checkout")
    files = json.loads(CONTRACT.read_text(encoding="utf-8"))["copied_inputs"]["files_sha256"]
    output.mkdir()
    for name, expected in files.items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or "\\" in name:
            raise ValueError(f"Unsafe input path: {name}")
        path = f"research/j5c/inputs/j5b_attempt_0001/{name}"
        url = f"https://raw.githubusercontent.com/emptiesvoid-cloud/QF_solver/{SOURCE}/{quote(path)}"
        with urlopen(url, timeout=60) as response:
            data = response.read(16 * 1024 * 1024 + 1)
        if len(data) > 16 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Archive hash mismatch: {name}")
        target = output.joinpath(*relative.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
        print(f"PASS {name}")


if __name__ == "__main__":
    main()
