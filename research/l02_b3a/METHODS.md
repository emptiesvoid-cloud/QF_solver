# Dérivation et protocole de contrôle

> Les fichiers de résultats cités restent dans l’arbre Git complet de la même révision et sont omis des exports allégés. La lecture d’un export allégé ne permet pas de vérifier ces données ou de rejouer les contrôles correspondants.

[Rapport](REPORT.md) · [Exécution et reçus](README.md) · [Plan enregistré](plan.json)

## 1. Entrées et conventions

L’entrée de chaque état est `campaign/<id>/primary.npz`. Les composantes s’obtiennent par `u[dofs]` puis par la connectivité native. Les indices de nœud, d’élément, de carré et de demi-carré commencent à zéro. Le contrôle confronte coordonnées, connectivité, correspondance des degrés de liberté et blocages avec le prévol gelé. La charge nodale est rapprochée du vecteur intégré Q12 de B1 à 10⁻¹² en norme infinie relative. Le chargement physique commun donne des répartitions nodales différentes selon les fonctions de forme. Les deux familles ont les mêmes tailles de grille. Tous les z, UX, UY et RZ sont nuls dans les états traités. Les champs membrane et perçage sont donc nuls.

Plaque de côtés a = 1 et b = 0,8 m, E = 70 GPa, ν = 0,30, κ = 5/6. Appuis sur w au périmètre, RX sur x constant, RY sur y constant. Avec la normale +Z, v = (RY, −RX), γ = ∇w + v, χ = (∂ₓvₓ, ∂ᵧvᵧ, ∂ᵧvₓ + ∂ₓvᵧ). La dernière composante de courbure est la composante d’ingénieur. Le produit tensoriel sur les moments est pondéré par (1,1,2). Pour le vecteur Q, on emploie la norme euclidienne.

```text
G = E/[2(1+ν)]      D = Et³/[12(1−ν²)]        S = κGt
α = π/a             β = π/b                     s = α² + β²
φ = sin(αx) sin(βy)       q = q₀ φ              q₀ = −1 Pa
B = q₀/(D s²)       w = [B + q₀/(S s)] φ       v = −B ∇φ
M = DB [(α²+νβ²)φ, (β²+να²)φ, −(1−ν)αβ cos(αx) cos(βy)]
Q = (q₀/s) ∇φ       div M = Q                   div Q = −q
∫ ‖Q‖² dA = q₀² ab/(4s)
```

Le code évalue Q directement pour éviter la soustraction dans la référence elle-même. La norme intégrée est vérifiée contre la formule fermée. Les poids de quadrature sont normalisés à une moyenne, puis multipliés par l’aire. Le carré emploie Gauss 12 × 12 sur [0,1]². Sur T3, (u,v) devient (u,(1−u)v), poids multiplié par 2(1−u) pour la moyenne. Les moyennes vectorielles servent au centrage avant une seconde sommation des carrés. La vérification à 24 × 24 cible notamment la direction locale de Q, qui varie vite au voisinage des zéros.

## 2. MITC3 par les arêtes

Références du commit B1 dans `src/solveur/elements/shell/mitc3.py`, lignes 35–52, 69–219, 221–266 et 346–367, et `mitc3_condensation.py`, lignes 8–42. Le produit place e₁ sur la première arête, e₃ sur la normale orientée, e₂ = e₃ × e₁. J a en lignes les vecteurs a₁ = x₁−x₀ et a₂ = x₂−x₀. Une composante covariante naturelle est une projection sur ces vecteurs. Le retour physique est J⁻¹, avec cette convention de lignes.

La flèche est affine. La rotation interpolée est P1(v) + b δ, avec b = 27 ξη(1−ξ−η) et δ la différence entre la rotation interne exprimée en v et la moyenne des v de coin. Aux points A, B, C de liaison (1/6,2/3), (2/3,1/6), (1/6,1/6), b = 1/2. En notant c le cisaillement compatible covariant et les deux directions par 1 et 2, les lignes constantes sont

```text
g₁ = (2 c₁(B) − c₂(B) + c₁(C) + c₂(C))/3
g₂ = (2 c₂(A) − c₁(A) + c₁(C) + c₂(C))/3
```

La partie de bulle vaut Jδ/2. Pour la partie restante, introduire ℓᵢⱼ = wⱼ−wᵢ + (xⱼ−xᵢ)·(vᵢ+vⱼ)/2 et la circulation c₀ = ℓ₀₁ + ℓ₁₂ − ℓ₀₂. En regroupant les coefficients de chaque vᵢ dans les deux lignes, on obtient

