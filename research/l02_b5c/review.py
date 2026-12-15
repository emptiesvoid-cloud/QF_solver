"""Prospective audit of prescribed states. No product import or global operations."""
from pathlib import Path
import csv, json, math, sys, collections
import numpy as np
from threadpoolctl import threadpool_info
assert all(x["num_threads"]==1 for x in threadpool_info())
home=Path(__file__).resolve().parent
out=Path(sys.argv[2])
read=lambda p: json.loads(p.read_bytes())
field=read(home/"FIELDS.json")
geo=read(home/"GEOMETRY.json")
hist=read(home/"PROVENANCE.json")
ref=read(out/"ORACLE.json")
def dataset(name):
    with np.load(out/(name+".npz"),allow_pickle=False) as z:
        return {k:z[k] for k in z.files}
A=dataset("ANALYTIC")
D=dataset("INDEPENDENT")
N=dataset("NATIVE")
tags=ref["fields"]
blocks=ref["blocks"]
phys=np.array(ref["parameters"]["moduli"])
phi=field["phi"]
R=geo["R"]
B=geo["B"]
H=phi/R
sites=ref["points"]
names=["Q"+str(j+1) for j in range(8)]+["D","B","A","C","g1","g2","g3","g4"]
weights=np.array(ref["weights"])
tol=1.e-8
allrows=collections.defaultdict(list)
verdicts={}
def save(k,v):
    (out/k).write_bytes((json.dumps(v,indent=2,allow_nan=False,default=lambda u:u.tolist())+"\n").encode())
def norm(y):
    return float(np.max(np.abs(y)))
def check(domain,key,observed,target,unit,f="",rel=False):
    a0=norm(target)
    raw=norm(np.asarray(observed)-target)
    den=a0 if rel and a0!=0 else float(unit)
    error=raw/den
    assert den>0 and math.isfinite(error)
    allrows["IDENTITIES"].append(dict(model=name,domain=domain,key=key,field=f,target_norm=a0,raw_gap=raw,
         denominator=den,normalizer="relative" if rel and a0!=0 else "absolute_scale",scaled=error,
         status="PASS" if error<=tol else "FAIL"))
def addxyz(label,y):
    return {label+"_"+d:x for d,x in zip("XYZ",y)}
def avg(x):
    return float(np.mean(x[:,:8]@weights))
def rms(x):
    v=x*x if x.ndim==2 else np.sum(x*x,axis=-1)
    return math.sqrt(avg(v))
def add_stats(values,label,area):
    for k,y in values.items():
        v=y if y.ndim==2 else np.sqrt((y*y).sum(-1))
        m=avg(v)
        rec=dict(model=name,field=tag,representation=label,observable=k,area_m2=area,integral=m*area,
                 mean=m,rms=rms(y),peak=norm(v),mean_kind=("signed" if y.ndim==2 else "magnitude"))
        if y.ndim==3:
            for j,d in enumerate("XYZ"):
                rec["mean_"+d]=avg(y[...,j])
        else:
            rec.update(mean_X="",mean_Y="",mean_Z="")
        allrows["STATISTICS"].append(rec)
def select(pack):
    return {k[len(name)+1:]:v for k,v in pack.items() if k.startswith(name+"_")}
def fpoint(i,j):
    xi,eta=sites[j]
    return dict(model=name,field=tag,face=i,point=names[j],xi=xi,eta=eta,
                s_m=(i+(1+xi)/2)*span/M,z_m=B*eta/2)
def conform():
    check("geometry","material",N["material_moduli"]/phys,1.,1.)
    axes=n["axes"]
    check("geometry","chord frame",axes,np.array([i["axes"] for i in cfg["faces"]]),1.)
    check("geometry","frame by sides",axes,d["axes"],1.)
    check("geometry","determinants",n["det"],ell*B/4,ell*B/4)
    check("geometry","roundtrip",n["local"].reshape(M,F,8,3)@axes[:,None,:,:],n["dofs"].reshape(M,F,8,3),phi)
    check("geometry","right handed",np.cross(axes[:,0],axes[:,1]),axes[:,2],1.)
    check("geometry","transverse derivative",n["director"][...,6:9],0.,H)
    for i,ax in enumerate(axes):
        allrows["FRAMES"].append(dict(model=name,face=i,det_min=n["det"][i].min(),det_max=n["det"][i].max(),
            rho=rho,**addxyz("t",ax[0]),**addxyz("G",ax[1]),**addxyz("N",ax[2])))
    scale=units[:,None]*units
    for i in range(M):
        sc=norm(n["total"][i]*scale)
        check("matrix","sum of four blocks",n["K"][i].sum(0)*scale,n["total"][i]*scale,sc,str(i))
        check("matrix","symmetry",n["K"][i]*scale,n["K"][i].transpose(0,2,1)*scale,sc,str(i))
    check("projection","covariant ties along width",n["ties"][:,:,:2]*2/B,n["values"][:,:,8:10,7],phi)
    check("projection","covariant ties along chord",n["ties"][:,:,2:]*2/ell,n["values"][:,:,10:12,6],phi)
