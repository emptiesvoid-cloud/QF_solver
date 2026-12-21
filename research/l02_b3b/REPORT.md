# L02-B3b · La triangulation déplace le défaut de cisaillement MITC3

> Les fichiers de résultats cités restent dans l’arbre Git complet de la même révision et sont omis des exports allégés. La lecture d’un export allégé ne permet pas de vérifier ces données ou de rejouer les contrôles correspondants.

**QF Solver 0.3.0 · 15 décembre 2026 · Expérience de développement sur une plaque de 2 mm, grille 40 × 32**

La succession des diagonales commande la phase du défaut. **Le passage du damier aux colonnes déplace et amplifie l’alternance.** À nombre égal de diagonales AC et BD, l’erreur L² de cisaillement passe de **74,8049 % à 107,3915 %**. La composante en colonnes représente 98,8484 % de la nouvelle erreur quadratique. **Avec AC partout, l’erreur descend à 31,1756 %**, mais elle se concentre au pourtour et les deux triangles d’un même carré se compensent souvent. Aucune des deux variantes ne satisfait la limite de 10 %.

Les deux résolutions publiques ont retourné `PASS`, chacune avec la décision de politique `WARNING` sur `EXPERIMENTAL_ROUTE`. Les contrôles mécaniques, les quatre autres objectifs B1 et les contrôles de reproduction sont satisfaits. Les données permettent de départager les mécanismes sur cette plaque. Elles ne justifient aucune promotion de MITC3 ni aucun changement de formulation.

[Contrat antérieur aux appels](PROTOCOL.md) · [Méthode](METHODS.md) · [Données, empreintes et relecture](README.md) · [Diagnostic B3a](../l02_b3a/REPORT.md) · [B1](../l02_b1/REPORT.md)

## 1. Décision par hypothèse

| Hypothèse | Statut | Observation discriminante |
|---|---|---|
| H1 · Influence de la succession des diagonales | **CONFIRMÉE DANS LE PÉRIMÈTRE** | À orientation globale équilibrée, passer du damier aux colonnes déplace le mode dominant et change la direction des compensations. Avec AC partout, ni le damier ni la signature croisée uniforme ne dominent après équilibre. La succession est discriminante. Le décompte AC/BD seul ne prédit pas l’amplitude. |
| H2 · Persistance d’un motif propre à la discrétisation | **PARTIELLEMENT ÉTAYÉE** | Le même terme croisé des rotations de coin subsiste et domine en colonnes. Le damier littéral disparaît dans les deux cas. En AC, la réponse des inconnues compense fortement le terme orienté et le défaut résiduel change de nature. Aucune indépendance vis-à-vis du maillage n’est démontrée. |
| H3 · Dégradation d’autres observables | **PARTIELLEMENT ÉTAYÉE** | Le recul du damier en colonnes accompagne de légères hausses des erreurs de flèche, de rotation et de travail. Le cisaillement brut y empire. Pour AC, qui réduit réellement la norme brute, les autres erreurs ciblées diminuent, mais 132 carrés de bord sur 140 se dégradent en cisaillement. Aucun nouveau dépassement d’un autre seuil B1. |
| H4 · Différence entre rigidité et récupération | **RÉFUTÉE DANS LE PÉRIMÈTRE** | Aux points communs, le champ natif et la ligne de cisaillement de la rigidité coïncident à la précision mesurée. La reconstruction indépendante aux sept points s’en écarte de moins de 7 × 10⁻¹¹ en norme normalisée. L’échantillonnage central seul ne reproduit pas l’intégrale continue. |

Les hypothèses peuvent se recouvrir. Le contraste entre deux solutions inclut les conséquences de la connectivité sur la rigidité et sur les charges nodales cohérentes. Il n’isole pas la part causale de chacune dans la variation du déplacement.

## 2. Précision brute et équilibre

Toutes les erreurs du tableau sont relatives, en %. DAM est le damier B1 archivé. AC et COL sont les deux seuls nouveaux équilibres. Le témoin MITC4 est relu dans B1. Les objectifs sont ceux de B1 à N3.

| État | Flèche centrale | Flèche L² | Travail | Moments L² | Cisaillement L² | Rotations L² |
|---|---:|---:|---:|---:|---:|---:|
| Limite | 1 | 1 | 2 | 5 | 10 | Sans seuil |
| DAM · B1 | 0,2663 | 0,4078 | 0,3974 | 3,5311 | **74,8049** | 0,2783 |
| AC uniforme | 0,2299 | 0,3751 | 0,3615 | 2,9788 | **31,1756** | 0,2430 |
| COL · colonnes | 0,2744 | 0,4155 | 0,4054 | 3,4819 | **107,3915** | 0,2870 |
| MITC4 · B1 | 0,0551 | 0,1914 | 0,1866 | 2,1161 | 2,6274 | 0,1259 |

