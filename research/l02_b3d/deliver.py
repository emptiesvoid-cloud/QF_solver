"""Produce readable comparisons and plots from archived and refined outputs."""
import csv
import json
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.lines import Line2D
import numpy as np

def load(path):
    return json.loads(path.read_bytes())

def rows(path):
    with path.open(encoding="utf-8",newline="") as stream:
        return list(csv.DictReader(stream))

def table(path,items):
    names=list(dict.fromkeys(k for row in items for k in row))
    with path.open("x",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=names,lineterminator="\n")
        writer.writeheader()
        writer.writerows(items)

def write(path,result):
    path.write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8",newline="\n")

CASES=("AC80","DAM80")
COLORS=("#156677","#a34724")
plt.rcParams.update({"figure.facecolor":"white","axes.spines.top":False,"axes.spines.right":False,
 "axes.axisbelow":True,"font.size":11,"axes.grid":True,"grid.color":"#dce6e8","axes.titleweight":"bold",
 "axes.titlelocation":"left","axes.labelcolor":"#1d3345","axes.titlecolor":"#1d3345","xtick.color":"#1d3345",
 "ytick.color":"#1d3345","lines.linewidth":2.1})

def load_cases(source):
    rows={}
    for tag in CASES:
        b=source/"input/campaign/phaseB"/tag
        a=source/"fields"/tag
        j=source/"solves"/tag
        rows[tag]=dict(before=b,after=a,algebra=load(j/"summary.json"), audit=load(source/"audits"/tag/"audit.json"),
            pre=load(b/"review.json")["metrics"],post=load(a/"comparison.json"),
            check=load(source/"check"/tag/"check.json"),operator=load(source/"check"/tag/"operators.json"),
            pre_diag=load(b/"diagnostic.json"))
    return rows

