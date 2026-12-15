"""Self-contained HTML, embedded figures and accessible three-state comparison."""
from html import escape
import json
import base64

def render(out,figures,angles,check):
    def val(x,d=5):
        return f"{float(x):.{d}f}".replace(".",",").replace("-","−")
    tabs=[]
    for r in angles:
        tabs.append(dict(tag=r["geometry"],half=val(r["h_deg"],6)+"°",
             turn=val(r["signed_turn_deg"],6)+"°",jump=val(float(r["jump"])*1e6,4),
             curvature=val(float(r["twist_m_inv"])*1e3,6),
             values=[val(float(r[k+"_J"])*1e6,6) for k in ("membrane","bending","shear","drilling")]))
    def image(k):
        rec=figures[k-1]
        encoded=base64.b64encode((out/rec["path"]).read_bytes()).decode()
        return ('<figure><img alt="'+escape(rec["title"]+". "+rec["note"],quote=True)+
                '" src="data:image/png;base64,'+encoded+'"></figure>')
    names=["Mouvements rigides","Projection des rotations","Cisaillement brut","Cisaillement MITC",
           "Saut à la génératrice","Courbure de torsion","Indicateur de perçage",
           "Énergie membranaire","Énergie de flexion","Énergie de cisaillement",
           "Énergie de perçage","Fermeture du travail virtuel","Accord à l’oracle"]
    keys=list(next(iter(check.values())))
    verdicts="".join("<tr><th>"+name+"</th>"+"".join(
        '<td class="pass">PASS</td>' if not info[k]["failed"] else '<td>FAIL</td>'
        for info in check.values())+"</tr>" for name,k in zip(names,keys))
    summary="".join("<tr><th>"+z["tag"]+"</th><td>"+z["half"]+"</td><td>"+z["jump"]+
                "</td><td>"+z["curvature"]+"</td>"+"".join("<td>"+v+"</td>" for v in z["values"])+"</tr>" for z in tabs)
    count=sum(d["checks"] for info in check.values() for d in info.values())
    text="""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>QF Solver · L02-B5b · Deux facettes MITC4</title>
<style>
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:70px}body{margin:0;color:#122f43;background:#f3f6f7;font:17px/1.58 system-ui,Segoe UI,sans-serif}
article,header>div,nav>div,footer>div{max-width:1120px;padding-inline:clamp(16px,5vw,62px);margin:auto}
header{background:#102e43;color:#f5fbff;padding:52px 0 42px;border-top:6px solid #45c2b2}header p{max-width:850px;color:#dce7ec;font-size:1.07rem}
h1,h2,h3{letter-spacing:-.034em;line-height:1.13;text-wrap:balance}h1{font-size:clamp(2rem,4.6vw,3.55rem);max-width:960px;margin:17px 0}
h2{font-size:clamp(1.6rem,3vw,2.1rem);margin:.42em 0 .7em}h3{font-size:1.22rem}p,li{max-width:88ch}
small,.step{font-size:.77rem;letter-spacing:.13em;font-weight:720;text-transform:uppercase}.step{color:#08695f}
header small{color:#82e0d1}nav{background:white;border-bottom:1px solid #d5e0e5;position:sticky;top:0;z-index:5}
nav>div{display:flex;gap:22px;overflow-x:auto}nav a{white-space:nowrap;font-size:.88rem;color:#20465f;text-decoration:none;padding:14px 0;font-weight:650}
a{color:#08665d}a:hover{text-decoration:underline}section{margin:48px 0}article p{color:#29455a}
figure{margin:22px 0;background:white;box-shadow:0 2px 6px #19344b0a;border:1px solid #d3dfe4;border-radius:12px;overflow:hidden}
img{display:block;width:100%;height:auto}.box{border-left:4px solid #bf501d;background:#fff2e8;padding:16px 21px;color:#743312;margin:19px 0}
.panel{padding:24px;border-radius:12px;background:white;border:1px solid #d4dfe4}.controls{display:flex;flex-wrap:wrap;gap:9px}
button{color:#183d54;border:1px solid #bacbd4;background:#fff;font:650 .92rem system-ui;cursor:pointer;border-radius:6px;padding:.65rem 1rem}
button[aria-pressed=true]{background:#087365;color:white;border-color:#087365}button:focus-visible,a:focus-visible{outline:3px solid #c55513;outline-offset:3px}
.metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;margin-top:22px}
.metric{border-top:2px solid #cfe2e6;padding-top:12px}.metric b{display:block;font-variant-numeric:tabular-nums;font-size:clamp(1.3rem,2.6vw,1.9rem)}
.metric span{font-size:.88rem;color:#53697a}.equation{background:#e2f1f0;font:1.15rem/1.6 Georgia,serif;padding:16px 20px;border-radius:8px;color:#124c49}
.scroll{overflow:auto;background:white;border:1px solid #d4dfe4;border-radius:10px;margin:20px 0}
table{width:100%;border-collapse:collapse;font-size:.88rem;font-variant-numeric:tabular-nums;white-space:nowrap}
th,td{text-align:right;padding:10px 12px;border-bottom:1px solid #e1eaee}th:first-child{text-align:left}thead{background:#e4edf1}tbody th{font-weight:550}
.pass{color:#046959;font-size:.8rem;font-weight:720}footer{background:#102e43;color:#dbe7ec;padding:24px 0;font-size:.88rem}
code{font-size:.88em;overflow-wrap:anywhere}figcaption{font-size:.83rem;color:#526373}
@media(max-width:640px){.metrics{grid-template-columns:1fr}.panel{padding:15px}body{font-size:16px}header{padding:32px 0}section{margin:33px 0}}
@media print{body{background:white;font-size:11pt}nav,.controls,.panel{display:none}header{color:#102e43;background:white;padding:8px 0}header p,header small{color:#102e43}
section{margin:20px 0}figure,table,.box,.equation{break-inside:avoid}h2,h3{break-after:avoid}.scroll{overflow:visible}table{font-size:8pt}td,th{padding:4px}}
</style></head>
<body><header><div><small>QF Solver 0.3.0　 /　 L02-B5b　 /　 MITC4</small>
<h1>Comment une rotation normale se transmet entre deux facettes</h1>
<p>Quand les plans forment un angle, une rotation normale à la section centrale acquiert une composante tangentielle sur chaque facette. Elle produit un cisaillement de signes opposés et une torsion de même signe. Ces effets sont présents avant l’interpolation MITC.</p>
<small>3 géométries　 ·　 6 familles　 ·　 0 résolution　 ·　 route expérimentale</small></div></header>
<nav><div><a href="#resultats">Mesures</a><a href="#montage">Montage</a><a href="#transfert">Projection et attache</a>
<a href="#energies">Énergies</a><a href="#directeur">Directeur</a><a href="#verdict">Verdicts</a></div></nav>
<article>
<section id="resultats"><span class="step">01　/　Comparer les trois états PLUS</span><h2>Un angle isolé à dimensions constantes</h2>
<p>Pour une amplitude de +1 mrad sur les deux nœuds centraux, choisir le pli à examiner. La corde, la largeur, l’épaisseur, les propriétés et le perçage historique sont fixes.</p>
<div class="panel"><div class="controls" role="group" aria-label="Configuration">
<button data-i="0" aria-pressed="false">FLAT</button><button data-i="1" aria-pressed="true">FOLD-N1</button><button data-i="2" aria-pressed="false">FOLD-N2</button></div>
<div class="metrics" aria-live="polite">
<div class="metric"><span>Demi-angle signé</span><b id="half">−2,343750°</b></div>
<div class="metric"><span>Saut lié × 10⁻⁶</span><b id="jump">−81,7895</b></div>
<div class="metric"><span>Torsion × 10⁻³ m⁻¹</span><b id="curvature">0,427936</b></div></div>
<p id="interpretation"></p></div>
<div class="scroll"><table><thead><tr><th>État</th><th>h</th><th>Saut ×10⁻⁶</th><th>χxy ×10⁻³ m⁻¹</th><th>Membrane</th><th>Flexion</th><th>Cisaillement</th><th>Perçage</th></tr></thead><tbody>@@SUMMARY@@</tbody></table></div>
<p>Les quatre dernières colonnes donnent les énergies des deux éléments en µJ. La flexion de PLUS est entièrement torsionnelle.</p></section>
<section id="montage"><span class="step">02　/　Géométrie et prescriptions</span><h2>Une rotation globale unique sur l’arête</h2>
<p>Le repère central est (t, G, n) = (+X, +Z, −Y). Les demi-angles du grand arc sont signés selon B5a. La corde et la largeur de l’élément 20 du niveau N1 sont conservées même pour FOLD-N2.</p>
@@FIG1@@@@FIG2@@
<p>Les six mouvements rigides, le champ nul et les variantes opposée, doublée et superposée à une rotation rigide contrôlent l’objectivité et la linéarité. Deux champs complètent cette famille d’essais.</p>
@@FIG3@@</section>
<section id="transfert"><span class="step">03　/　Origine du couplage</span><h2>La projection suffit pour le témoin PLUS</h2>
<div class="equation">p = −φ λ sin δ　　 r = φ λ cos δ<br>γᵧ = a cos δ + b sin δ　　 Δγᵧ = 2b sin h</div>
<p>λ vaut 1 sur l’arête commune et 0 sur l’arête extérieure. Pour PLUS, a = 0 et b = φ. Le cisaillement brut est déjà linéaire suivant la corde et constant sur la largeur. L’attache retrouve exactement cette forme.</p>
@@FIG4@@
<p>Avec COMP, la translation U = −φ z t annule b à la génératrice alors que le perçage d y reste égal à φ cos h / 2. FILTER isole une autre situation. La rotation tangente varie dans la largeur et le cisaillement brut s’annule aux milieux d’attache. Le cisaillement lié devient nul sur toute la facette.</p>
@@FIG5@@@@FIG6@@</section>
<section id="energies"><span class="step">04　/　Bilan à DDL prescrits</span><h2>Les trois facteurs d’intégration de PLUS</h2>
<div class="equation">E cisaillement = Dₛ A φ² sin² h / 3<br>E torsion = Dᵦ₃₃ A φ² sin² h / ℓ²<br>E perçage = kᵈ A φ² cos² h / 3</div>
<p>A est l’aire d’un seul rectangle. À angle nul, seule subsiste la stabilisation de perçage. Sur FOLD-N1, la compensation de trace ajoute 4,14943 mJ de membrane. En cisaillement, le coût de son extension de +5,79255 µJ est compensé par un terme croisé de −5,79255 µJ.</p>
@@FIG7@@
<p>Les 2 028 comparaisons de travaux par bloc couvrent toutes les paires ordonnées de champs. Les actions aux nœuds prescrits peuvent être non nulles. Chaque bloc respecte l’équilibre en force et en moment sur chaque élément.</p></section>
<section id="directeur"><span class="step">05　/　Deux interprétations physiques</span><h2>Pli réel ou approximation d’une surface lisse</h2>
<p>Pour un directeur lisse N, la variation (φ N) × N est nulle. Dans un pli physique, les normales des deux faces sont distinctes et la rotation commune peut faire varier leurs directeurs. Sur une approximation facettisée lisse, les mêmes rotations nodales ne conservent donc pas automatiquement la neutralité du champ continu.</p>
@@FIG8@@
<p>À corde fixe, sin h / ℓ tend vers zéro avec h. Sur un arc de rayon constant, 2 sin h / ℓ est la courbure signée, soit −1/R dans le sens du grand arc. Cette seconde limite est analytique. Elle ne représente aucune géométrie supplémentaire évaluée.</p></section>
<section id="verdict"><span class="step">06　/　Vérification et décision</span><h2>@@COUNT@@ comparaisons conformes dans le périmètre prescrit</h2>
<div class="scroll"><table><thead><tr><th>Domaine</th><th>FLAT</th><th>FOLD-N1</th><th>FOLD-N2</th></tr></thead><tbody>@@VERDICTS@@</tbody></table></div>
<p>Les hypothèses H1 à H6 sont confirmées dans leur périmètre. H7 reste partiellement étayée. La seconde implémentation reconstruit les polynômes et les actions au moyen de Simpson, sans importer QF. Le plus grand écart normalisé est de 4,21 × 10⁻¹⁵ au plus pour une limite de 10⁻⁸.</p>
<div class="box"><strong>Réserve historique conservée.</strong> L’écart brut matrice / déformations de membrane N2 de B5a reste un FAIL à 6,4434 × 10⁻⁸. Les échecs de précision B5, la portée expérimentale de MITC4 et le statut NOT_VERIFIED_NATIVE_POST ne changent pas.</div>
<p>Une étude distincte du transport d’un directeur continu serait discriminante. Aucun coefficient n’a été modifié. Aucune causalité globale ni fraction de l’erreur de flèche n’est établie.</p>
<p><a href="PROTOCOL.md">Protocole</a> · <a href="DERIVATION.md">Dérivation</a> · <a href="TRACE.csv">Traces</a> · <a href="ENERGY_BREAKDOWN.csv">Énergies</a> · <a href="VIRTUAL_WORK.csv">Travaux</a> · <a href="EVIDENCE.md">Traçabilité</a></p></section></article>
<footer><div>QF Solver　 /　 L02-B5b　 ·　 B2a historique　 ·　 Étude élémentaire hors équilibre　 ·　 EXPERIMENTAL_ROUTE</div></footer>
<script>
const data=@@DATA@@;
function show(i){
 document.querySelectorAll('button[data-i]').forEach((el,k)=>el.setAttribute('aria-pressed',String(i===k)));
 for(const name of ['half','jump','curvature']) document.getElementById(name).textContent=data[i][name];
 document.getElementById('interpretation').textContent=i===0?'Seul le perçage contribue. Le témoin est plan.':
   'Pour un angle orienté de '+data[i].turn+', les deux facettes stockent '+data[i].values[2]+' µJ en cisaillement et '+data[i].values[3]+' µJ en perçage.';
}
document.querySelectorAll('button[data-i]').forEach(btn=>btn.addEventListener('click',()=>show(+btn.dataset.i)));
show(1);
</script></body></html>"""
    text=text.replace("@@DATA@@",json.dumps(tabs,ensure_ascii=False)).replace("@@VERDICTS@@",verdicts)
    text=text.replace("@@SUMMARY@@",summary).replace("@@COUNT@@",f"{count:,}".replace(","," "))
    for j in range(1,9):
        text=text.replace("@@FIG"+str(j)+"@@",image(j))
    assert "@@" not in text and text.count("data:image/png;base64,")==8
    (out/"REPORT.html").write_text(text+"\n",encoding="utf-8",newline="\n")
