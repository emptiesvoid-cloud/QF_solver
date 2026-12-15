"""Frozen comparisons, including every zero, every virtual pair and the signs."""
from pathlib import Path
import math
import csv
import json
import sys
import numpy as np
from threadpoolctl import threadpool_info

here=Path(__file__).resolve().parent
out=Path(sys.argv[2])
read=lambda x:json.loads(x.read_bytes())
def put(name,obj):
    (out/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False,
                          default=lambda x:x.tolist())+"\n",encoding="utf-8",newline="\n")
def table(name,records):
    with (out/(name+".csv")).open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=records[0].keys(),lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)

assert all(t["num_threads"]==1 for t in threadpool_info())
GEO=read(here/"GEOMETRIES.json")
F=read(here/"PRESCRIBED_FIELDS.json")
prior=read(here/"PROVENANCE.json")
O=read(out/"ORACLE.json")
native=dict(np.load(out/"NATIVE.npz"))
second=dict(np.load(out/"INDEPENDENT.npz"))
phi=F["phi_rad"]
ell=GEO["ell_m"]
B=GEO["B_m"]
A=B*ell
blocks=O["blocks"]
sc=np.array(O["scales_J"])
units=np.tile([ell]*3+[1.]*3,6)
point_names=list(O["points"])
tol=1e-8
domains=["rigid","projection","raw","mitc","jump","twist","drill",
         "membrane","bending","shear","drilling","work","oracle"]
summary={}
assessments=[]
energies=[]
work=[]
balance=[]
projection=[]
shear=[]
twist=[]
drill=[]
jumps=[]
directors=[]
scaling=[]
nodes=[]
control=[]
cross=[]
frame_checks=[]
def norm(x):
    return float(np.max(np.abs(x)))
def assess(domain,key,observed,expected,absolute,detail):
    ref=norm(expected)
    diff=norm(np.asarray(observed)-expected)
    error=diff/(ref if ref else absolute)
    ok=error<=tol
    if not math.isfinite(error):
        raise ValueError((key,detail))
    rec=summary[name][domain]
    rec["checks"]+=1
    rec["failed"]+=int(not ok)
    if error>rec["max_scaled"]:
        rec.update(max_scaled=error,worst_key=key,worst_case=detail)
    assessments.append(dict(geometry=name,domain=domain,key=key,location=detail,
            expected_norm=ref,raw_gap=diff,denominator=ref if ref else absolute,scaled=error,
            normalizer="relative" if ref else "zero_scale",verdict="PASS" if ok else "FAIL"))
    return error
def dims(prefix,x):
    return {f"{prefix}_{s}":v for s,v in zip(("X","Y","Z"),x)}
def check_geometry():
    for side,face in enumerate(conf["faces"]):
        R=n["frames"][side]
        target=np.array(face["frame"])
        loc=str(side)
        assess("projection","axes",R,target,1,loc)
        assess("oracle","independent_axes",R,i["frames"][side],1,loc)
        assess("oracle","Jacobian",n["det"][side],np.full(13,A/4),A,loc)
        frame_checks.append(dict(geometry=name,side=side,delta_deg=math.degrees(face["delta_rad"]),
                    min_det_m2=n["det"][side].min(),max_det_m2=n["det"][side].max(),
                    warp_m=face["warp_m"],area_m2=face["area_m2"],frame_abs=norm(R-target),
                    **dims("t",R[0]),**dims("n",R[2])))
    scale=units[:,None]*units
    for b,key in enumerate(blocks):
        mat=n["K"][b]*scale
        assess("oracle","symmetry",mat,mat.T,1.,key)
        assess("oracle","independent_K",mat,i["K"][b]*scale,1.,key)
        for side in range(2):
            assess("oracle","local_K",n["local_K"][side,b]*scale[:24,:24],
                   i["local_K"][side,b]*scale[:24,:24],1.,key+str(side))
    for side in range(2):
        assess("oracle","local_sum",n["local_K"][side].sum(0)*scale[:24,:24],
               n["full"][side]*scale[:24,:24],1.,str(side))
    assess("oracle","sum_K",n["K"].sum(0)*scale,n["total_K"]*scale,1.,"assembly")
    assess("oracle","symmetry_K",n["total_K"]*scale,n["total_K"].T*scale,1.,"assembly")
