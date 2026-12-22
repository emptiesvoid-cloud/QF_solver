# L02-B3b · Méthode et traçabilité mécanique

[Résultats](REPORT.md) · [Contrat quantitatif](contract.json) · [Règles de décision gelées](PROTOCOL.md) · [Sources](sources.json) · [Manifeste des entrées](manifest.json) · [Relecture](README.md)

## 1. Dessin de l’expérience

La [section 6 du rapport B3a](../l02_b3a/REPORT.md) prescrit deux équilibres à 2 mm sur la grille N3. Le rapport, sa version HTML, la dérivation mécanique et la carte de parité proviennent de la livraison B3a vérifiée avant calcul. On réutilise le damier MITC3-T2-N3 et le témoin MITC4-T2-N3 de B1. Les 18 plaques B3a restent des données historiques. Les deux variables de comparaison sont l’opérateur évalué et le vecteur nodal qu’il reçoit. **La seule intervention dans les deux nouveaux modèles est la règle de triangulation**, avec réintégration de la même charge physique.

Les modèles sont produits par [prepare.py](prepare.py). Deux constructions indépendantes, une boucle sur les faces et une sélection vectorisée, doivent donner les mêmes indices orientés. L’entrée est reconstruite et comparée après sérialisation. Les coordonnées, les appuis, les indices de DDL et tous les champs du JSON B1 sauf `elements` et `loads` sont comparés directement à la référence.

| Donnée | Contrôle |
|---|---|
| Géométrie | Rectangle 1 m × 0,8 m dans z = 0. Pas h = 0,025 m. Numéro du nœud (i,j) égal à 33i + j. Indices à partir de zéro, X croissant avec i. Coins A, B, C, D depuis le bas gauche en sens direct. |
| DAM historique | σ = (−1)ⁱ⁺ʲ. 640 AC et 640 BD. |
| [AC](models/AC/model.json) | σ = +1 sur 1 280 carrés. |
| [COL](models/COL/model.json) | σ = (−1)ⁱ. Colonne 0 en AC, colonne 1 en BD. 640 AC et 640 BD. |
| Faces | AC donne ABC, ACD. BD donne ABD, BCD. Chaque variante change 640 diagonales et 1 280 triangles par rapport à DAM. |
| Contrôle géométrique | 1 353 sommets distincts, 2 560 T3, contour de 144 arêtes, arêtes internes opposées, degré de couverture 1, normale +Z. Angles de 45° à 90°. det J = 0,000625 m², aire par triangle 0,0003125 m², aire totale 0,8 m², conditionnement maximal de J ≈ 2,61804. |
| Matière et épaisseur | E = 70 GPa, ν = 0,30, κ = 5/6, t = 0,002 m, ρ = 1 kg/m³ conservée sans inertie. |
| Appuis | UZ nul sur les quatre côtés, RX nul sur les côtés x constant, RY nul sur les côtés y constant. UX et UY bloqués à l’origine et UY en (1,0). RZ libre. |
| DDL | 8 118 au total, 295 bloqués, 7 823 libres. Deux rotations internes par triangle, soit 5 120 variables éliminées localement. |
| Route | `load_model` puis `solve_model(model, enforce_policy=True)`. `engineering`, `linear_static`, `direct`, paramètres vides, backend automatique donnant SciPy sans repli. Aucun changement de garde. |
| Intégration et coefficients | Sept points historiques du triangle pour la rigidité, mêmes points de liaison, écart d = 10⁻⁴, facteur de stabilisation de RZ = 10⁻⁴. Aucun réglage à partir des résultats. |

Les normales seules ne déterminent pas les composantes. L’axe local 1 suit la première arête, l’axe 2 complète le trièdre direct. Rotations et efforts tranchants sont ramenés dans le plan XY. La transformation des moments est tensorielle. Les champs nodaux lissés de la wheel B1 sont exclus.

## 2. Référence et charges

On reprend [l’oracle B1](../l02_b1/oracle.py) et la [voie indépendante B3a](../l02_b3a/mechanics.py). Avec a et b les côtés, q₀ = −1 Pa et v = (RY, −RX), les conventions sont γ = ∇w + v et χ = (∂ₓvₓ, ∂ᵧvᵧ, ∂ᵧvₓ + ∂ₓvᵧ).

