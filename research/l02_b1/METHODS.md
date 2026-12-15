# Méthode et contrôles B1

[Décision et résultats](REPORT.md) · [Contrat prospectif](contract.json) · [Détail par cas](summary/TABLES.md)

## Entrées et référence

Le rectangle mesure `a = 1 m` et `b = 0,8 m`. Tous les nœuds ont z nul et toutes les normales pointent vers +Z. Un matériau isotrope en unités SI est employé avec `E = 70 GPa`, `ν = 0,30`, `G = E/[2(1+ν)]` et `κ = 5/6`. La masse volumique de 1 kg/m³ des entrées historiques est conservée, sans contribution inertielle en statique.

| Maillage | Macrocellules | Nœuds | DDL totaux | Fixes | Libres | Éléments T3 / Q4 | Variables internes MITC3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Patch | 4 × 4 | 25 | 150 | 78 | 72 | 32 / 16 | 64 |
| N1 | 10 × 8 | 99 | 594 | 79 | 515 | 160 / 80 | 320 |
| N2 et distordu | 20 × 16 | 357 | 2 142 | 151 | 1 991 | 640 / 320 | 1 280 |
| N3 | 40 × 32 | 1 353 | 8 118 | 295 | 7 823 | 2 560 / 1 280 | 5 120 |

Les nœuds sont numérotés `i(ny+1)+j`. À partir du coin inférieur gauche, les coins A, B, C, D se suivent dans le sens trigonométrique. Sur MITC3 la diagonale AC découpe les cellules de parité paire et BD celles de parité impaire. À l’intérieur des maillages distordus, `dx = 0,1 hx (−1)^(i+j)` et `dy = 0,1 hy (−1)^i`. Les bords restent fixes.

Le [prévol](preflight.py) contrôle chaque élément, les orientations, les angles, les aires, les arêtes intérieures de sens opposé, le contour simple et la caractéristique d’Euler. Une application affine T3 positive ou bilinéaire Q4 dont le déterminant affine est positif aux quatre coins conserve l’orientation. Avec la trace continue et un contour extérieur parcouru une fois, le degré de couverture est un. Les aires totalisent 0,8 m². Les déterminants sont aussi vérifiés aux points de rigidité, de liaison et de charge. En distorsion N2, les minima des déterminants naturels sont 0,00175 m² sur T3 et 0,0004375 m² sur Q4. Les angles minimaux sont 28,50° et 69,23°. La qualité native est `VALID` dans les deux cas.

Les six entrées MITC4 de 2 et 20 mm ont été copiées sans réécriture depuis le [lot07](../../qualification/studies/mitc4_static_030_sinus_t20_lot07/README.md). Taille du maillage, tableau des nœuds, connectivité, matériau, paramètres, charges et appuis ont été relus. Le [manifeste](manifest.json) donne l’empreinte du fichier, celle du modèle chargé et le chemin source. Les autres modèles ont été générés avant le gel des entrées.

### Sinusoïde

Les appuis sont UZ sur les quatre bords, RX sur les deux bords x constant, RY sur les deux bords y constant. Les jauges sont UX et UY à l’origine et UY à (a,0). RZ est libre partout. Les conventions cinématiques donnent `γ = (w,x + RY, w,y − RX)` et `χ = (RY,x, −RX,y, RY,y − RX,x)`.

L’[oracle](oracle.py) utilise `q₀ = −1 Pa`, `α = π/a`, `β = π/b`, `s = α² + β²`, `φ = sin(αx) sin(βy)`. Les termes sont définis par

```text
D = Et³/[12(1−ν²)]        S = κGt
B = q₀/(D s²)             W = B + q₀/(S s)
w = W φ                   qz = q₀ φ
RX =  B β sin(αx) cos(βy)
RY = −B α cos(αx) sin(βy)
Mxx = DB(α² + νβ²)φ       Myy = DB(β² + να²)φ
Mxy = −DB(1−ν)αβ cos(αx) cos(βy)
Qx = q₀ α/s cos(αx) sin(βy)
Qy = q₀ β/s sin(αx) cos(βy)
Ub = q₀ B ab/8            Us = q₀² ab/(8 S s)
Travail = q₀ W ab/4       U = Ub + Us
```