**Déplacements et travail.** AC améliore la flèche centrale, la flèche intégrée, le travail et les rotations. COL les dégrade légèrement, sans dépassement. Les écarts relatifs entre vecteurs nodaux de flèche et DAM sont seulement de 0,03871 % en AC et 0,00832 % en COL. Ceux des rotations RX, RY sont de 0,11226 % et 0,07960 %. Ces différences modestes à l’échelle de la solution ont un effet important sur les petites différences cinématiques dont dépend Q.

**Moments.** La norme tensorielle L² s’améliore dans les deux cas, plus nettement en AC. Il n’y a pas d’échange observé entre un gain de cisaillement et une perte de précision des moments.

| Grandeur | Référence | DAM | AC | COL |
|---|---:|---:|---:|---:|
| Flèche centrale (µm) | −30,487366 | −30,406191 | −30,417268 | −30,403722 |
| Travail (µJ) | 6,09747349 | 6,07323982 | 6,07543256 | 6,07275668 |
| Énergie totale uᵀKu/2 (µJ) | 3,04873674 | 3,03661991 | 3,03771628 | 3,03637834 |
| Membrane (µJ) | 0 | 0 | 0 | 0 |
| Flexion (µJ) | 3,04864863 | 3,03648270 | 3,03761937 | 3,03618875 |
| Cisaillement (pJ) | 88,11766 | 137,21055 | 96,90837 | 189,58832 |
| Stabilisation de rotation normale (µJ) | Sans objet | 0 | 0 | 0 |

La part exacte de cisaillement vaut 2,8903 × 10⁻⁵ de l’énergie totale. Un bon travail global n’est donc pas une mesure sensible de la qualité de Q. La stabilisation est active avec son coefficient historique. Sa contribution nulle sur ces déplacements ne correspond pas à une désactivation.

**Équilibre global.** Les résultantes sont stables. Les réactions locales se redistribuent. Sur les DDL bloqués, la norme euclidienne de la différence des réactions numériques rapportée à DAM vaut 58,23 % en AC et 61,87 % en COL, avec l’échelle de moment Lc = 1 m. Sans oracle nodal de réaction, cette différence ne permet pas de classer les solutions. Les fichiers `nodal.csv` donnent les six composantes par nœud.

| Réactions et contrôles normalisés | DAM | AC | COL |
|---|---:|---:|---:|
| Rz (N) | 0,324227787639 | 0,324227787704 | 0,324227787634 |
| Mx à l’origine (N·m) | 0,129691115065 | 0,129691115092 | 0,129691115063 |
| My à l’origine (N·m) | −0,162113893825 | −0,162113893856 | −0,162113893822 |
| Résidu natif relatif du solveur | 2,610 × 10⁻¹⁰ | 3,356 × 10⁻¹⁰ | 3,350 × 10⁻¹⁰ |
| Résidu libre B1 | 9,561 × 10⁻¹⁰ | 1,042 × 10⁻⁹ | 1,662 × 10⁻⁹ |
| Défaut de force | 4,990 × 10⁻¹¹ | 1,486 × 10⁻¹⁰ | 6,526 × 10⁻¹¹ |
| Défaut de moment | 9,565 × 10⁻¹² | 9,108 × 10⁻¹¹ | 1,820 × 10⁻¹¹ |
| Identité fᵀu = uᵀKu | 4,550 × 10⁻¹² | 6,689 × 10⁻¹³ | 1,516 × 10⁻¹² |
| Énergie des points de rigidité vs uᵀKu/2 | 2,741 × 10⁻¹¹ | 1,827 × 10⁻¹⁰ | 4,208 × 10⁻¹¹ |

Les composantes Rx, Ry et Mz de la résultante sont nulles. Les contraintes imposées sont respectées. Les réactions libres et l’écart entre les réactions exportées et l’action sur les DDL bloqués sont nuls. Le contrôle mécanique B1 est à 10⁻⁸. La garde native reste à 10⁻⁷.

## 3. Que devient l’alternance ?

Figure « Erreur par carré et erreur multipliée par le signe de la diagonale, mêmes échelles » (`results/phases.png`, arbre complet)