```text
G = E/[2(1+ν)]      D = Et³/[12(1−ν²)]        S = κGt
α = π/a             β = π/b                     s = α² + β²
φ = sin(αx) sin(βy)         qz = q₀ φ
B = q₀/(D s²)              W = B + q₀/(S s)
w = W φ                    v = −B ∇φ
M = DB [(α²+νβ²)φ, (β²+να²)φ, −(1−ν)αβ cos(αx) cos(βy)]
Q = (q₀/s) ∇φ              ∫ ‖Q‖² dA = q₀² ab/(4s)
Wext = q₀ W ab/4           Ub = q₀ B ab/8      Us = q₀² ab/(8 S s)
```

Le prévol contrôle les appuis, la loi, div M = Q, div Q + qz = 0, les dimensions et le travail. La référence de Q est calculée directement. Le sinus est projeté par l’intégrale de Nᵢ qz sur chaque nouvelle facette, indépendamment de la rigidité. Les charges Q12 sont entrées en UZ. Une intégration Q8 et une seconde implémentation contrôlent la répartition. Les règles utilisent Gauss tensoriel et la transformation de Duffy sur chaque T3. Le maximum des écarts normalisés est 2,085 × 10⁻¹⁵, sous 10⁻¹².

La résultante est (0,0,−0,324227787655481) N et le moment à l’origine (−0,129691115062192, +0,162113893827740, 0) N·m. La norme infinie des écarts de charges nodales rapportée au maximum B1 vaut **24,9802 %** dans les deux cas. Les incidences, les gradients, les repères locaux, la position des points, la matrice assemblée et la répartition des réactions peuvent changer. Le changement de charge nodale est une conséquence de l’interpolation sur les nouveaux triangles. Il ne faut pas assimiler l’équivalence physique à l’égalité des vecteurs.

## 3. Appels publics et contrôles de référence

Le [lanceur de développement](../../scripts/development_autonomous_l02_b3b.py) réserve irréversiblement chaque cas avant sa commande, vérifie les sources, la wheel, les empreintes des modèles, l’ascendance et les gardes. Il utilise un verrou de campagne et sérialise les appels avec le verrou de supervision voisin par un descripteur en lecture seule. Les deux réservations portent `peer_lock=true`. L’environnement d’exécution, l’extraction et les sorties appartiennent exclusivement à B3b.

Le [nœud public](native.py) conserve l’observateur passif de B1, testé à blanc. Chaque appel enregistré comprend une réduction et un audit. L’observateur délègue aux fonctions originales et conserve l’état déjà calculé. Aucun second membre supplémentaire, aucune factorisation de contrôle et aucune conversion dense des matrices globales ou réduites. Les petits blocs locaux 2 × 2 et les contrôles élémentaires ne sont pas des résolutions de la structure. Les huit facettes du prévol, quatre par modèle, donnent six modes nuls dans chacun des seize spectres stabilisés étendus ou condensés. Ces échantillons ne prouvent pas la stabilité sur toute géométrie.

Les contrôles suivent le [contrat B1](../l02_b1/contract.json). Avec Lc = 1 m, les lignes de moment sont divisées par Lc. Le résidu libre est le maximum de |Ku−f| sur les lignes libres rapporté au maximum des normes infinies de Ku et f sur ces lignes. Les balances de forces et de moments utilisent |Fz| et |Fz| Lc. L’identité de travail emploie max(|fᵀu|,|uᵀKu|). L’énergie de rigidité reconstruite, stabilisation comprise, est rapportée à uᵀKu/2. Les erreurs L² sont les racines des quotients des intégrales quadratiques. Les moments ont les poids 1, 1, 2. La flèche est le champ UZ interpolé. L’erreur de travail est rapportée au travail exact. La comparaison normalisée Q8/Q12 de B1 atteint au plus 1,947 × 10⁻¹⁵ pour une limite de 10⁻⁴.

## 4. Opérateur et reconstruction

[post.py](../l02_b1/post.py) reconstruit les champs B1 à partir des déplacements natifs. [crosscheck.py](../l02_b1/crosscheck.py) les vérifie par une implémentation locale distincte. [diagnostic.py](diagnostic.py) reprend les arêtes B3a. Les implémentations partagent les mêmes données et lois. Le calcul à 60 chiffres n’intervient jamais dans la résolution globale.

