# C48×4×4 · Contraintes de Cauchy à l’état final

**Verdict historique maintenu · FAIL ponctuel.** Au pas accepté 471, à `p = 1,5`, la comparaison directe QF v8 moins DOLFINx dépasse la limite sur **768 des 580 608 composantes**, dans **424 des 64 512 sites** et **355 des 4 608 éléments**. Le maximum atteint **3,0724413 × 10⁻⁴ Pa**, soit **2,33713 fois** la limite locale. L’énergie et le résidu libre respectent leurs limites distinctes.

**Cause démontrée.** À déplacement strictement identique, la différence de déformation de Green-Lagrange entre les deux restitutions, principalement sur les composantes YZ et ZZ de la référence, se propage dans la loi de Saint-Venant–Kirchhoff (StVK). L’évaluation P2 en arithmétique rationnelle retrouve QF à moins de 3,49 × 10⁻⁶ Pa partout. Sur chacune des 768 entrées en échec, la distance de QF à ce calcul indépendant représente au plus **1,690 %** de l’écart direct. La comparaison ne met en évidence aucun défaut de récupération de Cauchy dans QF v8. Les intermédiaires nécessaires pour identifier l’opération précise dans DOLFINx ne figurent pas dans la capture.

**Décision.** Conserver la comparaison directe, son seuil, l’échec du premier générateur et les archives. Le correctif local fournit une récupération de contrôle indépendante et une agrégation rejouable. Aucune modification du solveur ou du référentiel de qualification, aucune résolution globale. Ce transfert à déplacement imposé ne renseigne pas sur la convergence d’un calcul QF sous charge.

## 1. État, correspondance et observables

Le contrat DOLFINx fixe 471 incréments depuis zéro. Les 471 couples journal–NPZ concordent avec les empreintes des états dans le contrôle historique, les statuts `ACCEPTED` et les charges du calendrier. Le pas 471 est la **ligne de charge d’indice source 5760** du calendrier non uniforme. Le facteur normalisé final vaut exactement 1. Les 15 différences d’arrondi entre la normalisation du texte décimal et celle du flottant déjà converti restent sous 1,39 × 10⁻¹⁷ et ne concernent aucun des trois pas étudiés.

Le champ natif QF est celui du **post-traitement public de la wheel expérimentale v8** sur le déplacement DOLFINx imposé. Les 23 571 valeurs de déplacement de chacun des trois états sont identiques bit à bit à leur NPZ primaire. Les pas 1 et 12 ont des vecteurs de forces conservés, mais aucune contrainte DOLFINx de référence. Au pas 471, les champs sont conservés et le vecteur de forces QF terminal manque. Le rejeu le reconstruit par la même réduction sérielle que l’addendum, avec `P = J σ F⁻ᵀ`, les poids de référence et les gradients P2 calculés sur la géométrie des quatre sommets pour cette seule réduction.

| Pas | p | Résidu libre DOLFINx (N) | Résidu libre v8 (N) | Limite du journal (N) | Verdict v8 |
|---:|---:|---:|---:|---:|:---|
| 1 | 0,000260416667 | 3,78973 × 10⁻¹⁰ | 2,70889 × 10⁻¹⁰ | 1 × 10⁻⁹ | PASS |
| 12 | 0,003125 | 9,99835 × 10⁻¹⁰ | 9,97477 × 10⁻¹⁰ | 1 × 10⁻⁹ | PASS |
| 471 | 1,5 | 8,26427 × 10⁻⁸ | 1,56412 × 10⁻⁷ | 3,45951 × 10⁻⁷ | PASS, réintégré |

La limite est `max(10⁻⁹ N, 10⁻⁸ ‖f_ext,libre‖₂)` sur 23 328 DDL libres. Le bilan ne modifie aucun résultat historique d’une autre wheel. Le déplacement moyen surfacique terminal en Z, recalculé par les milieux des 32 faces TRI6 pondérés par A/3, vaut 0,411300323528213 m. Cette moyenne diffère de la moyenne des 81 nœuds de bout.

**Géométrie et repères.** Les 7 857 nœuds concordent dans le CSV, le MSH et le JSON. Les 4 608 TET10 concordent après échange des deux derniers nœuds locaux Gmsh. Le plan X = 0 encastre 81 nœuds. Sur X = 1, la traction morte globale +Z vaut 256 347,65625 Pa sur l’aire de référence, soit 250,339508056641 N. Le moment à l’origine vaut (3,911555, −250,339508, 0) N·m avec X et (3,911433, −223,276330, 0) N·m avec X + u. Chaque valeur est comparée dans sa propre configuration.