def metrics(out,cases):
    history=[];correction=[];fields=[];regional=[];parts=[];diagnostic=[]; hypotheses={}
    for k,d in cases.items():
        a=d["algebra"]
        for row in a["rows"]:
            history.append(dict(id=k,**row))
        q=d["post"]["quadratic"]
        correction.append(dict(id=k,**q,eta_u=a["relative_delta_l2"],shift_energy=a["energy"],
            dual=a["dual"],energy_norm=a["energy_distance"],identity_gap=a["energy_identity_relative"],
            Q2_over_S_deltaK=d["post"]["metrics"]["energy_Q_over_K"],
            Q_delta_operator_relative_gap=d["operator"]["gap_Q_relative_to_delta"],
            B1_initial_archive=d["audit"]["historical_B1"],
            B1_initial_global_extended=d["audit"]["global_B1_dyadic"],
            B1_final_global_extended=a["corrected_global_B1"],
            seconds_factor=a["factor_seconds"],seconds_load=a["load_seconds"],
            seconds_fields=d["post"]["seconds"],seconds_readback=d["check"]["seconds"]))
        for phase,tab in (("initial",d["pre"]),("corrected",d["post"]["metrics"])):
            if phase=="initial":
                m=dict(center_m=tab["center_m"],error_center=tab["err_center"],w_rel=tab["err_w"],
                    work_J=tab["work_J"],work_rel=tab["err_work"],M_rel=tab["err_M"],Q_rel=tab["err_Q"],
                    Ub=tab["Ub"],Us=tab["Us"],Um=tab["Um"],Ud=tab["Ud"],
                    Q_interior25=tab["B2_interior_relative"],Q_interior50=tab["B4_interior_relative"],Q_core=tab["B2_core_relative"],
                    Q_checker=tab["checker"],band_part=tab["A1_band_share"],
                    **{n:tab[n] for n in ("p_rms","r_rms","delta_rms","corner_rms","internal_rms","station","within","between","cell_mean","perp")},
                    residual_B1=d["audit"]["historical_B1"],
                    residual_extended_global=d["audit"]["global_B1_dyadic"],residual_extended_reduced=a["rows"][0]["B1"],
                    backward_normwise=a["rows"][0]["normwise"],backward_componentwise=a["rows"][0]["componentwise"])
                reg=load(d["before"]/"regional.json")
                g=d["pre_diag"]["groups"]
                phases=d["pre_diag"]["phases"]
            else:
                z=d["post"]
                m=dict(center_m=z["center_m"],error_center=z["errors"]["centre"],w_rel=z["errors"]["w"],
                    work_J=z["work"],work_rel=z["errors"]["work"],M_rel=z["errors"]["M"],Q_rel=tab["Q"],**z["energies"],
                    Q_interior25=tab["Q_interior25"],Q_interior50=tab["Q_interior50"],Q_core=tab["Q_core"],
                    Q_checker=tab["checker"],band_part=tab["band_part"],
                    **{n:tab[n] for n in ("p_rms","r_rms","delta_rms","corner_rms","internal_rms","station","within","between","cell_mean","perp")},
                    residual_B1=a["corrected_global_B1"],
                    residual_extended_global=a["corrected_global_B1"],residual_extended_reduced=a["rows"][-1]["B1"],
                    backward_normwise=a["rows"][-1]["normwise"],backward_componentwise=a["rows"][-1]["componentwise"])
                reg=load(d["after"]/"regional.json")
                g=z["groups"]
                phases=z["phase"]
            for w in ("w50","w80","w90"):
                for key in ("lower_m","upper_m","lower_h","upper_h","before","after"):
                    m[w+"_"+key]=reg["widths"][w][key]
            m.update({ax+"_neighbor_retained":g[ax]["retained"] for ax in ("x","y")})
            m.update({name+"_"+p:values[p] for name,values in phases.items() for p in ("ax","ay","relative")})
            fields.append(dict(id=k,state=phase,**m))
            directory=d["before"] if phase=="initial" else d["after"]
            regional.extend(dict(id=k,state=phase,**{x:v for x,v in t.items() if x!="id"})
                for t in rows(directory/"regions.csv"))
            parts.extend(dict(id=k,state=phase,**{x:v for x,v in t.items() if x!="id"})
                for t in rows(directory/"rotation_zones.csv"))
        for phase,key in (("initial","initial_extended"),("corrected","final_extended")):
            for comp,vals in a[key].items():
                diagnostic.extend(dict(id=k,state=phase,dof=comp,region=region,**record) for region,record in vals.items())
        pre,post=fields[-2:]
        brackets=all(pre[w+"_"+bound]==post[w+"_"+bound] for w in ("w50","w80","w90") for bound in ("lower_m","upper_m"))
        stable_bands=abs(pre["band_part"]-post["band_part"])<=.01
        stable_checker=abs(pre["Q_checker"]-post["Q_checker"])<=.01
        satisfactory=a["corrected_global_B1"]<=1e-10 and a["rows"][-1]["B1"]<=1e-10
        stable_steps=len(d["post"]["correction_q"])>=3 and max(z["delta_Q_relative"] for z in d["post"]["correction_q"][-2:])<=1e-8
        delta_percent=100*(post["Q_rel"]-pre["Q_rel"])
        hypotheses[k]=dict(adequate_empirical_reference=satisfactory and stable_steps and d["check"]["dyadic_fma_exact"],
           rho=q["rho"],delta_percentage_points=delta_percent,brackets_equal=brackets,stable_bands=stable_bands,
           stable_checker=stable_checker,stable_steps=stable_steps,above_10=post["Q_rel"]>.1)
    ranking=fields[1]["Q_rel"]<fields[3]["Q_rel"]
    a,b=hypotheses.values()
    tiny=ranking and all(d["adequate_empirical_reference"] and d["rho"]<=.01 and
        abs(d["delta_percentage_points"])<=.5 and d["brackets_equal"] and d["stable_bands"] and d["stable_checker"] for d in (a,b))
    tests=dict(H1="CONFIRMÉE DANS LE PÉRIMÈTRE" if tiny else "NON TRANCHÉE",
        H2="RÉFUTÉE DANS LE PÉRIMÈTRE" if tiny else "NON TRANCHÉE",
        H3="CONFIRMÉE DANS LE PÉRIMÈTRE" if tiny and fields[1]["band_part"]>.5 else "NON TRANCHÉE",
        H4="CONFIRMÉE DANS LE PÉRIMÈTRE" if tiny and fields[3]["Q_checker"]>.5 else "NON TRANCHÉE",
        H5="CONFIRMÉE DANS LE PÉRIMÈTRE" if all(z["above_10"] for z in (a,b)) else "NON TRANCHÉE",
        ranking=ranking,cases=hypotheses,forward_certified=False)
    write(out/"HYPOTHESES.json",tests)
    for name,obj in [("RESIDUAL_HISTORY",history),("ALGEBRAIC_CORRECTION",correction),
       ("FIELD_COMPARISON",fields),("REGIONAL_METRICS",regional),("ROTATIONS",parts),("RESIDUAL_ZONES",diagnostic)]:
        table(out/(name+".csv"),obj)
    return fields

