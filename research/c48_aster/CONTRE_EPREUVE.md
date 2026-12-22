> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# C48 — Contre-épreuve Code_Aster à déplacement imposé

**Verdict.** La récupération locale des contraintes de Cauchy par Code_Aster 18.1.0 concorde avec QF v8, le calcul rationnel et R1 au seuil ponctuel sur les **64 512 positions Basix**, avec zéro dépassement. Face à l’archive DOLFINx, elle donne **772 dépassements sur 427 sites**, dont 764 entrées communes aux 768 historiques. La comparaison historique QF v8 / DOLFINx reste **FAIL, 768 sur 424 sites**.

Deux contrôles fondent cette conclusion. Le maillage C48 complet a été évalué aux **cinq points natifs** de Code_Aster. Des sondes locales distinctes ont ensuite évalué chaque position Basix avec le même polynôme de déplacement. Il n’existe aucune coïncidence directe entre les deux règles. Un transfert numérique des cinq gradients donne un résultat différent, détaillé ci-dessous.

## État et traçabilité

Base `51404377`, worktree `[LOCAL_PATH_WITHHELD_001]`. Données de cette contre-épreuve dans `[LOCAL_PATH_WITHHELD_002]`. Le rejeu des scripts de `research/c48_cauchy` retrouve les 49 pièces du manifeste, dont les trois sources reconstituées, et les quatre empreintes de `R1-sealed`. État accepté 471, p = 1,5, facteur 1. Les 23 571 composantes du déplacement nodal lu par Aster sont celles de l’état scellé, au pas 471. Les 7 857 nœuds sont entièrement prescrits et aucune charge n’est appliquée dans cette évaluation. L’inventaire des archives et la procédure détaillée de rejeu sont conservés en privé ; ils ne sont pas fournis dans cette projection ([limites de la projection](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md)).

Le seuil reste `|Δσᵢⱼ| ≤ 10⁻⁴ Pa + 10⁻¹⁰ |σ_archive,ij|` aux positions Basix, y compris entre deux autres champs. Les neuf entrées du tenseur sont comptées, cisaillements symétriques inclus. La norme L² relative porte sur les entrées non pondérées, divisées par la norme du second champ. C’est un indicateur séparé du critère ponctuel.

| Rejeu à partir des primaires | Max. absolu (µPa) | Hors seuil | Sites |
|---|---:|---:|---:|
| QF v8 / DOLFINx historique | 307,244 | 768 | 424 |
| QF v8 / transformation reformée avec E archivé | 307,220 | 767 | 423 |
| QF v8 / DOLFINx historique + T(E R1 − E archivé) | 3,241 | 0 | 0 |
| QF v8 / C48-R1-fixed-H | 3,247 | 0 | 0 |

Ici T(E) = F (2,1 × 10⁹ E) Fᵀ / J avec F et J de R1 fixés. L’ajout de la seule contribution de déformation à la contrainte initiale ferme les **768** écarts sans en créer. Reformer d’abord T(E archivé) change déjà la cellule 3255, point 11, ZZ. R1 est une reconstruction identifiée séparément, dérivée du déplacement DOLFINx. Seule la référence historique est une sortie native DOLFINx.

## Contrôle sur un élément puis sur le C48 complet

Image locale `simvia/code_aster@sha256:4629a21a109309bb97fbdc27d750445cc869e151e2e2ed6290f69539614e4435`, version 18.1.0, Python 3.11.14, NumPy 1.26.4. Le fichier `fixed.comm` impose le champ par affectation de chaque DDL, vérifie sa relecture, puis appelle le noyau `getInternalMechanicalForces` depuis un état nul avec cet incrément. Seul le champ de contrainte est exploité. Aucun Newton ni système d’équilibre sous charge. L’hypothèse élastique sans histoire permet cette évaluation en une fois. Le journal confirme `MECA_TETRA10`, `ELAS`, `GREEN_LAGRANGE`, module 2,1 GPa et ν = 0. Chaque exécution conserve ses entrées et son manifeste préalable, image par digest, réseau désactivé, un CPU, 4 Gio, 128 processus, 150 s internes et 210 s de limite du lanceur.

La cellule 4582, critique en ZZ dans l’archive, est testée avec ses dix déplacements réels non affines. Les premières mises au point du lecteur ont corrigé l’initialisation à zéro des variables internes et le décodage des identifiants de points. Les traces restent sous `probe1` à `probe4`. Le témoin retenu est `element`. La comparaison sur le maillage complet a été conditionnée à sa réussite.

