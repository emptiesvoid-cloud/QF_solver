"""Format saved states only. No product import or mechanical execution."""
import csv
import json
from pathlib import Path
import sys
import shutil
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
root = Path(sys.argv[1])
dest = Path(sys.argv[2]) if len(sys.argv)>2 else HERE
dest.mkdir(exist_ok=True)
colors = ["#166678","#c44824"]
plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,
                     "axes.titleweight":"bold","axes.titlelocation":"left","axes.labelcolor":"#213948",
                     "text.color":"#182f3e","axes.edgecolor":"#96a5ac","grid.alpha":.18})


def read(p):
    return json.loads(p.read_bytes())


def save(p,obj):
    p.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8",newline="\n")


def table(p,rows):
    with p.open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def picture(fig,name):
    fig.savefig(dest/name,dpi=180,bbox_inches="tight",facecolor="white")
    plt.close(fig)


rows = []
all_metrics = []
profiles = []
regions = []
fig,axes = plt.subplots(2,3,figsize=(12,6.6),layout="constrained")
fig.suptitle("Crochet de Raasch   /   Réponse de la ligne médiane",fontsize=16,fontweight="bold")
shape = plt.figure(figsize=(12,5.3),layout="constrained")
shape.suptitle("Déformées MITC4   /   Déplacements amplifiés × 4",fontsize=16,fontweight="bold")
for level in (1,2):
    key = f"B5-N{level}"
    folder = root/key
    out = dest/key
    out.mkdir(exist_ok=True)
    source = root/"models"/key
    for p in [source/"model.json",source/"checks.json",*[folder/n for n in
              ("api.json","metrics.json","strips.csv","nodes.csv","centers.csv","observation.json","export.json")]]:
        shutil.copyfile(p,out/p.name)
    c = read(source/"checks.json")
    m = read(folder/"metrics.json")
    all_metrics.append(m)
    e = m["edge"]
    w,s,b = c["width"],c["small"],c["large"]
    a = dict(np.load(folder/"primary.npz"))
    xyz = a["xyz"].reshape(-1,w+1,3)
    u = a["u"][a["dofs"]].reshape(-1,w+1,6)
    color = colors[level-1]
    direct = np.dot(m["joint"]["direct_couple"],m["joint"]["basis"][0])
    arm = np.dot(m["joint"]["moment_from_forces"],m["joint"]["basis"][0])
    rows.append(dict(case=key,free=c["free"],total=c["total"],api=m["api"]["status"],policy=m["policy"],
                UZ_A_in=e["A_in"],UZ_A_mm=e["A_m"]*1000,reference_in=5.022,relative_error=e["error"],
                accuracy="DIAGNOSTIC" if level==1 else ("PASS" if e["error"]<=.02 else "FAIL"),
                UZ_mid_in=e["center_in"],S4_mid_in=5.02*[.987,.998][level-1],S4R_mid_in=5.02*[.989,.999][level-1],
                mid_relative_error=e["center_abaqus_error"],UZ_mean_nodes_in=e["mean_nodes_in"],
                UZ_mean_integrated_in=e["work_mean_in"],**m["balances"],joint_gap=m["joint"]["max_relative"],
                torque_from_forces_Nm=arm,torque_direct_Nm=direct,torque_total_Nm=direct+arm,
                energy_J=m["energy_J"],work_J=m["work_J"],**{k+"_J":v for k,v in m["components_J"].items()},
                shear_share=m["shear_fraction"],drill_share=m["components_J"]["drilling"]/m["energy_J"],
                peak_Mxy_N=m["peak_Mxy_N"],peak_Q_N_m=m["peak_Q_N_m"],**m["recovery"]["counts"]))
    with (folder/"strips.csv").open() as stream:
        records = list(csv.DictReader(stream))
    dist = np.r_[np.linspace(0,14*np.pi/3,s+1),14*np.pi/3+np.linspace(0,46*5*np.pi/6,b+1)[1:]]*.0254
    mid = (u[:,w//2]+u[:,(w+1)//2])/2
    for i,axis in enumerate(axes.flat):
        axis.plot(dist,mid[:,i]*1000,color=color,marker="o" if level==1 else None,
                  markersize=2.8,lw=1.6,label=key)
        if level==1:
            axis.axvline(dist[s],color="#777777",ls=":",lw=1)
            axis.set_title(["UX · mm","UY · mm","UZ · mm","RX · mrad","RY · mrad","RZ · mrad"][i])
            axis.grid()
            if i>=3:
                axis.set_xlabel("Abscisse développée (m)")
    if level==2:
        axes[0,0].legend(frameon=False)
    profiles.extend([dict(case=key,s_m=d,**dict(zip(["UX_m","UY_m","UZ_m","RX_rad","RY_rad","RZ_rad"],v)))
                     for d,v in zip(dist,mid)])
    for name,start,end in (("clamp",0,level),("junction_before",s-level,s),("junction_after",s,s+level),
                           ("end",s+b-level,s+b),("small_arc",0,s),("large_arc",s,s+b)):
        block = records[start:end]
        regions.append(dict(case=key,zone=name,s0_m=dist[start],s1_m=dist[end],
                            **{k+"_J":sum(float(row[k]) for row in block) for k in ("membrane","bending","shear","drilling")},
                            peak_Mxy_N=max(float(row["Mxy_peak_N"]) for row in block),
                            peak_Q_N_m=max(float(row["Q_peak_N_m"]) for row in block)))
    ax = shape.add_subplot(1,2,level,projection="3d")
    ax.set_title(f"{key}    {w} × {s+b}      UZ(A) = {1000*e['A_m']:.2f} mm",loc="center")
    deformed = xyz+4*u[:,:,:3]
    for grid,shade,alpha in ((xyz,"#84949f",.52),(deformed,color,.93)):
        ax.plot_wireframe(*grid.transpose(2,0,1),color=shade,lw=.62,alpha=alpha,rstride=1,cstride=1)
    ax.scatter(*deformed[-1,-1],color=color,s=18)
    ax.text(*(deformed[-1,-1]+[0.,0.,.11]),"A",weight="bold")
    ax.set(xlim=(-.05,2.7),ylim=(-.65,.95),zlim=(-.12,1.35),xlabel="X (m)",ylabel="Y (m)",zlabel="Z (m)")
    ax.set_box_aspect((2.75,1.6,1.47))
    ax.view_init(elev=25,azim=-60)
    ax.tick_params(labelsize=8)
    ax.legend(handles=[Line2D([0],[0],color="#84949f",label="Initial"),
                       Line2D([0],[0],color=color,label="Déformé")],loc="upper left",frameon=False)
picture(fig,"dofs.png")
picture(shape,"deformed.png")
table(dest/"regions.csv",regions)
table(dest/"profiles.csv",profiles)
change = abs(rows[1]["UZ_A_in"]-rows[0]["UZ_A_in"])/5.022
cross = read(root/"independent.json")
assert abs(change-cross["variation"])<1e-14
for row,level in zip(rows,cross["levels"]):
    assert abs(row["relative_error"]-level["error"])<1e-14
    assert [row["defined"],row["non_coplanar"]]==level["native_masks"]
    row["variation_over_reference"] = change if row is rows[1] else None
table(dest/"results.csv",rows)
save(dest/"results.json",dict(rows=rows,variation=change,variation_pass=change<=.02,
     accuracy_pass=rows[1]["relative_error"]<=.02,levels=all_metrics))
with (dest/"results.csv").open() as f:
    assert list(csv.DictReader(f))==[{k:"" if v is None else str(v) for k,v in r.items()}
                                    for r in read(dest/"results.json")["rows"]]
fig,axes = plt.subplots(2,2,figsize=(11,6.6),layout="constrained")
fig.suptitle("Torsion, cisaillement et énergies par bande de facettes",fontsize=15,fontweight="bold")
for level in (1,2):
    with (root/f"B5-N{level}"/"strips.csv").open() as stream:
        strips=list(csv.DictReader(stream))
    j=14*np.pi/3*.0254
    d = np.r_[np.linspace(0,j,4*level+1),np.linspace(j,3.431247496250772,32*level+1)[1:]]
    for ax,k,label in zip(axes.flat,["Mxy_mean_N","Q_peak_N_m","drilling","shear"],
                            ["Mxy moyen local (N)","Norme maximale de Q (N/m)","Perçage (J/m)","Cisaillement (J/m)"]):
        y = np.array([float(r[k]) for r in strips])
        if k in ("drilling","shear"):
            y /= np.diff(d)
        ax.stairs(y,d,baseline=None,color=colors[level-1],lw=1.6,label=f"N{level}")
        if level==1:
            ax.set_title(label)
            ax.axvline(j,color="#707070",ls=":",label="Raccord")
            ax.grid()
axes[0,0].legend(frameon=False)
for ax in axes[1]:
    ax.set_xlabel("Abscisse développée (m)")
picture(fig,"fields.png")

fig,axes = plt.subplots(1,2,figsize=(10.5,4),layout="constrained")
fig.suptitle("Deux niveaux de maillage   /   Écart à la cible 3D",fontsize=14,fontweight="bold")
dofs = [r["free"] for r in rows]
for ax in axes:
    ax.set_xlabel("DDL libres")
    ax.set_xticks(dofs,["1 296  (N1)","4 752  (N2)"])
    ax.set_xlim(800,5250)
    ax.grid(axis="y")
axes[0].set_ylabel("UZ(A) en pouces")
axes[0].axhspan(5.022*.98,5.022*1.02,color="#c7e8d8",label="Bande ±2 %")
axes[0].axhline(5.022,color=colors[0],ls="--",label="Estimation 5,022")
axes[0].plot(dofs,[r["UZ_A_in"] for r in rows],"o-",color=colors[1],lw=2)
axes[0].legend(frameon=False)
axes[1].set_ylabel("Erreur relative (%)")
axes[1].bar(dofs,[r["relative_error"]*100 for r in rows],width=750,color=colors)
axes[1].axhline(2,color="#25364b",ls="--",label="Seuil N2 de 2 %")
axes[1].legend(frameon=False)
picture(fig,"refinement.png")
