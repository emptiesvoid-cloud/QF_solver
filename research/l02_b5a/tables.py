"""Cross-read exported tables and compare fixed domains and decisions."""
from common import *

def inspect_tables():
    H=read(out/"HYPOTHESES.json")
    allwork=rows(out/"WORK_DECOMPOSITION.csv")
    comparison=[]
    changes=[]
    for q in (1,2):
        case=level(q)
        native=read(b5/case/"metrics.json")
        section=[r for r in rows(out/"SECTION_ROTATIONS.csv") if r["case"]==case]
        assert len(section)==36*q+1
        transfer=[r for r in rows(out/"EDGE_TRANSFER.csv") if r["case"]==case]
        assert len(transfer)==36*q-1
        point=dict(np.load(out/f"points-N{q}.npz"))
        frames=np.load(out/f"native-N{q}.npz")["frames"]
        u=arrays(q)
        X=u["xyz"][u["conn"]]
        normal=np.cross(X[:,1]-X[:,0],X[:,3]-X[:,0])
        normal/=np.linalg.norm(normal,axis=1)[:,None]
        assert peak(normal-frames[:,2])<1e-10
        assert peak(np.einsum("ij,ij->i",X[:,2]-X[:,0],normal))<1e-13
        assert peak(np.linalg.norm(X[:,2]-X[:,3],axis=1)-np.linalg.norm(X[:,1]-X[:,0],axis=1))<1e-13
        f=[r for r in rows(out/"VIRTUAL_WORK.csv") if r["case"]==case]
        num=["total_J","mean_J","fluct_J","along_J","across_J","interaction_J"]
        wf=[r for r in allwork if r["case"]==case]
        assert len(wf)==52*4*6
        for r in wf:
            a,b,c,d,e,g=[float(r[j]) for j in num]
            assert max(abs(a-b-c),abs(c-d-e-g))<1e-10
            if r["zone"]=="all":
                field=next(x for x in f if x["field"]==r["field"])
                assert abs(a-float(field["Gauss_"+r["block"]+"_J"]))<1e-10
        v=sum(abs(float(x["fluct_J"])) for x in wf if x["zone"]=="all" and x["block"]=="drilling"
              and x["field"] in ids[:4])
        assert abs(v-H["H1"]["abs_fluct_work_J"][q-1])<1e-13
        bands=np.zeros((36,4,4))
        for r in wf:
            if r["zone"].startswith("band_") and r["field"] in ids[:4]:
                bands[int(r["zone"][-2:]),ids.index(r["field"]),blocks.index(r["block"])]=float(r["total_J"])
        changes.append(bands)
        energy=[]
        for j in blocks:
            region=[r for r in rows(out/(j.upper()+"_DECOMPOSITION.csv")) if r["case"]==case]
            assert len(region)==52
            for r in region:
                a,b,c,d,e,g=[float(r[k]) for k in num]
                assert max(abs(a-b-c),abs(c-d-e-g))<1e-12
                assert abs(float(r["total_J_m2"])*float(r["area_m2"])-a)<1e-12
            key=lambda z:next(r for r in region if r["zone"]==z)
            for name in ("clamp","end","small_arc","large_arc","junction_before","junction_after"):
                benchmark=next(r for r in rows(b5/"regions.csv") if r["case"]==case and r["zone"]==name)
                for k in ("s0_m","s1_m"):
                    assert abs(float(benchmark[k])-float(key(name)[k]))<1e-13
                # Preserve raw differences, including cancellation in membrane.
                comparison.append(dict(case=case,zone=name,block=j,archive_J=float(benchmark[j+"_J"]),
                    Gauss_J=float(key(name)["total_J"]),delta_J=float(key(name)["total_J"])-float(benchmark[j+"_J"])))
            energy.append(float(key("all")["total_J"]))
        independently=read(out/"INDEPENDENT.json")[q-1]
        assert peak(np.array(energy)/independently["energy_Simpson_J"]-1)<1e-8
        assert abs(independently["derivative_J"]+2*energy[3])<1e-12
        assert native["recovery"]["distributed_Q12"]=="NOT_VERIFIED_NATIVE_POST"
        assert native["peak_Q_element"]//(5*q*q)==3
    mass=abs(changes[1]-changes[0]).sum((0,1))
    assert peak(mass-H["H3"]["absolute_J"])/PL<1e-8
    assert peak(mass/mass.sum()-H["H3"]["shares"])<1e-8
    C=rows(out/"WORK_CHANGES.csv")
    overlap=sum(min(float(r["shear_weight"]),float(r["couple_weight"])) for r in C)
    assert abs(overlap-H["H3"]["overlap"])<1e-12
    csvout("REGION_COMPARISON.csv",comparison)
    save("TABLES.json",dict(table_rows={p.name:len(rows(p)) for p in sorted(out.glob("*.csv"))},
           Gauss_H3_shares=mass/mass.sum(),overlap=overlap,
           all_energy_vs_Simpson=True,all_180_regions_per_mesh=True,
           B5_six_intervals_matched=True,independent_planarity=True,
           Q12="NOT_VERIFIED_NATIVE_POST"))
