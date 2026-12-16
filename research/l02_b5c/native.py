"""Read the pinned MITC4 element in the isolated B2a installation, on local states only."""
from pathlib import Path
import sys, hashlib, json, zipfile
import numpy as np
from threadpoolctl import threadpool_info
here=Path(__file__).resolve().parent
root,out=map(Path,sys.argv[1:])
read=lambda p: json.loads(p.read_bytes())
provenance=read(here/"PROVENANCE.json")
wheel=root/"inputs"/provenance["wheel"]["name"]
assert hashlib.sha256(wheel.read_bytes()).hexdigest()==provenance["wheel"]["sha256"]
site=Path(sys.prefix)/"Lib/site-packages"
with zipfile.ZipFile(wheel) as z:
    names=[k for k in z.namelist() if k.startswith(("solveur/","qf_solver/"))]
    assert len(names)==570 and all(z.read(k)==(site/k).read_bytes() for k in names)
from solveur.elements.shell.mitc4.element import MITC4Element
from solveur.elements.shell.mitc4.material import ShellMaterial
for name,module in list(sys.modules.items()):
    if name.split(".")[0] in ("solveur","qf_solver") and getattr(module,"__file__",None):
        assert Path(module.__file__).resolve().is_relative_to(site)
assert all(t["num_threads"]==1 for t in threadpool_info())
field=read(here/"FIELDS.json")
geo=read(here/"GEOMETRY.json")
ref=read(out/"ORACLE.json")
mat=ShellMaterial(**{k:v for k,v in geo["material"].items() if k!="type"})
engine=MITC4Element(mat)
assert mat.shear_factor==5/6 and mat.drilling_scale==1.e-4 and engine.shear_scheme=="mitc"
pts=ref["points"]
names=ref["blocks"]
assert list(map(tuple,pts[8:12]))==[engine.tying_pts[s] for s in "DBAC"]
assert np.max(abs(np.array(pts[12:])-engine.gauss_pts))<1e-15
def measure(cfg):
    name=cfg["name"]
    states=np.stack(list(field["states"][name].values()))
    assert list(field["states"][name])==ref["fields"]
    coords=np.array(cfg["nodes"])
    storage={}
    def add(k,x): storage.setdefault(k,[]).append(x)
    for face in cfg["faces"]:
        idx=face["nodes"]
        xyz=coords[idx]
        frame,xy=engine.project_to_local_midplane(xyz)
        T=engine.transform_dofs(frame)
        dofs=states[:,idx,:].reshape(len(states),24)
        local=dofs@T.T
        uv=local.reshape(-1,4,6)
        c=engine.stiffness_components(xyz)
        assert set(c)==set(names)
        K=np.stack([c[k] for k in names])
        actions=np.einsum("bij,fj->fbi",K,dofs)
        W=np.einsum("fbi,vi->fvb",actions,dofs)
        # Algebraic polarization only. No extra equilibrium model or physical state.
        def half(sign):
            x=dofs[:,None,:]+sign*dofs[None,:,:]
            return .5*np.einsum("fvi,bik,fvk->fvb",x,K,x,optimize=True)
        polar=(half(1)-half(-1))/2
        add("axes",frame)
        add("K",K)
        add("total",engine.stiffness(xyz))
        add("actions",actions)
        add("W",W)
        add("polar",polar)
        add("dofs",dofs)
        add("local",local)
        ties=engine.shear_tying_vectors(xy)
        add("ties",local@np.stack([ties[t] for t in "DBAC"]).T)
        values=[]
        details=[]
        dets=[]
        for xi,eta in pts:
            N,der=engine.shape_functions(xi,eta)
            J=der.T@xy
            det=J[0,0]*J[1,1]-J[0,1]*J[1,0]
            assert det>1.e-14
            physical=np.array([[J[1,1],-J[0,1]],[-J[1,0],J[0,0]]])@der.T/det
            grad=np.einsum("ij,fjk->fik",physical,uv)
            op=engine.strain_matrices_local(xy,xi,eta,ties)
            dets.append(op.detJ)
            theta=N@uv[:,:,3:]
            raw=grad[:,:,2]+np.column_stack([theta[:,1],-theta[:,0]])
            values.append(np.column_stack([local@op.Bm.T,local@op.Bb.T,raw,local@op.Bs.T,local@op.Bd.T,theta]))
            dvec=np.cross(theta@frame,frame[2])
            dx=np.cross(grad[:,0,3:]@frame,frame[2])
            dz=np.cross(grad[:,1,3:]@frame,frame[2])
            spin=(grad[:,0,1]-grad[:,1,0])/2
            details.append(np.column_stack([dvec,dx,dz,spin]))
        add("values",np.stack(values,axis=1))
        add("director",np.stack(details,axis=1))
        add("det",dets)
    return {k:np.stack(v) for k,v in storage.items()}
results={c["name"]+"_"+k:v for c in geo["configs"] for k,v in measure(c).items()}
results['material_moduli']=np.array([mat.membrane_matrix[2,2],mat.bending_matrix[2,2],mat.shear_matrix[0,0],mat.drilling_stiffness])
np.savez_compressed(out/"NATIVE.npz",**results)
print("B2a wheel verified, 60 rectangles, 16 fields, 24 by 24 per block, no system assembly")
