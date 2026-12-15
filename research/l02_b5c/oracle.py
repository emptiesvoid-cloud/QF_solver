"""Analytic predictions, independent of the product and of its element sampling."""
from pathlib import Path
import math, json, hashlib, sys
import numpy as np
from threadpoolctl import threadpool_info
assert all(x["num_threads"]==1 for x in threadpool_info())
home=Path(__file__).resolve().parent
out=Path(sys.argv[2])
geo=json.loads((home/"GEOMETRY.json").read_bytes())
fields=json.loads((home/"FIELDS.json").read_bytes())
phi=fields["phi"]
spec=fields["spec"]
R,B,L=(geo[k] for k in ("R","B","span"))
E=3300*.45359237*9.80665/.0254**2
Gm=E/2.7
e=.0508
db=Gm*e**3/12
ds=Gm*e*5/6
kd=1e-4*E*e
mod=np.array([Gm*e,db,ds,kd])
tags=list(spec)
F=len(spec)
gw=[.1012285362903763,.2223810344533745,.3137066458778873,.3626837833783620]
gx=[-.9602898564975363,-.7966664774136267,-.5255324099163290,-.1834346424956498]
q=1/math.sqrt(3)
points=[(i,0.) for i in gx+[-x for x in gx[::-1]]]+[(-1,0),(1,0),(0,-1),(0,1),(-q,-q),(q,-q),(q,q),(-q,q)]
weights=np.array(gw+gw[::-1])/2
lam=np.array([(1+x)/2 for x,y in points])
w=np.array([v[2] for v in spec.values()])
area0=B*L
laws={}
limits={}
for name,m1,m2,m3 in (("G1",1.,0.,1.),("G2",.5,0.,.5),("T1",0.,1.,0.),("T2",.5*(math.pi*R/L)**2,.5,0.)):
    limits[name]=[0.,area0*phi**2*db*m1/(2*R**2),area0*phi**2*ds*m2/2,area0*phi**2*kd*m3/2]