def compare(j):
    u=n["values"][:,j]
    old=d["R1"][:,j]
    motion=n["director"][:,j]
    x=d["R0"][:,j]
    o=a["values"][:,j]
    base,amp,w,v=field["spec"][tag]
    for key,sub,sc in (("membrane",slice(0,3),phi),("curvature",slice(3,6),H),("raw_tied",slice(6,10),phi),
                       ("drilling",10,phi),("rotations",slice(11,14),phi)):
        check("polynomial",key,u[...,sub],old[...,sub],sc,tag)
    check("R0","director",x[...,0:3],a["continuous"][:,j],phi,tag)
    check("R0","director derivative",x[...,3:6],a["contprime"][:,j],H,tag)
    check("R0","product rule",x[...,6:9]+x[...,9:12],x[...,3:6],H,tag)
    check("R0","membrane",x[...,12:15],0.,phi,tag)
    check("R0","normal curvatures",x[...,15:17],0.,H,tag)
    check("R0","twist",x[...,17],o[...,5],H,tag,True)
    check("R0","gamma_t",x[...,18],0.,phi,tag)
    check("R0","gamma_G",x[...,19],o[...,4],phi,tag,True)
    if cy and tag in ("G1","G2"):
        check("neutral","R0 variation",x[...,:3],0.,phi,tag)
        check("neutral","R0 derivative",x[...,3:6],0.,H,tag)
        check("neutral","R3 interpolation",x[...,20:23],0.,phi,tag)
        check("neutral","R3 derivative",x[...,23:26],0.,H,tag)
    check("projection","R1 director",motion[...,:3],a["discrete"][:,j],phi,tag)
    check("projection","R1 derivative",motion[...,3:6],a["slope"][:,j],H,tag)
    check("projection","p",u[...,11]-(n["axes"][:,0]@w)[:,None],o[...,0],phi,tag,True)
    check("projection","r minus spin",u[...,13]-motion[...,9],u[...,10],phi,tag)
    check("R2","membrane",u[...,:3],0.,phi,tag)
    check("R2","normal curvatures",u[...,3:5],0.,H,tag)
    check("R2","twist",u[...,5],o[...,3],H,tag,True)
    check("R2","drill",u[...,10],o[...,1],phi,tag,True)
    check("R2","shear_t",u[...,[6,8]],0.,phi,tag)
    check("R1","raw_G",u[...,7],o[...,2],phi,tag,True)
    check("R2","tied_G",u[...,9],o[...,2],phi,tag,True)
    check("MITC","operator effect",u[...,6:8],u[...,8:10],phi,tag)
    jr=u[1:,8,7]-u[:-1,9,7]
    jt=u[1:,8,9]-u[:-1,9,9]
    j0=x[1:,8,19]-x[:-1,9,19]
    check("trace","raw",jr,a["jump"][:,j],phi,tag,True)
    check("trace","tied",jt,a["jump"][:,j],phi,tag,True)
    check("trace","physical",j0,0. if cy else a["jump"][:,j],phi,tag)
    for i in range(1,M):
        allrows["TRACE_JUMPS"].append(dict(model=name,field=tag,station=i,s_m=i*span/M,
            incoming=u[i-1,9,9],outgoing=u[i,8,9],R0_jump=j0[i-1],raw_jump=jr[i-1],
            MITC_jump=jt[i-1],predicted=a["jump"][i-1,j],**addxyz("director_jump",motion[i,8,:3]-motion[i-1,9,:3])))
    R0=x[...,:3]
    R3=x[...,20:23]
    delta=motion[...,:3]
    for i in range(M):
        for p in range(len(sites)):
            k=fpoint(i,p)
            r=x[i,p]
            y=u[i,p]
            v1=motion[i,p]
            allrows["DIRECTOR_COMPARISON"].append(dict(**k,**addxyz("R0",r[:3]),**addxyz("R12",v1[:3]),
                **addxyz("error",v1[:3]-r[:3]),**addxyz("R0_ds",r[3:6]),**addxyz("theta_s_cross_N",r[6:9]),
                **addxyz("theta_cross_N_s",r[9:12]),**addxyz("R12_dx",v1[3:6]),**addxyz("R12_ds",rho*v1[3:6]),
                **addxyz("R3",r[20:23]),**addxyz("R3_ds",r[23:26]),p=y[11],q=y[12],r=y[13],spin=v1[9],drilling=y[10]))
            allrows["CURVATURE_COMPARISON"].append(dict(**k,R0_ss=r[15],R0_zz=r[16],R0_sz_engineering=r[17],
                R2_xx=y[3],R2_zz=y[4],R2_xz_engineering=y[5],oracle_facet=o[i,p,3],error=y[5]-r[17],
                derivative_referred_to_arc=rho*y[5],eps_xx=y[0],eps_zz=y[1],eps_xz=y[2]))
            allrows["SHEAR_COMPARISON"].append(dict(**k,R0_t=r[18],R0_G=r[19],R1_t=y[6],R1_G=y[7],R2_t=y[8],
                R2_G=y[9],predicted_G=o[i,p,2],raw_minus_tied=y[7]-y[9],R2_minus_R0_G=y[9]-r[19]))
    add_stats({"director":R0,"derivative":x[...,3:6],"gamma_G":x[...,19],"chi_xG_m_inv":x[...,17]},"R0",area0)
    add_stats({"director":delta,"director_error":delta-R0,"dx":motion[...,3:6],"ds_error":rho*motion[...,3:6]-x[...,3:6],
               "gamma_raw_G":u[...,7],"gamma_G":u[...,9],"gamma_error":u[...,9]-x[...,19],"d":u[...,10],
               "chi_xG_m_inv":u[...,5],"chi_error_m_inv":u[...,5]-x[...,17]},"R1_R2",area)
    add_stats({"director":R3,"director_error":R3-R0,"ds":x[...,23:26]},"R3",area0)
    # Twisting is part of the historical bending block. The two energies must not be added.
    e=wt[j,j]/2
    exact=a["work"][j,j]/2
    r0=a["work0"][j,j]/2
    twist=area*phys[1]*avg(u[...,5]**2)/2
    raw=area*phys[2]*(avg(u[...,6]**2)+avg(u[...,7]**2))/2
    check("energy","torsion subset",twist,exact[1],scales[1],tag,True)
    check("energy","raw shear",raw,exact[2],scales[2],tag,True)
    record=dict(model=name,field=tag,M=M,ell_m=ell,h_deg=math.degrees(cfg["step"]/2),area_m2=area,R0_area_m2=area0,
                rho=rho,director_rms=rms(delta),director_error_rms=rms(delta-R0),R0_director_rms=rms(R0),
                R3_director_error_rms=rms(R3-R0),derivative_s_error_rms=rms(rho*motion[...,3:6]-x[...,3:6]),
                gamma_raw_rms=rms(u[...,7]),gamma_rms=rms(u[...,9]),gamma_mean=avg(u[...,9]),gamma_jump_peak=norm(jt),
                raw_MITC_gap=norm(u[...,6:8]-u[...,8:10]),gamma_error_rms=rms(u[...,9]-x[...,19]),R0_gamma_rms=rms(x[...,19]),
                twist_mean_m_inv=avg(u[...,5]),twist_rms_m_inv=rms(u[...,5]),R0_twist_rms_m_inv=rms(x[...,17]),
                twist_error_rms_m_inv=rms(u[...,5]-x[...,17]),drill_rms=rms(u[...,10]),raw_shear_J=raw,twist_J=twist,
                normal_bending_J=e[1]-twist,twist_per_facet_area=twist/area,twist_per_R0_area=twist/area0,
                physical_J=sum(e[:3]),total_J=sum(e),R0_physical_J=sum(r0[:3]))
    for k,b in enumerate(blocks):
        record.update({b+"_J":e[k],b+"_prediction":exact[k],b+"_per_facet_area":e[k]/area,
                       b+"_per_R0_area":e[k]/area0,"R0_"+b+"_J":r0[k] if k!=3 else ""})
        check("energy",b,e[k],exact[k],scales[k],tag,True)
    if cy and tag in ("G1","G2","T1","T2"):
        law=ref["laws"][name][tag]
        for k,b in enumerate(blocks):
            check("law",b,e[k],law["energy_J"][k],scales[k],tag,True)
        for label,metric,unit in (("rms_chi","twist_rms_m_inv",H),("rms_shear","gamma_rms",phi),("rms_drill","drill_rms",phi),
                          ("jump_peak","gamma_jump_peak",phi),("signed_mean_chi","twist_mean_m_inv",H)):
            check("law",label,record[metric],law[label],unit,tag,True)
    if not cy and tag=="G2":
        old=hist["B5b_PLUS"][int(name=="FOLD")]
        for k,b in enumerate(blocks):
            check("B5b",b,e[k],float(old[b+"_J"]),scales[k],tag,True)
        check("B5b","jump",jt[0],float(old["jump"]),phi,tag,True)
        check("B5b","twist",avg(u[...,5]),float(old["twist_m_inv"]),H,tag,True)
        check("B5b","two directors",delta,R0,phi,tag)
    allrows["ENERGY_SCALING"].append(record)
    records[name,tag]=record