def finish(fig,out,name):
    fig.savefig(out/(name+".png"),dpi=165,bbox_inches="tight")
    plt.close(fig)

def history_plot(out,cases):
    fig,ax=plt.subplots(figsize=(8,4.7),layout="constrained")
    ax.set(title="Convergence sur les matrices archivées",xlabel="Substitutions de correction",ylabel="Résidu normalisé")
    for color,(tag,d) in zip(COLORS,cases.items()):
        h=d["algebra"]["rows"]
        i=[x["step"] for x in h]
        ax.semilogy(i,[x["B1"] for x in h],"o-",label=tag+" · somme dyadique",color=color)
        ax.semilogy(i,[x["B1_single_csr"] for x in h],"s--",color=color,alpha=.72,label=tag+" · CSR, un vecteur")
        ax.scatter([i[-1]],[d["algebra"]["corrected_global_B1"]],marker="D",s=60,color=color,edgecolor="black",zorder=8)
    ax.axhline(1e-10,ls=":",color="#414c55",label="Cible 10⁻¹⁰")
    ax.set_xticks(range(4))
    handles, labels=ax.get_legend_handles_labels()
    handles.append(Line2D([],[],marker="D",color="#28384d",linestyle="None"))
    labels.append("Matrice globale corrigée")
    ax.legend(handles,labels,loc="lower left",frameon=False,ncol=2,fontsize=9)
    finish(fig,out,"residus")

def facet_plots(out,cases):
    arrays={}
    for tag,d in cases.items():
        with np.load(d["after"]/"propagation.npz") as v:
            arrays[tag]=dict(v)
    def grid(name,head,quantity,attribute,scale,cols,cm,signed):
        fig,ax=plt.subplots(2,2,figsize=(10,8.2),layout="constrained")
        fig.suptitle(head,weight="bold",fontsize=17)
        datasets=[]
        for tag,z in arrays.items():
            for n in cols:
                vals=z[n]
                vals=quantity(vals,attribute)*scale
                datasets.append((tag,n,vals,z["xyz"][z["conn"],:2]))
        cap=max(abs(z).max() for _,_,z,_ in datasets)
        for a,(tag,n,z,vertices) in zip(ax.ravel(),datasets):
            pc=PolyCollection(vertices,array=z,cmap=cm,clim=(-cap if signed else 0,cap),edgecolors="none",antialiased=False)
            a.add_collection(pc)
            names=dict(mean0="Initial",mean_ref="Corrigé",mean_delta="Correction, XY")
            a.set(xlim=(0,1),ylim=(0,.8),xlabel="x (m)",ylabel="y (m)",aspect="equal")
            a.set_title(tag+" · "+(names[n] if n!="mean_delta" else ("ΔQx" if a in ax[:,0] else "ΔQy")))
            a.grid(False)
        fig.colorbar(pc,ax=ax,label=("N/m" if scale==1 else "10⁻¹¹ N/m"),shrink=.8)
        finish(fig,out,name)
    grid("cisaillement","Cisaillement moyen sur chaque triangle",lambda v,i:np.linalg.norm(v,axis=1),
         0,1,("mean0","mean_ref"),"viridis",False)
    fig,ax=plt.subplots(2,2,figsize=(10,8.2),layout="constrained")
    fig.suptitle("Cisaillement signé transmis par la correction",weight="bold",fontsize=17)
    cap=max(abs(z["mean_delta"]).max() for z in arrays.values())*1e11
    for (tag,z),panel in zip(arrays.items(),ax):
        for j,a in enumerate(panel):
            pc=PolyCollection(z["xyz"][z["conn"],:2],array=z["mean_delta"][:,j]*1e11,cmap="RdBu_r",clim=(-cap,cap),
                 edgecolors="none",antialiased=False)
            a.add_collection(pc)
            a.set(xlim=(0,1),ylim=(0,.8),xlabel="x (m)",ylabel="y (m)",aspect="equal")
            a.set_title(tag+" · ΔQ"+("x","y")[j])
            a.grid(False)
    fig.colorbar(pc,ax=ax,label="10⁻¹¹ N/m",shrink=.8)
    finish(fig,out,"delta-q")
    fig,ax=plt.subplots(2,3,figsize=(12,7.3),layout="constrained")
    fig.suptitle("Déplacement et rotations nodales dus à la correction",fontsize=16,weight="bold")
    for j,key in enumerate((2,3,4)):
        cap=max(abs(z["corner_delta_split"][:,key]).max() for z in arrays.values())*1e15
        for (tag,z),a in zip(arrays.items(),ax[:,j]):
            col=z["corner_delta_split"][:,key].reshape(81,65).T*1e15
            p=a.imshow(col,cmap="RdBu_r",origin="lower",extent=[0,1,0,.8],
                vmin=-cap,vmax=cap,interpolation="nearest")
            a.set(title=tag+" · "+("Δw","ΔRX","ΔRY")[j],xlabel="x (m)",ylabel="y (m)")
            a.grid(False)
        fig.colorbar(p,ax=ax[:,j],orientation="horizontal",label="10⁻¹⁵ "+("m" if j==0 else "rad"),fraction=.075)
    finish(fig,out,"cinematique")

