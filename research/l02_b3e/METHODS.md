# Méthodes · L02-B3e

## Ce qui est fixé

[Contrat](contract.json), [protocole](PROTOCOL.md), [solution](MANUFACTURED_SOLUTION.md), [traces](BOUNDARY_CONDITIONS.md) et [équivalence continue](CONTINUUM_EQUIVALENCE.md) ont été scellés avant les quatre appels. Les résultats d’interpolation étaient disponibles au gel des signatures. La comparaison principale relie les déplacements natifs MIXTE à ceux des appels TRACE. Les vecteurs B3d multi-termes interviennent seulement dans la vérification des antécédents. Le chargement est intégré sur la surface à partir de la pression continue par Duffy Q12. Q8, une seconde implémentation Q12 et le torseur analytique contrôlent la cohérence. Le plus grand écart normalisé de ces contrôles, intégrales des actions de contour incluses, est inférieur à 6,34 × 10⁻¹⁵.

Les matrices, les déplacements et les charges utilisent l’indexation capturée. Le classement géométrique des DDL de translation et de rotation est vérifié indépendamment. Les coins des carrés, notés A, B, C, D, sont parcourus depuis le sud-ouest dans le sens trigonométrique. AC est la diagonale montante. DAM emploie AC si i+j est pair et BD sinon. Le pas est h = 1/nₓ. Tous les états sont plans, orientés vers +z. Les rotations sont en radians, en variables v = (RY,−RX) pour le calcul global XY.

## Cohérence de l’interpolant

1. `preflight.py` évalue w et les rotations à tous les sommets. Les seules valeurs forcées à zéro sont les zéros trigonométriques analytiques. UX, UY et RZ de la référence sont nuls. Les champs sont décrits dans [la solution manufacturée](MANUFACTURED_SOLUTION.md).
2. `imposed.py` fournit les 18 fonctions de base des DDL retenus à la reconstruction B1. Les gradients et déformations de chacune sont intégrés aux sept points de la rigidité, en quatre contributions. La stationnarité est obtenue par les blocs locaux 2 × 2. La loi isotrope, les poids, le facteur de cisaillement 5/6 et la stabilisation de perçage 10⁻⁴ sont ceux de B1. Le calcul en XY est indépendant du changement de base de la wheel. Seules les géométries dont les paires d’arêtes dirigées coïncident sont regroupées.
3. On compare chaque bloc aux matrices locales archivées, puis leur dispersion COO→CSR à K. Pour I, MIXTE et TRACE, on accumule aussi les vecteurs internes locaux par indice. Les contrôles portent sur le maximum absolu divisé par le maximum de la matrice ou de |K| |u|. Les écarts sur l’échelle de charge sont également publiés. Les éventuels défauts de signe ou d’indexation affecteraient aussi la comparaison des actions.
4. En parallèle, la cinématique locale native projette les rotations internes de I avec les données condensées de la wheel et évalue ses sept matrices de cisaillement. L’écart aux champs d’arêtes est inférieur à 1,24 × 10⁻¹⁰ en norme rapportée au champ exact. Aucune valeur analytique de rotation au centre du triangle n’est injectée. La rotation intérieure correspond à la stationnarité du champ de coin. Une injection analytique définirait un autre problème local.
5. Pour le contrôle faible continu, les coefficients de UZ, RX, RY du nœud i sont les intégrales de Q·∇Nᵢ, −Mxy Nᵢ,x − Myy Nᵢ,y − Qy Nᵢ et Mxx Nᵢ,x + Mxy Nᵢ,y + Qx Nᵢ. Après assemblage cette action doit coïncider avec f + R*, R* provenant d’une quadrature de bord indépendante. Le dépôt fournit `CONSISTENCY_RESIDUALS.csv` par famille, zone et type de DDL. Les actions UZ ont l’unité N, les rotations N m. Les groupes `complement` et `fixed_B1` sont diagnostiques et recoupent les catégories libre ou prescrite.

## Décomposition aux points physiques

