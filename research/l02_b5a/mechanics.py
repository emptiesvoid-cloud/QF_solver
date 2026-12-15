"""Frames, trace kinematics, two-sided cuts and six frozen virtual fields."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from solveur.elements.shell.mitc4.element import MITC4Element
from solveur.elements.shell.mitc4.material import ShellMaterial

mat=ShellMaterial(E=E,t=t,nu=nu,density=1.)
eng=MITC4Element(mat)
D=np.zeros((9,9))
for (a,b),d in zip(limits,[mat.membrane_matrix,mat.bending_matrix,mat.shear_matrix,mat.drilling_stiffness]):
    D[a:b,a:b]=d

def fields(s,x,F,c):
    v=np.zeros((6,*x.shape[:2],6))
    v[:4,:,:,3:]=profile(s)[:,:,None,None]*F[None,:,None,0,:]
    v[:4,:,:,:3]=np.cross(v[:4,:,:,3:],x-c[:,None,:])
    v[4,:,:,4]=1
    v[4,:,:,:3]=np.cross([0,1,0],x-c[0])
    assert not v[[0,1,2,3,5],0].any() and v[4,0].any()
    return v.reshape(6,-1,6)

def mean_width(u):
    return np.trapezoid(u,dx=1/(u.shape[1]-1),axis=1)

def rms_width(v):
    x,y=v[:,:-1],v[:,1:]
    return np.sqrt(np.mean((x*x+x*y+y*y)/3,axis=1).sum(-1))

def components(prefix,a,unit):
    return {f"{prefix}_{name}_{unit}":value for name,value in zip(axis,a)}

def kinematics(q,x,F,c,u,s,face):
    n,w=len(s)-1,x.shape[1]-1
    r=x[:,:,2]-B/2
    U,theta=u[:,:,:3],u[:,:,3:]
    mean=mean_width(U)
    left,right=r[:,:-1,None],r[:,1:,None]
    slope=2/(w*B**2)*np.sum((2*left+right)*U[:,:-1]+(2*right+left)*U[:,1:],axis=1)
    fit=np.cross(G,slope)
    rigid=mean[:,None]+np.cross(fit[:,None],r[:,:,None]*G)
    deform=rms_width(U-rigid)
    tr=mean_width(theta)
    scatter=rms_width(theta-tr[:,None])
    fold=np.diff(np.unwrap(np.arctan2(face[:,0,1],face[:,0,0])))
    transported=[]
    for side in (face[:-1],face[1:]):
        local=theta[1:-1]@side.transpose(0,2,1)
        transported.append(local@side@F[1:-1].transpose(0,2,1))
    jump=theta[1:-1]@(face[1:,2]-face[:-1,2])[:,:,None]
    jump_rms=rms_width(jump)
    jump_trans=rms_width(transported[1]-transported[0])
    # Analytic identity for a normal-component jump due solely to a change of basis.
    bisector=(face[1:,0]+face[:-1,0])
    bisector/=np.linalg.norm(bisector,axis=1)[:,None]
    theory=2*np.sin(fold/2)[:,None,None]*(theta[1:-1]@bisector[:,:,None])
    assert max(peak(jump-theory),peak(jump_trans))<1e-10
    for i in range(n+1):
        active=0<i<n
        sections.append(dict(case=level(q),i=i,s_m=s[i],common=int(i%q==0),
            x_m=c[i,0],y_m=c[i,1],angle_deg=np.degrees(angle(s[i])),
            fold_deg=np.degrees(fold[i-1]) if active else "",
            **components("translation",F[i]@mean[i],"m"),
            **components("fit",F[i]@fit[i],"rad"),
            **components("theta",F[i]@tr[i],"rad"),
            theta_dispersion_rad=scatter[i],nonrigid_rms_m=deform[i],
            raw_jump_rms_rad=jump_rms[i-1] if active else "",
            transported_rms_rad=jump_trans[i-1] if active else ""))
    return dict(max_transported_rad=peak(jump_trans),jump_identity_rad=peak(jump-theory),
                max_raw_rad=peak(jump_rms),fold_deg=np.degrees(fold[[0,4*q-1,-1]]),
                max_deformation_m=peak(deform),max_theta_spread_rad=peak(scatter))

def cuts(q,x,F,c,s,act):
    w=5*q
    g=act.reshape(36*q,w,4,4,6)
    max_gap=0.
    max_closure=0.
    for i in range(1,len(s)-1):
        # Left = action of downstream part on the end of the upstream one.
        both=[]
        for sign,label,strip,nodes in [(1,"upstream",i-1,[1,2]),(-1,"downstream",i,[0,3])]:
            edge=g[strip][:,:,nodes,:]
            lever=np.stack([x[i,:-1]-c[i],x[i,1:]-c[i]],axis=1)
            force=edge[...,:3].sum((0,2))
            arm=np.cross(lever[:,None],edge[...,:3]).sum((0,2))
            moment=edge[...,3:].sum((0,2))
            vals=np.stack([force,arm,moment,arm+moment],axis=1)@F[i].T
            total=vals.sum(0)
            both.append(total)
            target=sign*np.array([P*G,np.cross(c[-1]-c[i],P*G)])@F[i].T
            scaled=(total[[0,3]]-target)/np.array([[P],[PL]])
            max_gap=max(max_gap,max(np.linalg.norm(scaled,axis=1)))
            for block,tensor in zip(blocks+["total"],[*vals,total]):
                torsors.append(dict(case=level(q),i=i,common=int(i%q==0),s_m=s[i],side=label,block=block,
                    **components("force",tensor[0],"N"),**components("arm",tensor[1],"Nm"),
                    **components("couple",tensor[2],"Nm"),**components("moment",tensor[3],"Nm")))
        closure=(both[0]+both[1])[[0,3]]/np.array([[P],[PL]])
        max_closure=max(max_closure,max(np.linalg.norm(closure,axis=1)))
        if i==4*q:
            joint=both[0][:,0]
            assert abs(joint[-1]-read(b5/level(q)/"metrics.json")["joint"]["cut_local"][0][1][0])<1e-10
    assert max(max_gap,max_closure)<1e-8
    return dict(cuts=len(s)-2,cut_target=max_gap,action_reaction=max_closure,joint_tangent=joint)

def samples(q,x,conn,u,v,s):
    # First column is actual, then virtual. The raw kinematic shear is a diagnostic only.
    eps=np.empty((len(conn),4,7,9))
    weights=np.empty((len(conn),4))
    rot=np.empty((len(conn),4,3))
    raw=np.empty((len(conn),4,2))
    drill_pair=np.empty_like(raw)
    grid=np.concatenate([u[None],v])
    for k,node in enumerate(conn):
        X=x[node]
        i=k//(5*q)
        R,X2=eng.project_to_local_midplane(X)
        vals=grid[:,node].reshape(7,24)
        local=vals@eng.transform_dofs(R).T
        phys=local[0].reshape(4,6)
        for l,(xi,eta) in enumerate(eng.gauss_pts):
            h=eng.strain_matrices_local(X2,xi,eta)
            op=np.vstack([h.Bm,h.Bb,h.Bs,h.Bd])
            eps[k,l]=local@op.T
            N,dN=eng.shape_functions(xi,eta)
            derivatives=(dN@np.linalg.inv(dN.T@X2).T).T@phys
            theta=N@phys[:,3:]
            raw[k,l]=derivatives[:,2]+[theta[1],-theta[0]]
            drill_pair[k,l]=[theta[2],.5*(derivatives[0,1]-derivatives[1,0])]
            weights[k,l]=h.detJ
            sp=s[i]+(1+xi)/2*(s[i+1]-s[i])
            rot[k,l]=axes(sp)@(N@u[node,3:])
    assert peak(eps[:,:,0,8]-drill_pair[:,:,0]+drill_pair[:,:,1])<1e-12
    assert weights.min()>1e-14
    return dict(eps=eps,weights=weights,rotation=rot,raw=raw,drill_pair=drill_pair,
                points=eng.gauss_pts,virtual=v,D=D)

def analyze(q):
    p=arrays(q)
    z=dict(np.load(out/f"native-N{q}.npz"))
    w=5*q
    n=36*q
    conn=p["conn"]
    idx=p["dofs"]
    x=p["xyz"].reshape(n+1,w+1,3)
    s=station(q)
    F=axes(s)
    c=(x[:,0]+x[:,-1])/2
    face=z["frames"][::w]
    assert peak(np.diff(x,axis=1)-B/w*G)<1e-13
    assert peak(F@F.transpose(0,2,1)-np.eye(3))<1e-10
    assert peak(np.linalg.det(F)-1)<1e-10 and peak(np.diff(z["frames"].reshape(n,w,3,3),axis=1))<1e-10
    u=p["u"][idx]
    f=p["f"][idx]
    r=p["reactions"][idx]
    data=kinematics(q,x,F,c,u.reshape(n+1,w+1,6),s,face)
    data.update(cuts(q,x,F,c,s,z["actions"]))
    v=fields(s,x,F,c)
    sample=samples(q,p["xyz"],conn,u,v,s)
    assert np.allclose(sample["points"],np.array([[-1,-1],[1,-1],[1,1],[-1,1]])/np.sqrt(3))
    length=np.linalg.norm(np.diff(c,axis=0),axis=1)
    assert peak(sample["weights"]-np.repeat(length,w)[:,None]*B/(4*w))<1e-13
    gp=sample["eps"]
    stress=gp[:,:,0]@D
    W=np.einsum("feij,ebij->efb",v[:,conn],z["actions"])
    strainW=np.stack([np.einsum("egfc,egc,eg->ef",gp[:,:,1:,a:b],stress[:,:,a:b],sample["weights"])
                      for a,b in limits],-1)
    data["area_m2"]=sample["weights"].sum()
    data["aspect_max"]=np.maximum(length*w/B,B/(length*w)).max()
    data["detJ_min_m2"]=sample["weights"].min()
    data["max_work_diff_PL"]=peak(W.sum(0)-strainW.sum(0))/PL
    assert data["max_work_diff_PL"]<1e-8
    resid=z["assembled"]-f-r
    for h,key in enumerate(ids):
        a=W[:,h].sum(0)
        b=strainW[:,h].sum(0)
        ext=np.sum(v[h]*f)
        react=np.sum(v[h]*r)
        projected=np.sum(v[h]*resid)
        gap=a.sum()-ext-react
        assert abs(gap)/PL<1e-8 and abs(gap-projected)/PL<1e-10
        works.append(dict(case=level(q),field=key,admissible=h!=4,
            **dict(zip([j+"_J" for j in blocks],a)),internal_J=a.sum(),load_J=ext,reaction_J=react,
            imbalance_J=gap,residual_work_J=projected,abs_gap_over_PL=abs(gap)/PL,
            **dict(zip(["Gauss_"+j+"_J" for j in blocks],b))))
    np.savez_compressed(out/f"points-N{q}.npz",**sample,W=W,strainW=strainW)
    save(f"kinematics-N{q}.json",data)
    print(q,data["joint_tangent"],data["cut_target"],data["action_reaction"],data["max_work_diff_PL"])
    return x[::q,::q],u.reshape(n+1,w+1,6)[::q,::q]

sections,torsors,works,common=[],[],[],[]
(x1,u1),(x2,u2)=[analyze(q) for q in (1,2)]
assert peak(x1-x2)<1e-13
for i,F in enumerate(axes(station(1))):
    for j in range(6):
        diff=(u2[i,j]-u1[i,j]).reshape(2,3)@F.T
        common.append(dict(i=i,j=j,s_m=station(1)[i],z_m=x1[i,j,2],
            **components("delta_u",diff[0],"m"),**components("delta_theta",diff[1],"rad")))
for name,table in [("SECTION_ROTATIONS",sections),("COMMON_NODES",common),
                   ("SECTION_TORSORS",torsors),("VIRTUAL_WORK",works)]:
    csvout(name+".csv",table)
