# L02-B4 · Protocole, identité et relecture

[Rapport et verdicts](REPORT.md) · [Contrat prospectif](contract.json) · [Manifeste des huit cas](manifest.json) · [Résultats détaillés](results.json) · [Reçus](jobs.json)

## Sources et gel

La campagne utilise uniquement la wheel 0.3.0 issue de [0bf5612c2a99108897b9654d5383bd568d784457](https://github.com/emptiesvoid-cloud/QF_solver/commit/0bf5612c2a99108897b9654d5383bd568d784457). Le point de départ du worktree est [l’intégration de B2a](https://github.com/emptiesvoid-cloud/QF_solver/commit/0d8da2f6069dbcd718cc209435b0a96d61ecd2be). Pendant B4, la cible a intégré B2b en [cf06504fc3f75ce771b2a365560e60e4cb986da1](https://github.com/emptiesvoid-cloud/QF_solver/commit/cf06504fc3f75ce771b2a365560e60e4cb986da1). Les comparaisons Git de `src/` et `pyproject.toml` entre la construction et ces deux points sont vides. Les preuves portent sur les octets installés. La branche de calcul reste indépendante de la mise à jour distante.

| Objet | Identité |
|---|---|
| Baseline historique B1 | `9221c810d1b25f668c22eb4ef34606a7672dfaad` |
| [Archive B2a](https://github.com/emptiesvoid-cloud/QF_solver/blob/a07bbdba93d70a5eb1c6ca6f3752d13eef785eb9/research/l02_b2a/L02-B2a-public.zip), 116 membres vérifiés | `70085225b084ed6bc5b1795013cb2a3af987d911232c39a411f79980fa7cdaab` |
| [Archive B2b](https://github.com/emptiesvoid-cloud/QF_solver/blob/95c5274b51b579d5ccc98b8ace8ee7a93c9feb4e/research/l02_b2b/L02-B2b-public.zip), 227 membres vérifiés | `fc590c0d01ff3a7c0a76aa795a49dba7bb20096bbe8dbf2bdb1eace953f7461a` |
| [Wheel B2a et contrôle de 658 blobs Git](wheel.json) | `ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39` |
| [Commit du gel](https://github.com/emptiesvoid-cloud/QF_solver/commit/a730982383691767bc59dea40eea221db767bde2) | `a730982383691767bc59dea40eea221db767bde2` |
| [Scellé initial des sources](source-seal.json) | `a613ab6d283c93c140e0b3fd2194d97cb38874742530831f2683a7848ba114d3` |
| [Scellé du manifeste d’entrée](model-seal.json) | `40cc9cc410b7ad5310f9c60a2d3165064e5ac1d251d95d30c9a0cf71ed79a18e` |
| [Archive B4 publique](L02-B4-public.zip) | `971b3a51755549f5e7f00e851f081e5902dad22daf2b6e8269872d64ddeea7f7` |
| B4 complète, conservée localement | `cd4b14413bec16d2e08a1bbf16b58c68db20389da037649af45711093533e352` |

Le [registre des sources](sources.json) conserve les empreintes des fichiers formatés avant calcul. Le gel des modèles suit le prévol à 09:45:47 UTC le 15 décembre 2026. La première réservation native suit ce scellement. Le contrat enregistre l’identifiant de routage `gpt-6.3-astra`. Aucun niveau d’effort attesté. Même agent pour les deux implémentations arithmétiques. Auteur et committer Git de cette branche expérimentale, QF Solver Governance. L’acteur effectif du push et la fusion synthétique de CI sont relevés sur la PR puisque leur identité n’est disponible qu’après le push.

## 1. Références admissibles

La [section 6.2 de Krysl et Chen](https://link.springer.com/article/10.1007/s11831-022-09798-5), la [figure 3](https://media.springernature.com/lw685/springer-static/image/art%3A10.1007%2Fs11831-022-09798-5/MediaObjects/11831_2022_9798_Fig3_HTML.png) et le [tableau 10, p. 309](https://link.springer.com/content/pdf/10.1007/s11831-022-09798-5.pdf#page=9) fixent la surface moyenne, l’encastrement, les efforts sur A et la réponse au milieu de A. Les deux PDF de l’éditeur et de la [bibliothèque allemande](https://d-nb.info/1271506831/34#page=9) ont été contrôlés par empreinte puis par extraction indépendante des quatre lignes de la page 9 avec `pdftotext -layout`. Il s’agit du même article dans les deux copies. Les [chiffres transcrits](references.json) ont été comparés avant les résolutions, y compris les colonnes exclues.

| Référence | FY en pouces | FZ en pouces | Usage pour 0,32 pouce et 1 lbf |
|---|---:|---:|---|
| Abaqus S4 | 1,75686e-3 | 5,42727e-3 | Déformable au cisaillement |
| Abaqus S3 | 1,75938e-3 | 5,42666e-3 | Déformable au cisaillement |
| Abaqus S4R5 | 1,75410e-3 | 5,41627e-3 | Groupe rigide au cisaillement suivant les auteurs |
| Abaqus STRI3 | 1,75092e-3 | 5,39922e-3 | Même groupe, limite de type Kirchhoff–Love |
| MacNeal et Harder | 1,754e-3 | 5,424e-3 | Approximation de poutre rapportée par Krysl et Chen |

Les auteurs extrapolent des séries de maillages uniformes à partir de 192 × 16, avec doublements successifs. Le tableau n’établit aucune borne certifiée. La coque QF admet le cisaillement transverse. La comparaison principale retient donc les deux extrapolations flexibles, en accord avec la géométrie, l’épaisseur, le matériau, les directions et la force linéique de l’article. Elle ne postule aucune identité des opérateurs. L’intervalle entre les deux valeurs absorbe seulement leur dispersion. La distance prospective vaut `max(a−u,0,u−b)/((a+b)/2)` pour les bornes ordonnées a et b, indépendamment sous chaque charge. Limite de 1 % sur M2. La [proposition historique de MacNeal et Harder, fig. 6](https://doi.org/10.1016/0168-874X%2885%2990003-4) situe le cas épais. Les hypothèses détaillées de l’approximation et l’identité exacte de la répartition des efforts historiques ne sont pas attestées. Le cas de 0,05 pouce et la variante 0,0032 pouce à 10⁻⁶ lbf sont exclus.

## 2. Modèle et chargement

Un pouce vaut 0,0254 m, une livre-masse 0,45359237 kg, la pesanteur conventionnelle 9,80665 m/s². Une livre-force vaut P = 4,4482216152605 N. Avec 1 psi = 1 lbf/in², on obtient E = 199 947 961 501,88248 Pa et ν = 0,22. L = 0,3048 m, largeur b = 0,02794 m, t = 0,008128 m. Le cisaillement a pour facteur 5/6 et la stabilisation de perçage conserve son coefficient produit 0,0001. La masse volumique de schéma, 1 kg/m³, n’intervient pas en statique sans pesanteur.

Pour s entre −b/2 et b/2, le point de surface est `(x, s cos θ, s sin θ)` avec `θ=πx/(2L)`. L’axe X est longitudinal. La section droite initiale suit Y et tourne vers Z selon la règle de la main droite. L’extrémité est exactement parallèle à Z. Les six DDL de chaque sommet à x=0 sont bloqués. Les deux cas statiques indépendants chargent respectivement +Y ou +Z en axes globaux. Le nœud d’indice zéro initialise la numérotation `i(ny+1)+j`. Le milieu chargé (L,0,0) est le nœud 73 ou 242.

Le produit reçoit `edge_traction` uniforme non suiveuse de **159,20621386043305 N/m** sur chaque segment physique du bout. Un contrôle de Gauss à quatre points par segment intègre les deux fonctions linéaires. La seconde lecture utilise les poids de la règle composée du trapèze, soit P/(2ny) aux deux extrémités et P/ny à l’intérieur. Aucun couple nodal. À l’origine, la force est P dans la direction positive et le moment vaut +PL autour de Z sous FY, −PL autour de Y sous FZ, avec PL = 1,3558179483314003 N·m. La différence maximale des coordonnées recomposées indépendamment est 2,79e-17 m.

| Maillage | Sommets | DDL totaux / bloqués / libres | MITC3 / MITC4 | Rotations internes MITC3 |
|---|---:|---:|---:|---:|
| M1, 24 × 2 | 75 | 450 / 18 / 432 | 96 / 48 | 192 |
| M2, 48 × 4 | 245 | 1 470 / 30 / 1 440 | 384 / 192 | 768 |

Les dimensions sont vérifiées sur les matrices CSR natives et la transformation de réduction. Chaque triangle condense deux rotations locales, de 20 à 18 DDL. Les mêmes sommets et les mêmes efforts assemblés sont comparés entre familles. ABCD suit +x puis +s. Si i+j est pair, les triangles sont ABC et ACD. Sinon ils sont ABD et BCD. Les [dossiers des modèles](models/) contiennent JSON, coordonnées, appuis, mapping, efforts, connectivités et diagnostic de chaque quadrilatère parent.

## 3. Gauchissement avant calcul

Le plan central passe par le barycentre. Sa normale orientée est le produit vectoriel des deux tangentes bilinéaires centrales, colinéaire au produit des diagonales. Le premier axe est AB projeté et normalisé. Les quatre distances signées sont rapportées à la plus grande longueur d’arête h. Les [mesures M1](models/MITC4-M1-FY/warping.csv) et [M2](models/MITC4-M2-FY/warping.csv) donnent également les deux angles de découpe AC et BD, la distance de D au plan ABC et les variations des directeurs.

| Grandeur extrême | M1 | M2 |
|---|---:|---:|
| Distance maximale au plan (µm) | 228,395 | 57,134 |
| Distance / h (%) | 1,63490 | 0,81795 |
| Angle entre normales AC ou BD (°) | 5,56518 | 2,78619 |
| Rotation de la direction transverse (°) | 3,750 | 1,875 |
| Écart maximal de normale au centre (°) | 2,78619 | 1,39354 |
| Minimum de la jacobienne surfacique (m²) | 4,43310e-5 | 1,10872e-5 |
| Minimum du déterminant projeté (m²) | 4,43023e-5 | 1,10854e-5 |
| Condition maximale du Jacobien / rapport des côtés | 1,10 / 1,10 | 1,10 / 1,10 |
| Minimum du double de l’aire triangulaire (m²) | 1,77419e-4 | 4,435475e-5 |

Les neuf points du réseau {−1,0,1}² et les quatre points de Gauss sont examinés. La normale analytique suit (−πs/(2L), −sin θ, cos θ). Le cosinus d’orientation dépasse 0,999999998. Les arêtes intérieures ont une incidence opposée et le contour attendu est unique. Les tranches en x sont disjointes hors interfaces. Dans une tranche, les sections interpolées entre deux directions séparées d’au plus 3,75° avancent strictement selon leur bissectrice, y compris sur les triangles. La surface ne se replie pas sur elle-même.

La géométrie est recevable au prévol. MITC4 M1 déclenche 48 avertissements par charge au-delà de 5°. M2 reste gauchi malgré le statut maillage PASS. Le rapport de planéité natif utilise la distance du quatrième sommet au plan ABC divisée par max(h,1 m). Le banc conserve aussi la variante sans plancher. Le contrôle de rang à 180 DDL totaux, le diagnostic SPD à 256 libres et l’audit dense à 200 ne ciblent aucun des systèmes de cette matrice. Aucune conversion dense globale ou réduite ajoutée.

## 4. Opérandes et critères

Le [prévol](preflight.py) charge les modèles dans la wheel installée et contrôle les repères, la politique, les appuis et les identités sans résolution. Le [test natif](test_native.py) observe l’assemblage élémentaire, la réduction, l’audit et la récupération aux nœuds. Les fonctions originales sont appelées. Le seul appel public par réservation est `solve_model(model, enforce_policy=True)` sous profil `engineering`, statique linéaire et méthode `direct` sans paramètre supplémentaire. Pour les huit calculs, backend demandé auto, SciPy effectif, aucun fallback, zéro raffinement direct, garde natif 1e-7. Aucun indice de correction dédiée lot07 ou d’action MITC3 factorisée dans ces sorties.

Les matrices, vecteurs et résultats proviennent de ces appels. Les fichiers `K.npz`, `reduced.npz`, `transform.npz`, `elements.npz` et `primary.npz` sont dans le ZIP, avec `native.json`, décisions de politique, exports, JUnit et journaux. Aucun réassemblage de substitution. Les quatre exceptions conservent leur trace, le résultat attaché et la levée de l’erreur.

- Les charges et moments appliqués sont rapportés à P et PL. La charge nodale est comparée en norme infinie au pic indépendant. Seuil 1e-10.
- Pour le résidu libre, les lignes de rotation sont divisées par L. Le maximum absolu de Ku−f est rapporté au plus grand des deux pics libres de Ku et f ainsi homogénéisés. Les réactions sont comparées à Ku−f sur les appuis avec échelle P, les rotations traitées de même. Les valeurs prescrites et les réactions libres doivent être nulles.
- Les normes euclidiennes du torseur extérieur, couples inclus, sont divisées par P et PL. Le [contrôle produit](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/core/audit.py#L1248-L1269) conserve son propre maximum des normes des moments appliqué et de réaction et de 1 N·m. Le seuil natif de moment est 1e-10 pour PASS et 1e-8 pour WARNING.
- Le travail utilise |fᵀu−uᵀKu| / max(|fᵀu|,|uᵀKu|). Le seuil B4 des bilans vaut 1e-8. Les parts d’énergie sont ½uₑᵀKₑ,part uₑ en axes locaux. Les sommes des écarts absolus de partition et le défaut de somme des énergies sont divisés par ½uᵀKu. Les deux rotations internes MITC3 sont reconstruites avec la matrice de récupération capturée.
- Avec D de blocs diag(1,1,1,1/h,1/h,1/h), le test élémentaire utilise DᵀKₑD, un seuil spectral relatif de 1e-10 et les vecteurs D⁻¹r. Le rapport d’action est ||Kr||₂/(||K||₂ ||r||₂) dans ces variables pour chaque rotation cartésienne autour du centre. Le contrôle supplémentaire des moments inclut le moment du résidu libre avant comparaison aux décalages de bras. Aucun changement de la décision native.
- La [règle B2a](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/post/shell_nodal_frames.py) est contrôlée par normales et hauteurs relatives à 1e-10, puis séparément par les valeurs singulières du nuage des sommets incidents, centré au nœud. La comparaison des moyennes définies transforme chaque déformation et courbure d’ingénieur avec demi-cisaillement, le cisaillement transverse en vecteur et les invariants de face en scalaires. La normalisation retient le pic avant moyenne. Les champs absents ne sont pas remplacés.

## 5. Exécution et preuves

Sous Windows 10, CPython 3.13.1 64 bits, NumPy 2.2.6, SciPy 1.15.2, bibliothèques OpenBLAS à un fil. Installation neuve hors checkout, origines dans le seul environnement B4. Les inventaires Git, wheel, installation et chemins d’import sont dans `campaign/inventory.json`, `setup/` et `campaign/<cas>/imports.json`. Les [dépendances](requirements-windows.txt) sont épinglées.

Le [lanceur enregistré](../../scripts/development_autonomous_l02_b4.py) conserve verrou, identité du worktree, nœuds pytest exacts, scellés et réservation créée avant l’appel. Le [superviseur](../../scripts/l02_b4_job.py) utilise l’adaptateur Windows de SHA-256 `b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1`. Quatre Gio de commit Job Object, 256 processus, exécution séquentielle, 900 s par cellule et 7 200 s cumulées. Observations de RSS et de disque distinctes des plafonds Windows. Plancher disque 2 Gio, limites observées de 2 Gio pour temporaires et archives, 8 Mio par flux et 16 Mio au total. Dix tests synthétiques réussis, suivi du dépassement volontaire de 2 s avec sortie 124, sans descendant. Les données de temps incluent l’attente depuis le démarrage scientifique et les travaux supervisés de préparation. La CI est distincte.

### Traçabilité de la lecture des refus

1. Le [bilan initial](finished.json) ne post-traite que les états retournés. Les quatre autres reçus portent `REFUSED_OR_ERROR`. La classe, la trace et les contrôles d’audit permettent de les classer précisément `REFUSED`.
2. La [révision 507c1b3aa](https://github.com/emptiesvoid-cloud/QF_solver/commit/507c1b3aa05e7e0b41fdc32bb1abe5085b57e265) lit aussi les données jointes à ces exceptions, en réemployant [post.py](post.py) et [crosscheck.py](crosscheck.py) gelés. L’un utilise l’action creuse SciPy et les repères de prévol. L’autre additionne les produits sur une grille dyadique entière, rétablit les dimensions en fractions rationnelles, les torseurs et les contributions locales depuis les repères exportés. Les normes et les rapports restent arrondis. Processus et implémentations distincts, mêmes données natives et même agent. Aucun second solveur.
3. Le premier contrôle de présentation a comparé `DIAGNOSTIC` et `NOT_VERIFIED` dans deux copies temporaires de MITC4 M1 FY. L’échec reste dans `campaign/jobs/supplement-verify/`. La [révision a6472e0f8](https://github.com/emptiesvoid-cloud/QF_solver/commit/a6472e0f850b7ffe76fa418038c1529cd827b7e0) aligne uniquement ces copies sur `distance_only` après contrôle des statuts publics. Les empreintes des tableaux et figures publiés sont identiques avant et après. [Vérification](readback/validation.json) de 8 lignes, 16 marqueurs et 1 440 polygones. Aucun nouvel appel.
4. Le ZIP public contient les deux lectures, leurs scripts et les révisions. [SHA256.json](SHA256.json) vérifie 418 membres. Le ZIP local en contient 419 avec la wheel. La [correspondance des empreintes](redactions.json) décrit 54 occultations de chemins de profil ou noms d’hôtes JUnit, et l’omission de la wheel déjà disponible dans B2a. Les scellés originaux restent ceux d’avant occultation. [Les 31 fichiers de la synthèse](replay-eight.json) ont été reproduits exactement depuis le ZIP public. Les reçus postérieurs à l’empaquetage sont dans [delivery](delivery/).

## 6. Relecture hors ligne, zéro résolution

Depuis ce dossier, avec un Python isolé disposant des versions NumPy et SciPy ci-dessus, utiliser deux destinations neuves. Ces commandes décrivent le rejeu arithmétique. Le script historique `run_matrix.ps1` et les tests natifs ne font pas partie du rejeu. Les réservations sont épuisées.

```powershell
$ErrorActionPreference = 'Stop'
foreach ($name in 'OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS','GOTO_NUM_THREADS') {
    [Environment]::SetEnvironmentVariable($name, '1', 'Process')
}
if ((Get-FileHash -Algorithm SHA256 .\L02-B4-public.zip).Hash -ne '971b3a51755549f5e7f00e851f081e5902dad22daf2b6e8269872d64ddeea7f7') { throw 'SHA-256' }
python -I -B .\replay.py --archive .\L02-B4-public.zip --extract .\unpacked
if ($LASTEXITCODE -ne 0) { throw 'archive' }
New-Item -ItemType Directory -Path .\review | Out-Null
foreach ($stage in 'audit','tables','verify') {
    python -I -B .\read_refusals.py $stage .\unpacked\campaign .\review
    if ($LASTEXITCODE -ne 0) { throw $stage }
}
$expected = Get-Content -Raw .\replay-eight.json | ConvertFrom-Json
foreach ($file in $expected.files.PSObject.Properties) {
    $path = Join-Path .\review $file.Name
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash -ne $file.Value) { throw $file.Name }
}
```

Le premier lecteur reproduit les quatre retours et contrôle l’intégrité de tous les membres. Le second rétablit les huit lignes, dont les quatre refus. Le contrôle à l’octet décrit l’environnement Windows utilisé. Des bibliothèques différentes peuvent donner des différences d’arrondi à examiner. Aucun appel de résolution n’est nécessaire pour les deux lectures.