def check_values(f,key):
    val=n["values"][f]
    closed=np.array(o["values"][f])
    other=i["values"][f]
    for j in range(2):
        side=["minus","plus"][j]
        for k,label in enumerate(point_names):
            loc=key+"/"+side+"/"+label
            z,e,u=val[j,k],closed[j,k],other[j,k]
            base=dict(geometry=name,field=key,side=side,point=label,xi=O["points"][label][0],eta=O["points"][label][1])
            for l,col in enumerate(O["columns"]):
                domain=(["projection"]*3+["membrane"]*3+["twist"]*3+["raw"]*2+["mitc"]*2+["drill"]*2)[l]
                size=phi/ell if 6<=l<=8 else phi
                assess(domain,col,z[l],e[l],size,loc)
                assess("oracle",col+"_independent",u[l],e[l],size,loc)
                if f<7 and 3<=l<=12 or (f<7 and l==14):
                    assess("rigid",col,z[l],0.,size,loc)
            def triplets(indices):
                return {O["columns"][l]+suffix:x[l] for l in indices for suffix,x in
                        [("",z),("_exact",e),("_second",u)]}
            projection.append(dict(**base,**triplets([0,1,2])))
            shear.append(dict(**base,**triplets([9,10,11,12]),raw_minus_tied_x=z[9]-z[11],
                              raw_minus_tied_y=z[10]-z[12]))
            twist.append(dict(**base,**triplets([6,7,8]),p_x_expected=F["states"][name][key]["C"]*phi*math.sin(h)/ell))
            drill.append(dict(**base,**triplets([2,13,14]),r_minus_spin=z[2]-z[13]))
            assess("drill","indicator",z[14],e[14],phi,loc)
            assess("drill","spin_identity",z[14]-z[2]+z[13],0.,phi,loc)
            if key!="FILTER":
                assess("mitc","raw_tied_identity",z[9:11]-z[11:13],np.zeros(2),phi,loc)
            if k in range(4,8):
                mode=0 if label in ("A","C") else 1
                length=(ell,B)[mode]
                cov=n["covariant"][f,j,k-4]
                assess("mitc","covariant",cov,e[9+mode]*length/2,phi*length/2,loc)
        if key=="PLUS":
            vec=n["facet_director"][f,j]
            exact=np.array(o["director"][j])
            smooth=n["smooth_director"][f,j]
            assess("projection","director",vec,exact,phi,side)
            assess("oracle","director_second",i["facet_director"][f,j],exact,phi,side)
            assess("projection","smooth",smooth,np.zeros(3),phi,side)
            directors.append(dict(geometry=name,side=side,**dims("facet",vec),**dims("oracle",exact),
                                  **dims("smooth",smooth),**dims("normal",n["frames"][j,2])))
    actual=n["trace"][f]
    truth=np.array(o["trace"][f])
    for j,tag in enumerate(("a","b","jump")):
        assess("jump",tag,actual[j],truth[j],phi,key)
    assess("jump","second_jump",i["jump"][f],truth[2],phi,key)
    for k,index in enumerate((6,7)):
        delta=(-1 if k==0 else 1)*h
        aim=truth[0]*math.cos(delta)+truth[1]*math.sin(delta)
        assess("jump","side",val[k,index,12],aim,phi,key+str(k))
    jumps.append(dict(geometry=name,field=key,a=actual[0],b=actual[1],b_exact=truth[1],
        minus_raw=val[0,6,10],plus_raw=val[1,7,10],minus_mitc=val[0,6,12],plus_mitc=val[1,7,12],
        jump=actual[2],jump_oracle=truth[2],jump_second=i["jump"][f],jump_gap=actual[2]-truth[2],
        d_minus=val[0,6,14],d_plus=val[1,7,14],chi_minus=val[0,6,8],chi_plus=val[1,7,8]))

