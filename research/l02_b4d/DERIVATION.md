# L02-B4d · Dérivation des travaux et des directions principales

## Support mécanique et dualité

Les seuls états étudiés sont les déplacements archivés B4 et B4b du M2 encastré. Dans chaque facette, x est le sommet physique, x′ sa projection, d = x′ − x. A fait tourner les translations et rotations vers le plan. H applique le transport (u + θ × d, θ). T₀ = A, T₁ = AH. Pour tout bloc j, Kᵢⱼ = Σₑ Pₑᵀ Tᵢₑᵀ Kplan,ₑⱼ Tᵢₑ Pₑ avec Pₑ extraction des DDL de facette. Le travail virtuel rend au nœud physique la force et le moment projeté augmenté de d × f, exprimés dans les mêmes axes. Les bras varient d’une facette à l’autre au même nœud. Leur effet ne s’obtient pas par une congruence nodale globale unique.

Pour a fixé en mètres, q = (u, aθ) et u_phys = Dₐ q, Dₐ = diag(I,I/a). En vertu de δqᵀ b = δu_physᵀ f, b = Dₐᵀ f. La rigidité S = Dₐᵀ Kff Dₐ est homogène en N/m. Les forces transversales ont des composantes de moment nulles. Le changement de métrique est appliqué même si leurs coordonnées numériques sont ici inchangées.

Pour les appuis homogènes, C = bᵀq en J. Avec rᵢ = Kᵢuᵢ − f sur les DDL libres, on retrouve la lecture B4c

    C₁ − C₀ = u₁ᵀ (K₀ − K₁) u₀ − u₁ᵀ r₀ + u₀ᵀ r₁ + u₁ᵀ (K₁ − K₁ᵀ) u₀.

Le dernier terme distingue l’assemblage flottant brut de sa réduction native symétrisée. Les réactions ne sont jamais corrigées. Le résidu libre normalisé et le moment extérieur sur PL sont deux contrôles indépendants. La charge répartie travaille sur la moyenne des cinq translations de bord pondérées par (1,2,2,2,1)/8. Une variation de compliance ne constitue pas une identité sur la flèche centrale.

## Directions propres et travail

Soit U une famille orthonormée de vecteurs propres de S, dans la métrique historique. Pour chaque vᵢ, le coefficient de charge vaut pᵢ = vᵢᵀ b. La stationnarité de λᵢ t²/2 − pᵢ t donne t = pᵢ/λᵢ et la contribution au travail vaut pᵢ²/λᵢ. Cette valeur est le double de l’énergie interne du coefficient correspondant. Le signe individuel de p dépend de l’orientation du vecteur. Les groupes traitent les ambiguïtés de base en sommant les contributions ou en projetant la forme de rigidité complète.

Les résidus propres et les erreurs d’orthogonalité quantifient l’écart à cette idéalisation. Le banc confronte la somme des travaux modaux à la restriction de S à l’espace retourné. Le verdict de convergence porte sur les paires reçues. La minoration par contrôles locaux entiers est indépendante de leur nombre. Voir [méthode et démonstration](SPECTRAL_METHOD.md).

## Pourquoi l’union est différente des deux listes modales

Soient U₀ et U₁ les deux bases propres. Une SVD de [U₀ U₁] fournit V, base orthonormée de leur somme. Pour i dans {0,1}, poser Gᵢ = Vᵀ Sᵢ V et g = Vᵀ b. Résoudre le seul petit système Gᵢ yᵢ = g. La direction de Galerkin xᵢ = V yᵢ donne Cᵥᵢ = gᵀ yᵢ. Les matrices réduites archivées étant définies positives, les restrictions de rang plein le sont aussi.

Pour qᵢ solution exacte, Vᵀ Sᵢ(qᵢ − xᵢ) = 0 et

    Cᵢ = Cᵥᵢ + (qᵢ − xᵢ)ᵀ Sᵢ (qᵢ − xᵢ).

D’où 0 ≤ Cᵥᵢ ≤ Cᵢ. La différence de deux minorants n’est en général ni une borne supérieure ni une borne inférieure de ΔC. Pour le champ archivé, le second membre de la projection énergétique est Vᵀ Sᵢ q_arch. Il diffère de g par le résidu projeté. Les deux lectures sont publiées, ainsi que ‖Vᵀ q_arch‖/‖q_arch‖.