data={}
for cfg in geo["configs"]:
    name=cfg["name"]
    cyl=name.startswith("N")
    M=cfg["M"]
    ell=cfg["ell"]
    h=cfg["step"]/2
    S,C=math.sin(h),math.cos(h)
    area=B*ell
    x=np.arange(M+1)/M
    f=np.sin(math.pi*x)
    f[0]=f[-1]=0.
    g=np.zeros((M+1,F))
    b=g.copy()
    coefficients=np.zeros((F,2))
    for j,(kind,amp,_,_) in enumerate(spec.values()):
        if kind=="Z": continue
        shape=f if kind[1]=="2" else np.ones_like(f)
        (g if kind[0]=="G" else b)[:,j]=phi*amp*shape
        if kind[0]=="T": coefficients[j,int(kind[1])-1]=phi*amp
    p=np.stack([-S*g[:-1]+C*b[:-1],S*g[1:]+C*b[1:]],axis=2)
    d=np.stack([C*g[:-1]+S*b[:-1],C*g[1:]-S*b[1:]],axis=2)
    chi=(p[:,:,0]-p[:,:,1])/ell
    interp=lambda a: a[:,:,0,None]*(1-lam)+a[:,:,1,None]*lam
    pp=interp(p)
    dd=interp(d)
    def moment(v):
        return v@np.array([[2.,1.],[1.,2.]])@v.transpose(0,2,1)/6
    ww=np.stack([np.zeros((M,F,F)),db*chi[:,:,None]*chi[:,None,:],ds*moment(p),kd*moment(d)],axis=-1)*area
    total=ww.sum(axis=0)
    # The two parity classes have identically zero integrated mutual work.
    for j,va in enumerate(spec.values()):
        for k,vb in enumerate(spec.values()):
            if va[0][0]!=vb[0][0]: total[j,k]=0.
    total0=total.copy()
    total0[:,:,3]=0.
    if cyl:
        total0[:,:,1]=area0*db*(math.pi/L)**2/2*np.outer(coefficients[:,1],coefficients[:,1])
        total0[:,:,2]=area0*ds*coefficients@np.array([[1.,2/math.pi],[2/math.pi,.5]])@coefficients.T
    i=np.arange(M)[:,None]
    u=(i+lam)/M
    beta=coefficients[:,0][None,:,None]+np.sin(math.pi*u)[:,None,:]*coefficients[:,1][None,:,None]
    betas=math.pi/L*np.cos(math.pi*u)[:,None,:]*coefficients[:,1][None,:,None]
    if not cyl:
        beta=pp.copy()
        betas=np.broadcast_to(-chi[:,:,None],pp.shape).copy()
    angle=u*geo["opening"] if cyl else np.broadcast_to(np.array([(cfg["q"][i]+cfg["q"][i+1])/2 for i in range(M)])[:,None],u.shape)
    nf=np.array([f["axes"][2] for f in cfg["faces"]])
    normal=np.stack([np.cos(angle),np.sin(angle),0.*angle],axis=-1)
    tangent=np.stack([-np.sin(angle),np.cos(angle),0.*angle],axis=-1)
    def rigid_normal(n):
        X,Y,Z=(w[:,i][None,:,None] for i in range(3))
        return np.stack([-Z*n[:,None,:,1],Z*n[:,None,:,0],X*n[:,None,:,1]-Y*n[:,None,:,0]],axis=-1)
    G=np.array([0.,0.,1.])
    continuous=rigid_normal(normal)-beta[...,None]*G
    contprime=(rigid_normal(tangent)/R if cyl else 0.)-betas[...,None]*G
    discrete=rigid_normal(nf[:,None,:])-pp[...,None]*G
    slope=np.broadcast_to(chi[:,:,None,None]*G,discrete.shape)
    values=np.stack([pp,dd,-pp,np.broadcast_to(chi[:,:,None],pp.shape),-beta,-betas],axis=3)
    if cyl:
        cm=math.cos(math.pi/M)
        z=phi**2
        sq={"G1":[1/R**2,S*S/3,C*C],"G2":[(1+cm)/(4*R**2),S*S*(2-cm)/6,C*C*(2+cm)/6],
            "T1":[0.,C*C,S*S/3],"T2":[C*C*(1-cm)/ell**2,C*C*(2+cm)/6,S*S*(2-cm)/6]}
        laws[name]={}
        for tag,(k2,sy2,d2) in sq.items():
            laws[name][tag]=dict(rms_chi=phi*math.sqrt(k2),rms_shear=phi*math.sqrt(sy2),rms_drill=phi*math.sqrt(d2),
               energy_J=[0.,M*area*z*db*k2/2,M*area*z*ds*sy2/2,M*area*z*kd*d2/2],
               jump_peak=2*phi*S if tag.startswith("G") else 0.,
               signed_mean_chi=(-phi/R if tag=="G1" else (-phi/math.tan(math.pi/2/M)/(M*R) if tag=="G2" else 0.)))
    for k,v in dict(values=values,continuous=continuous,contprime=contprime,discrete=discrete,slope=slope,
                    local_work=ww,work=total,work0=total0,jump=2*S*g[1:-1],p=p,d=d).items():
        data[name+"_"+k]=v
np.savez_compressed(out/"ANALYTIC.npz",**data)
summary=dict(fields=tags,blocks=["membrane","bending","shear","drilling"],parameters=dict(E=E,G=Gm,e=e,moduli=mod.tolist()),
             points=points,weights=weights.tolist(),values=["p_nonrigid","d","gamma_G","chi","R0_gamma_G","R0_chi"],
             laws=laws,limits_J=limits,analytic_sha256=hashlib.sha256((out/"ANALYTIC.npz").read_bytes()).hexdigest())
(out/"ORACLE.json").write_bytes((json.dumps(summary,indent=2,allow_nan=False)+"\n").encode())
print("Analytic predictions",limits,"J")
