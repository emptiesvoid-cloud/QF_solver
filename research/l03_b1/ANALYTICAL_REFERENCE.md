# Oracle analytique du TET4

Sur le tétraèdre de référence, N₀ = 1 − ξ − η − ζ et N₁ = ξ, N₂ = η, N₃ = ζ. La carte affine x = X₀ + J(ξ,η,ζ) a pour colonnes X₁−X₀, X₂−X₀, X₃−X₀. Ici J = I₃ m, det J = +1 m³ et V = det J/6 = 1/6 m³. Les gradients physiques, dans l'ordre des nœuds, valent (−1,−1,−1), (1,0,0), (0,1,0), (0,0,1) en m⁻¹.

Dans l'ordre des déformations xx, yy, zz, γxy, γyz, γxz, le bloc B d'un gradient (a,b,c) est formé des lignes (a,0,0), (0,b,0), (0,0,c), (b,a,0), (0,c,b), (c,0,a). La loi σ = λ tr(ε)I + 2με donne un bloc normal λ11ᵀ + 2μI₃ et trois coefficients de cisaillement μ. Avec E = 210 GPa et ν = 3/10, μ = 1 050 000 000 000/13 Pa et λ = 1 575 000 000 000/13 Pa. La matrice élémentaire K = V BᵀCB est constante sur le volume. Une seconde contraction donne pour les gradients gᵢ et gⱼ et les directions α et β le coefficient V[λgᵢαgⱼβ + μδαβ(gᵢ·gⱼ) + μgᵢβgⱼα].

Les moments barycentriques ∫Nᵢ² = V/10 et ∫NᵢNⱼ = V/20 pour i ≠ j donnent M = [ρV(I₄ + 11ᵀ)/20] ⊗ I₃. Par contraction de chaque translation rigide, tᵀMt = ρV = 1 300 kg. Les trois contractions expriment la même masse physique. Le champ uᵢ = t + Ω × Xᵢ produit une déformation nulle. L'espace de ces champs a dimension six et B a rang six, ce qui caractérise le noyau de K.

Les seuls DDL libres sont les translations du nœud 1. Son gradient (1,0,0) donne M_ff = 130 I₃ kg et K_ff = V diag(λ+2μ,μ,μ). Les composantes de la diagonale valent approximativement 4,71153846153846 × 10¹⁰, 1,34615384615385 × 10¹⁰ et 1,34615384615385 × 10¹⁰ N/m. Les valeurs propres ω² sont 17 500 000 000/169 s⁻² (deux fois) et 61 250 000 000/169 s⁻². Les fréquences issues de √(ω²)/(2π) sont 1 619,555382106894 Hz (deux fois) et 3 029,910679374876 Hz. L'ordre est YZ puis X.

Une base analytique possible a pour colonnes (e_Y,e_Z,e_X)/√130. Sous la métrique de masse, chaque colonne a une masse généralisée égale à 1. Une translation unitaire du nœud libre dans une direction donnée a une masse réduite de 130 kg. Le projecteur du doublet dans les coordonnées pondérées vaut diag(0,1,1) et le projecteur longitudinal vaut diag(1,0,0).

Les matrices exactes et les valeurs numériques viennent de `oracle.py`, qui utilise uniquement la bibliothèque standard. Le jeu analytique se régénère avec `python oracle.py dossier`.