Comme Uᵢ est inclus dans V, xᵢ se décompose exactement en sa projection sur Uᵢ et un complément orthogonal pour Sᵢ. Le travail sur le complément vaut Cᵥᵢ − Cᵤᵢ. La différence entre systèmes se décompose donc en ΔC des deux espaces propres et ΔC de leurs compléments respectifs. Les deux compléments dépendent de l’opérateur. Avec la même base V des deux côtés, on a aussi

    Cᵥ₁ − Cᵥ₀ = y₁ᵀ (G₀ − G₁) y₀ = Σₑⱼ x₁ₑᵀ (S₀ₑⱼ − S₁ₑⱼ) x₀ₑ.

Les actions hors V n’ont aucune condition d’équilibre imposée. Les vecteurs x sont utilisés seulement pour les travaux locaux et projetés.

## Géométrie du doublet

Écrire U₀ᵀU₁ = R diag(cos φⱼ) Hᵀ. Les vecteurs aⱼ = U₀ Rⱼ et bⱼ = U₁ Hⱼ sont unitaires, avec aⱼᵀ bₖ = δⱼₖ cos φⱼ. Les angles sont ordonnés par valeurs croissantes. Pour φⱼ non nul,

    Mⱼ = (aⱼ + bⱼ) / (2 cos(φⱼ/2))
    Dⱼ = (bⱼ − aⱼ) / (2 sin(φⱼ/2)).

Ces bissectrices et différences sont orthonormées ensemble en arithmétique exacte. Leurs combinaisons engendrent l’union. Pour φ₂ ≈ 0,70448°, le dénominateur de D₂ vaut 0,0122954. Le champ de rotation presque commun au bord s’annule en grande partie. La translation restante, petite dans chaque direction propre, devient visible dans la différence normalisée. Les figures orientent D₂ pour avoir une composante FY positive au nœud 242. Les projections de charge dépendent de ce choix de signe, les travaux y sont insensibles.

Pour un vecteur unité D₂ quelconque, l’énergie restreinte à la droite donne Cᴰ = (D₂ᵀ b)²/(D₂ᵀ S D₂). La différence s’écrit donc

    ΔCᴰ = (D₂ᵀ b)² (ρ₀ − ρ₁)/(ρ₀ρ₁),    ρᵢ = D₂ᵀ Sᵢ D₂.

Cette identité de restriction unidimensionnelle ne requiert aucune hypothèse de vecteur propre. Elle isole l’effet d’une variation de rigidité sous une même projection de force. Les bissectrices et différences, orthogonales euclidiennement, ne sont pas mutuellement orthogonales pour S. Les restrictions calculées séparément ne sont donc pas additives.

## Localisation et perçage

Le travail local de rigidité est vₑᵀKₑvₑ. L’énergie interne est sa moitié. Les fractions sont identiques. Au point de Gauss, z = r − spin, avec r rotation autour de la normale locale et spin = (∂v/∂x − ∂u/∂y)/2 dans les axes de la facette. La contribution de perçage est k Σg det J z²/2 avec k = 10⁻⁴ E t inchangé. Les RMS de r, du spin et de z sont pondérées par det J. Leurs différences de RMS ne donnent pas la RMS de z.

Le retour par inverse aux extrémités des arêtes retrouve les mêmes DDL globaux. Après interpolation, le prolongement par directeur sur K₁ ajoute au milieu le terme Δθ × Δd/4. Comparer ce terme entre voisins ne démontre pas une rupture de l’assemblage C0. K₀ est lu suivant sa carte native. Les directions sont normalisées dans la métrique choisie, leurs amplitudes ne sont pas des réponses physiques supplémentaires.

## Changement de métrique

Le transport Jₐ = Dₐ⁻¹ Dᴸ change les coordonnées qₐ = Jₐ qᴸ. Pour Vₐ = Jₐ V, l’identité Vₐᵀ Sₐ Vₐ = Vᵀ Sᴸ V et l’identité duale sur b préservent les travaux après tout changement de base inversible. Une orthonormalisation ne les change donc pas. Les normes euclidiennes, angles et valeurs de Ritz changent. La rediagonalisation à métrique différente est une épreuve de classification sur un espace physique gelé. Une direction dont le résidu complet échoue dans la nouvelle métrique n’est pas déclarée propre dans celle-ci.
