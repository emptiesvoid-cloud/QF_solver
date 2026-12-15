"""Reproduce the two B5 readings and isolate membrane cancellation."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from decimal import Decimal, getcontext
from scipy import sparse
import zipfile
import math
from solveur.elements.shell.mitc4.element import MITC4Element
from solveur.elements.shell.mitc4.material import ShellMaterial
getcontext().prec=60

def decimal_form(K,u):
    v=[Decimal.from_float(float(z)) for z in u]
    terms=[v[i]*Decimal.from_float(float(K[i,j]))*v[j] for i,j in zip(*K.nonzero())]
    return sum(terms)/2,sum(map(abs,terms))/2

def integrity():
    count=0
    for line in (b5/"SHA256SUMS").read_text().splitlines():
        h,name=line.split("  ",1)
        assert sha(b5/name)==h
        count+=1
    wheel=next(b5.glob("*.whl"))
    assert sha(wheel)==read(campaign/"manifest.json")["wheel"]==read(b5/"contract.json")["wheel_sha256"]
    installed=Path(sys.prefix)/"Lib/site-packages"
    with zipfile.ZipFile(wheel) as z:
        files=[n for n in z.namelist() if n.startswith(("solveur/","qf_solver/")) and not n.endswith("/")]
        for n in files:
            assert z.read(n)==(installed/n).read_bytes(),n
    receipts={p.parent.name:read(p) for p in (root/"archive/jobs").rglob("receipt.json")}
    assert len(receipts)==9 and all(r["exit_code"]==r["active_processes_after"]==0 for r in receipts.values())
    data=read(b5/"results.json")
    assert read(root/"archive/checked.json")==read(b5/"independent.json")
    assert read(root/"archive/replay.json")["metrics_and_csv_identical"]
    for row,d in zip(rows(b5/"results.csv"),data["rows"],strict=True):
        assert {k:("" if v is None else str(v)) for k,v in d.items()}==row
    return dict(manifest_files=count,wheel_sha256=sha(wheel),wheel_files=len(files),
                receipts=list(receipts),threads=threadpool_info()[0]["num_threads"])

def validate_tables(q,p,m):
    case=level(q)
    for path in (b5/case).iterdir():
        loc=campaign/("models" if path.name in ("model.json","checks.json") else "")/case/path.name
        assert sha(path)==sha(loc),path.name
    assert m==read(b5/"results.json")["levels"][q-1] and m["balance_pass"]
    w=5*q
    u=p["u"][p["dofs"]].reshape(-1,w+1,6)
    mid=(u[:,w//2]+u[:,(w+1)//2])/2
    table=[r for r in rows(b5/"profiles.csv") if r["case"]==case]
    assert peak(np.array([list(r.values())[1:] for r in table],float)-np.c_[station(q),mid])<1e-13
    strips=rows(b5/case/"strips.csv")
    zones=[r for r in rows(b5/"regions.csv") if r["case"]==case]
    for r in zones:
        i,j=[np.argmin(abs(station(q)-float(r[k]))) for k in ("s0_m","s1_m")]
        for k in blocks:
            assert abs(sum(float(x[k]) for x in strips[i:j])-float(r[k+"_J"]))<1e-14
        for k in ("Mxy_N","Q_N_m"):
            v=k.split("_",1)
            assert max(float(x[v[0]+"_peak_"+v[1]]) for x in strips[i:j])==float(r["peak_"+k])
    return len(table),len(zones)

def audit(q):
    case=level(q)
    path=campaign/case
    p=arrays(q)
    x,conn,idx,u,f,r,fr,fix=[p[k] for k in ("xyz","conn","dofs","u","f","reactions","free","fixed")]
    m=read(path/"metrics.json")
    counts=validate_tables(q,p,m)
    w=5*q
    n=36*q
    a=angle(station(q))
    small=np.arange(n+1)<=4*q
    ref=np.column_stack([np.where(small,14*np.sin(a),30*np.sqrt(3)-46*np.sin(a)),
                         np.where(small,14*(1-np.cos(a)),-16+46*np.cos(a))])*inch
    err=peak(x-np.c_[np.repeat(ref,w+1,axis=0),np.tile(np.linspace(0,B,w+1),n+1)])
    k=np.arange(n*w)
    first=k+k//w
    assert err<1e-13 and np.array_equal(conn,first[:,None]+[0,w+1,w+2,1])
    assert len(fr)==m["free"] and np.array_equal(np.sort(idx.ravel()),np.arange(len(u)))
    assert np.array_equal(np.sort(fix),np.sort(idx[:w+1].ravel())) and not u[fix].any()
    assert len(u)==m["total"] and not r[fr].any()
    weights=np.zeros_like(idx,float)
    weights[-w-1:,2]=P/w
    weights[[-1,-w-1],2]/=2
    assert peak(weights-f[idx])/(P/w)<1e-10
    K,Kr,A=[sparse.load_npz(path/(k+".npz")) for k in ("K","reduced","transform")]
    assert peak(A@u[fr]-u)==0
    diff=(Kr-A.T@K@A).tocsr()
    assert (not diff.nnz or peak(diff.data)/peak(Kr.data)<1e-12)
    ku=K@u
    scale=np.array([P]*3+[PL]*3)/w
    assert peak((ku-f-r)[idx]/scale)<1e-8
    mat=ShellMaterial(E=E,t=t,nu=nu,density=1.)
    eng=MITC4Element(mat)
    assert eng.shear_scheme=="mitc" and abs(mat.drilling_stiffness/(E*t)-1e-4)<1e-16
    D=[mat.membrane_matrix,mat.bending_matrix,mat.shear_matrix,np.array([[mat.drilling_stiffness]])]
    max_sym=np.zeros(4)
    min_psd=np.zeros(4)
    kerr=gerr=warp=frame_err=0.
    dec_global=dec_local=absolute=Decimal(0)
    gauss=[]
    actions=[]
    energies=[]
    bases=[]
    assembled=np.zeros_like(idx,float)
    for face in conn:
        X=x[face]
        v=u[idx[face]].ravel()
        R,xy=eng.project_to_local_midplane(X)
        bases.append(R)
        warp=max(warp,peak((X-X.mean(0))@R[2]))
        T=eng.transform_dofs(R)
        vloc=T@v
        mg=eng.stiffness_components(X)
        ml=eng.stiffness_local_components(xy)
        assert set(mg)==set(ml)==set(blocks)
        mats=np.array([mg[j] for j in blocks])
        full=eng.stiffness(X)
        kerr=max(kerr,peak(full-mats.sum(0))/peak(full))
        act=np.array([mg[j]@v for j in blocks])
        gerr=max(gerr,peak((act.sum(0)-full@v).reshape(4,6)/scale))
        actions.append(act.reshape(4,4,6))
        energies.append(act@v/2)
        assembled[face]+=act.sum(0).reshape(4,6)
        unit=np.tile([1.]*3+[1/max(np.linalg.norm(X[1]-X[0]),np.linalg.norm(X[3]-X[0]))]*3,4)
        norm=mats*unit[:,None]*unit
        spec=np.linalg.eigvalsh((norm+norm.transpose(0,2,1))/2)
        min_psd=np.minimum(min_psd,spec[:,0]/spec[:,-1])
        max_sym=np.maximum(max_sym,np.max(abs(norm-norm.transpose(0,2,1)),axis=(1,2))/spec[:,-1])
        h,aabs=decimal_form(mg["membrane"],v)
        dec_global+=h
        absolute+=aabs
        dec_local+=decimal_form(ml["membrane"],vloc)[0]
        gp=np.zeros(4)
        for xi,eta in eng.gauss_pts:
            z=eng.strain_matrices_local(xy,xi,eta)
            for j,op in enumerate([z.Bm,z.Bb,z.Bs,z.Bd]):
                strain=op@vloc
                gp[j]+=z.detJ*.5*(strain@D[j]@strain)
        gauss.append(gp)
    assert max(peak(min_psd),peak(max_sym),kerr)<1e-11
    reassembly=peak((assembled-ku[idx])/scale)
    assert max(reassembly,gerr)<1e-8 and warp<1e-13
    frames=np.array(bases)
    frame_err=peak(frames-np.repeat(axes((station(q)[1:]+station(q)[:-1])/2),w,axis=0))
    assert frame_err<1e-10
    actual=np.array(energies).sum(0)
    direct=np.array(gauss).sum(0)
    old=np.array([m["components_J"][j] for j in blocks])
    independent=np.array(read(b5/"independent.json")["levels"][q-1]["components_J"])
    assert abs(actual.sum()-.5*ku@u)/m["energy_J"]<1e-8
    def rel(a,b):
        return abs(a-b)/np.where(b!=0,abs(b),PL)
    same=rel(actual,old)
    stable=rel(direct,independent)
    mixed=rel(actual,independent)
    assert max(peak(same),peak(stable))<=1e-8
    for k,j in enumerate(blocks):
        closure.append(dict(case=case,block=j,B5_native_J=old[k],native_J=actual[k],native_rel=same[k],
                B5_Simpson_J=independent[k],Gauss_J=direct[k],strain_rel=stable[k],
                mixed_rel=mixed[k],mixed_test="PASS" if mixed[k]<=1e-8 else "FAIL",
                sym=max_sym[k],min_eig_over_max=min_psd[k]))
    chain=np.array([independent[0],direct[0],float(dec_local),float(dec_global),actual[0]])
    assert abs(np.diff(chain).sum()-(chain[-1]-chain[0]))<1e-19
    np.savez_compressed(out/f"native-N{q}.npz",actions=actions,energies=energies,gauss=gauss,
                        frames=frames,assembled=assembled)
    return dict(case=case,checks=m["checks"],balances=m["balances"],Qpeak_element=m["peak_Q_element"],
                profiles_regions=counts,geometry_m=err,warp_m=warp,frame=frame_err,
                reassembled=reassembly,K_rel=kerr,g_scaled=gerr,blocks_native_J=actual,
                membrane_chain_J=chain,membrane_increments_J=np.diff(chain),
                sum_abs_over_membrane=float(absolute)/actual[0],mixed_relative=mixed,drill_N_m=mat.drilling_stiffness,
                compliance_J=f@u,joint_moment=m["joint"]["cut_local"][0][1][0])

closure=[]
result=integrity()
result["levels"]=[audit(q) for q in (1,2)]
csvout("ENERGY_CLOSURE.csv",closure)
save("AUDIT.json",result)
for a in result["levels"]:
    print(a["case"],a["membrane_increments_J"],a["sum_abs_over_membrane"],a["mixed_relative"])
