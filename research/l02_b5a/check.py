"""Independent implementation. Only Python/NumPy, no QF import or first-pass helpers.
Closed-form rectangular gradients and Simpson actions. Uses the same two B5 inputs.
"""
from pathlib import Path
import sys, csv, json, math
from decimal import Decimal
import numpy as np

source, dest=map(Path,sys.argv[1:3])
force=float(Decimal("0.45359237")*Decimal("9.80665"))
inch=.0254
young=3300*force/inch**2
thick=2*inch
poisson=.35
width=20*inch
developed=math.radians(14*60+46*150)*inch
scale=force*developed
law=young/(1-poisson**2)*np.array([[1.,poisson,0],[poisson,1.,0],[0,0,(1-poisson)/2]])
ds=[law*thick,law*(thick**3/12),np.eye(2)*(5/6*young*thick/(2+2*poisson)),np.eye(1)*(young*thick/10000)]
groups=["membrane","bending","shear","drilling"]
spans=[slice(0,3),slice(3,6),slice(6,8),slice(8,9)]
field_ids=["T1","T2","T3","T4","R","Z"]
ez=np.array([0.,0.,1.])
assert not sys.flags.optimize

def table(name,case):
    with (dest/(name+".csv")).open(newline="",encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["case"]==case]

def largest(a):
    return float(np.max(np.abs(a)))

def basis(i,q,xy):
    # Derive the normal from radial coordinates, reversing on the second arc.
    if i<=4*q:
        normal=(xy-[0,14*inch])/(14*inch)
    else:
        normal=([30*math.sqrt(3)*inch,-16*inch]-xy)/(46*inch)
    nx,ny=normal
    return np.array([[-ny,nx,0.],[0,0,1.],[nx,ny,0.]])

def virtual(i,q,R,pos):
    r=i/q
    dist=math.radians(14*15*min(r,4)+46*150*max(0,r-4)/32)*inch
    amplitudes=[dist/developed,max(0,1-abs(r-4)),max(0,1-abs(r-16)/8),max(0,1-abs(r-2)/2)]
    result=np.zeros((6,len(pos),6))
    for k,value in enumerate(amplitudes):
        result[k,:,3:]=value*R[0]
        result[k,:,:3]=value*(pos[:,2,None]-width/2)*R[2]
    result[4,:,0]=pos[:,2]-width/2
    result[4,:,2]=-pos[:,0]
    result[4,:,4]=1
    return result

def differential(a,b,X,i,j):
    # Each input can have arbitrary columns. No product B matrix.
    U,V,W,Xr,Yr,Zr=X.transpose(1,0,2)
    left,right=1-i,i
    lo,hi=1-j,j
    def x(v):
        return ((v[1]-v[0])*lo+(v[2]-v[3])*hi)/a
    def y(v):
        return ((v[3]-v[0])*left+(v[2]-v[1])*right)/b
    spin=(x(V)-y(U))/2
    rz=(Zr[0]*left+Zr[1]*right)*lo+(Zr[3]*left+Zr[2]*right)*hi
    gx=x(W)+((Yr[0]+Yr[1])*lo+(Yr[2]+Yr[3])*hi)/2
    gy=y(W)-((Xr[0]+Xr[3])*left+(Xr[1]+Xr[2])*right)/2
    return np.array([x(U),y(V),y(U)+x(V),x(Yr),-y(Xr),y(Yr)-x(Xr),gx,gy,rz-spin])

def projection(values,d,wt,half):
    # Integrate each marginal conditional mean, then subtract norms by
    # inclusion-exclusion. No evaluation of first-pass fluctuation fields.
    def product(x,w):
        return np.einsum("...fi,ij,...j,...->f",x,d,x[...,0,:],w,optimize=True)
    total=product(values,wt)
    mean=product(np.sum(values*wt[...,None,None],axis=(0,1))/wt.sum(),wt.sum())
    marg=[]
    for ax in (1,0):
        m=wt.sum(ax)
        y=(values*wt[...,None,None]).sum(ax)/m[:,None,None]
        marg.append(product(y,m))
    u,v=marg
    result=np.array([total,mean,total-mean,u-mean,v-mean,total-u-v+mean]).T
    if half:
        result[0]/=2
    return result

