# Développement local et prédiction gelée

La référence est φ = sin(αx) sin(βy), α = π, β = π/0,8 en m⁻¹, s = α² + β², q₀ = −1 N/m². Poser B = q₀/(Ds²), G = q₀/(Ss), W = B+G. Les champs valent w = Wφ, v = −B∇φ et γ = G∇φ. Le coefficient de Taylor en ξⁱηʲ de φ est hⁱ⁺ʲ αⁱ βʲ sin(αx_c+iπ/2) sin(βy_c+jπ/2)/(i!j!).

## Appariement des degrés

Pour l’ordre d du cisaillement, le bloc `orderd` contient seulement w de degré d+1 et v de degré d, calculés séparément. Le cumul `sumd` inclut aussi w constant. Les ordres 0, 1, 2 emploient au plus w cubique. L’ordre 3 emploie la dérivée quatrième de w exclusivement comme contrôle du reste. Il ne fait pas partie du banc principal. La référence `B1` est trigonométrique. Pour chaque bloc, calculer D0 à D4 sans additionner les normes. Le témoin Kirchhoff est obtenu en remplaçant W par B dans la flèche et en conservant la rotation. Le supplément G∇φ porte le cisaillement physique.

## Coefficients locaux

Les dérivées suivantes sont prises au centre du carré. Poser u = ∇φ, a = (φxxx, φyyy), b = (φxyy, φxxy), c = (φxxy, φxyy). Ainsi a+b = ∇Δφ = −s u. Les différences centrées sur les arêtes donnent une contribution de pente h²W(a/24+b/8), et les rotations des quatre coins h²(−B)(a+b)/8. La différence alternée des rotations vaut −Bh²c/4. Les termes impairs en h s’annulent pour la moyenne du carré par symétrie centrale, sans obligation d’annulation sur chaque triangle.

    p₀ = G u                      r₀ = 0
    p₂ = −B h² a/12 + G h²(a/24 + b/8)
    r₂ = −B h² c/4
    γ* moyen tronqué = G [u + h²(a+b)/24].

L’ordre deux de p sépare une partie compatible et une petite contribution de cisaillement physique. À tout ordre, calculer δ sur chaque triangle par 2(Fσ−Id) g. Les termes impairs individuels peuvent porter un travail de bord.

## Prédiction primaire, sans régression

En N/m, l’erreur moyenne vectorielle prévue est la somme de trois contributions.

    e₀ = S (Fσ−Id) G u
    eK = −S B h² [Fσ a + f_d (P c + σ c)] / 12
    eG = S G h² [Fσ (a/24+b/8) − (a+b)/24].

Le signe de e est celui de Qh−Q*. L’expression de eK seule est contrôlée séparément. Omettre e₀ présupposerait la reproduction d’un cisaillement constant sous condensation à charge interne nulle. L’opérateur Fσ est évalué à chaque pas, sans développement en h de ses valeurs propres.

Le reste de moyenne est contrôlé par l’identité trigonométrique B3e avec sinc(z)=sin(z)/z et les champs archivés. Pour la comparaison point par point des huit cellules, les normes de différence sont calculées sur les mêmes points Duffy. Les contributions avant et après équilibre restent séparées.

## Validation réservée

Le contrôle principal est fixé par [le protocole](PROTOCOL.md). Pour chaque niveau, la base de validation est l’ensemble des positions hors des deux carrés utilisés pour la dérivation, avec exclusion identique dans les deux triangulations. Un essai secondaire compare BD−AC sur toutes les positions impaires réservées à h identique. Pour la variation en h, on compare les ratios de RMS sur chaque grille et les différences aux positions sélectionnées, en conservant leurs centres physiques effectifs. L’erreur quadratique observée dans la moyenne est divisée par l’intégrale totale archivée, variance et écart entre triangles inclus au dénominateur. Les prédictions se limitent à la moyenne, sans lissage et sans reconstruction native hors des huit cellules.
