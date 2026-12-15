"""Nine figures drawn from verified tables, SI units, no smoothing."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from tables import inspect_tables
inspect_tables()
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.colors import LinearSegmentedColormap

folder=out/"figures"
folder.mkdir(exist_ok=True)
ink="#142d45"
dull="#52667c"
blue="#13669c"
red="#bd451e"
teal="#00766c"
gold="#c58e20"
pal=[blue,red]
blockcol=[gold,blue,teal,red]
labels=["Membrane","Flexion","Cisaillement","Perçage"]
plt.rcParams.update({"font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False,
    "axes.edgecolor":"#bdc9d5","axes.labelcolor":dull,"ytick.color":dull,"xtick.color":dull,
    "text.color":ink,"axes.titlecolor":ink,"axes.titleweight":"bold","axes.titlesize":11,
    "axes.labelsize":9,"xtick.labelsize":9,"ytick.labelsize":9,"legend.fontsize":9,
    "legend.frameon":False,"lines.linewidth":1.9,"axes.axisbelow":True,"axes.grid":True,
    "grid.color":"#e6ecf1","grid.linewidth":.75,"figure.facecolor":"white","axes.unicode_minus":True})

def base(i,title,subtitle,nr=1,nc=1,h=5.8):
    fig,ax=plt.subplots(nr,nc,figsize=(11.8,h),squeeze=False)
    fig.subplots_adjust(left=.085,right=.97,top=1-1.18/h,bottom=.76/h,hspace=.48,wspace=.31)
    fig.text(.05,1-.23/h,f"QF SOLVER    /    L02–B5a      •      RAASCH     /     {i:02} ",fontsize=9,
             weight="bold",color=teal)
    fig.text(.05,1-.58/h,title,fontsize=17,weight="bold")
    fig.text(.05,1-.86/h,subtitle,fontsize=10,color=dull)
    return fig,ax

def finish(fig,i,name,note):
    fig.text(.05,.13/fig.get_figheight(),note,fontsize=8.5,color=dull)
    fig.savefig(folder/f"{i:02}-{name}.png",dpi=155,metadata={"Software":"QF Solver · B5a"})
    plt.close(fig)

def data(name,q):
    return [r for r in rows(out/(name+".csv")) if r["case"]==level(q)]

def values(table,name):
    return np.array([float(r[name]) if r[name] else np.nan for r in table])

def station_axis(ax,label=True):
    ax.axvline(J,color="#8493a3",lw=1,ls="--")
    ax.set_xlim(0,L)
    ax.set_xticks([0,J,1,1.5,2,2.5,3,L],["0","J","1","1,5","2","2,5","3","L"])
    if label:
        ax.set_xlabel("Abscisse développée s (m)")

def series(ax,x,y,q):
    ax.plot(x,y,color=pal[q-1],label=f"N{q}",lw=1.65 if q==1 else 2,marker="o" if q==1 else None,
            markersize=3.2,markerfacecolor="white",zorder=4 if q==1 else 3)

fig,ax=base(1,"Un crochet courbe formé de rectangles plans",
      "Vue suivant −Z. La génératrice G sort du plan. La normale n est orientée par t × G.",1,2,5.6)
a=ax[0,0]
grid=arrays(1)["xyz"].reshape(37,6,3)[:,0,:2]
a.plot(*grid.T,"o-",ms=3,color=ink)
for i in [0,4,14,24,36]:
    for v,col,lab in zip(axes(station(1)[i])[[0,2]],(blue,red),("t","n")):
        a.annotate("",xy=grid[i]+.27*v[:2],xytext=grid[i],arrowprops=dict(arrowstyle="-|>",color=col,lw=1.6))
        a.text(*(grid[i]+.32*v[:2]),lab,color=col,ha="center",va="center",weight="bold")
a.text(.23,.35,"J",ha="right",weight="bold")
a.text(2.51,-.39," A",va="center",weight="bold")
a.set_aspect("equal")
a.set_xlim(-.15,2.85)
a.set_ylim(-.86,1.21)
a.set(xlabel="X (m)",ylabel="Y (m)")
a.set_title("Géométrie N1 et bases analytiques",loc="left")
a=ax[0,1]
for q in (1,2):
    tab=data("SECTION_ROTATIONS",q)[1:-1]
    series(a,values(tab,"s_m"),values(tab,"fold_deg"),q)
a.axhline(0,color=dull,lw=.8)
a.set_title("Angle signé entre facettes (°)",loc="left")
station_axis(a)
a.legend(loc="upper right")
finish(fig,1,"frames","J marque le raccord tangent à 0,37238 m. Les plis intérieurs passent de +15° à +7,5° et de −4,6875° à −2,34375°.")

fig,ax=base(2,"Quatre torsions physiques, deux contrôles",
    "Valeurs nodales de φ en radians. Les profils sont identiques en abscisse physique sur N1 et N2.",2,2,7)
for i,a in enumerate(ax.flat):
    for q in (1,2):
        s=station(q)
        series(a,s,profile(s)[i],q)
    a.set_title(["T1   Progression sur le crochet","T2   Voisinage du raccord",
                 "T3   Grand arc","T4   Petit arc"][i],loc="left")
    station_axis(a,i>=2)
    a.set_ylim(-.07,1.12)
    if i==0:
        a.legend()
finish(fig,2,"virtual","R impose une rotation rigide autour de +Y, avec travail d’appui. Z est identiquement nul. Aucun autre profil n’est appliqué.")

fig,ax=base(3,"Rotation de section et écart à la rotation nodale",
    "Ajustement sur la trace de déplacement de la génératrice. Les rotations sont exprimées dans la même base analytique.",2,2,7.3)
for q in (1,2):
    tab=data("SECTION_ROTATIONS",q)
    s=values(tab,"s_m")
    for a,v in zip(ax.flat,[values(tab,"fit_t_rad"),values(tab,"theta_t_rad")-values(tab,"fit_t_rad"),
                          values(tab,"theta_n_rad")-values(tab,"fit_n_rad"),values(tab,"nonrigid_rms_m")*1000]):
        series(a,s,1e3*v,q)
for i,a in enumerate(ax.flat):
    a.set_title(["Rotation ajustée autour de t (mrad)","Rotation nodale moyenne − ajustement sur t (mrad)",
                "Rotation nodale moyenne − ajustement sur n (mrad)","Déformation RMS de la section (µm)"][i],loc="left")
    station_axis(a,i>=2)
ax[0,0].legend()
finish(fig,3,"rotations","L’ajustement identifie deux rotations. La rotation autour de G provient exclusivement des DDL de coque.")

cmap=LinearSegmentedColormap.from_list("ocean",["#f2f6f7","#9bdcd5","#37ada5","#117486","#123451"])
for number,field,nom in [(4,"drilling","perçage"),(5,"shear","cisaillement transverse")]:
    fig,ax=base(number,"Densité d’énergie de "+nom,
             "Mêmes 180 empreintes développées. L’intégrale par cellule est divisée par son aire facettisée réelle.",2,1,6.1)
    maps=[]
    for q in (1,2):
        tab=[r for r in data("MACROCELLS",q) if r["block"]==field]
        maps.append((1000*values(tab,"total")/values(tab,"area_m2")).reshape(36,5).T)
    fig.subplots_adjust(right=.855,hspace=.52)
    for i,a in enumerate(ax.flat):
        a.grid(False)
        mesh=a.pcolormesh(station(1),np.linspace(0,B,6),maps[i],cmap=cmap,vmin=0,vmax=np.max(maps),shading="flat")
        a.set_title(f"N{i+1}     •     maximum régional  {maps[i].max():.2f} mJ/m²",loc="left")
        a.set_ylabel("z (m)")
        station_axis(a,i==1)
        a.axvline(J,color=red,lw=1,ls="--")
    bar=fig.colorbar(mesh,cax=fig.add_axes([.88,.18,.016,.59]))
    bar.set_label("mJ/m²")
    finish(fig,number,field,"Même échelle sur les deux cartes. L’abscisse augmente vers la rive chargée. Les valeurs sont des densités régionales sans lissage.")

fig,ax=base(6,"Travaux virtuels signés des quatre blocs",
    "Les profils T sont admissibles et leur travail extérieur est nul. Le panneau de droite agrandit le terme de perçage.",1,2,5.8)
x=np.arange(4)
for q in (1,2):
    tbl=data("VIRTUAL_WORK",q)[:4]
    for j in range(4):
        ax[0,0].bar(x+(j-1.5)*.212+(q-1.5)*.092,values(tbl,blocks[j]+"_J"),.091,color=blockcol[j],
                    alpha=.5 if q==1 else 1,label=labels[j] if q==2 else None)
    ax[0,1].bar(x+(q-1.5)*.29,values(tbl,"drilling_J")*1000,.27,color=pal[q-1],label=f"N{q}")
for i,a in enumerate(ax.flat):
    a.set_xticks(x,ids[:4])
    a.axhline(0,color=ink,lw=.8)
    a.set_title(["Tous les blocs (J)","Perçage seul (mJ)"][i],loc="left")
    a.legend(ncols=2,loc="lower center" if i==0 else "lower right",fontsize=8)
ax[0,0].set_ylim(-5.3,5.1)
finish(fig,6,"work","À gauche, première barre claire pour N1 et seconde barre foncée pour N2. Le signe décrit un travail bilinéaire, sans attribution causale.")

fig,ax=base(7,"La hausse de perçage est portée par les moyennes",
    "Décomposition orthogonale sur chaque empreinte N1. Les fluctuations comprennent les deux directions et leur interaction.",1,2,5.7)
for j,name in enumerate(["DRILLING","SHEAR"]):
    a=ax[0,j]
    tab=[r for r in rows(out/(name+"_DECOMPOSITION.csv")) if r["zone"]=="all"]
    M=values(tab,"mean_J")*1000
    F=values(tab,"fluct_J")*1000
    for v,basev,col,lab in [(M,0*M,blue,"Moyenne"),(F,M,red,"Fluctuation")]:
        a.bar([0,1],v,.54,bottom=basev,color=col,label=lab)
        for k,r in enumerate(v):
            if r>5:
                a.text(k,basev[k]+r/2,f"{r:.2f}",ha="center",va="center",weight="bold",color="white")
    for k in (0,1):
        a.text(k,M[k]+F[k]+1.6,f"Σ  {M[k]+F[k]:.2f}",ha="center",weight="bold")
    a.set_xticks([0,1],["N1","N2"])
    a.set_ylim(0,82)
    a.set_xlim(-.57,1.57)
    a.set_title(["Perçage (mJ)","Cisaillement (mJ)"][j],loc="left")
    if j==1:
        a.legend(loc="upper left",ncols=2)
finish(fig,7,"projection","Les quotients de densité tiennent compte de l’aire de corde. Les barres indiquent les intégrales en mJ, indépendamment du nombre de facettes.")

fig,ax=base(8,"Transfert par les bras de levier et les couples directs",
    "Moment tangent sur la face aval du tronçon amont, au centre de la génératrice. L’équilibre concerne la somme.",2,2,7.3)
for q in (1,2):
    tab=[r for r in data("SECTION_TORSORS",q) if r["side"]=="upstream" and r["block"]=="total"]
    for a,k in zip(ax.flat,["arm_t_Nm","couple_t_Nm","moment_t_Nm","force_G_N"]):
        series(a,values(tab,"s_m"),values(tab,k),q)
for i,a in enumerate(ax.flat):
    a.set_title(["Bras des forces (N·m)","Couples nodaux (N·m)","Moment tangent total (N·m)","Résultante suivant G (N)"][i],loc="left")
    station_axis(a,i>=2)
ax[1,1].set_ylim(0,5.15)
ax[1,1].legend(loc="lower center",ncols=2)
finish(fig,8,"cuts","Les coupes physiques communes donnent le même moment total. Au raccord J, la part des couples passe de 8,61 % à 21,43 %.")

fig,ax=base(9,"Le raccord et les deux arcs répondent différemment",
    "Comparaison par unité d’aire aux mêmes limites physiques. Les voisinages du raccord sont déjà inclus dans leurs arcs.",1,2,6.1)
zones=["clamp","junction_before","junction_after","end","small_arc","large_arc","edge_low","interior","edge_high"]
names=["Encastrement","Amont J","Aval J","Rive chargée","Petit arc","Grand arc","Bord z = 0","Centre","Bord z = B"]
fig.subplots_adjust(left=.135,wspace=.42)
for i,f in enumerate(["DRILLING","SHEAR"]):
    a=ax[0,i]
    for q in (1,2):
        tab={r["zone"]:r for r in data(f+"_DECOMPOSITION",q)}
        a.barh(np.arange(len(zones))+(q-1.5)*.35,[1000*float(tab[z]["total_J_m2"]) for z in zones],
               .32,color=pal[q-1],label=f"N{q}")
    a.set_yticks(range(len(zones)),names)
    a.invert_yaxis()
    a.set_title(["Perçage (mJ/m²)","Cisaillement (mJ/m²)"][i],loc="left")
    a.legend(loc="lower right")
finish(fig,9,"regions","Amont J couvre les 93,10 mm précédents et aval J les 95,59 mm suivants. Chaque bord libre a une largeur de 101,6 mm.")
print("Figures and cross-read:",len(list(folder.glob("*.png"))))