- Axes globaux XYZ, X en mètres et σ en Pa. Les arêtes TETRA10 suivent 01, 12, 20, 03, 13, 23. `COOR_ELGA` donne les coordonnées de référence. FPG5 contient le centroïde puis les permutations de (½, ⅙, ⅙, ⅙), sommet dominant 2, 1, 0, 3 en indices de base zéro.
- `EPSI_ELGA` sur chacune des trois composantes isolées de u fournit la ligne correspondante de H = ∇ₓ₀u. On garde la diagonale et double les termes hors diagonale pour retrouver les dérivées. `EPSG_ELGA` donne directement Green–Lagrange. Les six champs suivent XX, YY, ZZ, XY, XZ, YZ. Aucune multiplication par deux des cisaillements de contrainte.
- Avec F = I + H, J = det F, E = (FᵀF − I)/2 et S = 2,1 × 10⁹ E, on vérifie σ = F S Fᵀ/J sur `SIEF_ELGA`. L’hypothèse S seule s’écarte de 202 025 Pa sur l’élément et de 8,672 MPa sur C48. La sortie est cohérente avec Cauchy. Une seconde transformation serait erronée.

| Contrôle natif | Cellule 4582 | C48 complet |
|---|---:|---:|
| Sites / composantes | 5 / 45 | 23 040 / 207 360 |
| Écart maximal de position (m) | 3,33 × 10⁻¹⁶ | 5,55 × 10⁻¹⁶ |
| H contre P2 rationnel, max. | 4,26 × 10⁻¹⁴ | 7,65 × 10⁻¹⁴ |
| E contre P2 rationnel, max. | 3,60 × 10⁻¹⁴ | 7,10 × 10⁻¹⁴ |
| E Aster contre E(H Aster), max. | 4,44 × 10⁻¹⁵ | 3,14 × 10⁻¹⁴ |
| J minimum | 0,999973 | 0,980657 |
| σ Aster contre T(E Aster), max. (µPa) | 23,030 | 102,618 |
| σ Aster contre rationnel, max. (µPa) | 74,674 | 117,861 |
| Rapport maximal à la limite du rationnel | 0,56853 | 0,97346 |
| Hors seuil ponctuel contre rationnel | **0** | **0** |

À ces cinq points il n’existe aucune valeur DOLFINx scellée. Le contrôle complémentaire reprend les coefficients historiques avec la valeur absolue du rationnel local comme échelle. Les positions passent 2 × 10⁻¹² m. Les erreurs H et E sont inférieures à 10⁻¹², terme absolu de Green utilisé comme contrôle de cohérence pour H. Sur le seul élément, le L² relatif de Cauchy atteint 1,407 × 10⁻¹⁰, au-dessus de 10⁻¹⁰, alors que chaque composante respecte le critère mixte. Sur C48 il vaut 1,736 × 10⁻¹². Le cas le plus proche de la limite est 4481/1/ZZ. Terra a retrouvé à 60 chiffres 210 740,548255963 Pa contre 210 740,548373824 Pa pour Aster. La formule v8 réévaluée aux cinq points donne également zéro dépassement sur C48, maximum 117,551 µPa.

## Comparaison aux 14 positions Basix

**Défaut d’appariement natif.** Les 23 040 positions FPG5 n’ont aucune correspondance dans leur cellule parmi les 64 512 sites Basix à 2 × 10⁻¹² m. Aucun appariement par voisin le plus proche, aucune moyenne de contraintes. Les deux méthodes suivantes distinguent l’effet du transport numérique de la réponse du noyau.

**Sondes locales.** Pour chaque cellule et chaque site q, on évalue les polynômes P2 originaux X et u aux dix nœuds de coordonnées barycentriques décalées de q − (¼,¼,¼,¼). On retranche le premier sommet à X et u pour limiter l’annulation numérique. La translation paramétrique a pour dérivée l’identité. Le centroïde de la sonde a donc le gradient matériel original au site q. Les translations rigides sont annulées dans les dérivées et rétablies pour vérifier les positions. Certains nœuds de sonde prolongent le polynôme hors du simplexe. Seul le centroïde est exploité, sur la trace de la cellule d’origine. Ces éléments déconnectés ne représentent aucune nouvelle structure physique.

Les entrées des sondes proviennent uniquement des coordonnées et déplacements nodaux. La contrainte comparée est le **SIEF_ELGA calculé par Aster** au centroïde. Les 14 sondes pilotes de 4582 sont reproduites bit à bit dans les huit blocs de 576 cellules. Les maxima de position, H et E face aux valeurs attendues valent respectivement 5,55 × 10⁻¹⁶ m, 3,18 × 10⁻¹⁵ et 2,72 × 10⁻¹⁵. Aucune position cible manquante. Ce procédé évalue localement les sites demandés et ne transforme pas la quadrature native de la maille globale.

| Champs comparés sur 580 608 entrées | Max. (µPa) | Hors seuil | Sites | Rapport max. |
|---|---:|---:|---:|---:|
| Aster sondes / QF v8 | 4,884 | 0 | 0 | 0,03474 |
| Aster sondes / rationnel | 3,328 | 0 | 0 | 0,02778 |
| Aster sondes / R1 | 4,109 | 0 | 0 | 0,03261 |
| Aster sondes / archive | 305,492 | 772 | 427 | 2,32380 |
| QF v8 / rationnel | 3,483 | 0 | 0 | 0,02480 |
| QF v8 / R1 | 3,247 | 0 | 0 | 0,02728 |
| QF v8 / archive | 307,244 | 768 | 424 | 2,33713 |
| Rationnel / R1 | 1,295 | 0 | 0 | 0,01034 |
| Rationnel / archive | 307,021 | 770 | 425 | 2,33543 |
| R1 / archive | 306,826 | 770 | 426 | 2,33395 |