Le prévol contrôle les dimensions en N et m, les appuis, les moments normaux libres, la loi de comportement, `div M = Q` et `div Q + qz = 0` par différentiation complexe en plusieurs points, et l’identité de travail. Les charges cohérentes viennent de l’intégrale de `Ni qz`. Les contrôles Q8 et Q12 utilisent Gauss tensoriel sur le carré. Sur T3, la transformation de Duffy `r=(1+ξ)/2`, `sₜ=(1−r)(1+η)/2` apporte le facteur `(1−r)/4`. La résultante est `Fz = 4q₀ab/π²` et le moment à l’origine vaut `(bFz/2, −aFz/2, 0)`. Le contrôle utilise aussi les forces élémentaires et les entrées historiques. Le plus grand écart relatif est `2,606 × 10⁻¹⁵` pour une limite de `10⁻¹²`. Aucun chargement n’est construit par action de la rigidité.

### Membrane

Avec `t = 0,020 m` et `(εxx, εyy, γxy) = (10⁻⁶, −2 × 10⁻⁷, 5 × 10⁻⁷)`, on impose `Nn` sur les quatre côtés, n étant la normale extérieure. L’intégration linéique cohérente se fait aux deux ordres de Gauss. Les déplacements de référence sont `ux = εxx x + γxy y` et `uy = εyy y`. La rotation de perçage est `−γxy/2`. La loi de contrainte plane donne `N = Et C ε/(1−ν²)` où les termes diagonaux de C valent 1, 1 et `(1−ν)/2`, le couplage normal valant ν. L’énergie est `ab Nᵀε/2`. Aux jauges membranaires s’ajoutent UZ, RX et RY fixés partout. Les erreurs de déplacement et RZ sont les maxima absolus rapportés au maximum absolu exact. N est mesuré en norme L² tensorielle. L’énergie du patch vient de `uᵀKu/2`.

## Opérateurs et stabilité

Les [microcontrôles](micro.py) utilisent les opérateurs élémentaires installés. Deux macrocellules intérieures de parités opposées par cas fournissent 48 triangles et 24 quadrilatères, avec répétitions entre modèles. Les 72 opérateurs retenus et les 48 opérateurs étendus T3 ont été inspectés. L est la plus grande longueur d’arête. Pour faire correspondre toutes les coordonnées à des longueurs, la transformation des déplacements physiques a une diagonale 1 pour les translations et 1/L pour les rotations, y compris les rotations internes. Le contrôle porte sur `H = TᵀKT`.

Les six vecteurs sont les trois translations et les trois couples `(ω × (x−x̄), ω)` exprimés dans ces coordonnées. La tolérance de nullité a été fixée à `10⁻¹¹ ‖H‖₂`. Les spectres signés et les six rapports `‖Hr‖₂/(‖H‖₂ ‖r‖₂)` sont conservés dans `campaign/micro.json`. Le maximum vaut `3,617 × 10⁻¹⁶` pour une limite de `10⁻¹⁰`. Le défaut de symétrie maximal vaut `6,358 × 10⁻¹⁷`. Aucun mode négatif significatif ni mode nul supplémentaire n’apparaît après stabilisation native. En retranchant la contribution de perçage des matrices élémentaires uniquement pour inspection, les 48 T3 comptent neuf modes nuls et les 24 Q4 dix. Les modèles résolus gardent la stabilisation `10⁻⁴ Et`. Ces sondes ne constituent pas une preuve de stabilité uniforme sur tous les maillages.

Pour MITC3, les deux rotations au centre enrichissent les 18 DDL de coin. Le complément de Schur, la projection de la matrice étendue, la stationnarité interne et l’énergie d’une perturbation déterministe sont confrontés aux composantes natives. L’écart maximal sur le travail de la perturbation est `5,821 × 10⁻¹⁵`. L’écart de récupération des rotations normalisé par le maximum du vecteur local vaut au plus `8,231 × 10⁻¹⁶`.

## Reconstruction et métriques

La [reconstruction XY](reconstruction.py) part des DDL de coin capturés. MITC3 interpole la rotation P1 augmentée de `27rs(1−r−s)δ`. Le vecteur δ est la rotation interne moins la moyenne des trois rotations de coin. Il découle de la stationnarité de l’énergie de flexion et de cisaillement sur un bloc élémentaire 2×2. Le champ de cisaillement covariant utilise les six points A à F et la distance de torsion native `10⁻⁴`. La bulle vaut 1/2 aux points constants et prend la même valeur aux trois permutations de torsion. Les deux rotations récupérées, δ, la stationnarité et le conditionnement local sont archivés. Pour MITC4, les deux composantes covariantes sont interpolées depuis les milieux d’arêtes opposées puis transformées par l’inverse de la Jacobienne locale au point courant.