def check_forces(f,key):
    g=n["global_g"][f]
    scale=units.reshape(6,6)[:4]
    whole=n["total_K"]@n["U"][f]
    assess("oracle","sum_actions",g.sum(0)*units-whole*units,0.,sc.sum()/phi,key)
    assess("oracle","sum_energy",n["E"][f].sum()-.5*whole@n["U"][f],0.,sc.sum(),key)
    for b,block in enumerate(blocks):
        label=key+"/"+block
        exact=o["energy_J"][f][b]
        actual=n["E"][f,b]
        second_E=i["E"][f,b]
        err=assess(block,"energy",actual,exact,sc[b],key)
        assess("oracle","energy_independent",second_E,exact,sc[b],label)
        assess("oracle","two_elements",n["element_energy"][f,:,b],np.array([exact/2]*2),sc[b],label)
        energies.append(dict(geometry=name,field=key,block=block,minus_J=n["element_energy"][f,0,b],
            plus_J=n["element_energy"][f,1,b],native_J=actual,exact_J=exact,second_J=second_E,
            signed_error_J=actual-exact,scaled=err,zero_scale_J=sc[b],verdict="PASS" if err<=tol else "FAIL"))
        if f<7:
            assess("rigid","nodal_action",g[b]*units,0.,sc[b]/phi,label)
            assess("rigid","energy",actual,0.,sc[b],label)
        scatter=np.zeros((6,6))
        for side in range(2):
            act=n["actions"][f,side,b]
            for_global=i["actions"][f,side,b]
            loc=label+"/"+str(side)
            scatter[conf["connectivity"][side]]+=act
            # A zero form has zero action for each PSD block.
            if exact==0:
                assess("oracle","action_zero",act*scale,0.,sc[b]/phi,loc)
                assess("oracle","second_action_zero",for_global*scale,0.,sc[b]/phi,loc)
            else:
                assess("oracle","action",act*scale,for_global*scale,sc[b]/phi,loc)
            resultant=n["resultants"][f,side,b]
            vf=assess("work","net_force",resultant[:3],0.,sc[b]/(ell*phi),loc)
            vm=assess("work","net_moment",resultant[3:],0.,sc[b]/phi,loc)
            balance.append(dict(geometry=name,field=key,side=side,block=block,**dims("F_N",resultant[:3]),
                                **dims("M_Nm",resultant[3:]),force_scaled=vf,moment_scaled=vm))
        assess("oracle","scatter",scatter.ravel()*units-g[b]*units,0.,sc[b]/phi,label)
        for j,row in enumerate(g[b].reshape(6,6)):
            nodes.append(dict(geometry=name,field=key,block=block,node=j,**dims("force_N",row[:3]),
                              **dims("couple_Nm",row[3:])))
    for v,other in enumerate(ids):
        for b,block in enumerate(blocks):
            w=n["W"][f,v,b]
            w0=o["work_J"][f][v][b]
            w2=i["W"][f,v,b]
            loc=key+"/"+other+"/"+block
            err=assess("work","W",w,w0,sc[b],loc)
            assess("oracle","W_independent",w2,w0,sc[b],loc)
            assess("work","reciprocity",w-n["W"][v,f,b],0.,sc[b],loc)
            if f<7 or v<7:
                assess("rigid","virtual_work",w,0.,sc[b],loc)
            work.append(dict(geometry=name,u=key,v=other,block=block,W_J=w,exact_J=w0,second_J=w2,
                gap_J=w-w0,scaled=err,reciprocity_J=w-n["W"][v,f,b],verdict="PASS" if err<=tol else "FAIL"))
        assess("work","sum_W",n["W"][f,v].sum()-n["U"][v]@whole,0.,sc.sum(),key+"/"+other)

def linearity():
    p=ids.index("PLUS")
    for mode,c in (("MINUS",-1.),("DOUBLE",2.),("SUPER",1.)):
        k=ids.index(mode)
        gap=n["values"][k]-c*n["values"][p]
        if mode=="SUPER":
            gap-=n["values"][ids.index("R_n")]
        gap[...,6:9]*=ell
        ev=assess("projection","linearity",gap,0.,phi,mode)
        for b,key in enumerate(blocks):
            eg=assess("work","linear_action",(n["global_g"][k,b]-c*n["global_g"][p,b])*units,0.,sc[b]/phi,mode+"/"+key)
            ee=assess(key,"quadratic_energy",n["E"][k,b]-c*c*n["E"][p,b],0.,sc[b],mode)
            control.append(dict(geometry=name,field=mode,block=key,field_scaled=ev,action_scaled=eg,energy_scaled=ee))
    for k,mode in enumerate(("SUPER","COMP")):
        v=ids.index(mode)
        for b,key in enumerate(blocks):
            ep=n["E"][p,b]
            ev=n["E"][v,b]
            # Algebraic extraction of the extension self-term and its signed
            # cross term, with no additional state evaluation.
            w=n["W"][p,v,b]
            extension=ev+ep-w
            signed=w-2*ep
            residual=ev-ep-extension-signed
            assess("work","cross_closure",residual,0.,sc[b],mode+"/"+key)
            cross.append(dict(geometry=name,field=mode,block=key,PLUS_J=ep,extension_J=extension,
                              signed_cross_J=signed,combined_J=ev,closure_J=residual))