L’appariement part de `cell_qf_id` et exige une bijection des 14 positions **dans chaque cellule** en coordonnées de référence. Les points communs à plusieurs éléments gardent leurs traces séparées. Il faut permuter 4 606 lignes de cellules. Aucune permutation locale des points n’est nécessaire après vérification géométrique. La carte ainsi reconstruite est identique à la carte scellée v6. Les 14 triplets et poids relèvent de la règle tétraédrique par défaut Basix 0.10.0, degré 4. Les barycentriques QF concordent avec `(1−r−s−t,r,s,t)` en respectant l’ordre des opérations. Le plus grand écart de poids est de 2,98 × 10⁻²² m³. Les poids intègrent 0,0009765625 m³.

**Comparateur.** La limite par entrée est `atol + rtol × |référence|`, avec égalité admise. Pour Cauchy, la référence est toujours la composante DOLFINx archivée. Le contrat de résolution et le comparateur ponctuel de transfert ont des fonctions distinctes. Les seuils de transfert v2, v3 et du protocole v8 sont conservés. Les contrôles ci-dessous sont descriptifs.

| Observable terminale | Plus grand écart absolu | atol | rtol | Verdict par composante |
|:---|---:|---:|---:|:---|
| Positions X des sites (m) | 1,11022 × 10⁻¹⁵ | 2 × 10⁻¹² | 0 | PASS |
| Green-Lagrange (sans dimension) | 1,88405 × 10⁻¹³ | 10⁻¹² | 10⁻¹⁰ | PASS |
| J = det F (sans dimension) | 1,89626 × 10⁻¹³ | 10⁻¹² | 10⁻¹⁰ | PASS |
| **Cauchy (Pa)** | **3,07244 × 10⁻⁴** | **10⁻⁴** | **10⁻¹⁰** | **FAIL, 768** |
| Énergie interne (J) | 7,10543 × 10⁻¹⁵ | 10⁻⁹ | 10⁻¹⁰ | PASS |
| Forces nodales appliquées (N) | 3,19744 × 10⁻¹⁴ | 10⁻⁸ | 10⁻¹⁰ | PASS |
| Résultante appliquée (N) | 4,54747 × 10⁻¹³ | 10⁻⁸ | 10⁻¹⁰ | PASS |
| Moment appliqué avec X (N·m) | 0 | 10⁻⁸ | 10⁻¹⁰ | PASS |
| Moment appliqué avec X + u (N·m) | 3,69482 × 10⁻¹³ | 10⁻⁸ | 10⁻¹⁰ | PASS |

Le minimum de J vaut 0,9789391018791308 des deux côtés. L’énergie `Σ ½ E:S dV₀` vaut 46,56661341660808 J pour 46,566613416608085 J au journal, limite 5,65666 × 10⁻⁹ J. La norme relative de Frobenius sur les tableaux complets de Cauchy vaut **3,92000023 × 10⁻¹²**, sous 10⁻¹⁰. Avec pondération par le volume, elle vaut 4,39375 × 10⁻¹². Aucune de ces normes ne remplace le verdict ponctuel. Employer le terme absolu seul donnerait 2 069 dépassements, le terme relatif seul 271 314.

## 2. Localisation des dépassements

Les tenseurs de Cauchy sont spatiaux, en axes cartésiens globaux XYZ et en Pa. Les deux exports donnent les neuf entrées 3 × 3. La dissymétrie maximale est nulle pour QF et de 7,45 × 10⁻⁹ Pa dans la référence. Le comptage historique conserve les deux sens des cisaillements. Le triangle supérieur seul donne 502 entrées en échec.

| Composante | Nombre par sens | Max. de l’écart absolu (µPa) | Max. au-delà de la limite (µPa) | Rapport maximal à la limite |
|:---|---:|---:|---:|---:|
| XX | 0 | 99,921 | 0 | 0,9143 |
| YY | 0 | 0,550 | 0 | 0,0055 |
| ZZ | 236 | 307,244 | 175,782 | 2,3371 |
| XY et YX | 0 + 0 | 79,705 | 0 | 0,7957 |
| XZ et ZX | 52 + 52 | 172,792 | 68,959 | 1,6641 |
| YZ et ZY | 214 + 214 | 185,914 | 85,620 | 1,8537 |

