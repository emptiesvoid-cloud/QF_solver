"""Physical rigid modes on the actual facets and product line load vector only."""
import sys
from pathlib import Path
import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from evidence import load, save, inf, sha
from solveur.api.public import load_model
from solveur.core.assembly.assembler import GlobalAssembler
from solveur.elements.shell.mitc4.element import MITC4Element
from solveur.materials.factory import MaterialFactory

root = Path(sys.argv[1])
summary = {}
for c in load(root/"preflight.json")["cases"]:
    folder = root/"models"/c["id"]
    model = load_model(folder/"model.json")
    data = dict(np.load(folder/"preflight.npz"))
    loads = GlobalAssembler().assemble_loads(model,model.dof_manager())
    gap = inf(loads[data["dofs"]]-data["consistent"])/inf(data["consistent"])
    assert gap <= 1e-10
    engine = MITC4Element(MaterialFactory.create(model.materials["shell"]))
    maxima = np.zeros(6)
    for face in data["conn"]:
        x = data["xyz"][face]
        K = engine.stiffness(x)
        length = np.linalg.norm(np.roll(x,-1,axis=0)-x,axis=1).max()
        scale = np.tile([1.]*3+[1/length]*3,4)
        matrix = scale[:,None]*K*scale
        modes = []
        for axis in np.eye(3):
            modes.append(np.tile(np.r_[axis,0.,0.,0.],4))
        for axis in np.eye(3):
            modes.append(np.column_stack((np.cross(axis,x-x.mean(0)),np.tile(axis,(4,1)))).ravel())
        rigid = np.array(modes).T / scale[:,None]
        ratios = np.linalg.norm(matrix@rigid,axis=0)/(np.linalg.norm(matrix,2)*np.linalg.norm(rigid,axis=0))
        maxima = np.maximum(maxima,ratios)
    assert maxima.max() <= 1e-10
    summary[c["id"]] = dict(rigid_scaled=maxima,nodal_load_relative=gap,facets_checked=len(data["conn"]))
    print(c["id"],maxima,gap)
assert pytest.main(["--collect-only","-q","-c",str(HERE/"pytest.ini"),"--rootdir",str(HERE.parents[1]),
                    *[str(HERE/"test_native.py")+"::test_state["+k+"]" for k in summary]]) == 0
save(root/"probe.json",summary)
