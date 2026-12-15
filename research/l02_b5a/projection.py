"""Quadrature-weighted projections on the 180 common developed cells. No fit to A."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *

s=station(1)
ii,jj=np.indices((36,5)).reshape(2,-1)
zones=dict(all=ii>=0,clamp=ii==0,junction_before=ii==3,junction_after=ii==4,end=ii==35,
           small_arc=ii<4,large_arc=ii>=4,edge_low=jj==0,edge_high=jj==4,
           interior=(jj>0)&(jj<4),peak_window=(ii==3)&((jj==0)|(jj==4)))
zones.update({f"band_{i:02}":ii==i for i in range(36)})
zones.update({f"width_{j}":jj==j for j in range(5)})
developed=(s[ii+1]-s[ii])*B/5
parts=["total","mean","fluct","along","across","interaction"]

def organize(a,q):
    # q*q facets per cell. Native Gauss order --,+-,++,-+.
    tail=a.shape[2:]
    ordered=a[:,[0,3,1,2]].reshape(36,q,5,q,2,2,*tail)
    return ordered.transpose(0,2,1,4,3,5,*range(6,ordered.ndim)).reshape(180,2*q,2*q,*tail)

def split(a,w):
    # Shapes are (region, s, z, fields, components). detJ is constant inside a
    # rectangle. The weights on a macrocell factor into s and z measures.
    weights=w[...,None,None]
    def avg(dims):
        return (weights*a).sum(dims,keepdims=True)/weights.sum(dims,keepdims=True)
    m=avg((1,2))
    x=avg(2)-m
    y=avg(1)-m
    return [a,m,a-m,x,y,a-m-x-y]

def forms(a,d,w,half=True):
    # actual energy / rotation norm followed by the virtual bilinear forms
    def val(h):
        product=((h[:,:, :,0,:]@d)[:,:,:,None,:]*h).sum(-1)
        result=(w[...,None]*product).sum((1,2))
        if half:
            result[:,0]/=2
        return result
    y=np.stack([val(h) for h in split(a,w)],axis=-1)
    gap=np.stack([y[...,0]-y[...,1]-y[...,2],y[...,2]-y[...,3:].sum(-1)])
    bound=np.maximum(abs(y).sum(-1),PL*1e-10)
    # Absolute test on cancellation and controls. Relative test on the nonzero global energies.
    assert peak(gap)/PL<1e-8
    if y[:,0,0].sum()>0:
        assert peak(gap[:,:,0].sum(1))/y[:,0,0].sum()<1e-8
    return y,peak(gap),peak(gap[:,:,0].sum(1))/y[:,0,0].sum()

def table_values(v,units):
    return {f"{key}_{units}":value for key,value in zip(parts,v)}

def analyze(q):
    case=level(q)
    raw=dict(np.load(out/f"points-N{q}.npz"))
    w=organize(raw["weights"],q)
    area=w.sum((1,2))
    assert peak(w-w.mean((1,2))[:,None,None])/w.max()<1e-12
    eps=organize(raw["eps"],q)
    rot=organize(raw["rotation"],q)
    y=[]
    gaps={}
    for name,(a,b) in zip(blocks,limits):
        v,g,r=forms(eps[...,a:b],raw["D"][a:b,a:b],w)
        y.append(v)
        gaps[name]=[g,r]
    v,g,r=forms(rot[:,:,:,None],np.eye(3),w,False)
    gaps["rotation"]=[g,r]
    data=np.stack(y,axis=1) # cells, blocks, (state + fields), modes
    historical=np.array(read(b5/"independent.json")["levels"][q-1]["components_J"])
    assert peak(data[:,:,0,0].sum(0)/historical-1)<1e-8
    # For H3 use band sums of the native element action method independently
    # of the polarisation at Gauss points.
    nativeW=raw["W"].reshape(36,q,5*q,6,4).sum((1,2))
    assert peak(data[:,:,1:,0].reshape(36,5,4,6).sum(1).transpose(0,2,1)-nativeW)/PL<1e-8
    means=(w[...,None]*np.concatenate([eps[:,:,:,0],rot],axis=-1)).sum((1,2))/area[:,None]
    for k in range(180):
        for j,name in enumerate(blocks+["rotation"]):
            units="J" if j<4 else "rad2m2"
            val=data[k,j,0] if j<4 else v[k,0]
            cells.append(dict(case=case,band=ii[k],width=jj[k],block=name,unit=units,area_m2=area[k],
                              **dict(zip(parts,val))))
        field_means.append(dict(case=case,band=ii[k],width=jj[k],s0_m=s[ii[k]],s1_m=s[ii[k]+1],
                  **dict(zip(["ex","ey","gxy","kx_m_inv","ky_m_inv","kxy_m_inv","gx","gy","d",
                              "theta_t_rad","theta_G_rad","theta_n_rad"],means[k]))))
    # Extra kinematic identities. No energy attributed to the untied shear.
    pair=organize(raw["drill_pair"],q)
    raw_s=organize(raw["raw"],q)
    tied=eps[:,:,:,0,6:8]
    drill=eps[:,:,:,0,8]
    err=raw_s-tied
    def inner(x,y):
        return (w*(x*y).sum(-1)).sum((1,2))
    # Signed cross terms retained.
    extra=np.stack([inner(tied,tied),inner(err,err),inner(raw_s,raw_s),inner(tied,err),
                    inner(pair[...,0:1],pair[...,0:1]),inner(pair[...,1:],pair[...,1:]),
                    inner(pair[...,0:1],pair[...,1:]),inner(drill[...,None],drill[...,None]),
                    inner(tied[...,0:1],tied[...,0:1]),inner(tied[...,1:],tied[...,1:])],axis=1)
    assert peak(extra[:,0]+extra[:,1]+2*extra[:,3]-extra[:,2])<1e-13
    assert peak(extra[:,4]+extra[:,5]-2*extra[:,6]-extra[:,7])<1e-13
    # Independently express the restricted drilling virtual strain from facet angles.
    a=angle(station(q))
    delta=np.diff(a)
    phi=profile(station(q))
    xi=raw["points"][:,0]
    h=.25*np.sin(delta[:,None,None]/2)*((1-xi[None,:,None])*phi.T[:-1,None,:]-
                                          (1+xi[None,:,None])*phi.T[1:,None,:])
    virtual_gap=peak(np.repeat(h,5*q,axis=0)-raw["eps"][:,:,1:5,8])
    assert virtual_gap<1e-12
    for z,mask in zones.items():
        A=area[mask].sum()
        base=dict(case=case,zone=z,s0_m=s[ii[mask].min()],s1_m=s[ii[mask].max()+1],
                  cells=mask.sum(),area_m2=A,developed_m2=developed[mask].sum())
        a=data[mask].sum(0)
        for j,name in enumerate(blocks):
            energy[name].append(dict(**base,**table_values(a[j,0],"J"),**table_values(a[j,0]/A,"J_m2")))
            for k,field in enumerate(ids):
                virtual.append(dict(**base,block=name,field=field,**table_values(a[j,k+1],"J")))
        rot_table.append(dict(**base,**table_values(v[mask,0].sum(0),"rad2m2"),
                              **table_values(v[mask,0].sum(0)/A,"rad2")))
        aux=extra[mask].sum(0)/A
        diag.append(dict(**base,**dict(zip(["tie2","raw_minus_tie2","raw2","tie_dot_difference",
            "normal_rotation2","spin2","normal_times_spin","drill2","tie_x2","tie_y2"],aux)),
            **{f"virtual_{ids[j]}_d_rms":np.sqrt(inner(eps[:,:,:,j+1,8:],eps[:,:,:,j+1,8:])[mask].sum()/A)
               for j in range(4)}))
    np.savez_compressed(out/f"projection-N{q}.npz",forms=data,rotations=v,area=area,
                        means=means,raw_moments=extra,bandW=nativeW)
    save(f"identities-N{q}.json",dict(max_abs_and_global_rel=gaps,virtual_drill_max=virtual_gap))
    return area,data,nativeW

def section(q,key):
    return np.array([float(r[key]) for r in rows(out/"SECTION_ROTATIONS.csv")
                    if r["case"]==level(q) and int(r["common"]) and r[key]!=""])

def couples(q):
    return np.array([[float(r[k]) for k in ("couple_t_Nm","moment_t_Nm")]
                    for r in rows(out/"SECTION_TORSORS.csv") if r["case"]==level(q)
                    and r["common"]=="1" and r["block"]=="total" and r["side"]=="upstream"])

def density(a):
    area,data,_=a
    return data[:,3,0,:3].sum(0)/area.sum()

def amp(a):
    return np.abs(a[1][:,3,1:5,2].sum(0)).sum()

def growth(y,x,floor):
    return y-x>=max(.25*abs(x),floor)

def judge(tests,priority=False):
    if any(t is None for t in tests):
        return "INCONCLUSIVE"
    if all(tests):
        return "CONFIRMED_IN_SCOPE"
    if (all(tests[:2]) if priority else any(tests)):
        return "PARTIALLY_SUPPORTED"
    return "NOT_SUPPORTED_IN_SCOPE"

def hypotheses(a,b):
    d1,d2=density(a),density(b)
    dt,dm,df=d2-d1
    wf1,wf2=amp(a),amp(b)
    h1=[growth(d2[2],d1[2],1e-6*PL/a[0].sum()),df/dt>=.5 if dt>0 else None,growth(wf2,wf1,1e-6*PL)]
    x,y=[section(q,"fit_t_rad")[1:] for q in (1,2)]
    rot=np.linalg.norm(y-x)/np.linalg.norm(x)
    h2=[dm/dt>=.75 if dt>0 else None,abs(df)<=.25*abs(dm),rot>=.1]
    mass=abs(b[2][:,:4]-a[2][:,:4]).sum(1)
    share=mass.sum(0)/mass.sum()
    c1,c2=couples(1),couples(2)
    jump=abs(c2[:,0]-c1[:,0])
    cmass=.5*(np.r_[0,jump]+np.r_[jump,0])
    overlap=np.minimum(cmass/cmass.sum(),mass[:,2]/mass[:,2].sum()).sum()
    assert np.isfinite(overlap)
    h3=[share[2]>=.5,overlap>=.5]
    def neighborhood(state):
        area,data,_=state
        def pool(x):
            z=x.reshape(36,5,-1).sum(1)
            return z[:-1]+z[1:]
        return pool(data[:,[3,2],0,0])/pool(area)
    diff=abs(neighborhood(b)-neighborhood(a))
    angle1=abs(section(1,"fold_deg"))
    change=abs(section(2,"raw_jump_rms_rad")-section(1,"raw_jump_rms_rad"))
    def corr(x,y):
        return np.corrcoef(x,y)[0,1] if x.std()*y.std()>0 else None
    coef=[corr(angle1,diff[:,0]),corr(angle1,diff[:,1]),corr(change,diff[:,0])]
    h4=[r>=.70 if r is not None else None for r in coef]
    fractions=[c[3,0]/c[3,1] for c in (c1,c2)]
    h5=[(share>=.20).sum()>=2,abs(fractions[1]-fractions[0])>=.10]
    bands=[]
    for i in range(36):
        bands.append(dict(band=i,s0_m=s[i],s1_m=s[i+1],
            **dict(zip(["abs_delta_"+j+"_J" for j in blocks],mass[i])),
            couple_mass_Nm=cmass[i],shear_weight=mass[i,2]/mass[:,2].sum(),couple_weight=cmass[i]/cmass.sum()))
    csvout("WORK_CHANGES.csv",bands)
    csvout("FOLDS.csv",[dict(i=i+1,s_m=s[i+1],fold_abs_deg=angle1[i],jump_change_rad=change[i],
           drill_change_J_m2=diff[i,0],shear_change_J_m2=diff[i,1]) for i in range(35)])
    result=dict(H1=dict(density_total_mean_fluct_J_m2=[d1,d2],fluct_fraction=df/dt,
                        abs_fluct_work_J=[wf1,wf2]),
                H2=dict(mean_fraction=dm/dt,fluct_over_mean=abs(df/dm),fit_t_rms_change=rot),
                H3=dict(blocks=blocks,absolute_J=mass.sum(0),shares=share,overlap=overlap),
                H4=dict(pearson=coef,sample=35),H5=dict(couple_fractions=fractions,change=abs(fractions[1]-fractions[0])))
    for j,(k,tests) in enumerate(zip(result,[h1,h2,h3,h4,h5])):
        result[k].update(tests=tests,verdict=judge(tests,priority=j==1))
        print(k,result[k])
    save("HYPOTHESES.json",result)

cells,field_means,virtual,rot_table,diag=[],[],[],[],[]
energy={k:[] for k in blocks}
a,b=analyze(1),analyze(2)
for k,records in energy.items():
    csvout(k.upper()+"_DECOMPOSITION.csv",records)
for key,records in [("ROTATION_DECOMPOSITION",rot_table),("MACROCELLS",cells),("FIELD_MEANS",field_means),
                    ("WORK_DECOMPOSITION",virtual),("KINEMATIC_DIAGNOSTICS",diag)]:
    csvout(key+".csv",records)
hypotheses(a,b)