Les zones sont huit tranches longitudinales de six mailles, affectées par l’abscisse moyenne des quatre sommets. Chacune contient 8 064 sites. Les colonnes de cisaillement additionnent les deux sens. Les maxima portent sur toutes les entrées de la zone.

| X de référence (m) | Sites en échec | XZ + ZX | YZ + ZY | ZZ | Total | Max. (µPa) |
|:---|---:|---:|---:|---:|---:|---:|
| 0 à 0,125 | 0 | 0 | 0 | 0 | 0 | 15,397 |
| 0,125 à 0,250 | 0 | 0 | 0 | 0 | 0 | 45,729 |
| 0,250 à 0,375 | 0 | 0 | 0 | 0 | 0 | 65,465 |
| 0,375 à 0,500 | 0 | 0 | 0 | 0 | 0 | 109,654 |
| 0,500 à 0,625 | 6 | 0 | 0 | 6 | 6 | 148,801 |
| 0,625 à 0,750 | 63 | 0 | 82 | 23 | 105 | 228,597 |
| 0,750 à 0,875 | 78 | 10 | 90 | 36 | 136 | 248,847 |
| 0,875 à 1 | **277** | **94** | **256** | **171** | **521** | **307,244** |

Le premier site en échec se trouve à X = 0,602072359 m. Le dernier huitième concentre 67,84 % des entrées en échec. Les indices Basix 11 et 9 en portent respectivement 557 et 174, sur une numérotation à partir de zéro.

**Cas critique ZZ.** Cellule QF 4582, point 11, ligne d’archive 143, point 11, à X = (0,9988149713, 0,0205370761, 0,0258935381) m. La référence donne 314 622,495732625 Pa, QF 314 622,496039869 Pa et le calcul rationnel 314 622,496039646 Pa. L’écart signé QF moins référence vaut +307,244 µPa pour une limite de 131,462 µPa. L’écart QF moins rationnel est de +0,223 µPa.

## 3. Reconstruction et attribution

La reconstruction repart uniquement de la géométrie, des dix déplacements nodaux par élément, de la table Basix et de la loi. Les coordonnées de Gauss, les contraintes ou les déformations produites servent ensuite à la comparaison. L’ordre local des arêtes est 01, 12, 20, 03, 13, 23. Pour les fonctions P2, `Nᵢ = Lᵢ(2Lᵢ−1)` aux sommets et `Nᵢⱼ = 4LᵢLⱼ` aux milieux.

- **Cinématique exécutée.** En formulation lagrangienne totale, `H = ∂u/∂ξ (∂X/∂ξ)⁻¹`, `F = I + H` et `J = det F`. La wheel centre X et u au premier sommet et utilise `E = (H + Hᵀ + HᵀH)/2`. Le code UFL de référence écrit `E = (FᵀF − I)/2`.
- **Loi exécutée.** Matériau isotrope élastique StVK, module 2,1 GPa, ν = 0, λ = 0 et μ = 1,05 GPa. On obtient `S = 2,1 × 10⁹ E`, puis `σ = F S Fᵀ / J`. UFL dérive P de l’énergie et calcule `P Fᵀ/J`. Le module QF nommé `total_lagrangian_j2.py` accepte ici le matériau élastique. Le passage Voigt interne suit XX, YY, ZZ, XY, YZ, XZ, avec facteur deux sur les déformations de cisaillement uniquement. QF symétrise la contrainte exportée.
- **Contrôle indépendant.** Le premier calcul NumPy retrouve **bit à bit** F, E, S, J et σ natifs dans l’environnement indiqué plus bas. Le second exprime les entrées binary64 sur des dénominateurs entiers communs et calcule par cofacteurs `F = ∂(X+u)/∂ξ (∂X/∂ξ)⁻¹ = B/d`. Avec `G = BᵀB − d²I`, on a `σ = 2,1 × 10⁹ B G Bᵀ / (2 d det B)`. Seules les sorties sont arrondies en binary64. Cette exactitude concerne les valeurs fournies et la cinématique P2 retenue.