for ig,conf in enumerate(GEO["configs"]):
    name=conf["id"]
    h=conf["h_rad"]
    o=O["geometries"][name]
    ids=o["prescribed"]
    n={k:x[ig] for k,x in native.items()}
    i={k:x[ig] for k,x in second.items()}
    summary[name]={j:dict(checks=0,failed=0,max_scaled=0.) for j in domains}
    check_geometry()
    for f,key in enumerate(ids):
        check_values(f,key)
        check_forces(f,key)
    linearity()
    p=ids.index("PLUS")
    tri=n["values"][p]
    scaling.append(dict(geometry=name,h_deg=math.degrees(h),signed_turn_deg=2*math.degrees(h),
        ell_m=ell,B_m=B,sin_h=math.sin(h),cos_h=math.cos(h),sin2=math.sin(h)**2,cos2=math.cos(h)**2,
        sin_over_ell_m_inv=math.sin(h)/ell,jump=n["trace"][p,2],twist_m_inv=tri[0,8,8],
        p_plus=tri[1,7,0],r_plus=tri[1,7,2],**dict(zip([k+"_J" for k in blocks],n["E"][p])),
        shear_minus=tri[0,6,12],shear_plus=tri[1,7,12],director_plus_G=n["facet_director"][p,1,2]))

ratios=[]
for key,law in [("jump","sin_h"),("twist_m_inv","sin_over_ell_m_inv"),("p_plus","sin_h"),("r_plus","cos_h"),
                ("bending_J","sin2"),("shear_J","sin2"),("drilling_J","cos2")]:
    measured=scaling[2][key]/scaling[1][key]
    target=scaling[2][law]/scaling[1][law]
    err=assess("oracle","ratio",measured,target,1.,key)
    ratios.append(dict(quantity=key,law=law,N2_over_N1=measured,expected=target,relative=err))

matrix=[]
for j in domains:
    matrix.append(dict(domain=j,**{g:("PASS" if v[j]["checks"] and not v[j]["failed"] else "FAIL")
                                    for g,v in summary.items()}))
assert len(energies)==3*13*4 and len(work)==3*13**2*4
assert len(projection)==3*13*2*13 and len(nodes)==3*13*4*6
def passed(*domains):
    return all(r["checks"] and not r["failed"] for v in summary.values() for k,r in v.items() if k in domains)
def status(*keys):
    if not passed("oracle","rigid","work"):
        return "INCONCLUSIVE"
    return "CONFIRMED_IN_SCOPE" if passed(*keys) else "NOT_SUPPORTED_IN_SCOPE"
h5=all(abs(row["raw_y"]-row["tied_y"])>phi*.1 for row in shear if row["field"]=="FILTER" and row["point"]=="A")
folded=all(x["jump"]<0 and x["bending_J"]>0 and x["shear_J"]>0 for x in scaling[1:])
h4=scaling[0]["drilling_J"]>0
consistency=all(d["B5a_edge_law_abs"]<1e-12 for d in prior["history"])
res={"H1":status("projection"),"H2":status("jump","mitc"),"H3":status("twist","bending"),
     "H4":status("membrane","bending","shear","drilling") if h4 else "NOT_SUPPORTED_IN_SCOPE",
     "H5":status("raw","mitc","jump") if h5 and folded else "NOT_SUPPORTED_IN_SCOPE",
     "H6":status("projection","jump"),"H7":"PARTIALLY_SUPPORTED" if consistency and folded and
           passed(*domains) else "INCONCLUSIVE"}
put("HYPOTHESES.json",dict(status=res,in_scope="Prescribed kinematics only",filter_detected=h5,
        nonzero_fold_response=folded,prior_edge_identity=consistency,prior_mixed_FAIL=prior["prior_FAIL"],
        global_Raasch_cause="NOT_IDENTIFIED",physical_fields="NOT_VERIFIED",
        native_distributed="NOT_VERIFIED_NATIVE_POST",MITC4="EXPERIMENTAL_ROUTE"))
put("CHECKS.json",summary)
for filename,data in [("PROJECTION_CHECKS",projection),("TIED_SHEAR",shear),("TWIST_CURVATURE",twist),
        ("DRILLING_FIELDS",drill),("ENERGY_BREAKDOWN",energies),("VIRTUAL_WORK",work),("ANGLE_SCALING",scaling),
        ("NODAL_ACTIONS",nodes),("RESULTANTS",balance),("TRACE",jumps),("DIRECTORS",directors),
        ("LINEARITY",control),("CROSS_TERMS",cross),("FRAMES",frame_checks),("RATIOS",ratios),("VERDICTS",matrix),
        ("ERRORS",assessments)]:
    table(filename,data)
print(res)
print("Comparisons",len(assessments),"failed",sum(r["verdict"]=="FAIL" for r in assessments))
print("Worst",max(assessments,key=lambda r:r["scaled"]))
for item in summary:
    print(item,{k:r["failed"] for k,r in summary[item].items() if r["failed"]})
