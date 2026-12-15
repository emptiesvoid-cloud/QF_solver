"""Algebraic breakdown of *existing* MITC tying strains and direct nodal couples.
Explanatory identities only, no additional hypothesis tests or virtual fields.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *

def study(q):
    p=arrays(q)
    native=dict(np.load(out/f"native-N{q}.npz"))
    gp=dict(np.load(out/f"points-N{q}.npz"))
    s=station(q)
    n,w=36*q,5*q
    angle_nodes=angle(s)
    R=axes(s)
    u=p["u"][p["dofs"]].reshape(n+1,w+1,6)
    delta=np.diff(u[:,:,:3],axis=1)/(B/w)
    theta=(u[:,1:,3:]+u[:,:-1,3:])/2
    projections=delta@R.transpose(0,2,1)
    angles=theta@R.transpose(0,2,1)
    a=projections[:,:,2]-angles[:,:,0]
    b=projections[:,:,0]+angles[:,:,2]
    h=np.diff(angle_nodes)/2
    # Outgoing then incoming facet at its two width edges, respectively.
    edge_a=np.stack([a[:-1],a[1:]],-1)*np.cos(h)[:,None,None]
    edge_b=np.stack([b[:-1],-b[1:]],-1)*np.sin(h)[:,None,None]
    xi,eta=gp["points"].T
    shape=np.stack([(1-xi)/2,(1+xi)/2])
    A=edge_a@shape
    H=edge_b@shape
    gram=gp["weights"].reshape(n,w,4)
    state=gp["eps"][:,:,0].reshape(n,w,4,9)
    gx,gy=state[...,6],state[...,7]
    dy=peak(gy-A-H)
    assert dy<1e-12
    # width integral of the moment on each edge at the line of physical nodes
    g=native["actions"].reshape(n,w,4,4,6)
    M0=g[:,:,:,[0,3],3:].sum((1,3))
    M1=g[:,:,:,[1,2],3:].sum((1,3))
    frames=native["frames"][::w]
    normals=frames[:,2]
    kd=gp["D"][8,8]
    d=state[...,8]
    kdint=kd*(gram*d).sum((1,2))
    couple=np.einsum("ic,ic->i",M0.sum(1)+M1.sum(1),normals)
    assert peak(couple-kdint)/PL<1e-10
    bridge=[]
    for i in range(1,n):
        U=M1[i-1].sum(0)
        V=M0[i].sum(0)
        cos_l,cos_r=np.cos(-h[i-1]),np.cos(h[i])
        sin_l,sin_r=np.sin(-h[i-1]),np.sin(h[i])
        dl,dr=M1[i-1,3]@normals[i-1],M0[i,3]@normals[i]
        tl,tr=M1[i-1,1:3].sum(0)@frames[i-1,0],M0[i,1:3].sum(0)@frames[i,0]
        rot_balance=cos_l*dl+cos_r*dr-sin_l*tl-sin_r*tr
        assert abs(rot_balance-(U+V)@R[i,2])<1e-12
        back=edge_a[i-1,:,1]+edge_b[i-1,:,1]
        ahead=edge_a[i,:,0]+edge_b[i,:,0]
        raw_jump=ahead-back
        calc=(cos_r-cos_l)*a[i]+(sin_r-sin_l)*b[i]
        assert peak(raw_jump-calc)<1e-12
        def rms(x):
            return np.sqrt(np.mean(x*x))
        record=dict(case=level(q),i=i,s_m=s[i],common=int(i%q==0),
            a_mean=a[i].mean(),b_mean=b[i].mean(),a_rms=rms(a[i]),b_rms=rms(b[i]),
            incoming_gy_mean=back.mean(),outgoing_gy_mean=ahead.mean(),gy_jump_rms=rms(raw_jump),
            a_jump_rms=rms((cos_r-cos_l)*a[i]),b_jump_rms=rms((sin_r-sin_l)*b[i]),
            drill_normal_Nm=cos_l*dl+cos_r*dr,bend_shear_normal_Nm=-sin_l*tl-sin_r*tr,
            normal_balance_Nm=rot_balance,normal_over_PL=abs(rot_balance)/PL)
        bridge.append(record)
        edges.append(record)
    assert max(r["normal_over_PL"] for r in bridge)<1e-8
    # Compare against a second, explicit rotation-gradient expression for kxy.
    ell=np.linalg.norm(np.diff(p["xyz"].reshape(n+1,w+1,3)[:,0],axis=0),axis=1)
    kappa=2*np.sin(h)/ell
    assert peak(kappa-np.where(np.arange(n)<4*q,1/(14*inch),-1/(46*inch)))<1e-11
    theta_at=u[:,:,3:]@R.transpose(0,2,1)
    diff_cos=np.diff(theta_at[...,0],axis=0)*(np.cos(h)/ell)[:,None]
    spin=kappa[:,None]*(theta_at[1:,:,2]+theta_at[:-1,:,2])/2
    dG=np.diff(theta_at[...,1],axis=1)/(B/w)
    linear=lambda y: y[:,:-1,None]*(1-eta)/2+y[:,1:,None]*(1+eta)/2
    cur0=dG[:-1,:,None]*(1-xi)/2+dG[1:,:,None]*(1+xi)/2-linear(diff_cos)
    cur1=-linear(spin)
    dk=peak(cur0+cur1-state[:,:,:,5])
    assert dk<1e-11
    S=gp["D"][6,6]
    Db=gp["D"][5,5]
    def integral(v):
        return (gram*v).sum((1,2))
    vals=dict(shear_x=.5*S*integral(gx**2),shear_a=.5*S*integral(A**2),
              shear_b=.5*S*integral(H**2),shear_cross=S*integral(A*H),
              shear_total=.5*S*integral(gy**2+gx**2),
              twist_gradient=.5*Db*integral(cur0**2),twist_normal=.5*Db*integral(cur1**2),
              twist_cross=Db*integral(cur0*cur1),twist_total=.5*Db*integral(state[...,5]**2))
    assert peak(vals["shear_total"]-sum(vals[k] for k in list(vals)[:4]))<1e-13
    assert peak(vals["twist_total"]-sum(vals[k] for k in list(vals)[5:8]))<1e-13
    areas=gram.sum((1,2))
    for i in range(n):
        bands.append(dict(case=level(q),i=i,s0_m=s[i],s1_m=s[i+1],half_angle_deg=np.degrees(h[i]),
            area_m2=areas[i],d_mean=kdint[i]/(kd*areas[i]),integrated_drill_Nm=kdint[i],
            direct_normal_sum_Nm=couple[i],**{k+"_J":v[i] for k,v in vals.items()}))
    zones={"all":slice(None),"small_arc":slice(0,4*q),"large_arc":slice(4*q,None),
           "junction_before":slice(3*q,4*q),"junction_after":slice(4*q,5*q)}
    for key,sel in zones.items():
        regional.append(dict(case=level(q),zone=key,area_m2=areas[sel].sum(),
                     **{k+"_J":v[sel].sum() for k,v in vals.items()}))
    # Compare RMS over matching interior stations and their full physical widths.
    inner=[r for r in bridge if r["common"] and r["i"]!=4*q]
    summary={k:np.sqrt(np.mean([r[k]**2 for r in inner])) for k in ("a_rms","b_rms","gy_jump_rms")}
    summary.update(case=level(q),stations=len(inner),gy_identity=dy,kxy_identity=dk,
                   max_normal_residual_PL=max(r["normal_over_PL"] for r in bridge),
                   max_strip_error_Nm=peak(couple-kdint))
    print(summary)
    return summary

edges,bands,regional=[],[],[]
save("TRANSFER_CHECK.json",[study(q) for q in (1,2)])
csvout("EDGE_TRANSFER.csv",edges)
csvout("STRIP_TRANSFER.csv",bands)
csvout("REGION_TRANSFER.csv",regional)