| Comparaison de Cauchy au même seuil local gelé | Hors seuil | Sites | Écart max. (µPa) | L² relatif |
|:---|---:|---:|---:|---:|
| v6 contre référence, historique reproduit | 771 | 435 | 318,369 | 4,03919 × 10⁻¹² |
| v8 contre référence | 768 | 424 | 307,244 | 3,92000 × 10⁻¹² |
| Rationnel contre v8 | 0 | 0 | 3,483 | 3,53977 × 10⁻¹⁴ |
| Rationnel contre référence | 770 | 425 | 307,021 | 3,91814 × 10⁻¹² |
| F et J v8, E de référence, contre référence | 0 | 0 | 1,032 | 1,12856 × 10⁻¹⁴ |
| F et J v8, E rationnel, contre référence | 770 | 425 | 307,021 | 3,91814 × 10⁻¹² |
| Récupération locale contre rationnel | 0 | 0 | 0,812 | 1,04273 × 10⁻¹⁴ |
| Récupération locale contre v8 | 0 | 0 | 3,134 | 3,63737 × 10⁻¹⁴ |
| Récupération locale contre référence | 768 | 424 | 306,691 | 3,91832 × 10⁻¹² |

Chaque L² relatif divise la norme de la différence par celle du second champ. Pour isoler l’effet du calcul, le seuil ponctuel conserve partout le terme relatif calculé sur σ DOLFINx.

**Ce que les contrastes isolent**

1. L’écart maximal de E au rationnel est de 1,747 × 10⁻¹⁵ pour v8 et 1,883 × 10⁻¹³ pour la référence. À cette dernière échelle, le module convertit l’écart en environ 395 µPa de seconde contrainte de Piola avant transformation spatiale. La déformation peut ainsi passer son propre seuil alors que Cauchy échoue.
2. En gardant F et J v8, substituer tout E de référence laisse 0,288 % de la norme initiale de l’écart. Substituer seulement Ezz laisse 428 dépassements, seulement Eyz et Ezy en laisse 340, substituer les deux groupes en laisse **zéro**. Ce champ hybride utilise la référence elle-même et ne valide pas la comparaison directe.
3. Reformer E par `(FᵀF − I)/2` au même F v8 déplace σ d’au plus 0,505 µPa et conserve exactement le masque des 768. La seule écriture de Green-Lagrange n’explique donc pas l’effet. Supprimer le centrage de X en maintenant celui de u reproduit la contrainte v6 bit à bit. Seules 544 de ses 771 entrées hors seuil sont communes avec v8.
4. Le rationnel et v8 partagent **764** entrées en échec face à la référence. Quatre sortent du masque et six y entrent en passant au rationnel. Les cellules et rapports de ces dix franchissements sont conservés dans `threshold_crossings`. Il serait faux d’attribuer chaque franchissement individuellement à une erreur exclusive de la référence.

**Limite de l’attribution.** La référence conserve E, J et σ, sans F, gradients de base physiques ni intermédiaires du code compilé aux sites. L’identité `√det(I+2E) = J` y ferme à 4,44 × 10⁻¹⁶ près. Les données localisent l’effet dans l’évaluation de la cinématique qui alimente E. Elles ne départagent pas les arrondis des dérivées P2, de la transformation géométrique ou de la contraction avec u. Aucun écart de trajectoire de Newton ne peut expliquer cette différence à u identique.

**Contre-vérification Terra.** Terra a recontrôlé les empreintes primaires, les 768 entrées, les 424 sites, la répartition tensorielle et le pire rapport. Son recalcul P2 isoparamétrique à 60 chiffres sur les 20 composantes les plus critiques retrouve v8 à 0,797 µPa près au maximum. Il a également revu l’algèbre entière et les masques. La seconde implémentation à 60 chiffres porte sur cet échantillon. Le décompte rationnel exhaustif vient du présent rejeu.

La première approximation affine de Terra a été écartée. Au cas critique elle déplaçait ZZ d’environ 7,08 µPa. Les moyennes de sommets arrondies en binary64 masquent certains écarts de milieu d’arête. Sur 82 944 coordonnées locales, le calcul entier retrouve 10 240 écarts non nuls, tous en X, d’au plus 5,55112 × 10⁻¹⁷ m. Un calcul décimal à 28 chiffres reproduit le décompte de 23 552 de l’ancien `midpoint-audit-v1.json`. Ce dernier décompte ne mesure donc pas exactement les écarts rationnels. La pièce historique reste intacte.

## 4. Correctifs locaux et contraste sous charge

