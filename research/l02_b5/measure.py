"""Read the native state. Element actions and energy partition, no linear solve."""
from pathlib import Path
import sys
import csv
import numpy as np
from scipy import sparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from evidence import save, load, inf, sha, NAMES
from fields import physical, fields
from solveur.elements.shell.mitc4.element import MITC4Element
from solveur.elements.shell.mitc4.material import ShellMaterial

P = .45359237 * 9.80665
INCH = .0254
L = INCH*(14*60 + 46*150)*np.pi/180
SCALE = np.array([P]*3+[P*L]*3)
COMPONENTS = ("membrane","bending","shear","drilling")


def table(path, rows):
    with path.open("x",encoding="utf-8",newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def analyze(root,key,dest):
    folder = root/key
    source = root/"models"/key
    c = load(source/"checks.json")
    w, s = c["width"], c["small"]
    a = dict(np.load(source/"preflight.npz"))
    p = dict(np.load(folder/"primary.npz"))
    raw = load(folder/"native.json")
    assert sha(folder/"native.json")==load(folder/"export.json")["json_sha256"]
    assert all(np.array_equal(a[k],p[k]) for k in ("conn","dofs","fixed","xyz"))
    x,conn,idx,u,f,r,free,fixed = (p[k] for k in ("xyz","conn","dofs","u","f","reactions","free","fixed"))
    assert np.array_equal(np.sort(np.r_[free,fixed]),np.arange(len(u)))
    assert np.array_equal(f,p["audit_f"]) and np.array_equal(f[free],p["rhs"]) and inf(p["offset"])==0
    K = sparse.load_npz(folder/"K.npz")
    ku = K@u
    residual = ku-f
    work = f@u
    quadratic = ku@u
    force = physical(f[idx],x)
    support = physical(r[idx],x)
    closure = support+force
    unit = np.ones_like(u)
    unit[idx[:,3:]] /= L
    peak = inf(f[free]*unit[free])
    balances = dict(residual=inf((residual*unit)[free])/peak,
                    force=np.linalg.norm(closure[:3])/P,moment=np.linalg.norm(closure[3:])/(P*L),
                    energy=abs(quadratic-work)/abs(work))
    checks = dict(load=inf(f[idx]-a["consistent"])/peak,
                  support=inf(((r-residual)*unit)[fixed])/peak,
                  constrained=inf(u[fixed]),free_reaction=inf(r[free]))
    nodal = u[idx]
    tip = nodal[-w-1:,2]
    A = tip[-1]
    center = (tip[w//2]+tip[(w+1)//2])/2
    edge = dict(A_m=A,A_in=A/INCH,other_in=tip[0]/INCH,center_in=center/INCH,
                mean_nodes_in=tip.mean()/INCH,work_mean_in=work/(P*INCH),
                error=abs(A/INCH-5.022)/5.022,center_abaqus_error=abs(center/INCH-5.020)/5.020,
                nodal_uz_m=tip)
    recovery = fields(raw,a,p,folder)
    engine = MITC4Element(ShellMaterial(E=3300*P/INCH**2,t=.0508,nu=.35,density=1.))
    joint = x[s*(w+1): (s+1)*(w+1)].mean(axis=0)
    expected = np.r_[0.,0.,P,np.cross(x[-1]-joint,[0.,0.,P])]
    tangent = np.array([.5,np.sqrt(3)/2,0.])
    frame = np.array([tangent,[0.,0.,1.],np.cross(tangent,[0.,0.,1.])])
    cut = np.zeros((2,w+1,6))
    comp = []
    values = []
    reassembled = np.zeros_like(nodal)
    for k,face in enumerate(conn):
        i,j = divmod(k,w)
        element = raw["element_results"][k]
        ue = nodal[face].ravel()
        matrices = engine.stiffness_components(x[face])
        actions = np.array([matrices[name]@ue for name in COMPONENTS])
        energies = actions@ue/2
        comp.append(energies)
        action = actions.sum(0).reshape(4,6)
        reassembled[face] += action
        if i==s-1:
            cut[0,j:j+2] += action[[1,2]]
        if i==s:
            cut[1,j:j+2] += action[[0,3]]
        local = np.array(element["local_frame"])
        assert inf(local-engine.local_frame(x[face])) < 1e-12
        assert len(element["integration_points"])==1 and element["location"]=="center"
        record = dict(element=k,strip=i,width_index=j,
                      **dict(zip(("Mxx_N","Myy_N","Mxy_N"),element["bending_moment"])),
                      **dict(zip(("Qx_N_m","Qy_N_m"),element["shear_force"])),
                      **dict(zip(("Nx_N_m","Ny_N_m","Nxy_N_m"),element["membrane_force"])),
                      **dict(zip(COMPONENTS,energies)))
        values.append(record)
    table(dest/"centers.csv",values)
    table(dest/"nodes.csv",[dict(node=k,**dict(zip(NAMES,row)),
                                  **{"R_"+d:v for d,v in zip(NAMES,r[idx[k]])},
                                  mask=int(a["defined"][k]),status=raw["nodal_results"][k]["shell_recovery"]["status"])
                             for k,row in enumerate(nodal)])
    comp = np.asarray(comp)
    totals = comp.sum(0)
    arc = np.array([comp[:s*w].sum(0),comp[s*w:].sum(0)])
    stations = comp.reshape(-1,w,4).sum(1)
    centers = np.array([[row["Mxy_N"],row["Qx_N_m"],row["Qy_N_m"]] for row in values])
    strips = centers.reshape(-1,w,3)
    table(dest/"strips.csv",[dict(strip=i,**dict(zip(COMPONENTS,energy)),
                                      Mxy_mean_N=v[:,0].mean(),Mxy_peak_N=inf(v[:,0]),
                                      Qx_integral_N=v[:,1].mean()*.508,Qy_integral_N=v[:,2].mean()*.508,
                                      Q_peak_N_m=np.linalg.norm(v[:,1:],axis=1).max())
                              for i,(v,energy) in enumerate(zip(strips,stations))])
    xx = x[s*(w+1):(s+1)*(w+1)]-joint
    resultants = np.array([physical(side,xx) for side in cut])
    normalized = (resultants-np.array([expected,-expected]))/SCALE
    gap = np.linalg.norm(normalized.reshape(-1,3),axis=1).max()
    transmitted = dict(center_m=joint,basis=frame,expected=expected,cut_global=resultants,
                       cut_local=resultants.reshape(2,2,3)@frame.T,raw_nodal_actions=cut,
                       moment_from_forces=np.cross(xx,cut[0,:,:3]).sum(0),
                       direct_couple=cut[0,:,3:].sum(0),closure=resultants.sum(0),max_relative=gap)
    energy_gap = abs(totals.sum()-quadratic/2)/(quadratic/2)
    checks.update(energy_partition=energy_gap,reassembled=inf((reassembled-ku[idx])*unit[idx])/peak,
                  joint=gap,edge_work=abs(work-P*np.trapezoid(tip,dx=1/w))/abs(work))
    valid = (max(balances.values())<=1e-8 and max(checks.values())<=1e-8 and checks["load"]<=1e-10
             and checks["constrained"]==checks["free_reaction"]==0 and work>0)
    peak_q = np.linalg.norm(centers[:,1:],axis=1)
    api = load(folder/"api.json")
    metrics = dict(case=key,api=api,policy=raw["run_verdict"],route=c["route"],total=c["total"],free=c["free"],
                   edge=edge,balances=balances,checks=checks,recovery=recovery,joint=transmitted,
                   load=force,reaction=support,closure=closure,work_J=work,energy_J=quadratic/2,
                   components_J=dict(zip(COMPONENTS,totals)),arc_components_J=arc,strip_edges_J=stations[[0,s-1,s,-1]],
                   shear_fraction=totals[2]/totals.sum(),peak_Mxy_N=inf(centers[:,0]),
                   peak_Q_N_m=peak_q.max(),peak_Q_element=peak_q.argmax(),
                   extrema_abs=np.max(abs(nodal),axis=0),A_dofs=nodal[-1],
                   balance_pass=valid,continue_allowed=valid and api["state"]=="RETURNED" and api["status"]=="PASS")
    save(dest/"metrics.json",metrics)
    print(key,edge["A_in"],edge["error"],balances,checks,recovery["counts"],valid)


if __name__=="__main__":
    root,key = Path(sys.argv[1]),sys.argv[2]
    dest = Path(sys.argv[3]) if len(sys.argv)>3 else root/key
    analyze(root,key,dest)