Le [post-traitement](post.py) applique les poids (1,1,2) à N et M et la norme euclidienne à Q et aux rotations. L’erreur L² est la racine du rapport des intégrales quadratiques. N étant nul sur plaque, sa norme absolue et sa norme rapportée à `|Fz|√(ab)/a` sont données séparément. Elles sont nulles sur les 20 plaques. Le point central est recherché physiquement dans les éléments même si la distorsion a déplacé le nœud. Les centres, repères, coordonnées naturelles et champs communs sont archivés. Pour les faces, le contrôle porte sur le tenseur de contrainte plane et le scalaire de von Mises au point natif.

La quadrature native de rigidité est Dunavant à sept points sur MITC3 et Gauss 2×2 sur MITC4. L’énergie reconstruite additionne membrane, flexion, cisaillement et perçage. Elle est confrontée à la matrice réellement capturée, puis intégrée à Q8 et Q12 séparément. Sur le Q4 distordu N2, l’écart d’énergie relatif à `uᵀKu/2` vaut `9,919 × 10⁻¹⁴` à la quadrature native, puis `7,989 × 10⁻⁶` à Q12. La fermeture algébrique et la sensibilité à l’intégration sont donc distinguées.

| Bilan | Numérateur | Dénominateur | Maximum relatif |
|---|---|---|---:|
| Résidu libre | `‖(Ku−f)libre‖∞` | plus grand de `‖Ku_libre‖∞` et `‖f_libre‖∞` | 2,365 × 10⁻⁹ |
| Force | `‖Σ(f + R)‖∞` des translations | Fref | 1,765 × 10⁻¹⁰ |
| Moment | norme infinie de la somme des produits vectoriels et des couples | Fref Lc | 9,123 × 10⁻¹¹ |
| Travail | module de `fᵀu−uᵀKu` | plus grand des deux modules | 8,290 × 10⁻¹² |
| Reconstruction à la quadrature native | module de la différence d’énergie | module de `uᵀKu/2` | 1,372 × 10⁻¹⁰ |

Les équations de rotation sont divisées par `Lc = 1 m`. Fref est le module de la résultante analytique pour les plaques et la somme des normes des forces nodales appliquées pour les patchs. La limite vaut `10⁻⁸` sans plancher absolu. La multiplication CSR et la [relecture dyadique](READBACK.md) respectent cette limite dans chaque cellule. Le seuil du produit est distinct.

### Réserve sur l’accord Q8/Q12

Le champ `post_check` du CSV représente la comparaison normalisée fixée au [contrat](contract.json). Les écarts sur intégrales d’erreurs quadratiques sont rapportés à l’intégrale quadratique de référence, ceux des composantes énergétiques à l’énergie exacte. Le maximum vaut `2,086 × 10⁻¹⁵`. Pour éviter qu’une convention de normalisation ne cache un écart, `raw_q8_q12_max` et `agreement.raw_relative` conservent aussi les variations par rapport à chaque petite intégrale Q12 prise isolément. Un dénominateur nul reste indéfini.

| Cas | Plus grande variation brute | Termes au-dessus de 10⁻⁴ |
|---|---:|---|
| 20 plaques | 6,019 × 10⁻¹⁴ | Aucun |
| MITC3 patch régulier | 0,0045721 | perçage, erreurs quadratiques de RZ et u |
| MITC3 patch distordu | 0,00077831 | perçage et erreur quadratique de RZ |
| MITC4 patch régulier | 0,0065720 | perçage, erreurs quadratiques de N, RZ et u |
| MITC4 patch distordu | 0,0164834 | perçage, erreurs quadratiques de N et RZ |

Le critère brut de `10⁻⁴` sur **toutes** les intégrales non nulles reste donc en échec pour les quatre patchs. À titre d’échelle, l’énergie de perçage MITC4 distordu vaut `2,917 × 10⁻³⁸ J` en Q8 et `2,965 × 10⁻³⁸ J` en Q12, contre `6,2 × 10⁻⁴ J` pour le patch. Ces variations concernent des valeurs théoriquement nulles proches du bruit d’arrondi. Elles ne changent aucun verdict de précision ou de garde. Les données détaillées et les deux conventions restent disponibles.