Sur le triangle, J a pour lignes les vecteurs a₁ et a₂ issus du sommet 0. La rotation interpolée dans les variables v est P1(v) + 27ξη(1−ξ−η)δ. Les équations suivantes viennent de la [dérivation par les liaisons et la stationnarité](../l02_b3a/METHODS.md).

```text
ℓᵢⱼ = wⱼ − wᵢ + (xⱼ − xᵢ)·(vᵢ + vⱼ)/2
c = ℓ₀₁ + ℓ₁₂ − ℓ₀₂
g = J⁻¹ [ℓ₀₁ − c/3, ℓ₀₂ + c/3]ᵀ
L = 4,05 J⁻¹ [[2,1],[1,2]] J⁻ᵀ
H = D [(1−ν) tr(L) I + (1+ν) L]/2
(H + S I/4) δ = −S g/2
vᵢₙₜ = moyenne(v de coin) + δ
τ = 3d [a₁·(v₂−v₀) − a₂·(v₁−v₀)]
Qₕ(ξ,η) = S {g + δ/2 + τ J⁻¹ [η−1/3, 1/3−ξ]ᵀ}
```

On reconvertit vᵢₙₜ en (−vᵢₙₜ,ᵧ, vᵢₙₜ,ₓ). L’écart relatif des rotations internes obtenues par la projection de la wheel et par les arêtes est au plus 3,47 × 10⁻¹⁵. [matrix_points.py](matrix_points.py) lit les matrices de la wheel, la transformation étendue et les sept points par triangle. Seules les coordonnées locales identiques octet pour octet partagent une évaluation des matrices. Repère et vecteur retenu restent propres à chaque élément. Le terme en τ a une moyenne nulle, mais contribue à la norme distribuée. La différence entre norme centrale et norme intégrée ne suffit donc pas à établir un défaut de récupération.

Le contrôle Decimal reprend les carrés (0,0), (0,1), (0,16), (10,8), (19,16) et (20,16), les deux triangles et quatre points par face. Il repart des flottants de coin exacts, reforme les liaisons et élimine les deux rotations absolues. L’incrément 2⁻¹⁰⁰ ajouté à 1 est perdu en binary64 et conservé en Decimal. Le test incrémental à 10⁻⁵⁵ est satisfait à 60 chiffres.

## 5. Décompositions, phases et contrastes

La moyenne d’erreur e = Qₕ − Q sur chaque triangle T est μ_T. Les moyennes μ_C sur le carré et μ_P sur deux carrés contigus utilisent les aires. L’identité se vérifie par réintégration des écarts centrés, sans obtenir la variance par soustraction.

```text
∫_T ‖e‖² = A_T ‖μ_T‖² + ∫_T ‖e − μ_T‖²
∫_C ‖e‖² = A_C ‖μ_C‖² + Σ_T A_T ‖μ_T − μ_C‖² + Σ_T ∫_T ‖e − μ_T‖²
Σ_C∈P A_C ‖μ_C‖² = A_P ‖μ_P‖² + Σ_C∈P A_C ‖μ_C − μ_P‖²
```

La fermeture est divisée par l’intégrale d’erreur du domaine non nul. Le maximum sur les neuf croisements est de 3,20 × 10⁻¹⁵, et sur les paires disjointes des trois équilibres de 1,70 × 10⁻¹⁵, sous 10⁻¹⁰. La composante parallèle vaut (e·Q)²/‖Q‖² et la composante orthogonale (eₓQᵧ−eᵧQₓ)²/‖Q‖² aux points d’intégration. Les zéros isolés n’ont pas d’aire. Le passage de Q12 à Q24 change la fraction orthogonale de moins de 8 × 10⁻⁹. Le pourtour est l’union des indices extrêmes et le cœur correspond à 10 ≤ i < 30 et 8 ≤ j < 24.

Les trois signes s₀ sont fixés avant résolution. Pour chaque signe, les coefficients de μ_C sur (s₀ Q̄ᵧ, 0) et (0, s₀ Q̄ₓ) sont les produits scalaires surfaciques divisés par les normes carrées des bases. Le numérateur de la part modale est la norme carrée projetée. Le dénominateur est l’intégrale complète sur la plaque. Les coefficients visent un diagnostic de phase, sans lissage, recherche de fréquence ou sélection ultérieure des zones.

