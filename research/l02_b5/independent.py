"""Second read, without the solver. Rectangle formulas and compensated CSR products."""
import csv
from decimal import Decimal
import json
import math
from pathlib import Path
import sys
import numpy as np
from scipy import sparse

inch = Decimal("0.0254")
force = Decimal("0.45359237") * Decimal("9.80665")
P = float(force)
REF = float(inch*Decimal("5.022"))
L = math.radians(14*60 + 46*150)*float(inch)
E = float(Decimal(3300)*force/inch**2)
nu = .35
t = .0508
D = E/(1-nu**2)*np.array([[1.,nu,0],[nu,1.,0],[0,0,(1-nu)/2]])
S = 5/6*E*t/(2*(1+nu))


def rectangular(x,u):
    ds, dz = x[1]-x[0],x[3]-x[0]
    a,b = math.hypot(*ds),math.hypot(*dz)
    axes = np.array([ds/a,dz/b,np.cross(ds,dz)/(a*b)])
    U,V,W,X,Y,Z = (u.reshape(8,3)@axes.T).reshape(4,6).T

    def along(v,r):
        return ((v[1]-v[0])*(1-r)+(v[2]-v[3])*r)/a

    def across(v,r):
        return ((v[3]-v[0])*(1-r)+(v[2]-v[1])*r)/b

    def sample(i,j):
        weights = np.array([(1-i)*(1-j),i*(1-j),i*j,(1-i)*j])
        eps = np.array([along(U,j),across(V,i),along(V,j)+across(U,i)])
        cur = np.array([along(Y,j),-across(X,i),across(Y,i)-along(X,j)])
        gamma = np.array([along(W,j)+((1-j)*(Y[0]+Y[1])+j*(Y[2]+Y[3]))/2,
                          across(W,i)-((1-i)*(X[0]+X[3])+i*(X[1]+X[2]))/2])
        drill = weights@Z - .5*(along(V,j)-across(U,i))
        N,M,Q = t*D@eps,t**3/12*D@cur,S*gamma
        return np.array([N@eps,M@cur,Q@gamma,.0001*E*t*drill**2]),np.r_[N,M,Q]

    # Simpson tensor rule integrates the bilinear drill term squared exactly.
    points = [(0,1),(.5,4),(1,1)]
    energy = sum(w*v*sample(i,j)[0] for i,w in points for j,v in points)*a*b/72
    return energy,sample(.5,.5)[1],axes


def read(path):
    return json.loads(path.read_bytes())


def check(root,key):
    path = root/key
    p = dict(np.load(path/"primary.npz"))
    m = read(path/"metrics.json")
    c = read(root/"models"/key/"checks.json")
    idx,x,conn,u,f,r,free = (p[k] for k in ("dofs","xyz","conn","u","f","reactions","free"))
    w = c["width"]
    native = read(path/"native.json")
    grid = u[idx]
    tip = grid[-w-1:,2]
    A = native["displacements"][-1]["dofs"]["UZ"]
    assert A==tip[-1] and np.allclose(x[-1],[(30*math.sqrt(3)+46)*.0254,-.4064,.508])
    applied = np.zeros_like(idx,dtype=float)
    applied[-w-1:,2] = P/w
    applied[[-w-1,-1],2] *= .5
    assert np.max(abs(f[idx]-applied))<1e-13
    end_work = P*math.fsum(tip[:-1]+tip[1:])/(2*w)
    fixed = r[idx[:w+1]]
    moment = np.array([-16*.0254*P,-(30*math.sqrt(3)+46)*.0254*P,0.])
    support = np.array([math.fsum(fixed[:,3]-x[:w+1,2]*fixed[:,1]),
                        math.fsum(fixed[:,4]+x[:w+1,2]*fixed[:,0]),math.fsum(fixed[:,5])])
    reaction = [math.fsum(col) for col in fixed[:,:3].T]
    K = sparse.load_npz(path/"K.npz")
    action = np.array([math.fsum(K.data[i:j]*u[K.indices[i:j]]) for i,j in zip(K.indptr[:-1],K.indptr[1:])])
    delta = action-f
    delta[idx[:,3:]] /= L
    energy = math.fsum(action*u)/2
    checks = dict(residual=max(abs(delta[free]))/(P/w),force=math.hypot(*np.add(reaction,[0,0,P]))/P,
                  moment=math.hypot(*(moment+support))/(P*L),energy=abs(2*energy-end_work)/abs(end_work))
    rows = list(csv.DictReader((path/"centers.csv").open()))
    parts = []
    errors = []
    peaks = []
    assert len(rows)==len(conn)==len(native["element_results"])
    for k,face in enumerate(conn):
        component,center,axes = rectangular(x[face],grid[face])
        parts.append(component)
        item = native["element_results"][k]
        values = np.r_[item["membrane_force"],item["bending_moment"],item["shear_force"]]
        assert max(abs(axes-np.array(item["local_frame"])).ravel())<1e-12
        assert np.array_equal(values,[float(rows[k][j]) for j in
                              ("Nx_N_m","Ny_N_m","Nxy_N_m","Mxx_N","Myy_N","Mxy_N","Qx_N_m","Qy_N_m")])
        errors.append(abs(values-center))
        peaks.append(abs(values))
    totals = np.sum(parts,axis=0)
    rel = np.max(errors,axis=0)/np.maximum(np.max(peaks,axis=0),1e-20)
    component_gap = max(abs(totals-np.array([m["components_J"][k] for k in
                        ("membrane","bending","shear","drilling")])))/energy
    assert abs(totals.sum()/energy-1)<1e-8 and component_gap<1e-8
    joint = np.asarray(m["joint"]["raw_nodal_actions"])
    target = np.array([-23.,-46.-23*math.sqrt(3),0.])*.0254*P
    for side,sign in zip(joint,[1,-1]):
        h = np.linspace(-.254,.254,w+1)
        M = np.array([math.fsum(side[:,3]-h*side[:,1]),math.fsum(side[:,4]+h*side[:,0]),math.fsum(side[:,5])])
        assert math.hypot(*(M-sign*target))/(P*L)<1e-8
        assert math.hypot(*(side[:,:3].sum(0)-[0,0,sign*P]))/P<1e-8
    err = abs(A-REF)/REF
    assert abs(err-m["edge"]["error"])<1e-14 and (max(checks.values())<=1e-8)==m["balance_pass"]
    return dict(A_m=A,error=err,balances=checks,work_J=end_work,energy_J=energy,
                components_J=totals.tolist(),component_gap_over_total=component_gap,
                center_component_peak_relative=rel.tolist(),joint_target_Nm=target.tolist(),
                native_masks=[sum(row["shell_recovery"]["status"]==s for row in native["nodal_results"])
                              for s in ("defined","non_coplanar")])


if __name__=="__main__":
    root = Path(sys.argv[1])
    results = [check(root,k) for k in ("B5-N1","B5-N2")]
    change = abs(results[1]["A_m"]-results[0]["A_m"])/REF
    out = dict(levels=results,variation=change,variation_pass=change<=.02,
               precision_pass=results[1]["error"]<=.02,reference_m=REF,
               abaqus_center_m=float(Decimal("5.020")*inch),new_solves=0)
    Path(sys.argv[2]).write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf-8",newline="\n")
    print(out)
