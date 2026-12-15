"""Read the pinned archives and construct only the three prescribed geometries."""
from pathlib import Path
import math
import csv
import json
import hashlib
import sys
import zipfile
import numpy as np
from threadpoolctl import threadpool_info

root,out=map(Path,sys.argv[1:3])
source=root/"inputs"
old=source/"B5a"
b5=source/"B5"
owner=Path("E:/QF-L02-B5a-20261215/L02-B5a-Owner.zip")
def get(p):
    return json.loads(p.read_bytes())
def put(name,x):
    (out/name).write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False,
                          default=lambda a:a.tolist())+"\n",encoding="utf-8",newline="\n")
def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()
def blob(x):
    return hashlib.sha1(b"blob "+str(len(x)).encode()+b"\0"+x).hexdigest()
def table(name):
    with (old/(name+".csv")).open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f))

assert all(t["num_threads"]==1 for t in threadpool_info())
def archive(p,h):
    assert sha(p)==h
    with zipfile.ZipFile(p) as z:
        idx=json.loads(z.read("INDEX.json"))
        assert set(z.namelist())==set(idx)|{"INDEX.json"} and len(idx)+1==len(z.namelist())
        for n,d in idx.items():
            with z.open(n) as stream:
                assert hashlib.file_digest(stream,"sha256").hexdigest()==d,n
    return dict(sha256=h,verified_members=len(idx))

proof=dict(target_at_start="82933d3906d670647dacb82406e70c2cf8af81a6",
           B5="bee544960da6120c5d5ff09725b0224d2820f641",
           B5a="54d844d3654759026ace03508d5db586992af06e",
           build="0bf5612c2a99108897b9654d5383bd568d784457")
proof["archives"]={
    "B5":archive(b5/"L02-B5-public.zip","7393733714c97be0c6ee9a5cccc3e041643b42e3218895bf3dbddc8445317dc6"),
    "B5a":archive(old/"L02-B5a-public.zip","c4511de906480e5e6e42078928725307cbe041d8dff379d2000dba359682c1c7"),
    "B5a_Owner":archive(owner,"037fdd94410bd9430241377f74ef5194b5175df6ef92c19fae7838bfbfdc25fe")}
with zipfile.ZipFile(owner) as z:
    index=json.loads(z.read("INDEX.json"))
    for d,tag,prefix in [(b5,"B5","B5/"),(old,"B5a","research/l02_b5a/")]:
        tree=get(source/(tag+"-blobs.json"))
        for n,v in tree.items():
            assert blob((d/n).read_bytes())==v and sha(d/n)==index[prefix+n],n
        manifest=(d/"SHA256SUMS").read_text().splitlines()
        for line in manifest:
            h,n=line.split("  ",1)
            assert sha(d/n)==h
        proof[tag+"_counts"]={"git":len(tree),"manifest":len(manifest),"manifest_sha256":sha(d/"SHA256SUMS")}
wheel=next(source.glob("*.whl"))
assert sha(wheel)=="ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39"
with zipfile.ZipFile(wheel) as z:
    tree=get(source/"product-blobs.json")
    members=[key for key in z.namelist() if key.startswith(("qf_solver/","solveur/"))]
    for key in members:
        x=z.read(key)
        assert tree["src/"+key]==blob(x) and (Path(sys.prefix)/"Lib/site-packages"/key).read_bytes()==x
    assert len(members)==len(tree)==570
    proof["wheel"]=dict(sha256=sha(wheel),files=len(members),mitc4={k:v for k,v in tree.items() if "/shell/mitc4/" in k})
proof["B5a_read"]={}
for name in ("REPORT","DERIVATION","PROTOCOL","GEOMETRY_FRAMES","LIMITATIONS","METHODS","COMPLIANCE_SENSITIVITY"):
    f=old/(name+".md")
    proof["B5a_read"][f.name]=dict(sha256=sha(f),characters=len(f.read_text(encoding="utf-8")))
for name in ("EDGE_TRANSFER","STRIP_TRANSFER","REGION_TRANSFER","KINEMATIC_DIAGNOSTICS","ENERGY_CLOSURE"):
    proof["B5a_read"][name+".csv"]=dict(sha256=sha(old/(name+".csv")),rows=len(table(name)))