def works():
    for k,b in enumerate(blocks):
        scale=scales[k]/M
        obs=n["W"][:,:,:,k]
        check("work","Simpson local",obs,d["local_work"][:,:,:,k],scale,b)
        check("work","polynomial local",obs,a["local_work"][:,:,:,k],scale,b)
        check("work","polarization",obs,n["polar"][:,:,:,k],scale,b)
        check("work","symmetry",obs,obs.transpose(0,2,1),scale,b)
        check("work","actions",(n["actions"][:,:,k]-d["actions"][:,:,k])*units,0.,scale/phi,b)
        y=n["actions"][:,:,k].reshape(M,F,4,6)
        xyz=np.array(cfg["nodes"])[np.array([face["nodes"] for face in cfg["faces"]])]
        check("work","resultant force",y[...,:3].sum(2)*R,0.,scale/phi,b)
        check("work","resultant moment",(y[...,3:]+np.cross(xyz[:,None],y[...,:3])).sum(2),0.,scale/phi,b)
        for j,t in enumerate(tags):
            for m,v in enumerate(tags):
                lab=t+"/"+v+"/"+b
                target=a["work"][j,m,k]
                check("work","integral",wt[j,m,k],target,scales[k],lab,True)
                check("work","continuum",d["work0"][j,m,k],a["work0"][j,m,k],scales[k]/rho,lab,True)
                allrows["POLARIZED_WORK"].append(dict(model=name,u=t,v=v,block=b,W_J=wt[j,m,k],oracle_J=target,
                    polarized_J=n["polar"][:,j,m,k].sum(),Simpson_J=d["local_work"][:,j,m,k].sum(),
                    R0_J=a["work0"][j,m,k] if k!=3 else "",R0_vector_J=d["work0"][j,m,k] if k!=3 else "",
                    sum_abs_local_J=abs(obs[:,j,m]).sum(),cross_in_sum_J=wt[j,m,k],self_u_J=wt[j,j,k]/2,self_v_J=wt[m,m,k]/2,
                    energy_sum_J=(wt[j,j,k]+wt[m,m,k])/2+wt[j,m,k]))
                if t.startswith("G") and v.startswith("T") and len(v)==2:
                    for r in range(M):
                        allrows["LOCAL_CROSS_WORK"].append(dict(model=name,face=r,u=t,v=v,block=b,W_J=obs[r,j,m],
                             analytic_J=a["local_work"][r,j,m,k],polarized_J=n["polar"][r,j,m,k]))
    check("matrix","work sum",n["W"].sum(3),np.einsum("mfi,mij,mvj->mfv",n["dofs"],n["total"],n["dofs"],optimize=True),
          scales.sum()/M)
    for j,key in enumerate(tags):
        label,mult,w,v=field["spec"][key]
        if label=="Z":
            check("rigid","strains",n["values"][:,j,...,:11]*np.array([1]*3+[R]*3+[1]*5),0.,phi,key)
            for k,b in enumerate(blocks):
                check("rigid","action_"+b,n["actions"][:,j,k]*units,0.,scales[k]/(M*phi),key)
                check("rigid","work_"+b,wt[j,:,k],0.,scales[k],key)
        if key==label or label=="Z": continue
        parent=tags.index(label)
        diff=(n["values"][:,j,:,:11]-mult*n["values"][:,parent,:,:11])*np.array([1]*3+[R]*3+[1]*5)
        check("invariance","strain",diff,0.,phi,key)
        for k,b in enumerate(blocks):
            check("invariance","action_"+b,(n["actions"][:,j,k]-mult*n["actions"][:,parent,k])*units,0.,scales[k]/(M*phi),key)
            check("invariance","energy_"+b,(wt[j,j,k]-mult**2*wt[parent,parent,k])/2,0.,scales[k],key)
            check("invariance","work_"+b,wt[j,:,k]-mult*wt[parent,:,k],0.,scales[k],key)
