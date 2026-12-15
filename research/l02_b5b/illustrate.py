"""Read the tables, draw the eight figures and produce a self-contained HTML report."""
from pathlib import Path
import base64
import csv
import json
import sys
import numpy as np
from threadpoolctl import threadpool_info
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.lines import Line2D

assert all(t["num_threads"]==1 for t in threadpool_info())
here=Path(__file__).resolve().parent
out=Path(sys.argv[2])
folder=out/"figures"
folder.mkdir(exist_ok=True)
def table(name):
    with (out/(name+".csv")).open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f))
def read(p):
    return json.loads(p.read_bytes())
def column(records,key):
    return np.array([float(r[key]) for r in records])
def pick(records,**kwargs):
    return [r for r in records if all(r[k]==v for k,v in kwargs.items())]

geometry=read(here/"GEOMETRIES.json")
fields=read(here/"PRESCRIBED_FIELDS.json")
cfg=geometry["configs"]
labels=[c["id"] for c in cfg]
angles=table("ANGLE_SCALING")
energies=table("ENERGY_BREAKDOWN")
trace=table("TRACE")
tie=table("TIED_SHEAR")
work=table("VIRTUAL_WORK")
check=read(out/"CHECKS.json")
assert all(v["checks"] and not v["failed"] for q in check.values() for v in q.values())
assert len(table("ERRORS"))==sum(v["checks"] for q in check.values() for v in q.values())
assert len(angles)==3 and len(trace)==39 and len(work)==2028
for z in angles:
    case=z["geometry"]
    line=pick(trace,geometry=case,field="PLUS")[0]
    assert z["jump"]==line["jump"] and z["shear_plus"]==line["plus_mitc"]
    for block in ("membrane","bending","shear","drilling"):
        E=float(pick(energies,geometry=case,block=block,field="PLUS")[0]["native_J"])
        assert float(z[block+"_J"])==E
        W=float(pick(work,geometry=case,block=block,u="PLUS",v="PLUS")[0]["W_J"])
        assert abs(2*E-W)<1e-8*E if E else W==0
        Wm=float(pick(work,geometry=case,block=block,u="PLUS",v="MINUS")[0]["W_J"])
        assert abs(W+Wm)<1e-8*E if E else Wm==0

ink="#102F46"
slate="#506779"
blue="#13669D"
green="#087768"
red="#BC481D"
pale="#E3F3EF"
sky="#E2EFF9"
light="#CDD9E2"
gray="#748493"
palette=[gray,blue,red]
plt.rcParams.update({"font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False,
 "axes.labelcolor":slate,"axes.titlecolor":ink,"axes.edgecolor":light,"text.color":ink,"xtick.color":slate,
 "ytick.color":slate,"font.size":10.5,"axes.titlesize":11,"axes.titleweight":"bold","axes.labelsize":10,
 "legend.fontsize":9,"legend.frameon":False,"axes.grid":True,"axes.axisbelow":True,"grid.color":"#E4EBF0",
 "grid.linewidth":.75,"xtick.labelsize":9,"ytick.labelsize":9,"lines.linewidth":2.2})
figures=[]
def canvas(num,title,sub,panels=2,height=5.1):
    f,axs=plt.subplots(1,panels,figsize=(11.6,height),squeeze=False)
    f.subplots_adjust(left=.085,right=.963,bottom=.78/height,top=1-1.36/height,wspace=.31)
    f.text(.045,1-.23/height,f"QF SOLVER    /    MITC4      ·      L02–B5b      /      {num:02}",weight="bold",color=green,fontsize=9)
    f.text(.045,1-.60/height,title,weight="bold",fontsize=17)
    f.text(.045,1-.89/height,sub,color=slate,fontsize=10)
    figures.append(dict(id=num,title=title,sub=sub))
    return f,axs[0]
def finish(f,key,note):
    label=f"{len(figures):02}-{key}.png"
    path=folder/label
    f.text(.045,.15/f.get_figheight(),note,color=slate,fontsize=8.6)
    f.savefig(path,dpi=145,facecolor="white",metadata={"Software":"QF Solver · B5b"})
    plt.close(f)
    figures[-1].update(path="figures/"+label,note=note)
