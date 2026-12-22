# Dérivation locale de la liaison et de la condensation

## Cinématique et signes

Le plan moyen est XY orienté +Z. Un nœud porte UX, UY, UZ = w, RX, RY, RZ. On utilise v = (RY, −RX), γ = ∇w + v, χ = (vₓ,ₓ, vᵧ,ᵧ, vₓ,ᵧ + vᵧ,ₓ). La troisième composante de χ est ingénieur. Le produit avec le moment physique Mxy n’a pas de facteur deux supplémentaire. Les translations sont en m, les rotations en rad, la courbure en m⁻¹, Q en N/m et M en N. Pour t = 0,002 m, E = 70 GPa, ν = 0,30, D = Et³/[12(1−ν²)] et S = (5/6)Et/[2(1+ν)].

Le repère natif prend pour premier axe la première arête unitaire, pour troisième axe la normale au triangle orienté, puis e₂ = e₃ × e₁. Appliquer le même changement orthogonal aux déplacements et aux rotations. Dans le calcul indépendant, on conserve le repère global. Avec sommets 0, 1, 2, arêtes a = X₁−X₀ et b = X₂−X₀, J a pour lignes aᵀ,bᵀ. Une dérivée physique en colonne est J⁻¹ fois la dérivée naturelle. L’aire vaut det(J)/2.

Les coordonnées barycentriques sont λ = (1−r−s,r,s). La translation et le perçage sont P1. La rotation interpolée vaut Σλᵢvᵢ + βδ avec β = 27 λ₀λ₁λ₂, δ = vᵢₙₜ−Σvᵢ/3. Les quatre formes natives sont λᵢ−β/3 et β. La bulle vaut un au centre et zéro sur chaque côté. Sa moyenne surfacique vaut 9/20. Le perçage est RZ + (UX,y − UY,x)/2, de raideur 10⁻⁴Et. Le matériau isotrope utilise le bloc de contraintes planes à diagonale (1,1,(1−ν)/2) et terme 12 égal à ν, multiplié par D en flexion et Et/(1−ν²) en membrane. La cisaille est isotrope S Id.

## Six évaluations covariantes

Au point naturel (r,s) la paire brute est J(∇w₁ + v₁ + βδ). Le tableau fixe le paramètre ε = 10⁻⁴ de la wheel. Ces lettres de points sont indépendantes des quatre coins du carré.

| Point | r | s |
|---|---:|---:|
| A | 1/6 | 2/3 |
| B | 2/3 | 1/6 |
| C | 1/6 | 1/6 |
| D | 1/3+ε | 1/3−2ε |
| E | 1/3−2ε | 1/3+ε |
| F | 1/3+ε | 1/3+ε |

Pour des valeurs échantillonnées portant les indices r,s, les deux constantes sont (2Bᵣ−Bₛ+Cᵣ+Cₛ)/3 et (2Aₛ−Aᵣ+Cᵣ+Cₛ)/3. La partie variable est (s−1/3,1/3−r) multiplié par τ = (Fᵣ−Dᵣ)−(Fₛ−Eₛ). Il n’y a pas de division par ε. Le passage par J⁻¹ restitue le vecteur physique. Les trois premières valeurs de β valent 1/2. Les trois dernières sont égales par permutation. Le lien transmet donc une contribution **constante δ/2**, tandis que la lecture brute D4 utilise βδ.

Une seconde expression s’obtient en posant m₁ = w₁−w₀ + a·(v₀+v₁)/2 et m₂ = w₂−w₀ + b·(v₀+v₂)/2, en m. Soit tᵥ = a·(v₂−v₀)−b·(v₁−v₀). La substitution des trois formes linéaires donne exactement

    g = J⁻¹ (m₁ + tᵥ/6, m₂ − tᵥ/6)ᵀ
    τ = 3 ε tᵥ
    D2 = g + J⁻¹ (s−1/3, 1/3−r)ᵀ τ
    D3 = D2 + δ/2.

La divergence du dernier terme variable est nulle, par antisymétrie de J⁻¹ [[0,1],[−1,0]] J⁻ᵀ. Sa moyenne est nulle. Il contribue au RMS même quand la moyenne est nulle.

## Équilibre interne

La flexion de coin est constante et ∫∇β = 0. Le produit croisé en flexion avec δ s’annule. En cisaillement la variation interne est Id/2. Pour une aire A, en variables v et par unité d’aire,

    H = D/2 [(1−ν) tr(R) Id + (1+ν) R]
    R = (1/A) ∫∇β ⊗ ∇β = 4,05 J⁻¹ [[2,1],[1,2]] J⁻ᵀ
    Kii / A = H + S Id/4
    (H + S Id/4) δ = −S g/2.

L’intégrale de R découle de la moyenne de λ₀ᵃλ₁ᵇλ₂ᶜ, égale à 2 a! b! c!/(a+b+c+2)!. La quadrature historique à sept points de degré cinq intègre ces produits de degré quatre. Les axes propres sur les triangles retenus sont d parallèle à la diagonale et n perpendiculaire. Les valeurs propres Hⱼ sont (4,05 D/h²)[2(1−ν)+(1+ν)cⱼ], avec c_d = 1/2 et c_n = 3/2.