L’opérateur Q_h est linéaire par rapport aux déplacements et rotations de coin, une fois les variables internes éliminées en l’absence de charge propre sur la bulle. On le vérifie sur trois différences. La voie d’arêtes B3a donne le cisaillement à partir des circulations du déplacement et de la rotation tangentielle. La voie B1 reconstitue les cisaillements covariants aux six points de liaison, puis le gradient de la bulle cubique 27λ₁λ₂λ₃ pour la courbure. La distance d’échantillonnage du terme de torsion est 10⁻⁴ dans le triangle de référence. Les moments utilisent le produit tensoriel Mxx² + Myy² + 2 Mxy². Les intégrales de cisaillement ont l’unité N².

Pour les différences I→M, I→T et M→T, `compare.py` intègre séparément l’erreur de départ eₐ, celle d’arrivée eᵦ et d = Qᵦ−Qₐ. La fermeture est |Eₐ + D + X − Eᵦ|/Eᵦ avec D = ∫d·d et X = 2∫eₐ·d. Une colonne distincte mesure ‖d−Q_h(uᵦ−uₐ)‖ / ‖Q*‖. Le champ final est évalué indépendamment avant sommation. Le produit croisé peut être de signe quelconque.

Les quinze domaines de chaque paire sont la plaque, les anneaux 1 et 2 séparés, la bande de 25 mm, ses côtés hors coins et ses quatre carrés de coin, les intérieurs à 25 et 50 mm et le cœur. Leurs limites suivent les deux maillages. Les tableaux régionaux étendus conservent aussi les partitions B3c de 1, 2 et 4 couches et les bandes de 12,5, 25, 50, 100 et 200 mm. Un découpage géométrique exact des triangles permet les intégrales sur une grille d’analyse commune de 12,5 mm. Les fragments sont regroupés par distance minimale aux quatre côtés, avec un pas de 0,78125 mm entre 0 et 100 mm puis 12,5 mm. Les intervalles des quantiles sont les deux frontières encadrantes, sans interpolation. L’aire globale est 0,8 m² et ∫‖Q*‖² = 0,2/s pour q₀ = −1.

Le calcul de la variance décompose E en carré de la moyenne d’erreur de chaque macrocellule, écarts des deux moyennes triangulaires à cette moyenne et variance au sein de chaque triangle. Les poids sont les aires. Les projections historiques utilisent (σ Q̄*y, σ Q̄*x) avec une amplitude ajustée par composante, σ ∈ {1, (−1)ⁱ, (−1)ⁱ⁺ʲ}. La fraction rapportée a pour dénominateur E brut. Les fractions des trois essais ne sont pas additionnées. `TRACE_EFFECT.csv` utilise le cosinus pondéré des champs d’erreur moyens et la distance L¹ entre les cartes des fractions de E par carré.

## Identité de la moyenne sur le mode de B1

On note P l’échange x↔y, σ la diagonale (+1 pour AC, −1 pour BD), p la pente moyenne des arêtes opposées plus la moyenne des v de coin et r = (vA−vB+vC−vD)/4. Pour une facette, la bulle donne v_interne = moyenne(v) + δ, avec

    (H + S Id/4) δ = −S g/2
    moyenne(Q_h) = S (g + δ/2).

Ici g est le cisaillement moyen MITC des coins et H l’opérateur de flexion de bulle par unité d’aire. Sa moyenne de produits de gradients fait intervenir 4,05 J⁻¹ [[2,1],[1,2]] J⁻ᵀ pour J formé des deux arêtes en lignes. Sur ces triangles, H a deux valeurs propres H_d et H_n égales à 4,05 D/h² fois [2(1−ν)+(1+ν)c], pour c = 1/2 et 3/2. Posons fⱼ = Hⱼ/(Hⱼ+S/4), f = (f_d+f_n)/2 et k = (f_d−f_n)/2. Le regroupement des deux triangles de la dérivation B3a donne

    moyenne(Q_h) = S [f p + σ k Pp + (f_d/3)(Pr + σ r)].

