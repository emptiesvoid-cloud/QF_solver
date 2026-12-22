# L02-A1: contrat de développement avant calcul

Le produit est la wheel construite sur le commit `7414c468825078ca72c53fbd93d98589c7af1df2`, arbre `ebe19c6a0802b9865b3dc417a39b2829f3581943`. La branche de banc et les scripts sont distincts du code numérique de cette wheel. La présente inscription est locale, explicite et distincte de l'automatisation L01 et de toute qualification.

| Cas | Maillage | Entrée | Chemin de résolution |
|---|---|---|---|
| A | 16×2×2 | `models/l1_16.json` | `qf_solver.solve_model` → assembleur L1 par paires |
| B | 16×2×2 | `models/hex8_16.json` | `qf_solver.solve_model` → HEX8 à 8 points |
| C | 4×2×2 | `models/j7_4.json` | `qf_solver.experimental.j7_distorted.solve_distorted_j7(..., formulation="mean")` |
| D | 4×2×2 | `models/j7_4.json` | `qf_solver.solve_model` → HEX8 à 8 points |

A/B ne diffèrent que par la famille des éléments. C/D utilisent le même JSON et le prévol vérifie les forces et appuis effectivement produits par l'API spécialisée. Aucun alias SRI JSON n'est créé. Les coordonnées, connectivités et leur ordre, déterminants aux points de Gauss, matériau, charges, appuis et sites de lecture sont vérifiés avant tout solve. E = 1 000 000 Pa, ν = binary64(0,495), les neuf noeuds de bout ont chacun une charge −binary64(1/9) N en z et un poids rationnel 1/9 pour la lecture. La résultante nominale est (0,0,−1) N et le moment en O (−0,5,20,0) N·m. La traction continue est −400|y−1/2||w−1/2| e_z Pa et dS=0,04 dy dw, avec z=w/25+3x(y−1/2)/10000. La référence concerne cette traction répartie et sa lecture pondérée ; elle ne qualifie pas un continuum à neuf charges ponctuelles. La charge enregistrée a l'échelle exacte s=9·fl(1/9)=(2^54−1)/2^54.

Pour D signé négatif et d=−D, le certificat continu indépendant encadre s_cont dans [L,U], les fractions exactes figurant dans `compare.py`. Le minimum de |d−s_cont|/s_cont est max(0,1−d/L,d/U−1) ; son maximum est max(|d/L−1|,|d/U−1|). Verdict sur tout l'intervalle : maximum ≤ 1/50 ; exclusion si minimum > 1/50 ; sinon indéterminé. Les bornes sont inclusives. Un signe positif est exclu. La précision ne constitue pas un critère de succès de processus ni une qualification.

Avec F les charges effectivement stockées, R les réactions aux degrés imposés, K l'opérateur de la formulation et u son champ physique complet, les quatre ratios sont limités à 1e−10 :

1. Identité énergétique : |uᵀKu−uᵀF|/2 en J, divisé par max(1 J, |uᵀF|/2).
2. Résidu libre : ‖(Ku−F)_libre‖₂ en N, divisé par max(1 N, ‖F‖₂).
3. Force : ‖Σ(R+F)‖₂ en N, divisé par max(1 N, ‖F‖₂).
4. Moment en O : ‖Σ x×(R+F)‖₂ en N·m, divisé par max(1 N·m, 20 m·‖F‖₂).

R=(Ku−F) sur les degrés fixes et zéro ailleurs ; charge descendante négative. uᵀKu et uᵀF sont des travaux complets, leur moitié est une énergie. L1 utilise ses deux mots, les actions reconstruites et condensées et les contrôles de stationnarité, travail et liaison du produit ; C conserve les deux mots de déplacement et les deux mots des blocs. Les HEX8 complets sont des résultats à un mot et leur bilan est recalculé en décimal sur la matrice binaire assemblée ; cette reconstruction réutilise le même opérateur et ne constitue pas une preuve indépendante de la loi matérielle.

Le lancement impose une réservation nouvelle par cas, un nodeid exact et une tentative sans reprise, un verrou, un seul fil BLAS, 600 s par cas, 3 600 s pour la série et ses contrôles locaux, 4 Gio de commit Job Object et 256 processus. Le RSS est une observation échantillonnée assortie d'un arrêt soft, pas le commit. Les contrôles d'espace, tailles, délai, sortie et disparition des descendants restent actifs. Un état défavorable est conservé tel quel. Les tentatives n'utilisent ni états historiques ni solveur externe.

Le résultat est expérimental et ne modifie aucun registre ni seuil de qualification. La très grande flèche par rapport aux 20 m de longueur est une vérification formelle du problème linéaire et ne valide pas les petits déplacements physiques sous cette charge.