```text
g = J⁻¹ [ℓ₀₁ − c₀/3, ℓ₀₂ + c₀/3]ᵀ
τ = 3d [a₁·(v₂−v₀) − a₂·(v₁−v₀)] = −6d c₀
Qₕ(ξ,η) = S {g + δ/2 + τ J⁻¹ [η−1/3, 1/3−ξ]ᵀ}
```

En effet, aux points D, E, F les décalages depuis (1/3,1/3) sont (d,−2d), (−2d,d), (d,d), avec d = 10⁻⁴. Les coordonnées barycentriques sont permutées. Les valeurs de b sont égales et la partie de flèche est constante. Il reste exactement τ dans [c₁(F)−c₁(D)]−[c₂(F)−c₂(E)]. Il n’y a pas de division par d dans le code examiné. Le facteur est conservé tel quel. Sa contribution à la moyenne est nulle. Cela ne démontre ni sa conformité à une publication externe ni l’absence d’effet de son énergie sur les degrés de liberté globaux.

## 3. Stationnarité locale

Le produit construit les 20 colonnes étendues, projette les composantes de rigidité par la transformation contenant −Kᵢᵢ⁻¹Kᵢₙ, puis réutilise la même récupération à l’évaluation. Ici on élimine seulement deux inconnues par triangle. L’intégrale de ∇b est nulle puisque la trace de b est nulle, d’où l’absence de couplage moyen avec la courbure affine de coin. Le terme de torsion est de moyenne nulle. Les moments barycentriques moyens d’ordre quatre valent 1/90 pour λᵢ²λⱼ² et 1/180 pour λᵢ²λⱼλₖ avec indices distincts. Ils donnent

```text
L = moyenne(∇b ⊗ ∇b) = (729/180) J⁻¹ [[2,1],[1,2]] J⁻ᵀ
H = D [(1−ν) tr(L) I + (1+ν) L]/2
(H + S I/4) δ = −S g/2
Q̄_T = S F g        F = H (H + S I/4)⁻¹
(RXᵢ,RYᵢ) = (−vᵢ,y, vᵢ,x)    avec vᵢ = moyenne des v de coin + δ
```

H est la Hessienne de flexion par unité d’aire dans les variables δ. L’énergie locale de cisaillement dépendant de δ est S‖g + δ/2‖²/2. L’ensemble est intégré exactement en théorie par les sept points de Dunavant de degré cinq, à l’arrondi des constantes près. Le contrôle `station` est la norme cumulée des résidus des blocs divisée par S‖g‖/2. `internal_gap` compare les rotations absolues en norme de Frobenius avec `recovered.npz` de B1 uniquement après reconstruction.

## 4. Du triangle au carré

Orienter la diagonale de gauche à droite et poser d₀ = (1,σ). Les deux arêtes extérieures d’un triangle donnent un vecteur p_T d’écarts ℓ/h le long de +X et +Y. Sur le trajet brisé entre les extrémités de la diagonale, la somme orientée vaut h d₀·p_T. Le retrait du tiers de la circulation sur chaque arête donne

```text
g_T = p_T + d₀ (ℓ_diag/h − d₀·p_T)/3.
```

Les deux p_T ont pour moyenne le p du rapport. Dans ℓ_diag/h − d₀·p, les flèches se télescopent. La différence des rotations moyennes vaut σ r. Il reste donc pour la moyenne des g_T le vecteur p + (σ I + X)r/3, car d₀d₀ᵀ = I + σ X. Ici X échange les deux axes. Les deux triangles ont la même matrice L = 4,05 (2I − σ X)/h². Les valeurs propres de H et le facteur de condensation s’écrivent

```text
H_d = 4,05 D/h² [2(1−ν) + (1+ν)/2]
H_n = 4,05 D/h² [2(1−ν) + 3(1+ν)/2]
f_j = H_j / (H_j + S/4)     pour j = d,n
f = (f_d + f_n)/2           k = (f_d − f_n)/2
F = f I + σ k X             F (σ I + X) = f_d (σ I + X)
```

Le produit donne l’identité du rapport. `formula_gap` compare cette expression aux moyennes de Qₕ retrouvées par intégration, en L² sur carrés rapportée à la norme exacte continue. Les minimes écarts de représentation des coordonnées flottantes par rapport aux carrés idéaux sont inclus.

### Contrôle trigonométrique indépendant des coefficients ajustés

Soient u = αh/2, z = βh/2, c(u) = cos(u), j(u) = sin(u)/u et R = S/(D s). En appliquant les formules de somme de sinus aux quatre coins analytiques, la moyenne de ∇φ sur le carré vaut sa valeur centrale multipliée par j(u)j(z). Pour les parties analytiques p* et r*, on obtient les identités vectorielles suivantes, avec ⊙ produit composante par composante.

