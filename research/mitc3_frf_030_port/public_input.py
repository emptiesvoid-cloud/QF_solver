"""Prepare the frozen model with the public opt-in. This script never dispatches a solve."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


def write_input(archive, output):
    with ZipFile(archive) as source:
        original = source.read("native/model.json")
    if hashlib.sha256(original).hexdigest() != "9e068369f5f744562ffcdf89ce72089f2e7c197ca7fd35cdb6192fc6d0a665a7":
        raise ValueError("Unexpected frozen model")
    model = json.loads(original)
    model["analysis"]["parameters"]["experimental_exact_mitc3_guard"] = True
    content = (json.dumps(model, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with output.open("xb") as target:
        target.write(content)
    return hashlib.sha256(content).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(write_input(args.archive, args.output))