def run(q):
    case=f"B5-N{q}"
    folder=source/"archive/campaign"/case
    p=np.load(folder/"primary.npz")
    x,conn,idx,pU=p["xyz"],p["conn"],p["dofs"],p["u"]
    n,w=36*q,5*q
    grid=x.reshape(n+1,w+1,3)
    u=pU[idx].reshape(n+1,w+1,6)
    F=[basis(i,q,section[0,:2]) for i,section in enumerate(grid)]
    v=np.concatenate([virtual(i,q,F[i],section) for i,section in enumerate(grid)],axis=1)
    knots=[(0.,1),(.5,4),(1.,1)]
    gauss=[(1-1/math.sqrt(3))/2,(1+1/math.sqrt(3))/2]
    fits=[]
    sections=table("SECTION_ROTATIONS",case)
    trace_err=0.
    for i,sec in enumerate(u):
        # Direct integral with Simpson samples on each generator segment.
        avg=np.zeros(6)
        fitted=np.zeros(3)
        for j in range(w):
            for r,m in knots:
                value=((1-r)*sec[j]+r*sec[j+1])*(m/(6*w))
                avg+=value
                fitted+=np.cross(ez,value[:3])*12*((j+r)/w-.5)/width
        results=np.array([F[i]@avg[:3],F[i]@fitted,F[i]@avg[3:]])
        expected=np.array([[float(sections[i][f"{h}_{k}_{unit}"]) for k in ("t","G","n")]
                          for h,unit in [("translation","m"),("fit","rad"),("theta","rad")]])
        trace_err=max(trace_err,largest(results-expected))
        fits.append(results[1,0])
    actual=np.concatenate([pU[idx][None],v])
    force_parts=np.zeros((n*w,4,4,6))
    shape=(180,2*q,2*q)
    grad=np.empty((*shape,7,9))
    theta=np.empty((*shape,1,3))
    weights=np.empty(shape)
    refs=np.load(dest/f"points-N{q}.npz")
    stored=refs["eps"]
    strain_error=0.
    rot_error=0.
    energy=np.zeros(4)
    for k,nodes in enumerate(conn):
        i,j=divmod(k,w)
        cell=(i//q)*5+(j//q)
        X=x[nodes]
        dx=X[1]-X[0]
        a=math.hypot(*dx)
        b=width/w
        R=np.array([dx/a,ez,np.cross(dx,ez)/a])
        local=(actual[:,nodes].reshape(7,8,3)@R.T).reshape(7,4,6).transpose(1,2,0)
        # 24 coordinate derivatives of the local expressions, not load cases.
        partial=np.eye(24).reshape(4,6,24)
        g=np.zeros((4,24))
        for r,lw in knots:
            for z,tw in knots:
                op=differential(a,b,partial,r,z)
                state=differential(a,b,local[:,:,:1],r,z)[:,0]
                for h,(part,d) in enumerate(zip(spans,ds)):
                    stress=d@state[part]*a*b*(lw*tw/36)
                    g[h]+=stress@op[part]
                    energy[h]+=stress@state[part]/2
        force_parts[k]=(g.reshape(4,8,3)@R).reshape(4,4,6)
        for m,(ix,iy) in enumerate([(0,0),(1,0),(1,1),(0,1)]):
            r,z=gauss[ix],gauss[iy]
            index=(cell,2*(i%q)+ix,2*(j%q)+iy)
            val=differential(a,b,local,r,z).T
            strain_error=max(strain_error,largest(val-stored[k,m]))
            grad[index]=val
            weights[index]=a*b/4
            angle0=math.atan2(F[i][0,1],F[i][0,0])
            angle1=math.atan2(F[i+1][0,1],F[i+1][0,0])
            tangent=np.array([math.cos((1-r)*angle0+r*angle1),math.sin((1-r)*angle0+r*angle1),0])
            shape4=np.array([(1-r)*(1-z),r*(1-z),r*z,(1-r)*z])
            omega=shape4@actual[0,nodes,3:]
            theta[index]=[omega@tangent,omega[2],omega@np.cross(tangent,ez)]
    independently=np.array(json.loads((source/"B5/independent.json").read_bytes())["levels"][q-1]["components_J"])
    energy_error=largest(energy/independently-1)
    assembled=np.einsum("ebij,feij->fb",force_parts,v[:,conn])
    listed=np.array([[float(r[j+"_J"]) for j in groups] for r in table("VIRTUAL_WORK",case)])
    work_error=largest(assembled-listed)/scale
    expected=np.load(dest/f"projection-N{q}.npz")
    pr=expected["forms"]
    rot=expected["rotations"]
    max_proj=0.
    total=np.zeros((4,7,6))
    for k in range(180):
        for h,(part,d) in enumerate(zip(spans,ds)):
            form=projection(grad[k,...,part],d,weights[k],True)
            max_proj=max(max_proj,largest(form-pr[k,h]))
            total[h]+=form
        rot_error=max(rot_error,largest(projection(theta[k],np.eye(3),weights[k],False)-rot[k]))
    proj_rel=largest((total[:,0]-pr[:,:,0].sum(0))/independently[:,None])
    cut_error=0.
    for row in table("SECTION_TORSORS",case):
        i=int(row["i"])
        upstream=row["side"]=="upstream"
        strip=i-1 if upstream else i
        center=grid[i,0]+width/2*ez
        force=np.zeros(3)
        lever=np.zeros(3)
        direct=np.zeros(3)
        for k in range(strip*w,(strip+1)*w):
            action=force_parts[k]
            g=action.sum(0) if row["block"]=="total" else action[groups.index(row["block"])]
            for node,local_force in zip(conn[k],g):
                if node//(w+1)==i:
                    force+=local_force[:3]
                    lever+=np.cross(x[node]-center,local_force[:3])
                    direct+=local_force[3:]
        for name,value,unit,den in [("arm",lever,"Nm",scale),("force",force,"N",force_const),
                                     ("couple",direct,"Nm",scale),("moment",direct+lever,"Nm",scale)]:
            entry=np.array([float(row[f"{name}_{a}_{unit}"]) for a in ("t","G","n")])
            cut_error=max(cut_error,largest(F[i]@value-entry)/den)
    compliance=math.fsum(float(a)*float(b) for a,b in zip(pU,p["f"]))
    slope=-math.fsum((force_parts[:,3]*pU[idx[conn]]).ravel())
    reference=-2*json.loads((folder/"metrics.json").read_bytes())["components_J"]["drilling"]
    sensitivity_error=abs(slope/reference-1)
    checks=dict(width_kinematics=trace_err,virtual=largest(v-refs["virtual"]),all_strains=strain_error,
                Simpson_relative=energy_error,work_over_PL=work_error,cuts_scaled=cut_error,
                projection_abs=max_proj,projection_relative=proj_rel,rotation_projection=rot_error,
                derivative_relative=sensitivity_error)
    assert max(checks.values())<=1e-8,checks
    return dict(case=case,checks=checks,compliance_J=compliance,derivative_J=slope,
                derivative_over_C=slope/compliance,energy_Simpson_J=energy.tolist(),
                cuts_table=len(table("SECTION_TORSORS",case)),operating_point=1)

force_const=force
reports=[run(1),run(2)]
(dest/"INDEPENDENT.json").write_text(json.dumps(reports,indent=2,allow_nan=False)+"\n",encoding="utf-8",newline="\n")
for item in reports:
    print(item)