records={}
units=np.tile([R,R,R,1.,1.,1.],4)
F=len(tags)
for cfg in geo["configs"]:
    name=cfg["name"]
    cy=name.startswith("N")
    M,ell,area,area0,span,rho=[cfg[key] for key in ("M","ell","area","analytical_area","span","ratio")]
    scales=area*phi**2*phys*np.array([1.,1/R**2,1.,1.])
    n,a,d=map(select,(N,A,D))
    wt=n["W"].sum(0)
    conform()
    for j,tag in enumerate(tags): compare(j)
    works()
    print(name,"read",M,"facets")
models=["N1","N2","N3"]
for name1,name in zip(models,models[1:]):
    for tag in tags:
        base,mult,w,v=field["spec"][tag]
        if base=="Z": continue
        old,new=records[name1,tag],records[name,tag]
        metrics=["gamma_rms","shear_J","drilling_J","drill_rms"]
        if base.startswith("G"): metrics+=["director_error_rms","gamma_jump_peak","derivative_s_error_rms"]
        if base!="T1": metrics+=["twist_rms_m_inv","twist_J"]
        for key in metrics:
            x,y=old[key],new[key]
            ratio=y/x
            def predicted(m):
                l=ref["laws"][m][base]
                return {"gamma_rms":l["rms_shear"],"shear_J":l["energy_J"][2],"drilling_J":l["energy_J"][3],
                     "drill_rms":l["rms_drill"],"director_error_rms":l["rms_shear"],"gamma_jump_peak":l["jump_peak"],
                     "twist_rms_m_inv":l["rms_chi"],"twist_J":l["energy_J"][1]}.get(key)
            prediction=""
            if predicted(name) is not None and not (key=="director_error_rms" and tag.startswith("SUPER")):
                prediction=predicted(name)/predicted(name1)
                check("ratio",key,ratio,prediction,1.,tag,True)
            allrows["RATIOS"].append(dict(coarse=name1,fine=name,field=tag,metric=key,coarse_value=x,fine_value=y,
                ratio=ratio,predicted=prediction,order_per_half_angle=-math.log2(ratio),
                order_per_chord=math.log(ratio)/math.log(new["ell_m"]/old["ell_m"])))