def comparisons(out,cases,fields):
    fig,ax=plt.subplots(1,2,figsize=(11,4.9),layout="constrained")
    for canvas,metric,title in zip(ax,("Q_rel","Q_interior25"),("Plaque entière","Intérieur à 25 mm")):
        for i,k in enumerate(CASES):
            v=[100*z[metric] for z in fields if z["id"]==k]
            canvas.bar(np.array([0,1])+i*3,v,color=[COLORS[i],"white"],edgecolor=COLORS[i],linewidth=2,width=.76)
        canvas.axhline(10,ls=":",color="#444")
        canvas.set_xticks([0,1,3,4],["AC\ninitial","AC\ncorrigé","DAM\ninitial","DAM\ncorrigé"])
        canvas.set(title=title,ylabel="Erreur L² relative (%)",ylim=(0,82))
        canvas.text(.14,11.8,"Limite globale B1",fontsize=9,color="#555")
    finish(fig,out,"comparaison")
    fig,ax=plt.subplots(1,2,figsize=(12,4.9),layout="constrained")
    for (tag,d),color in zip(cases.items(),COLORS):
        before=rows(d["before"]/"distance.csv")
        after=rows(d["after"]/"distance.csv")
        mm=1000*np.array([0.]+[float(v["hi_m"]) for v in after])
        for z,phase,ls in ((before,"initial","-"),(after,"corrigé","--")):
            ax[0].plot(mm,[0.]+[100*float(v["cumulative"]) for v in z],label=tag+" "+phase,ls=ls,color=color)
        shift=100*np.abs(np.array([float(w["cumulative"])-float(v["cumulative"]) for v,w in zip(before,after,strict=True)]))
        ax[1].semilogy(mm[1:],np.where(shift>0,shift,np.nan),color=color,label=tag)
    ax[0].set(title="Part cumulée depuis le bord",xlabel="Distance (mm)",ylabel="% de l’erreur quadratique")
    ax[1].set(title="Écart de cumul après correction",xlabel="Distance (mm)",ylabel="Écart absolu (points de %)")
    ax[0].legend(frameon=False);ax[1].legend(frameon=False)
    finish(fig,out,"profils")
    fig,ax=plt.subplots(1,2,figsize=(11,4.7),layout="constrained")
    region=[d["post"]["quadratic"] for d in cases.values()]
    i=np.arange(2)
    for offset,label,key,c in [(-.25,"Erreur initiale","E0","#156677"),(0,"Interférence en valeur absolue","twice_inner","#a34724"),
        (.25,"Perturbation au carré","delta2","#40506f")]:
        ax[0].bar(i+offset,[abs(r[key]) for r in region],width=.22,label=label,color=c)
    ax[0].set(yscale="log",title="Trois termes dans l’intégrale",ylabel="Échelle logarithmique (N²)")
    ax[0].set_xticks(i,CASES);ax[0].legend(loc="upper center",bbox_to_anchor=(.5,-.08),frameon=False,fontsize=8)
    ax[1].bar(i,[r["twice_inner"]*1e14 for r in region],color=COLORS)
    ax[1].axhline(0,color="#202a36",linewidth=.9)
    ax[1].set_xticks(i,CASES)
    ax[1].set(title="Signe de l’interférence",ylabel="2⟨e₀, ΔQ⟩ (10⁻¹⁴ N²)")
    finish(fig,out,"interference")

def run(source,out):
    out.mkdir(exist_ok=False,parents=True)
    cases=load_cases(source)
    result=metrics(out,cases)
    history_plot(out,cases)
    facet_plots(out,cases)
    comparisons(out,cases,result)
    print("B3d tables and seven figures",out.name,flush=True)
if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