def arrow(a,start,end,col,lw=2):
    a.annotate("",xy=end,xytext=start,arrowprops=dict(arrowstyle="-|>",lw=lw,color=col,shrinkA=0,shrinkB=0))
def marks(a,xx,yy,col,label=None):
    a.plot(xx,yy,"o-",ms=5,color=col,label=label,mfc="white",mew=1.6)
def centerline(a):
    a.axhline(0,color=slate,lw=.8)
    a.axvline(0,color=slate,ls="--",lw=1)
    a.set_xticks([-1,0,1],["Extérieure −","Commune","Extérieure +"])
def axisbars(a,ser,colors,ylim,fmt=2,unit=""):
    a.bar(np.arange(3),ser,color=colors,width=.55)
    a.axhline(0,color=slate,lw=.8)
    a.set_xticks(range(3),labels)
    a.set_ylim(*ylim)
    for k,v in enumerate(ser):
        offset=(ylim[1]-ylim[0])*.025
        a.text(k,v+offset*(1 if v>=0 else -1),f"{v:.{fmt}f}"+unit,ha="center",
               va="bottom" if v>=0 else "top",color=ink,weight="bold",fontsize=9)

f,ax=canvas(1,"Deux rectangles, une génératrice, six nœuds",
 "Corde de 95,562845 mm et largeur de 101,6 mm dans les trois configurations. Les deux éléments partagent les nœuds 2 et 3.")
a=ax[0]
p=np.array(cfg[1]["xyz_m"])*1000
q=np.c_[p[:,0]+p[:,2]*.34,p[:,2]*.80+p[:,1]*4]
for face,col in zip(cfg[1]["connectivity"],(sky,pale)):
    a.add_patch(Polygon(q[face],closed=True,facecolor=col,edgecolor=ink,lw=1.6))
a.plot(*q[[2,3]].T,lw=3,color=red)
a.scatter(*q.T,c=ink,s=26,zorder=4)
for j,(x,y) in enumerate(q):
    a.text(x,y+(8 if j%2 else -9),str(j),ha="center",va="center",weight="bold")
a.text(-49,-9,"−",ha="center",fontsize=19,color=blue)
a.text(49,-9,"+",ha="center",fontsize=19,color=green)
a.set(xlim=(-130,130),ylim=(-83,74))
a.set_axis_off()
a.set_title("FOLD-N1  ·  projection oblique, relief ×4",loc="left")
a=ax[1]
for j,c in enumerate(cfg):
    xx=np.array(c["xyz_m"])[::2,:2]*1000
    marks(a,xx[:,0],xx[:,1],palette[j],labels[j])
a.set(xlabel="X (mm)",ylabel="Y (mm)",ylim=(-4.4,1.35),xlim=(-105,105))
a.set_title("Profils physiques dans le plan XY",loc="left")
a.legend(loc="upper center",ncols=3,fontsize=8.2)
finish(f,"geometry","La génératrice suit +Z. Les axes du profil ont des échelles différentes. Les angles mesurés proviennent des coordonnées non amplifiées.")

f,ax=canvas(2,"Le trièdre de section est commun aux deux côtés",
 "FOLD-N1 vu suivant −Z. t, G et n forment une base directe. Les flèches utilisent les axes physiques, sans amplification angulaire.")
for j,a in enumerate(ax):
    R=np.array(cfg[1]["faces"][j]["frame"])
    for u,lab in [(np.array([1.,0.]),"t"),(np.array([0.,-1.]),"n")]:
        a.plot([0,1.08*u[0]],[0,1.08*u[1]],"--",color=gray,lw=1.2)
        a.text(*(u*1.14),lab,ha="center",va="center",color=gray,weight="bold")
    for v,lab,color in [(R[0,:2],"tᶠ",blue),(R[2,:2],"nᶠ",red)]:
        arrow(a,[0,0],v,color)
        a.text(*(v*.91+np.array(([0,.13] if j==0 else [0,-.13]) if color==blue else ([.13,0] if j==0 else [-.13,0]))),
               lab,color=color,weight="bold",ha="center",va="center")
    a.scatter([0],[0],facecolors="white",edgecolors=ink,s=88,zorder=5)
    a.scatter([0],[0],color=ink,s=11,zorder=6)
    a.text(-.06,.08,"G",ha="center",color=ink,weight="bold")
    a.set_aspect("equal")
    a.set(xlim=(-.28,1.30),ylim=(-1.26,.32))
    a.set_axis_off()
    a.set_title(("Entrante   δ₋ = +2,34375°","Sortante   δ₊ = −2,34375°")[j],loc="center")
