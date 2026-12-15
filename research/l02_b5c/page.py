"""Small offline HTML renderer for the already measured table."""
from pathlib import Path
import base64, json
def render(out,rows,ref,verdict):
    caption=[
        ("La même bande à trois niveaux","Une seule maille en largeur. La corde, le dièdre et l’aire facettisée varient. Le rayon, l’ouverture et le matériau sont conservés."),
        ("Variation du directeur","Les segments sont tracés séparément. La variation de directeur tend vers zéro. La pente régulière de chaque segment reste égale à −φ/R."),
        ("Torsion signée","Dans G2 la torsion suit la moyenne des deux amplitudes nodales par facette, divisée par −R. Le terme en dérivée de la normale annule ce signal dans R0."),
        ("Épreuve des attaches","Les symboles MITC suivent la fonction affine reconstruite entre les traces. L’écart brut–lié est inférieur à 6,51 × 10⁻¹⁹ sur les cinq géométries."),
        ("Intégrales d’énergie","Le cisaillement des profils normaux disparaît à la limite. La flexion de ces champs est entièrement en torsion. Le terme de perçage conserve son propre coût."),
        ("Contrôle tangentiel","Les échelles des colonnes diffèrent. Sous T2, R0 possède un signal de torsion physique non nul et changeant de signe. La réponse discrète s’en approche.")]
    figs=[]
    for i,(p,(title,text)) in enumerate(zip(sorted((out/"figures").glob("*.png")),caption),1):
        data=base64.b64encode(p.read_bytes()).decode()
        figs.append(f'<figure id="f{i}"><img width="1280" alt="{title}" src="data:image/png;base64,{data}"><figcaption><b>0{i} &nbsp; {title}.</b> {text}</figcaption></figure>')
    def fmt(x):
        return ("%.6f"%x).replace("-","−").replace(".",",") if abs(x)>=.5e-6 else "0,000000"
    data={}
    for tag in ("G1","G2","T1","T2"):
        rec=[]
        for key in ("N1","N2","N3"):
            r=rows[key,tag]
            rec.append([key]+[fmt(float(r[k])*factor) for k,factor in (
                ("director_error_rms",1e6),("twist_mean_m_inv",1e3),("twist_rms_m_inv",1e3),
                ("gamma_rms",1e6),("twist_J",1e6),("shear_J",1e6),("drilling_J",1e6))])
        data[tag]=[rec,[fmt(ref["limits_J"][tag][i]*1e6) for i in [1,2,3]]]
    def row(r):
        return "<tr>"+"".join("<td>"+x+"</td>" for x in r)+"</tr>"
    raw="""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>B5c · Le directeur continu et la torsion des facettes</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f1f5f6;color:#122f43;font:17px/1.57 "Segoe UI",Arial,sans-serif}
main,header>div{max-width:1170px;margin:auto;padding:28px 30px}header{background:#102e41;color:#f6fafb;border-bottom:5px solid #23b6a1}
header>div{padding-block:46px}small,.k{font-size:.77rem;letter-spacing:.13em;text-transform:uppercase;font-weight:700;color:#087664}
header small{color:#8ce4d5}h1{font-size:clamp(29px,4.1vw,53px);letter-spacing:-.04em;line-height:1.07;max-width:940px;margin:.45em 0}
h2{font-size:clamp(24px,3vw,32px);line-height:1.17;letter-spacing:-.022em;margin:15px 0}
header p{font-size:1.17rem;max-width:865px;color:#d9e8ef}nav{display:flex;flex-wrap:wrap;gap:12px 25px;margin-top:24px}
a{color:inherit;text-underline-offset:4px}nav a{font-size:.92rem;color:#c3dfec}p{margin:10px 0 16px}
section,figure{background:white;border:1px solid #d5e0e6;margin:0 0 24px;border-radius:12px;overflow:hidden}
section{padding:27px 30px}.tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:0 0 24px}
.tile{border-bottom:3px solid #098774;padding:17px 22px 20px;background:#fff;border-radius:9px}
strong.number{display:block;color:#076959;font-size:clamp(23px,3vw,34px);font-variant-numeric:tabular-nums;letter-spacing:-.035em}
.tile p{font-size:.9rem;margin:0;color:#435e70}figure img{display:block;width:100%;height:auto}figcaption{padding:16px 27px 20px;border-top:1px solid #dde7ec;background:#fbfcfd}
.tip{border-left:4px solid #0b8170;padding:12px 18px;background:#eef8f7;margin:15px 0}
.warn{border-color:#c25526;background:#fff4ea}.buttons{display:flex;gap:8px;flex-wrap:wrap;margin:20px 0 12px}
button{color:#0e475a;background:#fff;border:1px solid #8dacb6;border-radius:6px;padding:10px 14px;cursor:pointer;font:600 .94rem "Segoe UI",sans-serif}
button[aria-pressed=true]{color:white;background:#066c60;border-color:#066c60}button:focus-visible{outline:3px solid #d67227}
.scroll{overflow:auto}table{width:100%;min-width:805px;border-collapse:collapse;font-size:.95rem;font-variant-numeric:tabular-nums}
th,td{padding:11px 9px;border-bottom:1px solid #dae4e9;text-align:right}th{font-size:.81rem;color:#4a6174}tr>:first-child{text-align:left;font-weight:bold}
.s{font-size:.91rem;color:#415c70}code{overflow-wrap:anywhere;font-size:.87em}footer{margin:20px 0 36px}
@media(max-width:720px){main,header>div{padding:16px}.tiles{grid-template-columns:1fr}section{padding:18px}figcaption{font-size:.92rem;padding:13px}}
@media print{body{background:white;font-size:10pt}header{background:white;color:#102e41}header p,header small{color:#102e41}nav,.buttons{display:none}figure,.tiles,table{break-inside:avoid}table{min-width:0;font-size:8pt}figure img{max-height:68vh;object-fit:contain}}
</style></head>
<body><header><div><small>QF Solver 0.3.0 &nbsp; / &nbsp; L02-B5c &nbsp; / &nbsp; MITC4 historique</small>
<h1>La rotation normale laisse une torsion sur les facettes</h1>
<p>Le directeur continu reste immobile. Sur la bande facettisée, l’écart de directeur se réduit avec la corde. Sa dérivée dans chaque rectangle garde une amplitude finie.</p>
<nav><a href="#mesures">Mesures</a><a href="#theorie">Cinématique</a><a href="#f1">Géométrie</a><a href="#f4">Cisaillement</a><a href="#f5">Énergies</a><a href="#controle">Pli physique</a><a href="#decision">Décision</a></nav></div></header>
<main><div class="tiles">
<div class="tile"><span class="k">G1 · Torsion signée</span><strong class="number">−0,855871</strong><p>en 10⁻³ m⁻¹, identique sur N1, N2 et N3</p></div>
<div class="tile"><span class="k">G1 · Limite de torsion</span><strong class="number">2,619750 µJ</strong><p>énergie intégrée sur l’ouverture de 37,5°</p></div>
<div class="tile"><span class="k">G1 · Cisaillement</span><strong class="number">7,723 → 0,483 µJ</strong><p>de 8 à 32 facettes, limite nulle</p></div></div>
<section id="mesures"><small>01 &nbsp; Les champs prescrits</small><h2>Comparer les trois niveaux à rayon fixe</h2>
<p>La rotation d’amplitude φ = 1 mrad suit la normale N ou la tangente t. Les profils variables suivent une demi-onde f = sin(πs/L). Les quatre champs ci-dessous ont des translations nulles.</p>
<div class="buttons" role="group" aria-label="Champ de rotation">
<button data-key="G1" aria-pressed="true">G1 · Normale</button><button data-key="G2" aria-pressed="false">G2 · Normale variable</button>
<button data-key="T1" aria-pressed="false">T1 · Tangente</button><button data-key="T2" aria-pressed="false">T2 · Tangente variable</button></div>
<div class="scroll"><table><thead><tr><th>Maille</th><th>Écart δd<br>RMS × 10⁶</th><th>χ moyenne<br>10⁻³ m⁻¹</th><th>χ RMS<br>10⁻³ m⁻¹</th><th>γ RMS<br>× 10⁶</th><th>Torsion<br>µJ</th><th>Cisaillement<br>µJ</th><th>Perçage<br>µJ</th></tr></thead>
<tbody id="rows">__ROWS__</tbody></table></div>
<div class="tip" id="limits" aria-live="polite">G1 · Limites discrètes de 2,619750 µJ en torsion, 0,000000 µJ en cisaillement et 4,490147 µJ en perçage.</div>
<p class="s">Le premier indicateur mesure la différence vectorielle en axes globaux. χ est la torsion d’ingénieur. Le cisaillement est lié suivant G. Les valeurs sous la demi-unité du dernier chiffre affiché sont arrondies à zéro. Les CSV conservent les valeurs brutes.</p></section>
<section id="theorie"><small>02 &nbsp; L’identité déterminante</small><h2>Deux termes se compensent sur la surface lisse</h2>
<p>La dérivée de θ × N contient θ′ × N et θ × N′. Pour θ = g N, ces termes sont opposés. La variation de directeur, la courbure et le cisaillement continus sont nuls.</p>
<p>Dans chaque facette, la normale est constante. Pour G1, les projections aux deux extrémités de la corde valent −φ sin h et +φ sin h. Leur écart divisé par ℓ = 2R sin h donne φ/R. La courbure χ vaut donc −φ/R. Le cisaillement RMS vaut φ sin h / √3.</p>
<p>R0 utilise le directeur continu. R1 projette la rotation et lit le cisaillement brut. R2 applique l’attache MITC et les quatre blocs de rigidité. R3 interpole les variations nodales du directeur et retrouve le zéro de G1 et G2 hors produit.</p></section>
__FIGS__
<section id="controle"><small>03 &nbsp; Témoins de B5b</small><h2>Le pli a deux directeurs physiques</h2>
<p>La perturbation centrale de G2 redonne le champ PLUS sur les deux témoins. Sur FLAT, seule la stabilisation stocke 0,374075 µJ. Sur le pli réel, la variation des deux directeurs est physiquement admissible. Le saut orienté vaut −81,7895 × 10⁻⁶ et la torsion vaut +0,427936 × 10⁻³ m⁻¹. Le sens horaire historique et la perturbation d’une seule extrémité de corde expliquent la différence avec G1 du cylindre.</p>
<p>Les travaux croisés normal–tangent se compensent par symétrie à l’échelle de la bande. Sur N1, les modules des travaux G1–T2 en flexion totalisent 15,9973 µJ localement. Une somme signée nulle n’implique pas l’absence de couplage local.</p></section>
<section id="decision"><small>04 &nbsp; Portée du verdict</small><h2>Couplage discret persistant</h2><p><code>PERSISTENT_DISCRETE_DIRECTOR_COUPLING</code></p>
<p>H1 à H7 sont confirmées dans le périmètre des champs imposés. H8 reste partiellement étayée. L’énergie de torsion à la limite est indépendante du coût propre de perçage dans cette expérience. Aucune variation du coefficient de stabilisation n’a été effectuée.</p>
<div class="tip warn"><b>Raasch reste ouvert.</b> Les erreurs de 16,9575 % et 40,8799 %, la variation de 23,9224 % et le FAIL brut membrane N2 de B5a à 6,4434 × 10⁻⁸ pour 10⁻⁸ demeurent. Le diagnostic ne mesure aucune fraction causale de l’erreur de flèche.</div>
<p>__COUNT__ identités vérifiées à 10⁻⁸. Les écarts de discrétisation au continu sont des résultats conservés. Les contrôles incluent les six mouvements rigides, les superpositions et les facteurs 1/2 et 2. Aucune résolution globale. MITC4 reste <code>EXPERIMENTAL_ROUTE</code>. Les champs distribués restent <code>NOT_VERIFIED_NATIVE_POST</code>.</p>
<p class="s">Base de préparation 5899bb07e6aaca1cc465dd7605652f4b718ad7e0. La wheel B2a est identifiée dans PROVENANCE.json. Le protocole, la dérivation et les données complètes figurent dans l’archive publique B5c.</p></section>
<footer class="s">L02-B5c &nbsp; · &nbsp; Recherche à déplacements prescrits &nbsp; · &nbsp; Page autonome, sans dépendance réseau</footer></main>
<script>const data=__DATA__;
const controls=document.querySelectorAll("button[data-key]");
function show(key){
 const [rows,q]=data[key];
 document.getElementById("rows").innerHTML=rows.map(r=>"<tr>"+r.map(x=>"<td>"+x+"</td>").join("")+"</tr>").join("");
 document.getElementById("limits").textContent=key+" · Limites discrètes de "+q[0]+" µJ en torsion, "+q[1]+" µJ en cisaillement et "+q[2]+" µJ en perçage.";
 controls.forEach(b=>b.setAttribute("aria-pressed",String(key===b.dataset.key)));
}
controls.forEach(b=>b.addEventListener("click",()=>show(b.dataset.key)));
show("G1");</script></body></html>"""
    html=raw.replace("__DATA__",json.dumps(data,ensure_ascii=False)).replace("__ROWS__","".join(row(r) for r in data["G1"][0]))
    html=html.replace("__FIGS__","\n".join(figs)).replace("__COUNT__",f'{verdict["comparisons"]:,}'.replace(","," "))
    assert html.count('src="data:image/png;base64,')==6 and "http://" not in html and "https://" not in html
    (out/"REPORT.html").write_bytes((html+"\n").encode())
