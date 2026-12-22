> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# L02-A3 — transfert natif VV3D sur le cube manufacturé

La campagne est **partielle**. Six appels natifs ont été exécutés et les six états ont été retournés avec `status=PASS`. Six cellules restent non exécutées car la route publique de la baseline effectue une conversion dense du système global ou réduit, interdite par ce mandat. Les quatre familles ont un résultat de niveau 3. TET4 conserve l'échec de précision en énergie scalaire : **0,0615360686270701 > 0,05**. Aucun résultat de convergence à trois niveaux ne peut être déclaré pour cette campagne A3.

![Erreurs en fonction des DDL totaux et libres](convergence.png)

| Famille | Niveau | Éléments / DDL totaux / libres | État A3 | e_u | e_E | e_s | e_sigma |
|---|---:|---:|---|---:|---:|---:|---:|
| TET4 | 1 | 48 / 81 / 3 | Non exécuté, conversion dense native | — | — | — | — |
| TET10 | 1 | 48 / 375 / 81 | Non exécuté, conversion dense native | — | — | — | — |
| HEX8 | 1 | 8 / 81 / 3 | Non exécuté, conversion dense native | — | — | — | — |
| HEX20 | 1 | 8 / 243 / 21 | Non exécuté, conversion dense native | — | — | — | — |
| TET4 | 2 | 384 / 375 / 81 | Non exécuté, conversion dense native | — | — | — | — |
| TET10 | 2 | 384 / 2 187 / 1 029 | API PASS | 0,016770630 | 0,086921981 | 0,007555431 | 0,085712617 |
| HEX8 | 2 | 64 / 375 / 81 | Non exécuté, conversion dense native | — | — | — | — |
| HEX20 | 2 | 64 / 1 275 / 405 | API PASS | 0,004935186 | 0,024395268 | 0,000595129 | 0,024211172 |
| TET4 | 3 | 3 072 / 2 187 / 1 029 | API PASS ; e_s FAIL | 0,074416128 | 0,248064646 | **0,061536069** | 0,246877631 |
| TET10 | 3 | 3 072 / 14 739 / 10 125 | API PASS ; quatre limites L3 satisfaites | 0,002052301 | 0,023280502 | 0,000541982 | 0,023142967 |
| HEX8 | 3 | 512 / 2 187 / 1 029 | API PASS ; quatre limites L3 satisfaites | 0,017116214 | 0,113317163 | 0,012840780 | 0,113254376 |
| HEX20 | 3 | 512 / 8 019 / 4 557 | API PASS ; quatre limites L3 satisfaites | 0,000609086 | 0,005817087 | 0,000033839 | 0,005794864 |

`e_u` est l'erreur relative L² de déplacement, `e_E` l'erreur relative en norme d'énergie, `e_s` l'erreur relative de l'énergie scalaire, et `e_sigma` l'erreur relative L² de contrainte. Les intégrales Q12 sont obtenues à partir des états retournés. Le ratio `e_s` de la table compare l'énergie intégrée Q12 à l'énergie analytique ; l'énergie interne native est également conservée. Leurs écarts relatifs vont jusqu'à 5,10×10⁻¹⁵ sur ces six cas.

## Conversion dense et ordres

La route publique `solve_model` appelle `LinearStaticSolver.solve`. Sur les modèles d'au plus 180 DDL totaux, `mesh/validation_rank.py` assemble puis convertit la matrice réduite en dense pour son contrôle de rang. `core/solvers/policy.py` effectue un Cholesky dense pour les systèmes éligibles jusqu'à 256 DDL libres par défaut. Enfin `core/audit.py` convertit les matrices carrées d'au plus 200 DDL lors de l'audit, y compris la matrice réduite. La route publique fournit toujours cet audit. Les quatre L1 et TET4/HEX8 L2 sont donc affectés par au moins un de ces chemins. Aucun de ces six cas n'a été invoqué dans A3, leurs réservations affichent zéro tentative et leur verdict A3 reste `NOT_EXECUTED_NATIVE_DENSE`. Le garde natif et la formulation sont intacts. La phrase qui exigeait auparavant une nouvelle route strictement creuse découlait de l'interdiction générale de conversion dense du mandat A3 : le mandat distinct A3-bis autorise les diagnostics natifs existants sur ces six petits cas et ne nécessite donc pas cette nouvelle route pour les essayer.

| Famille | Ordre e_u L1→L2 | Ordre e_u L2→L3 | Ordre e_E L1→L2 | Ordre e_E L2→L3 | Conclusion A3 |
|---|---:|---:|---:|---:|---|
| TET4 | Indisponible | Indisponible | Indisponible | Indisponible | Seul L3 disponible ; e_s FAIL |
| TET10 | Indisponible | 3,030622 | Indisponible | 1,900599 | Transition observée au-dessus de 2,1 et 1,4 ; campagne incomplète |
| HEX8 | Indisponible | Indisponible | Indisponible | Indisponible | Seul L3 disponible ; limites L3 satisfaites |
| HEX20 | Indisponible | 3,018387 | Indisponible | 2,068233 | Transition observée au-dessus de 2,1 et 1,4 ; campagne incomplète |

