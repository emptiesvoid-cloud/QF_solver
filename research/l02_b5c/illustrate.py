"""Figures and self-contained HTML. Read only the published tables and frozen predictions."""
from pathlib import Path
import base64,csv,math,json,sys
import numpy as np
from threadpoolctl import threadpool_info
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from matplotlib.patches import FancyArrowPatch
assert all(x["num_threads"]==1 for x in threadpool_info())
home=Path(__file__).resolve().parent
out=Path(sys.argv[2])
pic=out/"figures"
pic.mkdir(exist_ok=True)
geo=json.loads((home/"GEOMETRY.json").read_bytes())
ref=json.loads((out/"ORACLE.json").read_bytes())
verdict=json.loads((out/"HYPOTHESES.json").read_bytes())
assert verdict["decision"]=="PERSISTENT_DISCRETE_DIRECTOR_COUPLING"
models=["N1","N2","N3"]
fields=["G1","G2","T1","T2"]
def table(name):
    with (out/(name+".csv")).open(encoding="utf-8",newline="") as s:
        return list(csv.DictReader(s))
rows={(r["model"],r["field"]):r for r in table("ENERGY_SCALING")}
def vals(tag,k): return np.array([float(rows[m,tag][k]) for m in models])
assert len(rows)==80 and len(table("POLARIZED_WORK"))==5120
base=geo["span"]
R=geo["R"]
ink="#132e43"
gray="#4c6374"
muted="#637884"
grid="#d9e3e8"
blue="#006bb1"
teal="#007961"
orange="#c34a19"
violet="#7456ae"
bg="#ffffff"
colors=[blue,teal,violet]
fmt=lambda x: ("0" if abs(x)<1.e-10 else ("%g"%x).replace("-","−").replace(".",","))
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"axes.titlecolor":ink,"axes.titleweight":"bold",
 "axes.labelcolor":ink,"xtick.color":gray,"ytick.color":gray,"axes.edgecolor":grid,"text.color":ink,
 "axes.spines.right":False,"axes.spines.top":False,"figure.facecolor":bg,"axes.facecolor":bg,
 "axes.axisbelow":True,"legend.frameon":False,"legend.fontsize":10,"lines.linewidth":2.2,"axes.labelsize":11,
 "xtick.labelsize":10,"ytick.labelsize":10,"mathtext.fontset":"dejavusans"})
def sheet(index,title,sub,rows=1,cols=2,height=5.5,top=.75,bottom=.18,space=.30):
    fig,ax=plt.subplots(rows,cols,figsize=(12.8,height),squeeze=False)
    fig.subplots_adjust(left=.085,right=.97,top=top,bottom=bottom,wspace=space,hspace=.46)
    fig.text(.028,.944,"B5c   /   %02d"%index,ha="left",va="center",fontsize=11,color=teal,weight="bold")
    fig.text(.152,.944,title,fontsize=18,va="center",weight="bold")
    fig.text(.028,.869 if height<7 else .887,sub,color=gray,fontsize=11.2,va="center")
    for a in ax.flat:
        a.grid(axis="y",color=grid,linewidth=.7)
        a.yaxis.set_major_formatter(FuncFormatter(lambda x,pos:fmt(x)))
        a.xaxis.set_major_formatter(FuncFormatter(lambda x,pos:fmt(x)))
    return fig,list(ax.flat)
def done(fig,key):
    fig.savefig(pic/(key+".png"),dpi=143,metadata={"Software":"L02-B5c"})
    plt.close(fig)
def horizontal(a,y=0,c=ink):
    a.axhline(y,ls=(0,(4,3)),color=c,lw=1.35,zorder=2)
def chord_axis(a):
    a.set_xticks(range(3),["N1\n95,56","N2\n47,79","N3\n23,90"])
    a.set_xlim(-.15,2.18)
    a.set_xlabel("Niveau et corde ℓ (mm)")
