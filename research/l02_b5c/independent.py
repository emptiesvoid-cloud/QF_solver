"""Independent differential geometry, director interpolation and local Simpson rule.
Reads prescriptions and geometry only. Does not read the scalar predictions or QF.
"""
from pathlib import Path
import math, json, hashlib, sys
import numpy as np
from threadpoolctl import threadpool_info
assert all(x["num_threads"]==1 for x in threadpool_info())
home=Path(__file__).resolve().parent
out=Path(sys.argv[2])
geo=json.loads((home/"GEOMETRY.json").read_bytes())
fields=json.loads((home/"FIELDS.json").read_bytes())
phi=.001
R=46*.0254
B=.1016
E=geo["material"]["E"]
nu=.35
e=.0508
D=np.array([[1,nu,0],[nu,1,0],[0,0,(1-nu)/2]])*E/(1-nu**2)
laws=[D*e,D*(e**3/12),np.eye(2)*E*e*5/(12*(1+nu)),np.array([[E*e/10000]])]
Z=np.array([0.,0.,1.])
v8=[.0198550717512319,.10166676129318665,.2372337950418355,.4082826787521751]
weights=np.array([.05061426814518815,.11119051722668725,.15685332293894365,.181341891689181])
weights=np.r_[weights,weights[::-1]]
q0=(1-math.sqrt(1/3))/2
sites=[(i,.5) for i in v8+[1-x for x in v8[::-1]]]+[(0,.5),(1,.5),(.5,0),(.5,1),(q0,q0),(1-q0,q0),(1-q0,1-q0),(q0,1-q0)]
dot=lambda a,b: np.sum(a*b,axis=-1)
def differential(U1,U2,N,N1,T,theta,dtheta):
    # Physical derivatives per metre of analytical arclength, using both terms.
    change=np.cross(theta,N)
    term1=np.cross(dtheta,N)
    term2=np.cross(theta,N1)
    prime=term1+term2
    gamma=np.stack([dot(U1,N)+dot(T,change),dot(U2,N)+dot(Z,change)],-1)
    curv=np.stack([dot(U1,N1)+dot(T,prime),np.zeros(len(theta)),dot(U2,N1)+dot(Z,prime)],-1)
    membrane=np.stack([dot(U1,T),dot(U2,Z),dot(U1,Z)+dot(U2,T)],-1)
    return change,prime,term1,term2,np.column_stack([membrane,curv,gamma])
def polynomial(a,x,y,ell):
    c=a[:,0]
    dx=a[:,1]-c
    dy=a[:,3]-c
    dxy=(a[:,2]-a[:,3])-dx
    def at(i,j): return c+dx*i+dy*j+dxy*i*j
    D1=(dx+y*dxy)/ell
    D2=(dy+x*dxy)/B
    p,q,r=at(x,y)[:,3:].T
    return np.column_stack([D1[:,0],D2[:,1],D2[:,0]+D1[:,1],D1[:,4],-D2[:,3],D2[:,4]-D1[:,3],
        D1[:,2]+q,D2[:,2]-p,D1[:,2]+at(.5,y)[:,4],D2[:,2]-at(x,.5)[:,3],r-(D1[:,1]-D2[:,0])/2,p,q,r])
