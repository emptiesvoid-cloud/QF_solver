"""Closed, signed scalar oracle. No NumPy, QF or measured response."""
from pathlib import Path
import math
import json
import sys

here=Path(__file__).resolve().parent
geom=json.loads((here/"GEOMETRIES.json").read_bytes())
fields=json.loads((here/"PRESCRIBED_FIELDS.json").read_bytes())
a=geom["ell_m"]
B=geom["B_m"]
A=a*B
phi=fields["phi_rad"]
E=3300*.45359237*9.80665/.0254**2
nu=.35
e=.0508
G=E/(2*(1+nu))
dm=G*e
db=G*e**3/12
db2=E*e**3/(12*(1-nu**2))
ds=5*G*e/6
kd=1.e-4*E*e
P=A*phi**2
g=1/math.sqrt(3)
points={"g1":(-g,-g),"g2":(g,-g),"g3":(g,g),"g4":(-g,g),
        "A":(0,-1),"C":(0,1),"B":(1,0),"D":(-1,0),"O":(0,0),
        "v0":(-1,-1),"v1":(1,-1),"v2":(1,1),"v3":(-1,1)}
cols=["p","q","r","ex","ey","gxy","kx","ky","kxy","raw_x","raw_y","tied_x","tied_y","spin","d"]

def exact(h,side,data,xi,eta):
    C,D,F=(data[k] for k in ("C","D","F"))
    X,Y,Z=data["omega"]
    sf=side*math.sin(h)
    c=math.cos(h)
    lam=(1-side*xi)/2
    normal=X*sf-Y*c
    p=X*c+Y*sf+phi*(-C*lam*sf+F*eta*c)
    r=normal+phi*(C*lam*c+F*eta*sf)
    gy=phi*(C*lam-D)*sf
    return [p,Z,r,0,0,-D*phi*c,0,-2*F*phi*c/B,-C*phi*math.sin(h)/a,
            0,gy-F*phi*eta*c,0,gy,normal+D*phi*c/2,phi*((C*lam-D/2)*c+F*eta*sf)]

def work(h,u,v):
    c2=math.cos(h)**2
    s2=math.sin(h)**2
    cc=u["C"]*v["C"]
    dd=u["D"]*v["D"]
    ff=u["F"]*v["F"]
    cd=(u["C"]*v["D"]+v["C"]*u["D"])/2
    return [2*P*dm*dd*c2,2*P*(db*cc*s2/a**2+4*db2*ff*c2/B**2),
            2*P*ds*s2*(cc/3-cd+dd),
            2*P*kd*(c2*(cc/3-cd/2+dd/4)+s2*ff/3)]

out=dict(points=points,columns=cols,blocks=["membrane","bending","shear","drilling"],
         constants=dict(ell=a,B=B,A=A,E=E,e=e,nu=nu,phi=phi,Dm33=dm,Db33=db,Db22=db2,Ds=ds,kd=kd),
         scales_J=[P*dm,P*db/a**2,P*ds,P*kd],geometries={})
for conf in geom["configs"]:
    key=conf["id"]
    h=conf["h_rad"]
    data=fields["states"][key]
    out["geometries"][key]=dict(
        prescribed=list(data),
        values=[[[exact(h,k,r,x,y) for x,y in points.values()] for k in (-1,1)] for r in data.values()],
        work_J=[[work(h,u,v) for v in data.values()] for u in data.values()],
        energy_J=[[w/2 for w in work(h,u,u)] for u in data.values()],
        trace=[[0.,(u["C"]-u["D"])*phi,2*math.sin(h)*(u["C"]-u["D"])*phi] for u in data.values()],
        director=[[0,0,k*math.sin(h)*phi] for k in (-1,1)])
    print(key,"predicted jump, twist, four energies",2*phi*math.sin(h),-phi*math.sin(h)/a,
          out["geometries"][key]["energy_J"][list(data).index("PLUS")])
(Path(sys.argv[2])/"ORACLE.json").write_text(json.dumps(out,indent=1,allow_nan=False)+"\n",
                                             encoding="utf-8",newline="\n")