summary={}
errors=allrows["IDENTITIES"]
for e in errors:
    rec=summary.setdefault(e["domain"],dict(tests=0,failed=0,max_scaled=-1))
    rec["tests"]+=1
    rec["failed"]+=int(e["status"]!="PASS")
    if e["scaled"]>rec["max_scaled"]:
        rec.update(max_scaled=e["scaled"],worst=e)
failures=[x for x in errors if x["status"]!="PASS"]
def ok(*groups):
    return not any(summary[k]["failed"] for k in groups)
def decreasing(k):
    return all(records["N1",t][k]>records["N2",t][k]>records["N3",t][k]>0 for t in ("G1","G2"))
support=[
 ok("R0","neutral"),
 ok("projection","neutral","R1") and all(records[m,t]["director_error_rms"]>0 for m in models for t in ("G1","G2")),
 ok("R2","ratio","law") and decreasing("gamma_rms") and decreasing("shear_J"),
 ok("R2","law","ratio","energy") and all(ref["limits_J"][t][1]>0 for t in ("G1","G2")),
 ok("R1","MITC","trace","polynomial"),
 ok("R0","law","energy") and all(records[m,"T2"]["R0_twist_rms_m_inv"]>0 and records[m,"T1"]["R0_director_rms"]>0 for m in models),
 ok("B5b")]
status={"H"+str(j+1):("CONFIRMED_IN_SCOPE" if p else "NOT_SUPPORTED_IN_SCOPE") for j,p in enumerate(support)}
status["H8"]="PARTIALLY_SUPPORTED" if all(support) and not failures else "INCONCLUSIVE"
decision="PERSISTENT_DISCRETE_DIRECTOR_COUPLING" if all(support) and not failures else "INCONCLUSIVE"
save("HYPOTHESES.json",dict(status=status,criteria="PROTOCOL.md",decision=decision,
    comparisons=len(errors),failures=len(failures),threshold=tol,domains=summary,physical_fields_Raasch="NOT_VERIFIED",
    global_attribution="PARTIAL",historical_raw_FAIL=hist["B5a_raw_FAIL"],native_Q12="NOT_VERIFIED_NATIVE_POST",
    MITC4="EXPERIMENTAL_ROUTE"))
for k,rows in allrows.items():
    with (out/(k+".csv")).open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
print("Decision",decision,len(errors),"comparisons",len(failures),"failed")
print("Worst",max(errors,key=lambda e:e["scaled"]))
if failures: print("First failures",failures[:2])