```text
G = [c(z)/j(z), c(u)/j(u)]        C = c(u)c(z)/[j(u)j(z)]
P = G + R [G − (C,C)]            T = R u z [α/β, β/α]
S p* = P ⊙ Q̄                     S r* = T ⊙ XQ̄
(aₓ*,aᵧ*) = k XP + f_d T/3
```

La dernière relation utilise la symétrie du maillage pair et du sinus. La composante non alternée est orthogonale aux fonctions croisées alternées sur l’ensemble de la plaque. Les écarts relatifs aux deux premières expressions, normalisés par ‖Q‖, restent sous 9,0 × 10⁻¹¹ et 1,2 × 10⁻¹². `terms.csv` distingue les termes calculés sur l’état total, la part analytique aux coins et la différence. `signed_share` est le produit scalaire de chaque terme avec la moyenne d’erreur, divisé par l’erreur quadratique totale. Les parts signées peuvent dépasser un ou être négatives. Leur somme, cible comprise, donne M pour l’état total. `uncond_rel` est la norme relative d’erreur des moyennes avant la correction δ/2, un terme intermédiaire sans valeur de solution.

## 5. MITC4 et points natifs

Dans `src/solveur/elements/shell/mitc4/element.py`, lignes 31–48 et 125–227, les lignes covariantes sont prises au milieu des deux arêtes de chaque direction. Dans [−1,1]², la première est interpolée selon η et la seconde selon ξ. Le retour se fait par J⁻¹ au point courant. Sur les rectangles alignés, cela revient à interpoler ℓ/h entre bas et haut pour Qₓ/S, entre gauche et droite pour Qᵧ/S. Le code par arêtes utilise [0,1]², avec (ξ,η) = (2u−1,2v−1). La rigidité emploie les quatre points ±1/√3. L’énergie du champ supposé est intégrée exactement sur ces rectangles.

Les lignes 655–680 et 734–762 de `src/solveur/post/stress.py` récupèrent les valeurs au centre du Q4 et au barycentre du T3. Les axes locaux sont stockés en lignes, d’où Q_XY = Rᵀ Q_local. Le contrôle porte sur l’orientation, le déterminant, la position, les indices et la loi Q = Sγ. Les sources de la wheel B1 et du commit sont comparées pour ces opérateurs, la condensation, le matériau et la récupération après normalisation des fins de ligne. Voir `wheel_sources` dans audit.json (`results/audit.json`, arbre complet).

## 6. Précision et indépendance

- **Voie principale** · `mechanics.py` et `analyse.py` effectuent le calcul en XY par arêtes et moments analytiques de la bulle. Les références numériques B1 n’alimentent pas les champs. Le champ compatible S(∇w+v interpolé) est conservé comme contre-exemple dans `compatible_error_rel`. Il est distinct du cisaillement supposé effectivement utilisé.
- **Voie étendue** · `precise.py` repart des coordonnées et degrés de liberté convertis exactement depuis binary64 par `Decimal.from_float`. Les calculs ont 60 chiffres décimaux. Elle forme directement les six liaisons et le résidu de stationnarité aux rotations internes absolues (0,0), (1,0) et (0,1), puis inverse le bloc 2 × 2 par déterminant. Les sept poids et positions publiés à précision finie sont conservés. Le Q4 utilise les fonctions bilinéaires et le Jacobien variable. Les écarts comprennent aussi les différences de constantes et d’ordre d’évaluation. L’expérience n’ajoute aucun chiffre aux entrées natives.
- **Voie matricielle locale** · `rows.py` reforme les lignes de 20 ou 24 colonnes dans les axes de la facette, y compris les deux lignes internes de stationnarité. Elle calcule ‖ |Bₛ| |u complet| ‖₂ / ‖Bₛ u complet‖₂. Les valeurs absolues au numérateur sont composante par composante. Ce rapport borne l’amplification pour des perturbations relatives composante par composante à opérateur fixé. Il n’inclut pas le conditionnement global. L’ordre des opérations et la formation des seules lignes internes peuvent différer du produit.
- **Échantillon** · Pour chaque état, indices entiers (0,0), (0,1), (0,ny//2), (nx//4,ny//4), (nx//2−1,ny//2), (nx//2,ny//2). Les deux moitiés sont prises sur T3. Le plan antérieur à l’extraction imposait centre et points décentrés. Les trois points supplémentaires choisis pour l’implémentation sont (1/6,1/6), (1/6,2/3) et (2/3,1/6) dans le triangle unité ou le carré unité. Les écarts étendus ne sont pas des bornes uniformes.

Les trois voies partagent les mêmes fichiers et lois matérielles. Elles ne constituent ni trois résolutions ni une expertise externe. Les cartes et projections sont exclusivement descriptives.