`identities.py` évalue une vérification trigonométrique descriptive après les appels, sans modifier les projections du protocole. Au centre du carré (x,y), écrire F = (cos αx sin βy, sin αx cos βy), A = αh/2 et Y = βh/2. Avec ⊙ produit composante par composante,

    p = F ⊙ ((2W sin A/h − Bα cos A) cos Y, (2W sin Y/h − Bβ cos Y) cos A)
    r = PF ⊙ (Bα, Bβ) sin A sin Y
    moyenne(Q*) = (q₀/s) F ⊙ (α,β) sinc A sinc Y.

La partie de l’erreur sans σ est proportionnelle composante par composante à F. La partie accompagnée de σ est proportionnelle à PF. Le produit croisé global contient donc la somme de σ F₁F₂. Elle se sépare en deux sommes de sinus de phases doubles aux milieux des mailles. Pour le signe uniforme et pour le signe damier, chacune s’annule sur ces grilles paires de plus de deux subdivisions. La norme de la partie signée est inchangée par σ² = 1. L’égalité des normes moyennes découle ici de cette orthogonalité et la contribution locale dépend de σ. Les écarts par triangle et les variances sont intégrés séparément. Le contrôle numérique de l’expression moyenne a un écart maximal de 2,43 × 10⁻¹¹ rapporté à ‖Q*‖.

## Réponse de la trace et équilibre

`channels.py` applique les colonnes du même opérateur aux composantes de la différence Δu, sur les rotations complémentaires, les autres rotations et la flèche. Ce sont des contributions à une seule différence enregistrée. Les termes `gradient_raw`, `corner_raw` et `internal_raw` correspondent à un autre découpage cinématique de cette même différence. Les additionner aux contributions par DDL compterait deux fois le champ. Les colonnes `signed` sont des produits avec ΔQ divisés par ‖ΔQ‖². Elles peuvent dépasser 1 par compensation. Ces contrôles descriptifs complètent les décisions préenregistrées.

L’action de réaction est Ku−f restreinte aux DDL prescrits, y compris les rotations des équations affines. On compare les six composantes du torseur, le travail de surface, le travail des réactions, la somme et uᵀKu. Les multiplicateurs bruts d’une relation de rotation relative ne constituent pas seuls le torseur d’appui. Pour Δu = uT−uM, la stricte identité ΔuᵀKΔu = Δuᵀ[(KuT−f)−(KuM−f)] se répartit entre les nouvelles réactions et les deux résidus libres. Une première contraction CSR présente une sensibilité relative de 1,07 × 10⁻⁸ sur AC80 à l’échelle de cette très petite différence. Le calcul sur entiers dyadiques des mêmes opérandes ferme exactement. Il contrôle cette identité de travail et ne borne pas l’erreur directe sur u.

## Indépendance

`read_again.py` tourne dans un processus isolé dépourvu d’import produit. La seconde méthode projette chaque triangle dans son propre repère, résout la stationnarité locale en variables absolues, reconstruit Q aux trois sommets et exploite son caractère affine en coordonnées barycentriques. Elle recalcule les erreurs de flèche, rotations et moments, les quatre énergies, les intégrales de profils et les produits croisés. Elle sélectionne les quinze domaines par position physique des centroïdes sur des frontières alignées. Les calculs de résidus par entiers dyadiques et par FMA plus `math.fsum` sont identiques au dernier arrondi. Le résidu historique B1 reste calculé par CSR binaire64.

Les deux voies partagent les données physiques, les conventions, NumPy et SciPy, la précision binaire64 des champs, l’ordre Q12 et la géométrie des fragments B3c. L’intégration barycentrique sur les fragments diffère de la première évaluation par moyenne et torsion. Les deux contrôles algébriques ne font aucune substitution. L’indépendance concerne le processus et certaines méthodes. Aucune indépendance complète de bibliothèques ni de modèle IA n’est revendiquée.