finish(f,"frames","L’angle orienté de la facette entrante vers la sortante est −4,6875°. Les composantes se comparent après transport dans les mêmes axes.")

f,ax=canvas(3,"Rotation intérieure et contrôles de trace",
 "Les trois génératrices sont échantillonnées aux deux extrémités de largeur. La perturbation PLUS ne déplace aucun nœud.",3,4.9)
states=fields["states"]["FOLD-N1"]
for j,(nam,k,title,scale,ticks) in enumerate([
 ("PLUS",4,"PLUS  ·  θₙ (mrad)",-1000,[-1,0,1]),
 ("COMP",0,"COMP  ·  Uₜ (µm)",1e6,[-50.8,0,50.8]),
 ("FILTER",3,"FILTER  ·  θₜ (mrad)",1000,[-1,0,1])]):
    a=ax[j]
    data=np.array(states[nam]["U_theta"])[:,k].reshape(3,2)*scale
    for side,color in enumerate([blue,red]):
        a.plot([-1,0,1],data[:,side],label=["Bas","Haut"][side],color=color,lw=2,ls=["-","--"][side],
               marker=["o","s"][side],mfc="white",ms=6 if side==0 else 4)
    a.set_title(title,loc="left")
    a.set_ylim(-1.26*max(ticks),1.26*max(ticks))
    a.set_yticks(ticks)
    a.set_xticks([-1,0,1],["−","Commune","+"])
    if j==0:
        a.legend(ncols=2,loc="lower center")
finish(f,"fields","Bas et haut désignent z = −B/2 et +B/2. Les deux traces de PLUS coïncident. COMP conserve la rotation de PLUS et lui ajoute une translation.")

f,ax=canvas(4,"Une même rotation donne deux projections tangentielles",
 "PLUS impose +1 mrad autour de n. La composante p change de signe entre facettes. La composante r reste presque égale à 1 mrad.")
a=ax[0]
for j,(m,k) in enumerate([(-1,"Entrante"),(1,"Sortante")]):
    a.bar(np.arange(3)+(j-.5)*.30,m*column(angles,"p_plus")*1e6,width=.28,label=k,color=[blue,red][j])
a.set_xticks(range(3),labels)
a.set_ylim(-53,62)
a.axhline(0,lw=.7,color=slate)
a.set_title("p dans la base de facette (µrad)",loc="left")
a.legend(loc="upper center",ncols=2)
a=ax[1]
axisbars(a,(.001-column(angles,"r_plus"))*1e6,palette,(0,1.04),4)
a.set_title("Écart φ − r des deux côtés (µrad)",loc="left")
finish(f,"projection","Les projections tangentielles de FOLD-N1 valent −40,895 et +40,895 µrad. La rotation prescrite reste un vecteur global unique.")

f,ax=canvas(5,"Une trace nulle ne garantit pas une énergie nulle",
 "FOLD-N1. À gauche, brut et MITC coïncident. À droite, le contrôle FILTER varie dans la largeur et son cisaillement lié s’annule.")
a=ax[0]
for ident,col,marker in [("PLUS",blue,"o"),("COMP",red,"s")]:
    for j,side in enumerate(["minus","plus"]):
        r=pick(tie,geometry="FOLD-N1",field=ident,side=side)
        sub=[next(z for z in r if z["point"]==k) for k in ("D","O","B")]
        a.plot(np.array([-1,-.5,0])+j,column(sub,"tied_y")*1e6,color=col,marker=marker,
                 mfc="white",ms=6,label=ident if not j else None)
a.set_title("Cisaillement γᵧ par corde (×10⁻⁶)",loc="left")
a.set_ylim(-55,64)
centerline(a)
a.legend(loc="upper left",ncols=2)
a=ax[1]
r=pick(tie,geometry="FOLD-N1",field="FILTER",side="plus")
sub=[next(z for z in r if z["point"]==k) for k in ("A","O","C")]
for k,col,label in [("raw_y",blue,"Brut"),("tied_y",red,"MITC")]:
    marks(a,[-1,0,1],column(sub,k)*1000,col,label)