**Agrégation.** Le processus initial `relative_jacobian_v8_replay.py` a écrit les champs et reçus avant l’agrégation, puis a quitté avec le code 1, sans reprise. Aux lignes 565–566, il cherchait la rubrique `field_differences` du rapport public v6 dans le rapport v3. Le nouveau lecteur `archive.previous_reports` lit explicitement `cauchy_diagnostic` dans v3 et `field_differences` dans v6. Il vérifie leurs résultats et la filiation des limites v2. `replay.py` reconstruit les trois résumés à partir des primaires, y compris les comparaisons avec v6. L’addendum historique est uniquement une cible de régression. L’échec du générateur est indépendant de l’écart numérique entre les champs.

**Récupération.** Le correctif local `reconstruction.recover_local` fournit un champ de contrôle séparé côté référence. Il différencie l’interpolant affine des sommets augmenté des corrections quadratiques d’arête. Pour un milieu m entre i et j, il forme `((m−i)+(m−j))/2` pour X et u, puis calcule F, E, J et σ sans importer les champs des deux producteurs. Il conserve les termes de géométrie des six milieux. L’écart maximal au rationnel est de **0,812 µPa**. Ce champ reste distinct de l’archive et ne remplace ni la référence ni le verdict. Il n’y a pas de motif démontré pour modifier la loi ou le post-traitement QF.

**Contraste proposé, non exécuté.** La question résiduelle sous charge est l’effet d’un déplacement obtenu par QF lui-même. Une seule transition suffit à l’isoler d’une dérive accumulée sur le chemin. La comparaison de récupération ci-dessus constitue déjà le témoin à déplacement imposé.

| État de départ ou cible | p | Facteur | Usage |
|---:|---:|---:|:---|
| 469 | 1,40625 | 0,9375 | Second état nécessaire au prédicteur |
| 470 | 1,453125 | 0,96875 | Dernier état accepté imposé au départ |
| 471 | 1,5 | 1 | Cible unique, témoin DOLFINx déjà disponible |

Après autorisation séparée et gel de l’environnement d’exécution, initialiser **un seul incrément QF 470 → 471** avec `u₄₇₀ + (u₄₇₀ − u₄₆₉)`, ratio sécant 1. Conserver la wheel v8, les 32 tractions mortes, l’encastrement, StVK, Basix 14 points, la norme libre, la limite de 3,4595092434417957 × 10⁻⁷ N, les plafonds de 15 corrections et huit divisions par deux, sans découpage ni reprise. Vérifier avant toute exécution la capacité de restaurer les deux vecteurs et ce prédicteur. Le fichier candidat à 471 facteurs reste non exécutable. Les trois SHA des états sont regroupés dans `provenance.last_increment_inputs`.

Conserver u, charges, résidus et pas de recherche linéaire, ainsi que F, E, S, J, σ et identifiants aux mêmes sites. Mesurer séparément `σ_QF(u_QF) − σ_QF(u₄₇₁)` et `σ_QF(u₄₇₁) − σ_ref(u₄₇₁)`, puis vérifier leur somme entrée par entrée. Le premier terme mesure l’effet de l’état obtenu sous charge. Le second est déjà connu. Si le premier reste négligeable, examiner les intermédiaires de la récupération DOLFINx au déplacement scellé avant toute campagne globale. En cas de non-convergence, conserver cet échec séparément. Ce plan ne confère aucune autorisation d’exécution.

## 5. Provenance et rejeu

Worktree isolé `C:/qf_c48_cauchy_diag`, branche `diagnostic/c48-cauchy-offline`, base `origin/0.3.0` au commit `0b206ae43192b30124890b823d1865199c690863`. La route Basix v8 provient de la wheel candidate construite sur `a8eb5616` avec modifications locales. Elle n’est pas présente telle quelle dans ce checkout.

Les chemins ci-dessous utilisent **EVID** pour `C:/qf_solids030_evidence`, **REF** pour `E:/QFC24Independent3D` et **RUN** pour `REF/.codex/development-runs/c24-dolfinx-c48x4x4-degree4-p15-r1`.

