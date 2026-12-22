"""Read the installed historical 24-DOF element. No public API or system solve."""
from pathlib import Path
import sys
import hashlib
import json
import zipfile
import numpy as np
from threadpoolctl import threadpool_info
from solveur.elements.shell.mitc4.element import MITC4Element
from solveur.elements.shell.mitc4.material import ShellMaterial

here=Path(__file__).resolve().parent
root,out=map(Path,sys.argv[1:3])
read=lambda p: json.loads(p.read_bytes())
geom=read(here/"GEOMETRIES.json")
fields=read(here/"PRESCRIBED_FIELDS.json")
oracle=read(out/"ORACLE.json")
wh=next((root/"inputs").glob("*.whl"))
assert hashlib.sha256(wh.read_bytes()).hexdigest()==read(here/"PROVENANCE.json")["wheel"]["sha256"]
site=Path(sys.prefix)/"Lib/site-packages"
with zipfile.ZipFile(wh) as z:
    keys=[key for key in z.namelist() if key.startswith(("qf_solver/","solveur/"))]
    assert len(keys)==570 and all(z.read(key)==(site/key).read_bytes() for key in keys)
for name,obj in list(sys.modules.items()):
    if name.split(".")[0] in ("solveur","qf_solver") and getattr(obj,"__file__",None):
        assert Path(obj.__file__).resolve().is_relative_to(site)
assert all(t["num_threads"]==1 for t in threadpool_info())
engine=MITC4Element(ShellMaterial(**{k:v for k,v in geom["material"].items() if k!="type"}))
mat=engine.material
assert engine.shear_scheme=="mitc" and mat.shear_factor==5/6 and mat.drilling_scale==1e-4
D=np.zeros((9,9))
D[:3,:3]=mat.membrane_matrix
D[3:6,3:6]=mat.bending_matrix
D[6:8,6:8]=mat.shear_matrix
D[8,8]=mat.drilling_stiffness
points=oracle["points"]
assert list(engine.tying_pts)==list(points)[4:8]
assert all(list(engine.tying_pts[k])==points[k] for k in engine.tying_pts)
assert np.array_equal(engine.gauss_pts,list(points.values())[:4])
blocks=oracle["blocks"]

def read_config(cfg):
    name=cfg["id"]
    x=np.array(cfg["xyz_m"])
    conn=np.array(cfg["connectivity"])
    records=fields["states"][name]
    U=np.array([v["U_theta"] for v in records.values()]).reshape(len(records),36)
    assert U.shape==(13,36) and len(x)==6
    m=len(U)
    local=np.zeros((2,4,24,24))
    full=np.zeros((2,24,24))
    K=np.zeros((4,36,36))
    assembled=np.zeros((36,36))
    actions=np.zeros((m,2,4,4,6))
    resultants=np.zeros((m,2,4,6))
    energies=np.zeros((m,2,4))
    values=np.zeros((m,2,len(points),15))
    dets=np.zeros((2,len(points)))
    frames=np.zeros((2,3,3))
    direct=np.zeros((m,2,3))
    global_direct=np.zeros((m,2,3))
    covariant=np.zeros((m,2,4))
    for j,f in enumerate(conn):
        X=x[f]
        r,xy=engine.project_to_local_midplane(X)
        frames[j]=r
        T=engine.transform_dofs(r)
        ix=(6*f[:,None]+np.arange(6)).ravel()
        dofs=U[:,ix]
        u=(dofs@T.T).reshape(m,4,6)
        c=engine.stiffness_components(X)
        assert set(c)==set(blocks)
        full[j]=engine.stiffness(X)
        assembled[np.ix_(ix,ix)]+=full[j]
        for k,b in enumerate(blocks):
            local[j,k]=c[b]
            K[k][np.ix_(ix,ix)]+=c[b]
            g=dofs@c[b].T
            energies[:,j,k]=np.sum(dofs*g,axis=1)/2
            act=g.reshape(m,4,6)
            actions[:,j,k]=act
            resultants[:,j,k,:3]=act[:,:,:3].sum(1)
            resultants[:,j,k,3:]=(act[:,:,3:]+np.cross(X,act[:,:,:3])).sum(1)
        v=u.reshape(m,24)
        tying=engine.shear_tying_vectors(xy)
        covariant[:,j]=v@np.stack([tying[k] for k in ("A","C","B","D")]).T
        for z,(xi,eta) in enumerate(points.values()):
            N,dN=engine.shape_functions(xi,eta)
            jac=dN.T@xy
            # Explicit two-dimensional adjugate for raw derivatives.
            det=jac[0,0]*jac[1,1]-jac[0,1]*jac[1,0]
            assert det>1e-14
            inv=np.array([[jac[1,1],-jac[0,1]],[-jac[1,0],jac[0,0]]])/det
            grad=np.einsum("ij,fjk->fik",inv@dN.T,u)
            rot=N@u[:,:,3:]
            op=engine.strain_matrices_local(xy,xi,eta,tying)
            dets[j,z]=op.detJ
            shear=grad[:,:,2]+np.column_stack([rot[:,1],-rot[:,0]])
            spin=(grad[:,0,1]-grad[:,1,0])/2
            values[:,j,z]=np.column_stack([rot,v@op.Bm.T,v@op.Bb.T,shear,v@op.Bs.T,spin,v@op.Bd.T])
        core=U.reshape(m,6,6)[:,[2,3],3:].mean(1)
        direct[:,j]=np.cross(core,r[2])
        global_direct[:,j]=np.cross(core,geom["common_frame"][2])
    s=U.reshape(m,6,6)
    dU=(s[:,3,:3]-s[:,2,:3])/geom["B_m"]
    omega=(s[:,2,3:]+s[:,3,3:])/2
    t,G,n=np.array(geom["common_frame"])
    trace=np.column_stack([dU@n-omega@t,dU@t+omega@n,
            values[:,1,list(points).index("D"),12]-values[:,0,list(points).index("B"),12]])
    global_g=np.einsum("bij,uj->ubi",K,U)
    global_work=np.einsum("vi,ubi->uvb",U,global_g)
    global_energy=.5*np.einsum("ui,ubi->ub",U,global_g)
    return dict(local_K=local,full=full,K=K,total_K=assembled,actions=actions,resultants=resultants,
                element_energy=energies,values=values,det=dets,frames=frames,facet_director=direct,
                smooth_director=global_direct,covariant=covariant,trace=trace,global_g=global_g,
                W=global_work,E=global_energy,U=U,D=D)

records=[read_config(c) for c in geom["configs"]]
np.savez_compressed(out/"NATIVE.npz",**{k:np.stack([r[k] for r in records]) for k in records[0]})
print("Verified wheel members",len(keys),"three configurations, 39 prescribed states, 0 solves")