Dans le carré, p est la somme de la pente moyenne de w sur les quatre arêtes et de la moyenne des v. Poser r = (v_A − v_B + v_C − v_D)/4 et X(x,y) = (y,x). Les termes propres de H sont H_d = 4,05 D [2(1−ν)+(1+ν)/2]/h² et H_n = 4,05 D [2(1−ν)+3(1+ν)/2]/h². Alors fⱼ = Hⱼ/(Hⱼ+S/4), f = (f_d+f_n)/2 et k = (f_d−f_n)/2. Le [rapport](REPORT.md) donne l’identité de Q̄ₕ. Son écart avec les moyennes intégrées ne dépasse pas 3,49 × 10⁻¹² en norme rapportée à ‖Q exact‖.

Pour comparer les champs à travers une diagonale déplacée, [crossed.py](crossed.py) partitionne chaque carré en quatre secteurs centre-arête. Trois points par secteur intègrent exactement, en arithmétique exacte, les produits de ces champs affines. Les erreurs par rapport au sinus restent intégrées à Q12. Pour Fᵢⱼ égal à l’opérateur i appliqué aux coins j, 0 désigne DAM et 1 la variante.

```text
D = F₁₀ − F₀₀           U = F₀₁ − F₀₀
G = F₁₁ − F₁₀           I = G − U
F₁₁ − F₀₀ = D + G = D + U + I
‖D+G‖² = ‖D‖² + ‖G‖² + 2〈D,G〉
```

La fermeture de cette dernière égalité est au plus 2,61 × 10⁻¹⁶ relativement à ‖D+G‖². La double différence du scalaire Eᵢⱼ = ‖Fᵢⱼ−Q‖²/‖Q‖² est E₁₁−E₁₀−E₀₁+E₀₀. Elle inclut les produits croisés. La lecture complémentaire [readout.py](readout.py), écrite après clôture, met en tableau les zones et moyennes déjà définies et vérifie par une seconde voie les identités de p et r. Elle n’introduit aucun nouvel état, seuil ou motif. La variation directe de la moyenne est (σ₁−σ₀) S [k X p₀ + f_d r₀/3]. Pour la réponse, on applique au couple (Δp,Δr) les quatre termes sur σ₁. L’écart avec les différences mesurées par secteurs est inférieur à 1,26 × 10⁻¹².

## 6. Effet sur le système global

En notant ρ = Ku−f et Δ les variations par rapport à DAM, on relit sur les lignes libres l’identité K₁ Δu = Δf − ΔK u₀ + Δρ. Toutes les actions proviennent des CSR natives. Ce contrôle de différence de systèmes est distinct de la fermeture des décompositions quadratiques.

| Mesure | AC | COL |
|---|---:|---:|
| Entrées non nulles de K, DAM en avait 155 612 | 164 938 | 157 902 |
| Entrées non nulles de la matrice réduite | 158 077 | 151 023 |
| ‖ΔK‖ de Frobenius / ‖K₀‖, unités SI des DDL conservées | 0,331184 | 0,213257 |
| ‖Δf‖∞ sur les lignes libres | 2,07840 × 10⁻⁴ | 2,07840 × 10⁻⁴ |
| ‖ΔK u₀‖∞ | 1,06808 × 10⁻³ | 1,06351 × 10⁻² |
| ‖K₁ Δu‖∞ | 1,06506 × 10⁻³ | 1,06249 × 10⁻² |
| ‖Δρ‖∞ | 8,72 × 10⁻¹³ | 1,04 × 10⁻¹² |
| Défaut de l’identité / maximum des deux côtés | 1,20 × 10⁻¹⁰ | 1,05 × 10⁻¹¹ |

La soustraction de deux actions proches peut amplifier l’arrondi. Le premier défaut dépasse 10⁻¹⁰ sur cette identité linéaire, à laquelle le seuil de décomposition quadratique ne s’applique pas. Les maxima d’action ne sont ni des énergies ni des mesures de l’amplification par l’inverse de K. L’effet relatif de ΔK et de Δf sur la solution ne peut en être déduit.
