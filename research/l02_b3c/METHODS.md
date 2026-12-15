# L02-B3c · Méthodes et conventions

## Provenance et portée

Les deux expériences suivent le [contrat](contract.json) et le [protocole](PROTOCOL.md) enregistrés avant la phase A. Le [bilan hors résolution](PHASE_A.md) précède le [prévol](PREFLIGHT.md). Les six documents demandés de B3a et B3b ont été lus dans la copie Owner contrôlée contre la [tête scientifique de la PR 192](https://github.com/emptiesvoid-cloud/QF_solver/tree/52b6941ad76eb58b054ef4ce5531efccefd69abf/research). L’arbre B1 de cette tête correspond aux mêmes objets Git que la [référence B1](https://github.com/emptiesvoid-cloud/QF_solver/tree/aa3edf541a14dc27da97c71a10d585f68bc20402/research/l02_b1). Les empreintes des documents et les inventaires sont dans `setup/intake.json`, `history/SHA256.json` et `prior/SHA256.json` de l’archive. Les opérandes retenus et leurs empreintes sont énumérés dans [sources.json](sources.json).

L’archive B1 fournit DAM40, celle de B3ab fournit AC40 et COL40 ainsi que les résultats B3b sur les trois maillages. Les données primaires incluent K, la réduction et la transformation creuses, le chargement, la numérotation, les blocages, les déplacements, les efforts internes, les réactions et les champs aux points natifs. Aucune réécriture de ces sources. Les tableaux issus de la série 04 ont été scellés dans [phaseA.json](phaseA.json). Le modèle AC80 et le modèle DAM80 ont été chargés et identifiés séparément avant appel. Le [manifeste](manifest.json) porte les empreintes des fichiers et celles des objets chargés.

Les deux résolutions utilisent la même wheel historique et la voie publique `solve_model(model, enforce_policy=True)`. La lecture des opérateurs locaux de la wheel est exclusivement un contrôle hors résolution. Un module de développement ajoute deux nœuds nommés au lanceur. Aucun fichier du solveur ni de qualification ne change. L’identifiant de modèle enregistré est celui du signal attesté dans le contrat. Aucun niveau d’effort n’est renseigné.

## Données de référence

Longueurs Lx = 1 m et Ly = 0,8 m, épaisseur t = 0,002 m, module Y = 70 GPa, ν = 0,30, masse volumique 1 kg/m³, coefficient de cisaillement κ = 5/6. Poser α = π/Lx, β = π/Ly, s = α² + β², φ = sin(αx) sin(βy), q₀ = −1 N/m². La pression vaut q₀φ sur +Z. La rigidité de flexion est D = Yt³ / [12(1−ν²)], celle de cisaillement S = κYt / [2(1+ν)]. Avec B = q₀/(Ds²) et W = B + q₀/(Ss), la solution de Reissner–Mindlin utilisée dans `l02_b1/oracle.py` est

- w = Wφ et (RX, RY) = B(∂yφ, −∂xφ).
- v = (RY, −RX), γ = ∇w + v, Q = Sγ = (q₀/s)∇φ.
- (Mxx, Myy) = DBφ (α²+νβ², β²+να²). Mxy = −DB(1−ν)αβ cos(αx) cos(βy).
- N est nul. Le travail vaut q₀WLxLy/4, l’énergie de flexion q₀BLxLy/8 et l’énergie de cisaillement q₀(W−B)LxLy/8.

La résultante de pression vaut 4q₀LxLy/π². Les moments en O sont (Ly Fz / 2, −Lx Fz / 2, 0). La norme quadratique exacte de Q sur la plaque est RΩ = q₀²LxLy/(4s) = 0,00790799482 N². Le cisaillement est exprimé en N/m. Les angles et p, r, δ sont sans dimension. Pour M, la norme tensorielle compte deux fois le carré de la composante xy. La flèche L² porte sur w. La flèche centrale est la valeur au nœud du centre et le travail discret est fᵀu. Les cinq erreurs sont positives, normalisées chacune par la valeur absolue ou la norme analytique correspondante.

## Nœuds, connectivités et appuis

Le nœud (i,j) a l’indice i(ny+1)+j. A, B, C, D désignent ici les coins sud-ouest, sud-est, nord-est et nord-ouest d’une macrocellule de côté h. AC associe ABC à ACD. DAM emploie ces deux triangles si i+j est pair, ABD et BCD sinon. Deux constructions de la connectivité sont comparées. Vérifier le recouvrement, les contours orientés, les longueurs, les angles, les normales +Z, les aires et les Jacobiennes. Sur la grille fine, chaque déterminant affine vaut 0,00015625 m² à l’arrondi près. Chaque aire vaut sa moitié. Les déplacements et rotations sont transportés entre repères par la matrice locale de chaque triangle. La comparaison de Q s’effectue dans les axes globaux X et Y.

UZ est bloqué sur tout le bord, RX sur x = 0 et Lx, RY sur y = 0 et Ly. Les jauges UX, UY à l’origine et UY en (Lx,0) sont inchangées. Comptages et coûts dans le [prévol](PREFLIGHT.md). La charge nodale provient des intégrales compatibles des fonctions P1 multipliées par la pression. Comparer Q8, Q12, une intégration indépendante, le modèle rechargé et les torseurs. La restriction des charges par la transposée de l’interpolation P1 donne des écarts relatifs de 3,13e−15 pour AC et 2,35e−15 pour DAM vis-à-vis de leur parent. La différence de charges AC80−DAM80, rapportée en norme infinie à DAM80, vaut 0,24995. Ni charges discrètes ni rigidités ne sont supposées invariantes.

## Cinématique et condensation

La [dérivation B3a](https://github.com/emptiesvoid-cloud/QF_solver/blob/52b6941ad76eb58b054ef4ce5531efccefd69abf/research/l02_b3a/METHODS.md) est réutilisée sur les déplacements imposés à l’analyse. Les fichiers `b3a/mechanics.py`, `b3a/controls.py` et `b3a/precise.py` sont identiques aux sources archivées. La rotation intérieure est reconstruite par stationnarité du bloc de deux inconnues de chaque triangle, sans force externe associée. L’identité locale pour la moyenne de cisaillement est Q̄ₕ/S = g + δ/2. Le vecteur g réunit le gradient de w et les rotations de coin dans l’opérateur d’arêtes. δ est la correction à la rotation moyenne des trois sommets exprimée dans la convention v. Les tableaux de rotations physiques contiennent (−vᵧ, vₓ). La stationnarité publiée vaut 2‖défaut interne‖₂ / (S‖g‖₂) sur chaque groupe.

Pour le carré, soit J(x,y) = (y,x). Définir les vecteurs

- pente = (wB−wA+wC−wD, wD−wA+wC−wB)/(2h),
- p = pente + (vA+vB+vC+vD)/4,
- r = (vA−vB+vC−vD)/4.

Pour λ égal à 1/2 puis 3/2, poser Hλ = 4,05 D [2(1−ν)+(1+ν)λ]/h² et fλ = Hλ/(Hλ+S/4). Appeler fd, fn les deux valeurs, f = (fd+fn)/2 et k = (fd−fn)/2. Le signe σ vaut +1 pour AC et −1 pour BD. La moyenne d’erreur sur le carré est donnée par l’identité

**ē = Sf p + Sk σ Jp + (S fd/3) Jr + (S fd/3) σ r − Q̄.**

Les quatre termes de cinématique correspondent à `p_iso`, `p_cross`, `r_exchange` et `r_cross`, dans cet ordre. Deux portent explicitement σ. p et r eux-mêmes dépendent des déplacements obtenus à l’équilibre numérique. La norme de l’écart à l’identité, divisée par √RΩ, est au plus 2,64e−11. Pour chaque terme T, la contribution signée est Σ A T·ē / E sur la zone. La somme rejoint la part des moyennes de carrés à 1,32e−11 près. Les signes et les compensations interdisent d’interpréter ces nombres comme un partage positif ou des effets causaux indépendants.

`matrix_points.py` réapplique la transformation du produit et sa configuration condensée aux DDL natifs, évalue les sept matrices de cisaillement par élément et compare les résultantes à la construction d’arêtes. Le point central est également confronté au résultat natif. L’énergie par intégration des lignes est ∫‖Qₕ‖²/(2S). Le produit quadratique de la petite matrice de cisaillement déjà projetée est publié séparément. La reconstruction B1 et le contrôle indépendant `crosscheck.py` fournissent des vérifications supplémentaires des déplacements, rotations, moments, énergies et erreurs. Aucune moyenne nodale B2a n’intervient.

## Identités de variance et projections

Sur T, noter e = Qₕ−Q, μT = ∫T e / AT. Alors ET = AT‖μT‖² + ∫T‖e−μT‖². Dans une paire de triangles, ē est la moyenne des μT pondérée par les aires. Ajouter exactement les trois termes

1. A‖ē‖²,
2. Σ AT‖μT−ē‖²,
3. Σ ∫T‖e−μT‖².

Appliquer la même identité aux paires disjointes de carrés adjacents (0,1), (2,3) et suivantes, séparément selon X puis Y. La fraction conservée compare le terme moyen après regroupement au terme moyen avant regroupement. Calculer indépendamment les intégrales de (e·Q)²/‖Q‖² et det(e,Q)²/‖Q‖². Les zéros isolés de Q sont de mesure nulle. L’écart Q12/Q24 de la part orthogonale peut atteindre 8,0e−9. Il décrit la quadrature près de ces zéros. La fermeture parallèle + orthogonale est testée à la même quadrature.

Les signatures fixées sont σ = 1, (−1)ⁱ et (−1)ⁱ⁺ʲ. Pour chaque phase, projeter les deux composantes de ē sur z = σ JQ̄, avec coefficients aᵢ = Σ A zᵢ ēᵢ / Σ A zᵢ². Diviser la norme projetée au carré par E, incluant la variance. Les projections ne sont pas cumulées. Aucun ajustement de phase. Les pondérations sont toujours géométriques. La somme des erreurs quadratiques s’effectue avant toute représentation graphique.

## Intégration régionale

La distance d vaut min(x,Lx−x,y,Ly−y). Les partitions A et B, le cœur et les intervalles sont ceux du [protocole](PROTOCOL.md). Chaque carré commun de 12,5 mm est coupé géométriquement suivant la diagonale native, puis par les tranches de d. Dans chaque angle du pourtour, deux rectangles d’intérieurs disjoints couvrent le L de la tranche. On omet un éventuel morceau vide. Les coupes utilisent des coordonnées dyadiques sur le carré unité. Les polygones sont triangulés pour la quadrature uniquement. Pour un point (x,y) du triangle natif de centre (xc,yc), la forme affine évaluée est

**Qₕ(x,y) = Q̄ₕ + [S tw / (2 AT)] (y−yc, xc−x).**

tw est le coefficient de torsion de la construction d’arêtes. La réintégration de chaque triangle retrouve son erreur d’origine. Appliquer la transformation de Duffy et les produits de Gauss d’ordres 8 et 12, avec poids et Jacobienne. Intégrer également la référence par primitives trigonométriques sur les rectangles. Vérifier les aires et R, les fermetures à chaque niveau, la comparabilité de R et des aires sur B et le bilan E = aire × RMS². L’écart cumulé en valeur absolue Q8/Q12 sur les fragments vaut au plus 2,78e−16 de E global. Ce contrôle de sensibilité ne donne pas une borne rigoureuse sur l’erreur d’intégration.

Les tableaux portent E, R, √E, √(E/R), E/RΩ, √(E/RΩ), E/EΩ, aire, E/aire et RMS. Les quantiles et le maximum portent sur les RMS par carré commun ou morceau de ce carré dans la tranche, pondérés par aire. `sampled_max` désigne le plus grand échantillon Q12 de la norme locale. `tri_max` est le maximum des RMS par triangle natif. Aucun des deux ne certifie le supremum continu. Les côtés sont orientés par X ou Y croissant. Les profils de coin emploient max(min(x,Lx−x),min(y,Ly−y)). Les largeurs cumulatives viennent du premier franchissement tabulé et leurs bornes ne dépendent pas d’un ajustement de courbe.

## Résidus et précision

Calculer Ku−f en CSR dans l’ordre natif et le comparer aux sorties. Pour le contrôle B1, diviser les composantes de moments par Lc = 1 m. La norme infinie sur DDL libres est divisée par le plus grand des deux maxima libres de Ku et f. Les défauts de torseur sont divisés par |Fz| et |Fz| Lc. L’identité de travail compare fᵀu à uᵀKu avec le maximum des deux valeurs absolues au dénominateur. Le rapport d’énergie compare l’intégrale des contributions à uᵀKu/2. L’erreur analytique totale et l’erreur analytique de cisaillement ont leurs propres dénominateurs. La garde L² du produit et le critère indépendant B1 ne sont pas interchangeables.

`residuals.py` convertit exactement les opérandes binary64 en entiers multipliés par 2⁻³⁸⁴, avec refus si un dénominateur sort de la grille. Les produits et la somme par ligne sont calculés en entiers de précision arbitraire avant mise à l’échelle par 2⁻⁷⁶⁸ et arrondi final. Les témoins retrouvent 2⁻¹⁰⁰ dans une somme et −2⁻⁸⁰ dans un produit annulés en binary64. La précision étendue s’applique aux opérandes conservés. Elle ne restaure aucune information perdue dans leur génération. La voie décimale à 60 chiffres est vérifiée par 1 + 10⁻⁵⁵ et 1 + 2⁻¹⁰⁰. Sur 48 points par état, soit 240 ici, l’écart absolu maximal de Q est de 6,80e−14 N/m et celui de rotation interne de 2,29e−20 rad.

Les actions de chaque bloc de rigidité élémentaire sont regroupées seulement à géométrie locale et repère identiques bit à bit. Chaque élément conserve ses déplacements. Une réinsertion creuse compare K et les sommes avant et après assemblage. Les efforts internes et le chargement de chaque face, les résidus libres et réactions sont distincts. Les lecteurs des équilibres croisés n’effectuent aucune factorisation. La petite taille du résidu ne fournit pas une borne d’erreur de déplacement sans information sur l’inverse de la rigidité réduite. Aucune nouvelle inversion n’a été effectuée.
