# Conditionnement et précision numérique

## Système réduit

La matrice réduite stockée est symétrique terme pour terme. Les deux valeurs propres dominantes estimées par Lanczos sans inversion sont 4,5820654 pour AC80 et 3,0936251 pour DAM80 après congruence DAD. Le résidu spectral vaut respectivement 4,18e−7 et 2,01e−7 en norme L². Les quotients de Rayleigh des déplacements chargés transformés D⁻¹u₀ valent 7,636e−8 et 7,636e−8. **Sous positivité**, diviser le quotient du grand mode par celui du mode chargé donne un indicateur inférieur de κ₂ de 6,00e7 et 4,05e7. Le même test sans échelle donne environ 2,19e9 pour chaque état, à partir de la diagonale maximale et du quotient de Rayleigh du déplacement natif. Ces quotients décrivent un contraste minimal observé. La plus petite valeur propre n’a pas été encadrée par ce calcul.

Les puissances de deux utilisées pour D vont de 2⁻¹⁴ à 2. Avant congruence, les diagonales UX/UY atteignent 4,15e8, UZ environ 4,30e7 à 5,10e7, RX et RY 337 à 1 131, et RZ 0,182 à 1,458 en unités natives. Les unités conjuguées sont N/m en translation et N·m/rad en rotation. Ce contraste mêle différences d’unités, membrane, cisaillement, flexion et stabilisation. La normalisation B1 utilise l’unité de longueur de 1 m. La congruence algébrique rend l’échelle de diagonale plus homogène.

Sous positivité, les estimations de κ₂ et ε_machine × κ₂ placent ces systèmes dans une zone où des chiffres significatifs peuvent être perdus en binary64. L’indicateur minimal est de l’ordre de 10⁻⁷ sans échelle et de 10⁻⁸ avec échelle pour ce produit. Il ne prédit pas l’erreur directe du chargement. Les gains mesurés dans les directions de résidu successives, ‖D⁻¹δuⱼ‖₂ / ‖Drⱼ₋₁‖₂, atteignent 1,07e6 pour AC80 et 2,91e5 pour DAM80. Les faibles erreurs rétrogrades de l’état natif sont compatibles avec un système sensible et avec la très faible perturbation finalement mesurée.

## Indices de positivité

Chaque LU a une permutation commune aux lignes et colonnes, avec 31 007 pivots positifs. Les plus petits pivots de DAD sont 9,8881e−5 et 3,0080e−4. L’écart infini entre U et diag(U)Lᵀ divisé par ‖U‖∞ au sens du plus grand coefficient est de 5,94e−15 et 6,07e−15. Cela donne un indice numérique de positivité. Une comparaison triangulaire en valeurs absolues conduit à des estimations d’inverse extrêmement pessimistes, 5,34e75 et 1,30e68. Le calcul en binary64 ne fournit pas d’enclos dirigé de ces majorants ni de contrôle suffisamment resserré du défaut des facteurs. On ne peut pas certifier la positivité ou la norme de l’inverse de la matrice stockée par ce test.

## Énergie et propagation restante

À l’aire pondérée des sept points d’intégration de la rigidité, ‖S_Q v‖² est S fois la contribution quadratique de cisaillement, avec S = (5/6)Gt ≈ 4,48718e7 N/m. S_Q applique ici l’opérateur de récupération incluant la condensation et S désigne la rigidité matérielle. L’intégrale Q12 sur les fragments donne la même norme de ΔQ à 10⁻¹⁰ près en relatif. Si le système stocké est SPD et correspond exactement à la somme des contributions condensées positives, alors ‖S_Q v‖² ≤ S vᵀ A v. La constante a les unités requises pour convertir l’énergie en N². Le rapport ‖ΔQ‖²/(S ΔuᵀAΔu) vaut 7,204e−4 et 3,388e−3 sur les deux corrections. Cette vérification sur deux directions ne démontre pas l’ordre de Loewner sur tout l’espace. L’écart de rigidité entre blocs et CSR est documenté séparément.

Pour la référence restante, avec B = DAD et r* sur A, les mêmes hypothèses donneraient

**‖S_Q (u* − u_ref)‖ / ‖Q_exact‖ ≤ √[S/(RΩ λ_min(B))] ‖D r*‖₂.**

Par exemple, une hypothèse illustrative λ_min(B) ≥ 10⁻²⁰ donnerait respectivement 8,58e−27 et 3,37e−29 comme majorants normalisés, en utilisant max D = 2. Cette hypothèse n’est pas issue d’une certification. Les dernières corrections observées donnent 8,08e−31 et 8,96e−33, normalisées par ‖Q_exact‖. Elles documentent une stabilité empirique avec une marge considérable sous les fenêtres H1/H2. L’effet éventuel d’une autre matrice dans la précision de l’assemblage historique reste distinct et n’est pas couvert par cette estimation.