def along(a):
    a.set_xlim(0,1)
    a.set_xticks(np.arange(5)/4)
    a.set_xlabel("Abscisse développée s/L")
def title(a,txt):
    a.set_title(txt,loc="left",pad=9,fontsize=12)
def points(a,x,y,c,label,shape="o",**kw):
    a.plot(x,y,marker=shape,ms=6,color=c,label=label,**kw)
def arrow(a,start,end,c):
    a.add_patch(FancyArrowPatch(start,end,arrowstyle="-|>",mutation_scale=12,color=c,lw=1.8,zorder=5))
def load_paths(k):
    z={}
    for r in table(k):
        key=(r["model"],r["field"])
        if key[0] in models and key[1] in fields and r["point"] in ("D","B"):
            z.setdefault(key,[]).append(r)
    for k2 in z:
        z[k2].sort(key=lambda row:(int(row["face"]),float(row["xi"])))
    return z
direct=load_paths("DIRECTOR_COMPARISON")
shear=load_paths("SHEAR_COMPARISON")
bend=load_paths("CURVATURE_COMPARISON")
def profile(data,m,t,key,scale=1.):
    return np.array([float(r[key])*scale for r in data[m,t]]).reshape(-1,2)
def segments(a,x,y,col,label=None,ls="-",lw=2.,alpha=1.):
    for i,(xx,yy) in enumerate(zip(x,y)):
        a.plot(xx,yy,color=col,label=label if i==0 else None,ls=ls,lw=lw,alpha=alpha)
def bandpos(data,m,t):
    return profile(data,m,t,"s_m",1/base)
def xy(q):
    return np.array([np.cos(q),np.sin(q)])
fig,(a,b)=sheet(1,"Un même cylindre, trois longueurs de corde","Vue dans le plan XY. Le parcours est trigonométrique, la génératrice G est dirigée vers le lecteur.",top=.763,bottom=.155,space=.25)
opening=geo["opening"]
theta=np.linspace(0,opening,250)
a.plot(*(R*xy(theta)),color=ink,lw=2.8)
q=np.linspace(0,opening,9)
a.plot(*(R*xy(q)),"o-",ms=4,color=blue,lw=1.1)
for angle in q[::2]:
    arrow(a,R*xy(angle),(R+.155)*xy(angle),teal)
for angle in (q[:-1]+q[1:])/2:
    arrow(a,R*math.cos(opening/16)*xy(angle),(R+.105)*xy(angle),orange)
a.annotate("s = 0",(1.168,0),xytext=(-58,-2),textcoords="offset points",va="center")
a.text(.77,.77,"s = L",ha="left",va="bottom")
a.text(.615,.535,"N(s)   lisse",color=teal,weight="bold")
a.text(.615,.46,"Nf   de facette",color=orange,weight="bold")
a.text(.615,.28,"R = 1,1684 m\nΘ = 37,5°\nB = 101,6 mm",color=ink,fontsize=11,linespacing=1.5)
a.set_aspect("equal")
a.set_xlim(.55,1.43)
a.set_ylim(-.072,.89)
a.axis("off")
title(a,"N1 · huit cordes")
x=np.linspace(-1,1,350)
for k,(m,Nf) in enumerate(zip(models,(8,16,32))):
    h=opening/(2*Nf)
    sag=R*(np.sqrt(1-x*x*math.sin(h)**2)-math.cos(h))*1000
    b.plot(x,sag,color=colors[k],label=m)
    b.text(.015,sag.max()+.021,("%.3f mm"%sag.max()).replace(".",","),color=colors[k],fontsize=10)
