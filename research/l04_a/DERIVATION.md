# Énergie et linéarisation sur la configuration initiale

Pour le solide isotrope de module Y et coefficient ν, μ = Y/[2(1+ν)] et λ = Yν/[(1+ν)(1−2ν)]. F = I + H, H = ∂u/∂X, J = det F > 0. La contraction : porte sur les deux indices. Les tenseurs sont en base cartésienne, le cisaillement d’ingénieur vaut deux fois la composante de déformation dans le vecteur de Voigt xx, yy, zz, xy, yz, xz.

    E = (FᵀF − I)/2 = (H + Hᵀ + HᵀH)/2
    W = λ tr(E)²/2 + μ E:E            [J/m³ initial]
    S = λ tr(E) I + 2 μ E               [Pa]
    P = F S
    σ = F S Fᵀ/J

La chaîne δW = S:δE = P:δF donne pour une direction G = δF

    δE = sym(FᵀG)
    δP = G S + F [λ tr(δE) I + 2 μ δE].

Sous superposition d’une rotation propre Q, E, W et S restent identiques. P devient QP et σ devient QσQᵀ. Aucune symétrie de P n’est requise. La limite linéaire en H restitue Hooke. Ces propriétés ne donnent aucune plage physique de validité en compression.

## Discrétisation

Les fonctions P2 sont L_i(2L_i−1) et 4L_i L_j en coordonnées barycentriques. Sur l’élément droit, G_a = ∇_X N_a est affine. Pour la composante i du nœud a, B_ai = e_i ⊗ G_a. Le travail de référence est évalué sur le volume initial, avec la même règle pour les variations.

    Π = ∫ W dV,   f_ai = ∫ P:B_ai dV
    K_ai,bk = ∫ B_ai : δP[B_bk] dV
    K_geo = ∫ δ_ik (G_a · S G_b) dV
    K_mat = ∫ sym(FᵀB_ai) : C : sym(FᵀB_bk) dV

La séparation native utilise le tenseur matériel nul pour isoler K_geo. Les efforts et la tangente sont exportés directement. P et Π au niveau élémentaire sont reconstruits à partir des champs natifs, avec W = E:S/2. Les points natifs ne livrent pas deux observables indépendantes de plus.

F est affine, E quadratique, P cubique. Les intégrandes W, P:B et B:δP peuvent atteindre le degré quatre. Pour F constant, la tangente reste au plus quadratique. Hammer à quatre points et la règle à cinq points de degré trois suffisent alors. Le témoin à milieux perturbés distingue exactitude polynomiale et cohérence variationnelle. Dans le cube unité, (r,s,t) = (x,(1−x)y,(1−x)(1−y)z) a pour jacobien (1−x)²(1−y). Le degré par axe après substitution est au plus six. Gauss à cinq points par axe intègre jusqu’au degré neuf. La seconde lecture peut employer les moments exacts du simplexe ou une autre règle exacte de degré quatre.

## Archives C48

Dans cette étude ν = 0 donc S = Y E. Pour deux cinématiques Q et A, écrire T_F(S) = F S Fᵀ/J. Alors σ_Q − σ_A = T_Q(S_Q − S_A) + (T_Q − T_A)(S_A). Cette décomposition signée est ordonnée et non unique. Les normes des termes ne sont pas additives. Ajouter séparément l’écart d’export QF sur son propre champ. À champ fixé, changer de règle modifie l’intégrale et les efforts. Cela ne prédit pas la solution d’une continuation avec une autre règle. Le moment de réaction s’évalue sur x + u et le travail externe par trapèzes sur les 471 intervalles.