Le pire rapport Aster / archive reste à 4582/11/ZZ. Les 772 entrées regroupent 52 XZ et 52 ZX, 217 YZ et 217 ZY, 234 ZZ. Quatre entrées du masque historique sortent et huit entrent. L’écart relatif L² vaut 3,91539 × 10⁻¹² face à l’archive et 5,76479 × 10⁻¹⁴ face à v8.

**Transfert de gradients, contrôle distinct.** À partir du C48 réellement connecté, on forme ∂u/∂ξ = H_A ∂X/∂ξ aux quatre sites excentrés. Cette dérivée est affine pour P2. Le centroïde réservé pour contrôle donne 3,61 × 10⁻¹⁶ m d’écart maximal. On évalue ensuite la dérivée aux 14 points, puis H et StVK hors Aster. Les sites proches des arêtes demandent une extrapolation depuis le tétraèdre intérieur. La différence de H face à v8 atteint 1,33 × 10⁻¹³. Cette voie amplifie les écarts numériques et ne peut pas servir de référence ponctuelle de substitution.

| Transfert contre | Max. (µPa) | Hors seuil | Sites |
|---|---:|---:|---:|
| QF v8 | 212,376 | 145 | 130 |
| Rationnel | 211,233 | 144 | 129 |
| R1 | 211,200 | 144 | 129 |
| Archive | 308,405 | 1 468 | 883 |

**Contre-vérification Terra.** Terra a relu les primaires et R1, recalculé le contraste ancré, décodé les champs natifs, contrôlé l’élément critique et refait le transfert indépendamment. Il a vérifié les neuf manifestes de sondes, les connectivités et les dix positions et déplacements par sonde. Son autre ordre de sommation donne au maximum 2,78 × 10⁻¹⁷ m sur X et 1,39 × 10⁻¹⁷ m sur u. Il retrouve les comptages des quatre comparaisons des sondes ainsi que les 764 franchissements communs.

**Portée.** L’accord des sondes avec v8, le rationnel et R1 conforte l’attribution de l’écart à la déformation historique, sans identifier l’opération interne de DOLFINx. La conclusion porte uniquement sur la récupération à déplacement imposé. Aucune comparaison sous charge ni équivalence de checkpoint n’est nécessaire pour cette portée. Aucun jugement de convergence ou de qualification supplémentaire.

## Empreintes et rejeu hors résolution

| Pièce | SHA-256 |
|---|---|
| État DOLFINx 471 | `10d691318607ad2afb3e923bb5c608ee11e08d541e5795731dd6d5345e295d83` |
| Capture v8 | `622f78302a9028aaecf38d3de2fad152a3dc480a3e0b1dec29ee2c1095e8213c` |
| R1 originale et rejouée | `b53c1eb29e999f44e50a0151d16623e5d0c1623ea2332b02c8e1211f6c202979` |
| Agrégat historique rejoué | `29a84c4a5423d8f51691bd548f2b6b2efea29389bbcb9ee7720c2d1d9d9bceb8` |
| Rationnel, `diagnostic-fields.npz` | `3e2e9b4f61b28a13328840ac49a8c7cd4114f9efeecd15a3d5334a4f61f23847` |
| `element/work/fields.npz` | `f585a16944b19a31036971ea539681e55a8fe0fef6d5272d61adea26177c91b2` |
| `full/work/fields.npz` | `b117d707da7e5fecd217a5510c7c033bfef21924bc0d2f255c9686fed9fe4bb1` |
| `metrics.json` | `13b8a8a89c087ca7fbb141f5045b82d49e8fc6bae881114877e0f3ca47a9388d` |
| `sites.json`, empreintes des neuf blocs incluses | `ea9a0d145ac527dfb4983da99b8c378a318440da94a22e7cceaeb5cbb2587c9e` |
| `probes.npz` | `fcdc9ac843587af7d74e44093f0319fca9cc845448db18ac7d17ac2d3f3d8268` |

Les versions originales des lanceurs sont conservées sous `source/`. Le rejeu de lecture vérifie les manifestes, les champs et les agrégats sans Docker. La première commande recalcule les références dans un répertoire neuf. Les deux suivantes contrôlent le contraste et les captures Aster scellées.

```powershell
Set-Location -LiteralPath '[LOCAL_PATH_WITHHELD_001]'
$py = '[LOCAL_PATH_WITHHELD_003]'
$root = '[LOCAL_PATH_WITHHELD_002]'
$fresh = Join-Path $root ([guid]::NewGuid().ToString('N'))
& $py -I -B research/c48_cauchy/reference_r1.py --out $fresh
& $py -I -B research/c48_cauchy/check_r1.py $fresh
& $py -I -B research/c48_aster/verify.py $root
```
