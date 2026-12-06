# F36 TET10 · flexion en grandes transformations

F36 est une barre de 1 m suivant X, de section carrée 31,25 mm × 31,25 mm. Le modèle compte 3 577 nœuds, 1 944 TET10 et 10 584 DDL libres. Les 49 nœuds à X = 0 sont encastrés. Les 49 forces nodales de bout, à X = 1 m, sont des forces mortes suivant +Z. Le matériau Saint-Venant–Kirchhoff a E = 2,1 GPa et ν = 0. À `p = 1,5`, la résultante de charge atteint 250,339508 N. Le facteur `p` est sans dimension. Le numéro de pas QF est un indice dans une grille absolue, avec `p = pas / 2512` pour ce dossier. Le point terminal correspond au pas 3768.

## Déformée et courbes

![Projection X–Z des nœuds initiaux et déformés, à l’échelle réelle pour les deux solveurs](data/terminal-deformation.png)

![Courbes de flèche et d’énergie QF Solver et Code_Aster aux mêmes charges](data/load-curves.png)

![Écarts signés entre Code_Aster et QF Solver sur la flèche et l’énergie](data/common-load-differences.png)

Le CSV contient **57 états à charge commune**. La première ligne de données (`increment=0`, `step=0`, `p=0`) est l’état initial nul. Les 56 lignes suivantes correspondent aux incréments acceptés par Code_Aster. La colonne `increment` numérote les états comparés alors que `step` désigne le pas de la grille QF. Les abscisses `p = step / 2512` sont strictement croissantes et non uniformes. La dernière ligne est `increment=56`, `step=3768`, `p=1,5`. Chaque écart est calculé directement entre les deux valeurs de la ligne, sans interpolation. L’axe de flèche représente UZ moyen sur les mêmes 49 nœuds de bout. Le CSV source donne aussi la moyenne surfacique P2, intégrée sur 18 TRI6.

| Observable à p = 1,5 | QF Solver | Code_Aster | Code_Aster − QF Solver |
| --- | ---: | ---: | ---: |
| UZ nodal moyen au bout (m) | 0,411292651542 | 0,411294695607 | +2,0441 µm |
| Énergie évaluée sur Hammer4 (J) | 46,565791686 | 46,566306736 | +5,1505e−4 J |
| Énergie sur la règle de résolution de chaque code (J) | 46,565791686 | 46,566134913 | +3,4323e−4 J |
| Minimum de det(F) aux points Hammer4 | 0,9808488002 | 0,9808502378 | +1,4376e−6 |

L’écart maximal terminal d’une composante de déplacement est de 2,0702 µm. Pour la contrainte de Cauchy, l’écart L² relatif terminal aux points Hammer4 est de 2,6790e−4 et le maximum d’erreur de composante atteint 16,96 kPa. Les normes L² volumiques utilisent les poids Hammer4 et les jacobiens de référence, avec la norme du champ QF au dénominateur. Les énergies intègrent la densité `½ E_GL:S`. Le résultat terminal détaillé inclut les réactions en N et les bilans de moment en N·m dans les configurations initiale et courante.

### Quadratures et portée

- **QF Solver** résout avec Hammer4, quatre points de permutations barycentriques de `(a,b,b,b)` où `a ≈ 0,5854101966`, `b ≈ 0,1381966011`, de poids 1/24 sur le tétraèdre de référence. La voie TET10 Total Lagrangien et la reprise compensée high/low sont expérimentales. Les états du chemin QF viennent de campagnes successives, avec provenance par capture ou rejeu. Le terminal high/low est conservé dans le checkpoint du pas 3768.
- **Code_Aster 18.1.0** résout avec `RIGI=FPG5`, cinq points pour le TETRA10. Le barycentre a un poids de −2/15. Les quatre permutations de `(1/2,1/6,1/6,1/6)` ont un poids de 3/40. Le calcul part de l’état nul et converge aux 56 incréments enregistrés.
- Les champs volumiques comparés et la courbe principale d’énergie sont calculés aux mêmes points Hammer4 à partir des deux champs de déplacement. La courbe d’écarts montre aussi l’énergie Code_Aster sur FPG5 moins l’énergie QF sur Hammer4. Les contraintes (Pa), les déplacements (m), l’énergie (J) et `det(F)` (sans dimension) sont exprimés en SI. Ces écarts documentent un seul maillage et un seul trajet de charge expérimental.

