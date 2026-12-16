# Travaux sur deux champs physiques imposés

## Normalisation et signes

Ordre nodal (UX, UY, UZ, RX, RY, RZ), rotations axiales globales, sens direct. En coordonnées homogènes q = (u,Lθ), les deux champs D et M sont unitaires, avec UY positif au nœud 242. On garde le nom BIS2 pour M dans les fichiers. Leurs 30 premières composantes sont nulles. Si 2c et 2s sont les normes archivées de la somme et de la différence avant normalisation, les directions principales unitaires sont a = cM − σsD, b = cM + σsD. Le signe commun est celui de M. Le signe relatif σ est celui qui restitue l'appartenance de a au premier doublet de K₀ et de b au premier doublet de K₁. Les deux projections croisées ont le facteur cos φ = c² − s². D n'est pas un mode propre supplémentaire.

Une variation physique d'amplitude z en mètres produit z(u,θ) où θ est exprimé par mètre. Sur une droite unitaire, le coefficient de z² dans deux fois l'énergie est le quotient de Rayleigh. La compliance restreinte vaut (fᵀu)²/ρ dans la notation où u contient aussi les rotations et f les couples. Les restrictions à des espaces qui se recouvrent ne sont pas additives.

Pour chaque facette, K₀ applique R aux deux vecteurs nodaux. K₁ applique d = x′ − x puis (R(u + θ × d), Rθ). La transposée rend le couple d × f au point physique. Les références indépendantes n'ont aucun bras de surface moyenne. Elles n'utilisent ni spin de perçage ni énergie de stabilisation.

## Variation de métrique et loi

Dans les coordonnées s,y, J = [X,s X,y], F = [U,s U,y]. La dérivée en z de (J+zF)ᵀ(J+zF) est JᵀF+FᵀJ. La moitié donne e covariant. Avec t = X,s/|X,s|, n = (X,s × X,y)/|X,s × X,y| et l = n × t, écrire J = [t l] P. Alors E = P⁻ᵀ e P⁻¹. La première lecture emploie (E₁₁,E₂₂,2E₁₂) et C = E_Y/(1−ν²) fois la matrice dont le bloc normal est [[1,ν],[ν,1]] et la diagonale de cisaillement (1−ν)/2. Le poids comprend t_épaisseur et √det(g), g = JᵀJ.

Le second lecteur conserve les composantes covariantes. Avec H_U = g⁻¹e_U, il intègre E_Y t_épaisseur/(1+ν) fois [tr(H_U H_V) + ν/(1−ν) tr(H_U) tr(H_V)]. C'est la même loi isotrope en contraintes planes, sans construction du repère du premier code. A(U,V) est la forme bilinéaire. L'énergie de zU est z² A(U,U)/2. Les combinaisons non renormalisées D±M donnent DD+MM±2DM. Un produit scalaire nul en q n'impose aucune annulation de DM.

## Interpolation objective sur l'hélicoïde

Pour un vecteur constant ω et U = c + ω × X, l'interpolant cartésien I donne c + ω × IX. Sur la géométrie lisse, son défaut vaut ω × (IX − X). On emploie donc aussi U* = IU + Ω × (X − IX) et

    U*,α = (IU),α + Ω,α × (X − IX) + Ω × (X,α − (IX),α).

FIT décompose globalement U en translation, rotation et résidu. Avec r = X − moyenne(X), Ω résout [Σ(|r|²I − rrᵀ)] Ω = Σ r × (U − moyenne(U)). La translation s'élimine par reproduction des constantes.

SEC exploite la droite des centres et les deux rives. À la station i, Ωᵢ = eₓ × (dU_c/ds)ᵢ + eₓ [n₀ᵢ · (U_droite − U_gauche)/b], avec n₀ = eₓ × g_dir. Différences centrées à l'intérieur et unilatérales du premier ordre aux bouts. Interpolation longitudinale de ces estimations, uniforme dans la largeur. Pour une rotation rigide, le premier terme donne ω − eₓ(ω·eₓ) et le second restitue sa composante axiale. FIT et SEC restituent donc le même solide rigide, tout en pouvant diverger en déformation. Le terme en Ω,α est indispensable. X − IX est une erreur d'interpolation, jamais une excentricité de section. Ces choix diagnostiques ne changent aucun opérateur produit.
