# Conditions aux limites et travail des réactions

MIXTE garde UZ sur chaque côté, RX sur x = 0 ou 1 et RY sur y = 0 ou 0,8. Les jauges bloquent UX et UY en (0,0) et UY en (1,0). RZ reste libre. Aux quatre coins les deux rotations sont déjà nulles. TRACE ajoute uniquement RY = −Bα cos(αx) sin(βy) sur les deux côtés verticaux et RX = Bβ sin(αx) cos(βy) sur les deux horizontaux, hors coins. Aucune bulle interne n'est prescrite.

Le format `fixed_dofs` de la wheel ne décrit que des zéros. Son interface JSON `multipoint_constraints` expose des différences affines ordonnées. Chaque équation exprime la rotation relative sur un même côté, `R_i − R_coin = R*(i) − R*(coin)`, mesurée depuis l'extrémité de coordonnée variable minimale. Le deuxième terme est la même rotation physique sur le coin déjà fixé. Les deux coefficients sont +1 et −1. Aucun nœud auxiliaire, terme nul, ressort ou changement de charge. La substitution native résout la relation du coin et donne l'offset analytique. Les colonnes indépendantes du transformé T sont exactement les colonnes d'identité libres. Le prévol vérifie entrée par entrée T, l'offset, l'expansion de I, la matrice réduite symétrisée et Tᵀ(f−K offset). L'API restera sous politique active.

| Grille | DDL totaux | Zéros MIXTE | Rotations ajoutées | Libres TRACE | Internes condensés |
|---|---:|---:|---:|---:|---:|
| 40 × 32 | 8 118 | 295 | 140 | 7 683 | 5 120 |
| 80 × 64 | 31 590 | 583 | 284 | 30 723 | 20 480 |

Le maximum absolu des valeurs ajoutées est 1,197201516 × 10⁻⁴ rad. La trace d'arête est linéaire entre sommets. Les écarts aux milieux de chaque segment sont contrôlés séparément. Les deux familles restent distinctes d'un encastrement homogène.

Le vecteur natif `reactions` expose les lignes fixes historiques. Pour inclure les équations affines, le bilan utilise R = (Ku−f) sur le complément des colonnes indépendantes, zéro ailleurs. Avec les équations relatives, les multiplicateurs de liaison et les réactions du coin se combinent en cette même action physique. On vérifie uᵀKu = uᵀf + uᵀR à la tolérance B1, résidu libre séparé. Le travail de R est conservé même si son analogue continu est nul. L'énergie élastique vaut la moitié du travail final total en chargement proportionnel.
