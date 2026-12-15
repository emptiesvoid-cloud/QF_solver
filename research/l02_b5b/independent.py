"""Second implementation. Tensor polynomials on [0,1]^2 and Simpson integration.
No calls to the element library or to the closed-form oracle.
"""
import math
import json
from pathlib import Path
import sys
import numpy as np
from threadpoolctl import threadpool_info

here=Path(__file__).resolve().parent
geom=json.loads((here/"GEOMETRIES.json").read_bytes())
supplied=json.loads((here/"PRESCRIBED_FIELDS.json").read_bytes())
assert all(t["num_threads"]==1 for t in threadpool_info())
alpha=.001
inch=.0254
young=3300*4.4482216152605/inch**2
poisson=.35
thickness=2*inch
hooke=np.array([[1.,poisson,0],[poisson,1.,0],[0,0,(1-poisson)/2]])*young/(1-poisson**2)
laws=[hooke*thickness,hooke*thickness**3/12,np.eye(2)*young*thickness*5/(12*(1+poisson)),
      np.array([[young*thickness/10000]])]
knots=[(0,1),(.5,4),(1,1)]
r=(1-math.sqrt(1/3))/2
sites=[(r,r),(1-r,r),(1-r,1-r),(r,1-r),(.5,0),(.5,1),(1,.5),(0,.5),(.5,.5),
       (0,0),(1,0),(1,1),(0,1)]
spans=[slice(3,6),slice(6,9),slice(11,13),slice(14,15)]

def prescribed(key,pos,ell,width):
    result=np.zeros((6,6))
    if key.startswith(("T_","R_")) or key=="SUPER":
        omega=alpha*np.array({"t":[1,0,0],"G":[0,0,1],"n":[0,-1,0]}[key[-1] if key!="SUPER" else "n"])
        if key.startswith("T_"):
            result[:,:3]=ell*omega
        else:
            result[:,3:]=omega
            result[:,:3]=-np.cross(pos,omega)
    if key in ("PLUS","MINUS","SUPER","DOUBLE","COMP"):
        result[2:4,4]-=alpha*{"MINUS":-1,"DOUBLE":2}.get(key,1)
    if key=="COMP":
        result[:,0]=-alpha*pos[:,2]
    if key=="FILTER":
        result[:,3]=2*alpha*pos[:,2]/width
    return result

def poly(vals,length,width,x,y):
    # Nodal polynomial c00 + c10*x + c01*y + c11*x*y.
    o=vals[0]
    dx=vals[1]-o
    dy=vals[3]-o
    cross=(vals[2]-vals[3])-dx
    def at(i,j):
        return o+i*dx+j*dy+i*j*cross
    along=(dx+y*cross)/length
    across=(dy+x*cross)/width
    p,q,r=at(x,y)[3:]
    spin=(along[1]-across[0])/2
    return np.array([p,q,r,along[0],across[1],across[0]+along[1],
        along[4],-across[3],across[4]-along[3],
        along[2]+q,across[2]-p,along[2]+at(.5,y)[4],across[2]-at(x,.5)[3],spin,r-spin])

def read_config(cfg):
    name=cfg["id"]
    pos=np.array(cfg["xyz_m"])
    ids=list(supplied["states"][name])
    bands=np.array([[0,2,3,1],[2,4,5,3]])
    ell=2*46*inch*math.sin(math.radians(150/64))
    width=4*inch
    h={"FLAT":0.,"FOLD-N1":-150/64,"FOLD-N2":-150/128}[name]
    slope=math.radians(h)
    expected=np.array([[i*ell*math.cos(slope),abs(i)*ell*math.sin(slope),z]
                       for i in (-1,0,1) for z in (-width/2,width/2)])
    assert np.max(abs(expected-pos))<1e-13
    dofs=np.stack([prescribed(k,pos,ell,width) for k in ids])
    assert np.max(abs(dofs-np.array([supplied["states"][name][k]["U_theta"] for k in ids])))<1e-16
    A=np.zeros((len(ids),len(ids),4))
    K=np.zeros((4,36,36))
    forces=np.zeros((len(ids),2,4,4,6))
    localK=np.zeros((2,4,24,24))
    frames=[]
    values=[]
    director=[]
    for b,nodes in enumerate(bands):
        coords=pos[nodes]
        dx,dy=coords[1]-coords[0],coords[3]-coords[0]
        a,B=math.hypot(*dx),math.hypot(*dy)
        axes=np.array([dx/a,dy/B,np.cross(dx,dy)/(a*B)])
        frames.append(axes)
        director.append(np.cross(dofs[:,2,3:],axes[2]))
        local=(dofs[:,nodes].reshape(len(ids),8,3)@axes.T).reshape(len(ids),4,6).transpose(1,2,0)
        values.append(np.stack([poly(local,a,B,i,j).T for i,j in sites],axis=1))
        # Differentiate the polynomial analytically by its 24 coordinates.
        grad=(np.eye(24).reshape(24,8,3)@axes.T).reshape(24,4,6).transpose(1,2,0)
        for i,wi in knots:
            for j,wj in knots:
                op=poly(grad,a,B,i,j)
                resp=poly(local,a,B,i,j)
                for k,sub in enumerate(spans):
                    weighted=laws[k]*(wi*wj*a*B/36)
                    A[:,:,k]+=resp[sub].T@weighted@resp[sub]
                    localK[b,k]+=op[sub].T@weighted@op[sub]
                    forces[:,b,k]+=(resp[sub].T@weighted@op[sub]).reshape(len(ids),4,6)
        indices=(6*nodes[:,None]+np.arange(6)).ravel()
        for k in range(4):
            K[k][np.ix_(indices,indices)]+=localK[b,k]
    values=np.stack(values,axis=1)
    return dict(values=values,local_K=localK,K=K,W=A,E=np.array([A[i,i]/2 for i in range(len(ids))]),
                frames=frames,facet_director=np.stack(director,axis=1),actions=forces,
                jump=values[:,1,7,12]-values[:,0,6,12])

all_data=[read_config(c) for c in geom["configs"]]
np.savez_compressed(Path(sys.argv[2])/"INDEPENDENT.npz",
                  **{k:np.stack([r[k] for r in all_data]) for k in all_data[0]})
print("Three two-facet geometries independently read. No product import.")