On pose fⱼ = Hⱼ/(Hⱼ+S/4), f = (f_d+f_n)/2, k = (f_d−f_n)/2, P(x,y) = (y,x), Fσ = f Id + σ k P. Alors δ = 2(Fσ−Id)g. La moyenne D3 vaut Fσ g. Chaque facteur est strictement compris entre zéro et un. La variance liée autour de la moyenne est inchangée. À champ nodal donné, cette condensation réduit la norme du champ lié dès que g est non nul. Elle peut accroître son erreur face à une cible non nulle.

## Compatibilité et terme cubique

Pour v = −∇w, chaque m est l’intégrale de la dérivée directionnelle de w le long de l’arête diminuée de sa règle du trapèze. Pour une restriction aux arêtes de degré au plus deux, la dérivée est affine. Tous les m s’annulent et tᵥ = 0 car le gradient de la rotation est symétrique. D2 et D3 sont nuls. L’interpolation brute P1 peut déjà produire une erreur non nulle dans ce cas.

Pour une restriction cubique w(t) = a₀ + a₁t + a₂t² + a₃t³, t allant de 0 à 1, le résidu exact vaut **−a₃/2**. C’est une erreur de représentation à partir des données de coin. Les rotations quadratiques ne sont connues du lien que par leurs valeurs nodales. La fonctionnelle liée en redistribue les défauts de circulation.

## Deux triangles d’un carré

A, B, C, D désignent maintenant les sommets du carré à partir du sud-ouest dans le sens trigonométrique. La somme des m des deux triangles, regroupée par composante et divisée par les longueurs correspondantes, donne

    p = [(wB−wA+wC−wD), (wD−wA+wC−wB)]ᵀ/(2h) + (vA+vB+vC+vD)/4
    r = (vA−vB+vC−vD)/4
    moyenne(g) = p + (Pr+σr)/3
    moyenne(Qh) = S [f p + σ k Pp + f_d (Pr+σr)/3].

Ici σ = +1 sur ABC/ACD et −1 sur ABD/BCD. Pour obtenir la troisième ligne directement, la somme des deux termes correctifs tᵥ/6 transformés complète la moyenne des deux lois de coin. La quatrième ligne utilise P(Pr+σr) = σ(Pr+σr). L’échange et la différence des deux orientations isolent sans ajustement S(f p + f_d Pr/3) et S(k Pp + f_d r/3).

Sur les champs K de base, en unités de θ, les seules valeurs non triviales de (p,r) sont les suivantes.

| w/(hθ) | p/θ | r/θ |
|---|---|---|
| ξ³ | (−1/2,0) | (0,0) |
| ξ²η | (0,0) | (−1/2,0) |
| ξη² | (0,0) | (0,−1/2) |
| η³ | (0,−1/2) | (0,0) |

Par exemple, pour ξ²η la moyenne condensée de γ est −θ f_d (σ,1)/6. Pour ξ³ elle est −θ(f,σk)/2. Le terme mixte voit déjà la diagonale dans D2. Pour le terme pur le couplage transverse apparaît par la condensation anisotrope du triangle. Un terme constant de cisaillement ajouté traverse D2 à l’identique puis devient Fσ γ₀ en D3, en l’absence de charge interne.

## Limites d’échelle

Le rapport 4Hⱼ/S est proportionnel à (t/h)². À t fixé et h → 0, fⱼ tend vers 1 et k vers 0. À h fixé et t → 0, fⱼ tend vers 0 et k aussi. La réponse absolue de Q comporte en plus S. Les données de coin induites par un chargement fixé dépendent elles-mêmes de t. Ces limites de coefficients ne constituent pas une convergence globale démontrée.

## Travail virtuel

Sur chaque triangle, les neuf variations physiques sont les bases de w, RX et RY aux sommets, prolongées avec le même opérateur interne stationnaire dans les deux intégrales. Pour la lecture continue, intégrer M:χ' + Q·(∇w'+v'). Le terme de volume conjugue (−div Q, Q−div M) à (w',v'). Le contour conjugue (Q·n, −(M n)y, (M n)x) à (w',RX',RY'). La bulle s’annule sur les arêtes. Les forces sont en N, les couples en N m et les travaux en J avec variation hθ ou θ.

Pour la lecture discrète liée, utiliser les contraintes D3 et ajouter au bilan par parties ∫Q₃·(γ'₃−γ'₄). Le travail continu sur le seul test P1 est enregistré séparément pour comparaison aux actions B3e. La différence d’action inclut le défaut cinématique et la modification des fonctions de test. L’équilibre des actions internes d’un état résolu ne s’impose pas à un champ manufacturé prescrit. Un saut de contrainte sur une diagonale peut être admissible pour un espace C⁰.