## Données et régénération

```sh
python examples/f36_tet10/plot.py
```

| Fichier | Provenance |
| --- | --- |
| [Charges communes et observables](data/common-loads.csv) | Source `f36-code-aster/comparison/comparison-curve.csv` du calcul archivé. SHA-256 `bab6265b04c2028bc96e8dfa9835407ab6aa0a91396c7497d7c3b2d203b6c1ac`. |
| [Écarts aux charges communes](data/common-load-differences.csv) | Différences signées Code_Aster − QF Solver, dérivées ligne à ligne. |
| [Nœuds et déplacements terminaux](data/terminal-nodes.csv) | Export de `nodes`, `u_qf` et `u_aster` du fichier `f36-code-aster/comparison/terminal-common-fields.npz`, SHA-256 `be4b25d6121b187d4f16964ee3d00d4605d86d261fff9a33a0c5523e2ac55fdc`. Index des nœuds à partir de zéro. |
| [Résultats terminaux et contrôle MED](data/terminal-summary.json) | Fichier `f36-code-aster/comparison/comparison-summary.json` de la même archive. |
| [Revue d’intégration high/low](../../docs/verification/f36-tet10-high-low-integration-030.md) | Périmètre produit, contrat HL05, statuts et traçabilité du port. |

Le SHA-256 du checkpoint QF terminal d’origine est `31b6c7d2e949df91813b7292da723945a7fe20cf753d80ac00cd77bd40256ffb`. La déformée montre les positions nodales `X + u` projetées dans le plan X–Z avec une échelle géométrique identique dans les deux panneaux.

## Exemple de reprise high/low

L’exemple HL05 restaure l’état accepté 1507 et l’état précédent 1472. La vérification locale hors FEM va jusqu’à la construction du prédicteur sécant du pas 1630. Le [modèle de reprise](resume/model.json) contient des références portables. Les deux modèles d’origine et leurs deux checkpoints sont dans [l’archive d’entrées](resume/accepted-inputs.zip). Les modèles historiques conservent leurs métadonnées et leurs empreintes. Leurs anciens chemins internes n’interviennent pas lors de la restauration de ces états.

Depuis un checkout installé avec `python -m pip install -e .`, contrôler l’identité des entrées, les appuis et la construction du prédicteur sans résoudre :

```sh
python examples/f36_tet10/resume.py
```

La commande affiche les pas 1472 et 1507, la cible 1630 et un rapport de prédiction voisin de 3,51428571429. L’option `--run` lance la résolution FEM de cet incrément. Les résultats décrits ci-dessous proviennent de la capture archivée. La commande de résolution requiert un nouveau dossier de sortie.

```sh
python examples/f36_tet10/resume.py --run results/f36-hl05
```

La capture HL05 archivée donne un segment convergé à `p = 0,6488853503184714`, quatre corrections, 10 584 mots bas non nuls, UZ moyen = 0,206858127338 m et une énergie de 10,9492767743 J. Le résidu libre restauré vaut 6,81e−11 avec les deux mots et 1,36e−9 avec le mot haut seul, pour une tolérance Newton de 1e−9. Le garde direct a accepté les quatre corrections. Le contrôleur complémentaire exact est configuré, avec recours conditionnel à `psutil` s’il doit être déclenché. Lors d’une résolution, l’exemple écrit un JSON et un checkpoint retenu au pas 1630. Le script contrôle le segment, la convergence, la présence du checkpoint et du mot bas, le déterminant positif, le résidu et les deux bornes du témoin Code_Aster (2 µm sur la flèche, 3e−5 relatif sur l’énergie Hammer4).