| Pièce vérifiée | SHA-256 |
|:---|:---|
| `REF/research/c24_independent_3d/solve-c48x4x4-degree4-contract.json` | `b6da161befa27534fd585a543e57b3ab38ca1f6dca99e697efed712ec42378da` |
| `RUN/manifest.json` | `f4e0d59d09084d406f3053d929b956ddc139215a42b25ffcdeaa7c6d1f4d0c2a` |
| `RUN/capture/increment-0471.json` | `fd0a444ec06a8ed86b3dd966b810205b56f81458ae970bc0fa8f2bb1b112fb03` |
| `RUN/capture/state-0471.npz` | `10d691318607ad2afb3e923bb5c608ee11e08d541e5795731dd6d5345e295d83` |
| `E:/QF-C48-Relative-Jacobian-Capture/site-observables-step-0471.npz` | `622f78302a9028aaecf38d3de2fad152a3dc480a3e0b1dec29ee2c1095e8213c` |
| `EVID/wheel-c48-relative-jacobian/qf_solver-0.3.0-py3-none-any.whl` | `2b2129d5b1dfc17a3012ee09b7dcdeef8ce47da67d16982262f15c571b08e8e4` |
| `EVID/c48-relative-jacobian-wheel-luna/protocol-v5.json` | `f14ce4d22dd84d409e8445cc696d37ab771c55006db0f6fb698e600086c96a82` |
| `EVID/c48-relative-jacobian-wheel-luna/postprocess-protocol-v1.json` | `71c4d956ac107280c8e43fe596b28e3796b426290e6bca801ead3d0d3eca3e31` |
| `EVID/c48-relative-jacobian-wheel-luna/postprocess-addendum-v1.json` | `fc997bab5a49c21761817fd73b496d2786344592556adf53ca5243a519d83188` |

Les deux protocoles vérifient respectivement 46 et 26 entrées, avec recouvrement. Le protocole v5 lie notamment le modèle terminal de `c48-wheel-luna`, la règle `degree4-rule.json`, les comparateurs `c48-degree4-wheel-luna/report-v3.json` et `c48-public-gauss-luna-retry1/report-v6.json`. Le second protocole lie les trois captures de sites, les reçus et les deux vecteurs. Le registre DOLFINx indique `CONSUMED / COMPLETE / CONVERGED`.

**Réserve de provenance.** Sur 49 pièces du manifeste DOLFINx, 46 ont encore le SHA attendu, dont `forms.py` et `degree4_problem.py`. Les versions actuelles de `development_autonomous_policy.json`, `scripts/development_autonomous.py` et `research/c24_independent_3d/solve_c24.py` divergent. Le rejeu expose les deux empreintes de chacune dans `current_source_drift` et n’exécute aucun de ces fichiers. Les primaires concordent avec les scellés. L’identité complète de l’environnement producteur historique n’est pas établie.

### Commandes PowerShell vérifiées

Le rejeu utilise Python 3.13.1 et NumPy 2.2.6. Il exige les archives locales aux chemins scellés. Chaque invocation crée un nouveau dossier de sortie sur E: et refuse un chemin existant ou situé dans les archives. Les deux tests sont indépendants du lanceur FEM.

```powershell
Set-Location -LiteralPath 'C:/qf_c48_cauchy_diag'
$py = 'E:/QF-Solids-030-runtime-a8eb5616-c48-center/Scripts/python.exe'
$dir = 'research/c48_cauchy'
$out = Join-Path 'E:/qf_c48_cauchy_replay_030' ([guid]::NewGuid().ToString('N'))
& $py -I -B "$dir/replay.py" --out $out
& $py -I -B "$dir/regression.py" Regression.test_analytic_and_pairing
& $py -I -B "$dir/regression.py" Regression.test_sealed
Get-ChildItem -LiteralPath $out -File | Get-FileHash -Algorithm SHA256
```

Les deux tests réussissent. Le premier contrôle un cisaillement fini avec translation, la permutation des sites, le rejet des doublons et l’égalité au seuil. Le second exige notamment le FAIL direct, les comptages, la géographie, les substitutions et la concordance du calcul local avec les entrées scellées. Deux générations indépendantes donnent les mêmes octets dans l’environnement indiqué.

Les données de rejeu sont dans `E:/qf_c48_cauchy_replay_030/diagnostic/`. Les indices du CSV commencent à zéro. Le NPZ contient les champs de contrôle complets, la carte et les masques.

| Fichier | SHA-256 reproduit |
|:---|:---|
| `aggregate.json` | `29a84c4a5423d8f51691bd548f2b6b2efea29389bbcb9ee7720c2d1d9d9bceb8` |
| `exceedances.csv` | `35dded502e226824a2637386e63f0090c66f1bf03782a662a8e724aea0c02fdc` |
| `diagnostic-fields.npz` | `3e2e9b4f61b28a13328840ac49a8c7cd4114f9efeecd15a3d5334a4f61f23847` |