b.axhline(0,color=ink,lw=1.6)
b.set_xlabel("Coordonnée centrée sur la corde 2x/ℓ − 1")
b.set_ylabel("Écart normal arc − corde (mm)")
b.set_ylim(-.04,1.12)
b.set_xticks([-1,-.5,0,.5,1])
b.legend(loc="upper left",handlelength=1.5)
title(b,"Flèche géométrique de chaque arc")
done(fig,"01-geometry")
fig,axes=sheet(2,"Le directeur s’approche du continu, sa pente persiste","G1  ·  Variation signée suivant G, en millionièmes. Chaque segment est une facette. Les ruptures sont des sauts de trace.",3,1,7.35,.81,.102)
fig.text(.019,.46,"δd · G   (× 10⁻⁶)",rotation=90,va="center",ha="center",fontsize=12)
for i,(a,m) in enumerate(zip(axes,models)):
    x=bandpos(direct,m,"G1")
    y=profile(direct,m,"G1","R12_Z",1e6)
    segments(a,x,y,colors[i],lw=2.3)
    horizontal(a)
    a.set_ylim(-52,52)
    a.set_yticks([-40,0,40])
    a.set_xlim(0,1)
    a.set_xticks(np.arange(9)/8)
    a.set_title(m+"    ·    "+str(len(x))+" facettes",loc="left",pad=4,fontsize=11)
    a.text(.99,1.04,"RMS   "+("%.4f"%(1e6*vals("G1","director_error_rms")[i])).replace(".",","),
           transform=a.transAxes,ha="right",color=colors[i],weight="bold",fontsize=10.4)
    if i<2: a.tick_params(labelbottom=False)
axes[-1].set_xlabel("Abscisse développée s/L      ·      R0 et R3 se confondent avec la ligne zéro")
done(fig,"02-director")
fig,(a,b)=sheet(3,"La torsion discrète garde une limite non nulle","G1 et G2  ·  Courbure mixte d’ingénieur χ, en 10⁻³ m⁻¹. La surface lisse donne zéro pour les deux rotations normales.",bottom=.218)
x=np.arange(3)
for t,c,s in [("G1",blue,"o"),("G2",teal,"s")]:
    points(a,x,vals(t,"twist_mean_m_inv")*1e3,c,t,s)
horizontal(a)
horizontal(a,-1/R,blue)
horizontal(a,-2/math.pi/R,teal)
a.text(1.0,-.927,"−φ/R",color=blue,ha="center")
a.text(1.,-.633,"−2φ/(πR)",color=teal,ha="center")
a.set_ylim(-1.01,.095)
a.set_ylabel("Moyenne signée (10⁻³ m⁻¹)")
chord_axis(a)
title(a,"Moyennes et limites à rayon fixe")
a.legend(loc="center left",bbox_to_anchor=(0.,.70),ncol=2)
u=np.linspace(0,1,300)
b.plot(u,-np.sin(math.pi*u)/R,color=ink,label="Limite discrète",ls="--",lw=1.7)
for m,c in [("N1",orange),("N3",blue)]:
    segments(b,bandpos(bend,m,"G2"),profile(bend,m,"G2","R2_xz_engineering",1e3),c,m,lw=2.5)
horizontal(b)
along(b)
b.set_ylabel("χ locale (10⁻³ m⁻¹)")
b.set_ylim(-1.12,.065)
b.legend(loc="lower center",ncol=3,fontsize=9.7)
title(b,"G2 · distribution sur la bande")
done(fig,"03-twist")
fig,(a,b)=sheet(4,"Le cisaillement décroît avant comme après attache","G1  ·  R0 = 0. La rotation interpolée sur la corde produit le profil brut. MITC restitue le même champ.",bottom=.218)
for m,c in zip(models,colors):
    y=profile(shear,m,"G1","R1_G",1e6)[0]
    yt=profile(shear,m,"G1","R2_G",1e6)[0]
    xq=np.linspace(0,1,5)
    a.plot([0,1],y,color=c,label=m)
    a.plot(xq,yt[0]+xq*(yt[1]-yt[0]),"o",markerfacecolor="white",ms=5,mew=1.4,color=c)
