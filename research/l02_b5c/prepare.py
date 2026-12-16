"""Provenance and prescriptions only. No import of the historical operator."""
from pathlib import Path
import math, json, zipfile, hashlib, csv, io, sys
import numpy as np
from threadpoolctl import threadpool_info
assert all(t["num_threads"]==1 for t in threadpool_info())
root,out=map(Path,sys.argv[1:])
src=root/'inputs'
owner=Path("E:/QF-L02-B5b-20261215/L02-B5b-Owner.zip")
def sha(b):
    return hashlib.sha256(b).hexdigest()
def blob(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def save(name,v):
    (out/name).write_bytes((json.dumps(v,indent=2,allow_nan=False,default=lambda a:a.tolist())+"\n").encode())
def tree(k):
    return {r.split("\t")[1]:r.split("\t")[0].split()[2] for r in (src/(k+".tree")).read_text(encoding="utf-8-sig").splitlines()}
def audit(x,h):
    assert sha(x)==h
    with zipfile.ZipFile(io.BytesIO(x)) as z:
        idx=json.loads(z.read("INDEX.json"))
        assert set(z.namelist())==set(idx)|{"INDEX.json"} and len(z.namelist())==len(idx)+1
        for k,d in idx.items():
            with z.open(k) as s: assert hashlib.file_digest(s,"sha256").hexdigest()==d,k
        return idx
ids={"target":"5899bb07e6aaca1cc465dd7605652f4b718ad7e0",
     "b5":"bee544960da6120c5d5ff09725b0224d2820f641","b5a":"54d844d3654759026ace03508d5db586992af06e",
     "b5b":"159908493bbc03ebc40afe1fb7a2c1caeddc839a","build":"0bf5612c2a99108897b9654d5383bd568d784457"}
archives={"b5":"7393733714c97be0c6ee9a5cccc3e041643b42e3218895bf3dbddc8445317dc6",
    "b5a":"c4511de906480e5e6e42078928725307cbe041d8dff379d2000dba359682c1c7",
    "b5b":"14044479dd55eb2e14c26518f2ee58f0353a88ad5259924b89d8b8726bca4792"}
oh="e953cd8921105fb550c4311d0c6df02cd5e974cd3cadc8dbbe70804046634b48"
oi=audit(owner.read_bytes(),oh)
proof={"git":ids,"B5b_owner":{"sha256":oh,"verified":len(oi)},"archive":{}}
for k,h in archives.items():
    t=tree(k)
    with zipfile.ZipFile(src/(k+".zip")) as z:
        assert set(t)=={f for f in z.namelist() if not f.endswith("/")}
        manifest=z.read("SHA256SUMS")
        checks={line.split("  ",1)[1]:line.split("  ",1)[0] for line in manifest.decode().splitlines()}
        assert set(t)==set(checks)|{"SHA256SUMS"}
        for path,git in t.items():
            b=z.read(path)
            assert blob(b)==git
            if path in checks: assert sha(b)==checks[path]
            prefix="research/l02_b5b/" if k=="b5b" else "inputs/"+k.replace('b','B')+"/"
            assert sha(b)==oi[prefix+path]
        pack=z.read(next(p for p in t if p.endswith("public.zip")))
        idx=audit(pack,h)
        proof['archive'][k]=dict(git_blobs=len(t),manifest=sha(manifest),verified_files=len(checks),
            verified_zip_entries=len(idx),sha256=h,report=checks["REPORT.md"])
        if k=="b5":
            b5=json.loads(z.read("B5-N1/model.json"))
            ref=json.loads(z.read("contract.json"))
            (src/"requirements-windows.txt").write_bytes(z.read("requirements-windows.txt"))
            proof["B5_model_sha256"]=checks["B5-N1/model.json"]
        if k=="b5a":
            fail=[r for r in csv.DictReader(io.StringIO(z.read("ENERGY_CLOSURE.csv").decode())) if r["mixed_test"]=="FAIL"]
            assert len(fail)==1 and fail[0]["case"]=="B5-N2" and fail[0]["block"]=="membrane"
            proof["B5a_raw_FAIL"]=fail[0]
        if k=="b5b":
            with zipfile.ZipFile(io.BytesIO(pack)) as pub:
                fn=next(p for p in idx if p.endswith(".whl"))
                wheel=pub.read(fn)
                assert idx[fn]==sha(wheel)==ref["wheel_sha256"]=="ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39"
                assert ref["baseline"]==ids["build"]
                wt=tree("wheel")
                with zipfile.ZipFile(io.BytesIO(wheel)) as wh:
                    found=[p for p in wh.namelist() if p.startswith(("qf_solver/","solveur/"))]
                    assert len(found)==len(wt)==570
                    for p in found: assert blob(wh.read(p))==wt["src/"+p]
                (src/Path(fn).name).write_bytes(wheel)
                proof["wheel"]=dict(name=Path(fn).name,sha256=sha(wheel),git_blobs=len(wt))
            b5b=json.loads(z.read("GEOMETRIES.json"))
            c3=json.loads(z.read("PRESCRIBED_FIELDS.json"))
            proof["B5b_PLUS"]=list(csv.DictReader(io.StringIO(z.read("ANGLE_SCALING.csv").decode())))[:2]
            proof["B5b_derivation"]=checks["DERIVATION.md"]
# Polar angles on all consecutive large-arc stations, retaining B5 sense separately.
inch=.0254
R=46*inch
B=4*inch
a=math.radians(150/32)
A=8*a
L=R*A
phi=.001
m=b5["materials"]["shell"]
assert m==b5b["material"] and m["nu"]==.35 and m["t"]==2*inch and abs(m["E"]-3300*4.4482216152605/inch**2)<1e-7
vertices=np.asarray(b5["nodes"])
cent=np.array([30*math.sqrt(3),-16])*inch
arc=vertices[24::6,:2]-cent
assert len(arc)==33 and b5["elements"][20]["nodes"]==[24,30,31,25]
dr=np.max(abs(np.sqrt((arc*arc).sum(1))-R))
da=np.max(abs(np.diff(np.unwrap(np.arctan2(arc[:,1],arc[:,0])))+a))
assert dr<1e-13 and da<1e-13 and abs(vertices[25,2]-vertices[24,2]-B)<1e-14
assert abs(b5b["ell_m"]-2*R*math.sin(a/2))<1e-14 and B==b5b["B_m"]
proof["extraction"]=dict(source_element=20,source_width_m=B,stations=len(arc),signed_turn=-a,
       radius_m=R,opening_rad=A,max_radius_error_m=dr,max_signed_turn_error_rad=da)
save("PROVENANCE.json",proof)
axes=np.eye(3)
G=axes[2]
def basis(q):
    N=np.array([math.cos(q),math.sin(q),0.])
    return np.array([[-N[1],N[0],0.],G,N])
configs=[]
profiles={}
spec={}
for field in ("G1","G2","T1","T2"):
    spec[field]=[field,1.,[0.]*3,[0.]*3]
for k in range(3):
    spec["TR_"+"XYZ"[k]]=["Z",0.,[0.]*3,(axes[k]*B*phi).tolist()]
    spec["RR_"+"XYZ"[k]]=["Z",0.,(axes[k]*phi).tolist(),[0.]*3]
omega=phi*np.array([1.,-2.,3.])/math.sqrt(14)
for k in ("G2","T2"):
    spec["SUPER_"+k]=[k,1.,omega.tolist(),[0.]*3]
for k in ("G1","T2"):
    for tag,scale in (("HALF",.5),("DOUBLE",2.)):
        spec[tag+"_"+k]=[k,scale,[0.]*3,[0.]*3]
assert len(spec)==16
for name,M in (("N1",8),("N2",16),("N3",32),("FLAT",2),("FOLD",2)):
    cyl=name.startswith("N")
    span=L if cyl else 2*b5b["ell_m"]
    q0=0 if cyl else -math.pi/2
    step=A/M if cyl else (-a if name=="FOLD" else 0.)
    q=np.array([q0+(i if cyl else i-1)*step for i in range(M+1)])
    rb=np.array([basis(x) for x in q])
    rb[np.abs(rb)<1e-16]=0
    if cyl:
        nodes=np.array([R*r[2]+G*z for r in rb for z in (-B/2,B/2)])
    else:
        control=b5b["configs"][0 if name=="FLAT" else 1]
        nodes=np.asarray(control["xyz_m"])
    faces=[]
    length=2*R*math.sin(step/2) if cyl else b5b["ell_m"]
    for i in range(M):
        ids4=[2*i,2*i+2,2*i+3,2*i+1]
        x=nodes[ids4]
        r=basis((q[i]+q[i+1])/2)
        assert np.max(abs(r@r.T-np.eye(3)))<1e-14 and np.max(abs(np.cross(*r[:2])-r[2]))<1e-14
        assert np.max(abs((x-x[0])@r.T-np.array([[0,0,0],[length,0,0],[length,B,0],[0,B,0]])))<1e-13
        assert length*B/4>0 and (i==0 or faces[-1]["nodes"][1:3]==[ids4[0],ids4[3]])
        faces.append(dict(nodes=ids4,axes=r,det=length*B/4))
    cfg=dict(name=name,M=M,span=span,ell=length,ratio=M*length/span,area=length*B*M,
             analytical_area=span*B,step=step,q=q,station_frames=rb,nodes=nodes,faces=faces)
    configs.append(cfg)
    profiles[name]={}
    for key,(family,amp,w,v) in spec.items():
        rows=[]
        for j,x in enumerate(nodes):
            i=j//2
            f=(0. if i in (0,M) else math.sin(math.pi*i/M)) if family.endswith("2") else 1.
            theta=np.array(w)+amp*phi*f*rb[i,2 if family.startswith("G") else 0]
            rows.append(np.r_[np.cross(w,x)+v,theta])
        profiles[name][key]=np.array(rows)
    if not cyl:
        assert np.array_equal(profiles[name]["G2"],c3["states"][control["id"]]["PLUS"]["U_theta"])
    print(name,M,length,span,cfg["area"])
for j in range(2):
    assert np.array_equal(configs[j]["nodes"],configs[j+1]["nodes"].reshape(-1,2,3)[::2].reshape(-1,3))
save("GEOMETRY.json",dict(R=R,B=B,opening=A,span=L,material=m,configs=configs))
save("FIELDS.json",dict(phi=phi,spec=spec,axes="XYZ global translations and rotations",states=profiles))