baseline=get(old/"HYPOTHESES.json")
proof["B5a_read"]["HYPOTHESES.json"]=dict(sha256=sha(old/"HYPOTHESES.json"),H2=baseline["H2"])
proof["prior_FAIL"]=[r for r in table("ENERGY_CLOSURE") if r["mixed_test"]=="FAIL"]
assert len(proof["prior_FAIL"])==1 and proof["prior_FAIL"][0]["block"]=="membrane"
proof["history"]=[]
for m in (1,2):
    k=f"B5-N{m}"
    w=5*m
    path=b5/k/"model.json"
    model=get(path)
    xyz=np.array(model["nodes"]).reshape(36*m+1,w+1,3)
    r=xyz[4*m:,0,:2]-np.array([30*math.sqrt(3),-16])*.0254
    turns=np.diff(np.unwrap(np.arctan2(r[:,1],r[:,0])))
    chords=np.diff(xyz[4*m:,0,:2],axis=0)
    folds=np.diff(np.unwrap(np.arctan2(chords[:,1],chords[:,0])))
    h=-5*math.pi/(384*m)
    old_h=np.radians([float(z["half_angle_deg"]) for z in table("STRIP_TRANSFER")
                      if z["case"]==k and int(z["i"])>=4*m])
    assert np.max(abs(turns-2*h))<1e-13 and np.max(abs(folds-2*h))<1e-13
    assert np.max(abs(old_h-h))<1e-13
    assert np.max(abs(np.linalg.norm(r,axis=1)-46*.0254))<1e-13
    num=4*m*w
    ref=model["elements"][num]
    p=np.asarray(model["nodes"])[ref["nodes"]]
    chord=math.dist(p[1],p[0])
    width=math.dist(p[3],p[0])
    if m==1:
        ell,B=chord,width
        material=model["materials"]["shell"]
    assert material==model["materials"]["shell"]
    edges=[z for z in table("EDGE_TRANSFER") if z["case"]==k and z["common"]=="1" and int(z["i"])!=4*m]
    assert len(edges)==34
    b,g=[np.array([float(z[key]) for z in edges]) for key in ("b_rms","gy_jump_rms")]
    h_local=old_h[0]
    predicted=2*np.abs(np.sin(np.where(np.array([int(z["i"]) for z in edges])<4*m,math.pi/(24*m),h_local)))*b
    assert np.max(abs(predicted-g))<1e-12
    proof["history"].append(dict(id=k,model_sha256=sha(path),element=num,nodes=ref["nodes"],xyz_m=p,
        chord_m=chord,width_m=width,h_signed_rad=h,h_signed_deg=np.degrees(h),
        max_fold_error_rad=np.max(abs(folds-2*h)),max_radius_turn_error_rad=np.max(abs(turns-2*h)),
        B5a_34_regular_b_rms=np.sqrt(np.mean(b*b)),B5a_34_regular_jump_rms=np.sqrt(np.mean(g*g)),
        B5a_edge_law_abs=np.max(abs(predicted-g)),B5a_h_error_rad=np.max(abs(old_h-h))))
put("PROVENANCE.json",proof)
print(proof["archives"])
t=np.array([1.,0.,0.])
G=np.array([0.,0.,1.])
n=np.cross(t,G)
conn=[[0,2,3,1],[2,4,5,3]]
amp=1e-3
configs=[]
fields={}
for name,h in zip(["FLAT","FOLD-N1","FOLD-N2"],[0.,*[item["h_signed_rad"] for item in proof["history"]]]):
    triads=[]
    for delta in [-h,h]:
        a=math.cos(delta)*t-math.sin(delta)*n
        triads.append(np.array([a,G,np.cross(a,G)]))
    x=np.array([c+y*G for c in (-ell*triads[0][0],np.zeros(3),ell*triads[1][0]) for y in [-B/2,B/2]])
    assert len(set(map(tuple,x)))==6 and set(conn[0]).intersection(conn[1])=={2,3}
    checks=[]
    for face,R,delta in zip(conn,triads,[-h,h]):
        p=x[face]
        v=p[1]-p[0]
        u=p[3]-p[0]
        assert np.max(abs(p[2]-p[0]-v-u))<1e-14
        assert np.max(abs(R@R.T-np.eye(3)))<1e-14 and np.linalg.det(R)>0
        assert np.max(abs(v-ell*R[0]))<1e-14 and np.max(abs(u-B*G))<1e-14
        normal=np.cross(v,u)
        area=np.linalg.norm(normal)
        jac=normal@R[2]/4
        err=np.max(abs((p-p[0])@R[2]))
        measured=math.atan2(v[1],v[0])
        assert abs(area/(ell*B)-1)<1e-13 and jac>1e-14 and abs(measured-delta)<1e-14 and err<1e-13
        checks.append(dict(delta_rad=measured,area_m2=area,detJ_constant_m2=jac,warp_m=err,frame=R))
    configs.append(dict(id=name,h_rad=h,signed_turn_rad=2*h,unsigned_angle_rad=2*abs(h),xyz_m=x,
                        connectivity=conn,faces=checks))
    data={}
    def add(key,translation=0*t,omega=0*t,C=0.,D=0.,F=0.):
        val=np.zeros((6,6))
        val[:,:3]=np.cross(omega,x)+translation-D*amp*x[:,2,None]*t
        val[:,3:]=omega+F*amp*(2*x[:,2,None]/B)*t
        val[2:4,3:]+=C*amp*n
        data[key]=dict(U_theta=val,C=C,D=D,F=F,omega=omega,translation=translation)
    add("ZERO")
    for j,d in zip(("t","G","n"),[t,G,n]):
        add("T_"+j,translation=amp*ell*d)
        add("R_"+j,omega=amp*d)
    add("PLUS",C=1)
    add("MINUS",C=-1)
    add("SUPER",C=1,omega=amp*n)
    add("DOUBLE",C=2)
    add("COMP",C=1,D=1)
    add("FILTER",F=1)
    fields[name]=data
    print(name,math.degrees(h),ell,B,checks[0]["detJ_constant_m2"],len(data))
put("GEOMETRIES.json",dict(ell_m=ell,B_m=B,material=material,common_frame=[t,G,n],origin=[0,0,0],
                         shared_nodes=[2,3],configs=configs,loads=[]))
put("PRESCRIBED_FIELDS.json",dict(phi_rad=amp,units="m, rad. Columns UX UY UZ RX RY RZ. Global axes.",
    families={"C1":["ZERO"],"C2":["T_t","R_t","T_G","R_G","T_n","R_n"],
              "C3":["PLUS","MINUS","SUPER"],"C4":["DOUBLE"],"C5":["COMP"],"C6":["FILTER"]},states=fields))