Les limites L3 utilisées sont celles du mandat : TET10 et HEX20 `(0,03 ; 0,15 ; 0,05 ; 0,15)`, HEX8 `(0,10 ; 0,35 ; 0,05 ; 0,35)` pour `(e_u,e_E,e_s,e_sigma)`. Le contrat propre TET4 lie sa proposition de critères `criteria_tet4_draft.json`, dont le SHA-256 est `2950a590bd77aa823a97b37a852a7b5f341870756196266a95f1428dc91bc975` ; le seuil scalaire est 0,05. Ses autres seuils L3 proposés sont 0,10, 0,35 et 0,35, avec ordres 1,2 et 0,7. Le FAIL scalaire historique et la portée diagnostique TET4-L3 sont conservés. Une baisse d'erreur sur deux points ne démontre pas à elle seule un régime asymptotique.

## Contrat et prévol

Le cube unité utilise E = 10⁶ Pa, ν = 0,30, appuis nuls sur les six faces et le champ manufacturé `u*=(0,0,10⁻⁴ sin(πx) sin(πy) sin(πz))`. Les trois composantes de `f=−div(σ(u*))` sont calculées depuis l'oracle historique. Les douze empreintes des maillages `prepared_20261029` correspondent à leurs équivalents `prepared_20261030_r2`. Le prévol a recompté les nœuds, connectivités, DDL, appuis, vérifié chaque géométrie affine, les milieux d'arêtes et les Jacobiennes positives. Les quadratures d'élément du produit sont TET4 P1, TET10 droit Hammer4, HEX8 complet 2³ et HEX20 3³. Les charges et erreurs utilisent Q8/Q12 indépendantes. Les matrices globales et réduites des six cas exécutés restent creuses ; les inversions 3×3 des Jacobiennes dans l'adaptateur sont locales.

Les adaptations vectorisées de l'oracle et du post-traitement ont été comparées au code scalaire historique sur des champs synthétiques et une cellule par famille à Q8 et Q12. La charge vectorisée a aussi été comparée à une intégration scalaire indépendante sur ces cellules. Avant chacun des six appels, l'accord entre charges Q8/Q12 et les résultantes et moments analytiques a été vérifié à 10⁻⁶. Aucun chargement n'a été dérivé de la rigidité QF ou du résultat testé.

## Bilans et coût

Les six résultats respectent les appuis à zéro. Le maximum du résidu libre relatif natif est 2,10×10⁻¹⁴ ; les maxima de fermeture relative de force et de moment sont 3,49×10⁻¹⁵ et 6,7568364342×10⁻¹⁶ après relecture (la version initiale indiquait 6,36×10⁻¹⁶). La fermeture de moment est normalisée par `(|F_ext|+|F_reaction|) × L_ref`, avec `L_ref = 1 m` pour le cube unité : l'explicitation de cette longueur ne change aucun nombre archivé. L'identité de travail `|2U−W|/max(|2U|,|W|,10⁻³⁰)` vaut au plus 8,04×10⁻¹⁶. Les seuils de cas sont 10⁻⁸ pour résidu et fermetures, 10⁻⁶ pour travail et convergence des charges, et 10⁻⁴ pour l'accord de post-traitement Q8/Q12. Le maximum de différence Q8/Q12 post est 1,18×10⁻¹¹. Les vecteurs de charges, déplacements, réactions, résultantes, moments, énergies et valeurs Q8/Q12 complètes sont dans les preuves. L'état `status=PASS` de l'API est distinct des critères de précision. La sortie ne conserve pas séparément un verdict de qualification public ; les WARNING et réserves précédents restent applicables.

| Cas | Assemblage natif (s) | Résolution native (s) | Post Q8/Q12 (s) | Job total (s) | Pic commit (Mio) | Pic RSS observé (Mio) |
|---|---:|---:|---:|---:|---:|---:|
| TET10 L2 | 0,679 | 0,082 | 0,929 | 9,587 | 294,3 | 260,1 |
| HEX20 L2 | 2,134 | 5,500 | 0,476 | 36,446 | 250,3 | 216,5 |
| TET4 L3 | 0,508 | 0,080 | 5,578 | 15,102 | 337,1 | 303,7 |
| TET10 L3 | 5,100 | 1,568 | 7,117 | 53,009 | 1 208,6 | 1 168,5 |
| HEX8 L3 | 1,482 | 0,087 | 1,230 | 10,104 | 289,7 | 254,4 |
| HEX20 L3 | 16,883 | 45,632 | 1,895 | 274,859 | 798,5 | 760,8 |

Le temps natif de résolution est celui rapporté par le produit et peut inclure son travail de correction. Le Job inclut préparation, API et post-traitement. La campagne et les contrôles scientifiques ont duré 939,35 s sur 7 200 s ; un seul appel par cellule exécutée, un fil BLAS, 1 200 s maximum par Job, 4 Gio de commit et 256 processus. Aucun descendant ne subsistait après chaque Job.