Le produit de l’erreur par le signe σ de la diagonale rend visible l’enveloppe du mode. Le tableau donne la part de **l’intégrale quadratique brute** portée par chaque projection indépendante. Le seuil descriptif de dominance, fixé avant calcul, est 50 %. Les parts des trois projections ne sont pas un découpage additif.

| État | Damier | Colonnes | Signe constant | Coefficients (aₓ, aᵧ) sur la phase prescrite | Norme projetée / ‖Q exact‖ |
|---|---:|---:|---:|---:|---:|
| DAM | 99,6578 % | < 10⁻¹⁸ % | < 10⁻¹⁸ % | (0,46542 · 1,04519) | 74,6768 % |
| AC | 6,66 × 10⁻¹⁰ % | < 10⁻¹⁸ % | 4,3815 % | (0,05714 · 0,07632) | 6,5257 % |
| COL | < 10⁻¹⁸ % | 98,8484 % | < 10⁻¹⁸ % | (0,01694 · 1,71017) | 106,7714 % |

En COL, c’est surtout l’erreur **Y** qui suit σ Q̄ₓ. Les moyennes de deux carrés voisins s’opposent dans 100 % des paires disjointes selon X, contre 4,375 % selon Y. Les paires conservent respectivement 0,155 % et 99,598 % de la norme **carrée** des moyennes de carrés. En DAM, toutes les paires s’opposent selon les deux axes et conservent 0,154 % et 0,241 %. En AC, elles en conservent 65,92 % et 76,51 %. Les moyennes vectorielles globales de l’erreur sont inférieures à 10⁻¹² N/m en norme pour DAM et AC. En COL, la composante Y vaut −0,003393 N/m. Une signature croisée de signe constant peut avoir une moyenne spatiale nulle, puisque le champ de référence change de signe.

### Décomposition sans lissage

| Part de l’erreur quadratique | DAM | AC | COL |
|---|---:|---:|---:|
| Moyenne du carré | 99,6578 % | 42,8436 % | 99,1078 % |
| Dispersion des deux moyennes triangulaires autour de celle du carré | 0,1729 % | 56,0670 % | 0,8009 % |
| Variance intratriangle | 0,1693 % | 1,0894 % | 0,0913 % |
| Moyenne élémentaire, somme des deux premières lignes | 99,8307 % | 98,9106 % | 99,9087 % |
| Parallèle au cisaillement exact | 27,0816 % | 18,8219 % | 17,0243 % |
| Orthogonale au cisaillement exact | 72,9184 % | 81,1781 % | 82,9757 % |

Les trois premières lignes ferment le total. Les deux dernières le partitionnent indépendamment. La variance de l’erreur inclut la variation du champ exact dans le triangle. Sur les arêtes diagonales, 92,19 % des paires AC ont un produit scalaire négatif entre les deux moyennes d’erreur, contre 0 % pour DAM et 6,56 % pour COL. En COL, les deux populations de carrés d’orientation opposée donnent séparément 107,3915 % d’erreur relative. Aucune orientation isolée n’explique l’échec.

Figure « Cartes par triangle des normes et des composantes signées » (`results/facettes.png`, arbre complet)

### Le gain AC résiste-t-il à la suppression de toute moyenne ?

Oui pour cette solution et cette norme. On intègre ‖Qₕ − Q‖² dans chaque triangle **avant** de sommer. La norme brute baisse de 58,32 % et son carré de 82,63 %. La baisse est également visible sur les sept points de rigidité. Aucune compensation entre erreurs de signes opposés dans une moyenne spatiale ne peut produire à elle seule une telle baisse de la somme des carrés.

| Domaine | Nb de carrés | DAM | AC | COL |
|---|---:|---:|---:|---:|
| Pourtour d’une cellule, erreur relative locale | 140 | 71,6914 % | 88,5309 % | 102,4929 % |
| Intérieur hors pourtour, erreur relative locale | 1 140 | 75,2007 % | 8,8465 % | 108,0128 % |
| Cœur central, erreur relative locale | 320 | 75,0564 % | 13,6434 % | 107,7999 % |
| Part du pourtour dans l’intégrale d’erreur totale | 140 | 10,5782 % | **92,8752 %** | 10,4903 % |
| Médiane des RMS par carré (N/m) | 1 280 | 0,06530 | 0,00931 | 0,07644 |
| 95ᵉ percentile des RMS (N/m) | 1 280 | 0,11996 | 0,09111 | 0,19612 |
| Maximum des RMS (N/m) | 1 280 | 0,12950 | 0,14517 | 0,21182 |