def readings(cfg):
    name=cfg["name"]
    cy=name.startswith("N")
    M=cfg["M"]
    length=cfg["span"]/M
    coords=np.array(cfg["nodes"])
    a=np.stack(list(fields["states"][name].values()))
    keys=list(fields["spec"])
    F=len(keys)
    times=np.zeros((M,F,F,4))
    times0=np.zeros_like(times)
    acts=np.zeros((M,F,4,24))
    store={}
    def add(k,v):
        store.setdefault(k,[]).append(v)
    # Construct the fields a second time from the names and global axes.
    g=np.zeros(F)
    t=np.zeros(F)
    varying=np.zeros(F,dtype=bool)
    speed=np.zeros((F,3))
    shift=np.zeros((F,3))
    for j,key in enumerate(keys):
        if key.startswith(("TR_","RR_")):
            idx="XYZ".index(key[-1])
            if key[0]=="T": shift[j,idx]=B*phi
            else: speed[j,idx]=phi
        else:
            if key.startswith("SUPER"): speed[j]=phi*np.array([1,-2,3])/math.sqrt(14)
            (g if key[-2]=="G" else t)[j]=phi*(.5 if key.startswith("HALF") else 2 if key.startswith("DOUBLE") else 1)
            varying[j]=key[-1]=="2"
    for i in range(M):
        ids=[2*i,2*i+2,2*i+3,2*i+1]
        assert ids==cfg["faces"][i]["nodes"]
        xyz=coords[ids]
        edge=xyz[1]-xyz[0]
        ell=math.hypot(*edge)
        tangent=edge/ell
        axial=(xyz[3]-xyz[0])/B
        normal=np.cross(tangent,axial)
        axes=np.asarray([tangent,axial,normal])
        add("axes",axes)
        local=(a[:,ids].reshape(F,8,3)@axes.T).reshape(F,4,6)
        deriv=(np.eye(24).reshape(24,8,3)@axes.T).reshape(24,4,6)
        nodeN=xyz[:2].copy()
        nodeN[:,2]=0
        nodeN=nodeN/R if cy else np.array([normal,normal])
        ends=np.cross(a[:,ids[:2],3:],nodeN)
        def evaluate(x,y):
            k=(i+x)/M
            alpha=k*5*math.pi/24
            if cy:
                N=np.array([math.cos(alpha),math.sin(alpha),0.])
                T=np.cross(Z,N)
                N1=T/R
                f=np.where(varying,math.sin(math.pi*k),1.)
                df=np.where(varying,math.pi/geo["span"]*math.cos(math.pi*k),0.)
                theta=speed+(g*f)[:,None]*N+(t*f)[:,None]*T
                dt=(g*df)[:,None]*N+(t*df)[:,None]*T+(g*f)[:,None]*N1-(t*f)[:,None]*N/R
            else:
                N,T,N1=normal,tangent,np.zeros(3)
                theta=(1-x)*a[:,ids[0],3:]+x*a[:,ids[1],3:]
                dt=(a[:,ids[1],3:]-a[:,ids[0],3:])/ell
            if cy and x in (0,1):
                assert np.max(abs(a[:,ids[int(x)],3:]-theta))<1e-16
                assert np.max(abs(a[:,ids[int(x)],:3]-np.cross(speed,xyz[int(x)])-shift))<1e-16
            change,prime,t1,t2,val=differential(np.cross(speed,T),np.cross(speed,Z),N,N1,T,theta,dt)
            return np.column_stack([change,prime,t1,t2,val,(1-x)*ends[:,0]+x*ends[:,1],(ends[:,1]-ends[:,0])/length])
        pts=np.stack([evaluate(x,y) for x,y in sites],axis=1)
        add("R0",pts)
        add("R1",np.stack([polynomial(local,x,y,ell) for x,y in sites],axis=1))
        for j,sub in enumerate((slice(12,15),slice(15,18),slice(18,20))):
            vals=pts[:,:8,sub]
            times0[i,:,:,j]=np.einsum("fpi,ij,gpj,p->fg",vals,laws[j],vals,weights)*B*length
        for x,wx in ((0,1),(.5,4),(1,1)):
            for y,wy in ((0,1),(.5,4),(1,1)):
                val=polynomial(local,x,y,ell)
                gradient=polynomial(deriv,x,y,ell)
                for j,sub in enumerate((slice(0,3),slice(3,6),slice(8,10),slice(10,11))):
                    z=val[:,sub]@laws[j]*(ell*B*wx*wy/36)
                    times[i,:,:,j]+=z@val[:,sub].T
                    acts[i,:,j]+=z@gradient[:,sub].T
    return {**{k:np.stack(v) for k,v in store.items()},"local_work":times,"work0":times0.sum(0),"actions":acts}
data={cfg["name"]+"_"+k:v for cfg in geo["configs"] for k,v in readings(cfg).items()}
np.savez_compressed(out/"INDEPENDENT.npz",**data)
summary=dict(R0="change[0:3],prime[3:6],theta_s cross N[6:9],theta cross N_s[9:12],membrane[12:15],bending[15:18],shear[18:20],R3[20:23],R3prime[23:26]",
             R1="membrane[0:3],bending[3:6],raw[6:8],tied[8:10],drill[10],p q r[11:14]",
             independent_sha256=hashlib.sha256((out/"INDEPENDENT.npz").read_bytes()).hexdigest())
(out/"SECOND.json").write_bytes((json.dumps(summary,indent=2)+"\n").encode())
print("Independent differential geometry and direct Simpson work completed for all five models")