a.set_title("FILTER suivant la largeur (×10⁻³)",loc="left")
a.set_xticks([-1,0,1],["−B/2","Centre","+B/2"])
a.legend(loc="upper right")
finish(f,"shear","Le saut lié de PLUS est −81,789 × 10⁻⁶. COMP déplace le cisaillement vers les deux bords extérieurs et conserve son intégrale quadratique.")

f,ax=canvas(6,"La courbure de torsion garde le même signe sur les deux côtés",
 "Le gradient de p est identique dans les deux rectangles de PLUS. La rotation q est nulle. La courbure mixte est donc −∂p/∂x.")
a=ax[0]
for j,row in enumerate(angles):
    value=float(row["p_plus"])*1e6
    for side in (-1,1):
        a.plot([side,0],[0,side*value],color=palette[j],marker="o",mfc="white",
               label=labels[j] if side<0 else None)
a.legend(loc="upper left",fontsize=8)
a.set_ylim(-52,52)
centerline(a)
a.set_title("Rotation p (µrad) dans chaque facette",loc="left")
a=ax[1]
axisbars(a,column(angles,"twist_m_inv")*1e3,palette,(0,.54),4)
a.set_title("Courbure χₓᵧ (10⁻³ m⁻¹)",loc="left")
finish(f,"twist","La discontinuité de p résulte du changement de base. La dérivée est prise à l’intérieur de chaque facette, sans dériver à travers le pli.")

f,ax=canvas(7,"À corde fixe, les énergies physiques varient avec sin² h",
 "Énergies intégrées sur les deux rectangles pour PLUS. Les trois abscisses sont les seuls demi-angles testés.")
order=[0,2,1]
x=abs(column(angles,"h_deg"))[order]
a=ax[0]
for k,col,lab in [("shear_J",blue,"Cisaillement"),("bending_J",red,"Torsion"),("membrane_J",gray,"Membrane")]:
    a.scatter(x,column(angles,k)[order]*1e6,s=48,color=col,marker={"shear_J":"o","bending_J":"s","membrane_J":"^"}[k],label=lab)
a.legend(loc="upper left")
a.set_ylim(-.12,2.2)
a.set_title("Blocs physiques (µJ)",loc="left")
a=ax[1]
a.scatter(x,column(angles,"drilling_J")[order]*1e9,s=50,color=green)
a.set_ylim(373.25,374.25)
a.set_title("Perçage (nJ)  ·  échelle resserrée",loc="left")
for a in ax:
    a.set_xticks(x,["0","1,171875","2,34375"])
    a.set_xlim(-.18,2.51)
    a.set_xlabel("Amplitude du demi-angle |h| (°)")
finish(f,"energy","Le perçage est proportionnel à cos² h. Le rapport FOLD-N2 / FOLD-N1 vaut 0,250105 pour la flexion et le cisaillement, à dimensions constantes.")

f,ax=canvas(8,"Directeur lisse et directeurs des deux plans",
 "La même perturbation de rotation est appliquée aux deux nœuds communs. Les variations sont projetées sur G, axe global partagé.")
for j,a in enumerate(ax):
    z=pick(table("DIRECTORS"),geometry=labels[j+1])
    val=[float(z[0]["facet_Z"])*1e6,0.,float(z[1]["facet_Z"])*1e6]
    axisbars(a,val,[blue,green,red],(-56,56),3)
    a.set_xticks(range(3),["Plan −","Directeur lisse","Plan +"])
    a.set_title(labels[j+1]+"   ·   ΔN · G (×10⁻⁶)",loc="left")
    a.scatter([1],[0],s=40,c=green,zorder=5)
finish(f,"directors","Pour FLAT, les trois variations sont nulles. La comparaison porte sur la cinématique au raccord, sans oracle de déplacement du crochet.")

from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location("html_report",here/"html_report.py")
renderer=module_from_spec(spec)
spec.loader.exec_module(renderer)
renderer.render(out,figures,angles,check)
print("8 figures, 3 geometries, self-contained illustrated report and CSV checks complete.")