En AC, 1 136 des 1 140 carrés intérieurs s’améliorent. L’intérieur fait varier le carré de l’erreur relative globale de −0,49346 et le pourtour de +0,03107. Le maximum local augmente. Le gain correspond donc à une réduction étendue dans l’intérieur et à une concentration résiduelle au bord. En COL, seuls 410 carrés sur 1 280 s’améliorent. La somme des gains locaux vaut 0,07369 contre 0,66740 de pertes. Les erreurs locales prennent pour référence le champ exact du domaine considéré. Le cœur est inclus dans l’intérieur.

## 4. Opérateur et déplacement résolu ont des effets différents

Les lignes donnent la connectivité utilisée pour reconstruire Q et les colonnes le vecteur nodal imposé. Chaque case recondense ses propres rotations. **Seule la diagonale du tableau est à l’équilibre.** Les deux premières prédictions hors équilibre à coins DAM ont été scellées avant le premier appel.

| Erreur L² de Q | u DAM | u AC | u COL |
|---|---:|---:|---:|
| Opérateur DAM | **74,8049 %** | 201,1030 % | 160,6844 % |
| Opérateur AC | 149,5394 % | **31,1756 %** | 160,6844 % |
| Opérateur COL | 149,5394 % | 201,1035 % | **107,3915 %** |

À coins DAM, changer la moitié des diagonales augmente l’erreur dans les deux cas. La phase prescrite porte alors 67,3630 % du total pour chacune des variantes. **C’est l’adaptation des inconnues à l’équilibre qui inverse le résultat en AC.** En COL, cette adaptation ne compense que partiellement la hausse. Le résidu libre du vecteur DAM appliqué au modèle alternatif vaut 1,706 fois la norme de la charge libre en AC et 17,02 fois en COL.

| Contraste à partir de DAM | AC | COL |
|---|---:|---:|
| Norme de l’effet direct D à coins DAM | 1,87035 | 1,87035 |
| Norme de l’effet U du changement de déplacement sur DAM | 1,58803 | 1,06567 |
| Norme de l’interaction I | 0,45153 | 0,61905 |
| Norme de la réponse G = U + I sur le nouvel opérateur | 1,47365 | 1,11227 |
| Cosinus entre D et G | −0,90946 | −0,72778 |
| Norme de la variation de champ D + G | 0,81023 | 1,30663 |
| Variation directe du carré de l’erreur | +1,67663 | +1,67663 |
| Variation du carré due à la réponse sur le nouvel opérateur | −2,13901 | −1,08291 |
| Variation nette du carré | **−0,46239** | **+0,59372** |

Les normes de différences de champs sont rapportées à ‖Q exact‖. Les trois dernières lignes utilisent son carré. L’interaction vectorielle ne se déduit pas d’une soustraction de normes. La double différence du **scalaire** erreur quadratique vaut −5,62368 et −3,10528. Valeurs complètes et produits scalaires (`results/crossed.json`, arbre complet).

Figure « Variations locales de l’erreur quadratique et interaction » (`results/effets.png`, arbre complet)

## 5. Rotations et condensation

La [dérivation B3a](../l02_b3a/METHODS.md) écrit la moyenne du carré, avec X qui échange les deux axes, sous la forme

```text
Q̄ₕ = S [ f p + (f_d/3) X r ] + σ S [ k X p + (f_d/3) r ].
```

Le vecteur p combine la pente moyenne de la flèche et les rotations de coin. Le vecteur r est leur différence mixte. Les deux termes portant σ changent de signe lorsqu’on inverse la diagonale à coins fixés. Les facteurs de condensation restent f_d = 0,05725023 le long de la diagonale et f_n = 0,09027772 dans la direction normale. Le conditionnement maximal du bloc interne vaut 1,03631. Sa stationnarité normalisée reste inférieure à 10⁻¹⁶.

| RMS vectorielle | DAM | AC | COL |
|---|---:|---:|---:|
| Rotation de coin, nœuds uniques (µrad) | 76,5232 | 76,5741 | 76,5352 |
| Rotation interne absolue (µrad) | 76,4550 | 76,4783 | 76,4488 |
| Écart interne à la moyenne des trois coins (nrad) | 89,4365 | 64,4552 | 100,6497 |
| p (× 10⁻⁹) | 10,2420 | 44,9575 | 27,0414 |
| r (× 10⁻⁹) | 158,0781 | 147,4707 | 147,6067 |