horizontal(a)
a.set_xlabel("Position x/ℓ dans la première facette")
a.set_ylabel("γ suivant G (× 10⁻⁶)")
a.set_xlim(-.04,1.04)
a.set_ylim(-48,48)
a.legend(loc="upper right",fontsize=9.5)
title(a,"Trait continu brut et cercles MITC")
for k,c,lab,s in [("gamma_jump_peak",orange,"Saut   2φ sin h","o"),("gamma_rms",blue,"RMS   φ sin h / √3","s")]:
    y=vals("G1",k)*1e6
    points(b,np.arange(3),y,c,lab,s)
    for i,v in enumerate(y): b.text(i,v+3.4,("%.2f"%v).replace(".",","),ha="center",color=c,fontsize=10)
b.set_ylim(0,98)
b.set_ylabel("Amplitude (× 10⁻⁶)")
b.legend(loc="upper right",fontsize=10)
chord_axis(b)
title(b,"Saut signé positif et RMS")
done(fig,"04-shear")
fig,axes=sheet(5,"Deux limites pour les énergies physiques du témoin normal","Intégrales sur toute la bande en µJ. Les pointillés indiquent les limites analytiques discrètes. Le perçage est compté à part.",cols=3,space=.30,bottom=.22)
for i,(a,k,lbl,bkey,upper) in enumerate(zip(axes,("shear_J","twist_J","drilling_J"),
        ("Cisaillement","Torsion","Stabilisation de perçage"),(2,1,3),(8.9,3.05,5.25))):
    for t,col,marker in (("G1",blue,"o"),("G2",teal,"s")):
        v=vals(t,k)*1e6
        lim=ref["limits_J"][t][bkey]*1e6
        horizontal(a,lim,col)
        points(a,np.arange(3),v,col,t,marker)
        if i!=0:
            a.text(.95,lim+.064*upper,t+"   →   "+("%.4f"%lim).replace(".",","),ha="center",color=col,fontsize=10)
    if i==0: a.legend(loc="upper right")
    a.set_ylim(-.023*upper,upper)
    chord_axis(a)
    title(a,lbl)
    a.set_ylabel("Énergie (µJ)")
done(fig,"05-energy")
fig,axes=sheet(6,"L’oracle distingue les rotations normales et tangentielles","Même amplitude φ sin(πs/L). Les pointillés montrent la surface lisse R0 et les traits colorés le niveau N3.",rows=2,height=7.6,top=.81,bottom=.10,space=.24)
for j,(tag,col,descr) in enumerate((("G2",teal,"normale"),("T2",blue,"tangentielle"))):
    a=axes[j]
    b=axes[j+2]
    u=np.linspace(0,1,401)
    for k,data,key,scale,axis,exact,yl in [
         (0,direct,"R12_Z",1e3,a,-np.sin(math.pi*u) if j==1 else 0*u,(-1.25,.25) if j==1 else (-.014,.014)),
         (1,bend,"R2_xz_engineering",1e3,b,-math.pi/base*np.cos(math.pi*u) if j==1 else 0*u,(-4.9,4.9) if j==1 else (-1.01,.19))]:
        segments(axis,bandpos(data,"N3",tag),profile(data,"N3",tag,key,scale),col,"N3",lw=2.7)
        axis.plot(u,exact,"--",lw=1.5,color=ink,label="R0")
        axis.set_ylim(*yl)
        along(axis)
    a.set_xlabel("")
    a.set_ylabel("δd · G (× 10⁻³)")
    b.set_ylabel("χ (10⁻³ m⁻¹)")
    title(a,tag+"  ·  Rotation "+descr)
    title(b,tag+"  ·  Torsion")
done(fig,"06-tangential")
assert len(list(pic.glob("*.png")))==6
# Offline standalone presentation. No links to CDNs, remote fonts or dynamic fetches.
import importlib.util
spec=importlib.util.spec_from_file_location("page",home/"page.py")
page=importlib.util.module_from_spec(spec)
spec.loader.exec_module(page)
page.render(out,rows,ref,verdict)
print("Six plots, three discretizations, two controls, 80 states, self-contained HTML")