## Provenance et comparaison historique

La baseline `9221c810d1b25f668c22eb4ef34606a7672dfaad` a produit une wheel neuve SHA-256 `1345ad2eb9ec1ae5c7f722d7e55d5bfdceba0f7d3d21709fa40e5350d8a9fce8`. Ses 569 fichiers produit Python/JSON concordent octet par octet avec le checkout et l'installation neuve. L'API a été exécutée hors checkout et son origine dans l'environnement installé a été vérifiée. Le build utilisait `python -m build --wheel --no-isolation`; son journal console intégral n'a pas été conservé dans un fichier séparé. Les sorties et reçus des essais le sont.

Les scripts historiques de la famille résiduelle proviennent de `ac0f1855a88cc66e48e629eadc4f0e681d1d719d`, les témoins TET4 L1/L2 de `ba36860a156468dd7c54ee435a809222e227205a`, et le diagnostic TET4 L3 optimisé de `096857b890353c8cf1c8e02007fe97c5455cb50a`. Les reçus historiques famille consultés indiquent une exécution depuis leur checkout source `src/solveur`, et non une wheel A3. Les transferts antérieurs à état imposé de l'audit solide utilisaient notamment la wheel locale a8 v7 SHA-256 `5015297cb6c374a4d588e6f08d88a27e32d560e82f3296674129b99b36b56d21` ; ils ne sont pas ces six nouvelles résolutions. Les anciens registres et autorisations restent inchangés.

La comparaison numérique aux sidecars historiques complets donne un écart absolu maximal de 1,08×10⁻¹⁴ sur les quatre erreurs des six cas. Pour TET4 L3, la différence de e_s est −1,46×10⁻¹⁵ par rapport à `0,06153606862707159`. Les hashes des sidecars historiques et les différences exactes figurent dans `history/comparison.json`. Cet accord numérique ne prouve ni l'identité générale des opérateurs ni la validité de tous les exports. En particulier `e_sigma` concerne les contraintes reconstruites depuis le déplacement natif par le post-traitement indépendant ; le champ de contraintes récupéré ou exporté nativement n'est pas vérifié ici.

Une relecture arithmétique séparée dans six autres processus a relu les états et appliqué le post-traitement scalaire historique Q8, sans assemblage ni résolution. Son écart relatif maximal avec les intégrales Q8 vectorisées est 2,33×10⁻¹³. Cette relecture utilise les mêmes données et l'oracle historique et a été réalisée par le même agent, pas par Luna High : aucune identité Luna n'était vérifiée dans le contexte actif.

La CI de la baseline a terminé avec logiciel et distribution `SUCCESS`, mais L01 `FAIL` sur la cellule Windows/Python 3.10 et la revue de matrice. Aucun run n'a été relancé manuellement. Les contrôles de la tête de cette PR sont consultables sur sa page GitHub et restent distincts des appels locaux.

Les scripts A3 ont été formatés puis gelés avant le prévol et les calculs. Le manifeste SHA-256 est `4863b25bbda8a5d459355dd73b473093771d7790458ec2108f8188fc5f581fbe`. L'archive historique, non redistribuée dans cette version ([limites de la projection](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md)) a pour SHA-256 `f363b374bd94c63f0e6a4edea10f7f3efc5c5b5892e05cd67dba73449d378e51`. Elle contient les sources gelées, modèles, états, métriques, reçus résumés, JUnit et contre-vérifications ; les chemins personnels sont absents des métadonnées publiques. L'archive locale complète `[LOCAL_PATH_WITHHELD_001]` contient aussi la wheel, les commandes, les reçus intégraux et les logs, SHA-256 `6d06a24d0fbe79ba0c12e9e3e90a20c8eb901af9d286b85b82cd6c345198788d`. Chaque archive a été relue membre par membre avec son inventaire SHA-256.

Pour inspecter ou rejouer les traitements hors solveur, extraire l'archive, vérifier `SHA256SUMS.json`, puis utiliser les scripts gelés `review-sources.zip`, `summary-sources.zip` et `history-sources.zip` avec les chemins d'entrée et de sortie indiqués dans leurs arguments. Le script de comparaison historique livré dans le checkout reçoit son dossier historique par la variable `QF_VV3D_HISTORY_ROOT` pour éviter de publier un chemin local. La version exacte exécutée figure dans `history-sources.zip`, liée par empreinte. Les captures historiques restent sous leurs propriétaires et leurs hashes sont enregistrés dans la comparaison. Le contrôle de provenance historique ne constitue pas un nouveau solve.

## Suite

Limiter la conclusion au cube VV3D manufacturé et à ces routes. Pour L02-B, préparer séparément une matrice MITC3/MITC4 couvrant membranes, flexion, cisaillement, distorsion, modes rigides et benchmarks de référence, avec ses propres identités et budgets. Aucun calcul L02-B n'est lancé ici.