Le coefficient Y de σ S f_d r/3 projeté sur la phase prescrite est presque invariant, de 1,58771 à 1,58870. En AC, le coefficient de S f p devient −1,72989, celui de σ S k X p vaut +0,21785 et celui du terme en X r vaut −0,00033. Il ne reste que +0,07632. En COL, S f p ne fournit que −0,00596 en Y. Avec les autres termes, il reste +1,71017. En X, la compensation en colonnes ramène le coefficient total à +0,01694. Coefficients signés des quatre termes et de la cible (`results/rotation_terms.csv`, arbre complet).

Sur les moyennes des carrés, le produit scalaire de la part de G due à Δp avec G, divisé par ‖G‖², vaut 77,10 % en AC et 58,51 % en COL. Le complément vient de Δr. Il s’agit d’une attribution algébrique signée de la **réponse moyenne**, non d’une répartition de l’erreur totale. La condensation pondère les deux directions et participe au mécanisme. Les contrôles locaux ne montrent aucun défaut d’élimination. Aucun état d’équilibre sans condensation n’a été calculé.

## 6. Champ mécanique, récupération et précision numérique

| Contrôle indépendant | DAM | AC | COL |
|---|---:|---:|---:|
| Erreur de Q aux sept points de rigidité | 74,8049 % | 31,1756 % | 107,3915 % |
| Erreur de Q aux seuls barycentres natifs | 74,7205 % | 31,0005 % | 107,3257 % |
| Écart normalisé rigidité / arêtes, 17 920 points par état | 6,64 × 10⁻¹¹ | 6,92 × 10⁻¹¹ | 6,60 × 10⁻¹¹ |
| Écart normalisé export / rigidité au barycentre | 0 | 0 | 0 |
| Écart relatif d’énergie de cisaillement intégrée | 5,67 × 10⁻¹² | 1,45 × 10⁻¹² | 6,79 × 10⁻¹² |
| Défaut maximal de fermeture locale | 3,20 × 10⁻¹⁵ | 2,08 × 10⁻¹⁵ | 2,97 × 10⁻¹⁵ |

Le calcul de l’énergie de cisaillement par le seul produit quadratique de la sous-matrice projetée, déjà arrondie, est plus sensible. L’écart relatif avec l’intégrale des lignes de cisaillement atteint 4,97 × 10⁻⁶ en AC. Ce diagnostic distinct est supérieur à 10⁻⁸. Le contrôle H4 prévu compare les **champs** et leur intégrale. Le contrôle B1 compare l’énergie **totale** à uᵀKu/2. Tous deux satisfont leurs limites. L’écart sur la petite sous-énergie ne démontre ni deux champs différents ni une précision garantie du calcul global.

Les erreurs de champ, de flèche centrale et de travail obtenues indépendamment s’accordent à 2,12 × 10⁻¹³ près au maximum sur les trois états. Sur les deux nouveaux cas, le contrôle local à 60 chiffres porte sur 96 points. L’écart vectoriel maximal avec les arêtes en binary64 est 1,85 × 10⁻¹⁴ N/m. Ces données rendent insuffisante une explication par un arrondi local ou un lissage. Elles ne bornent pas l’erreur du vecteur issu de la factorisation globale. La correction B2a des moyennes nodales dans des repères compatibles est indépendante de cette expérience.

## 7. Périmètre et suite proposée

**Verdict.** Le mécanisme de B3a persiste à l’équilibre sous une autre alternance. Son amplitude dépend fortement de la réponse des degrés de liberté. Les colonnes imposent une phase dominante différente, tandis qu’AC transforme surtout le défaut en écarts entre triangles et en concentration de bord. Le résultat négatif de COL et le dépassement de 10 % en AC sont conservés. Une seule épaisseur, une grille, une charge et les appuis étudiés ne permettent de conclure ni sur la convergence ni sur une triangulation optimale.

**L02-B3c proposé, non lancé.** Commencer hors résolution par une décomposition des résidus sur les DDL libres de bord et d’intérieur à partir des matrices archivées, avec sommation étendue. Si un mandat distinct autorise ensuite des résolutions, comparer en priorité AC et un damier de référence à un unique niveau plus fin, avec les mêmes contrôles et deux définitions préalables de la bande de bord, en nombre de mailles et en largeur physique. Cela permettrait de tester si le défaut AC se resserre avec h ou reste étendu. Une attribution entre ΔK et Δf demanderait en plus une étude de sensibilité distincte. Aucune correction de formulation n’est proposée.
