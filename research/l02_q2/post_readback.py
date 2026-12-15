"""Replay the frozen E1 measurements, with the nested metadata key restored."""
from pathlib import Path
import shutil
import sys
from unittest.mock import patch


def forbidden(*args, **kwargs):
    raise RuntimeError("global resolution is prohibited in this readback")


def main(root, destination=None):
    root=root.resolve()
    if destination is not None:
        destination=destination.resolve()
        assert not destination.is_relative_to(root), "use a new directory outside the extracted archive"
        destination.mkdir(parents=True,exist_ok=False)
        for directory in ("frozen","state","models"):
            shutil.copytree(root/directory,destination/directory)
        for name in ("model.json","preflight.json","i1.json"):
            shutil.copyfile(root/name,destination/name)
        root=destination
    sys.path.insert(0,str(root/"frozen/research/l02_q2"))
    import bench
    import solveur.api
    import solveur.api.public

    # The frozen measure script read a top-level key when the contract put it
    # under decisions. Supply precisely the frozen value for the summary.
    bench.CONTRACT["distributed_native"]=bench.CONTRACT["decisions"]["distributed_native"]
    with patch.object(solveur.api,"solve_model",forbidden),patch.object(solveur.api.public,"solve_model",forbidden):
        bench.measure(root)


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None)
