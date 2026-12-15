# Crochet et repères de section

[Rapport](REPORT.md) · [110 sections](SECTION_ROTATIONS.csv) · [222 nœuds communs](COMMON_NODES.csv) · [Coupes](SECTION_TORSORS.csv)

## Surfaces et conventions

La génératrice G est le vecteur global +Z. On parcourt la fibre médiane dans le sens de s croissant depuis l'encastrement. En pouces dans les expressions suivantes, on pose J = 14π/3 et L = J + 46·5π/6. Leur conversion donne 0,3723834492 et 3,4312474963 m. La largeur B vaut 20 in, soit 0,508 m.

| Intervalle | Direction ψ | Centre du cercle (X,Y) | Section c(s) à mi-largeur |
|---|---|---|---|
| 0 à J | s/14 | (0, 14) | (14 sin ψ, 14 − 14 cos ψ, 10) |
| J à L | π/3 − (s−J)/46 | (30√3, −16) | (30√3 − 46 sin ψ, −16 + 46 cos ψ, 10) |

La section du raccord passe par (7√3, 7, 10) et possède une tangente commune à 60°. La courbure change de signe. La rive libre est à (30√3 + 46, −16, z). Le coin A est à z = B. La traction en +G y est distribuée sur toute la génératrice. Le trièdre direct a pour lignes t = (cos ψ, sin ψ, 0), G et n = (sin ψ, −cos ψ, 0). Ainsi t × G = n. Le moment positif suit la règle de la main droite. Chaque corde possède la direction analytique au milieu de son intervalle. Sa normale est constante sur la largeur.

![Crochet et angles entre facettes](figures/01-frames.png)

## Géométrie reproduite

| Indicateur | N1 | N2 |
|---|---:|---:|
| Pas le long des arcs et en largeur | (4 + 32) × 5 | (8 + 64) × 10 |
| Génératrices et nœuds | 37 et 222 | 73 et 803 |
| Quadrilatères | 180 | 720 |
| Aire des cordes en m² | 1,742100634 | 1,742830361 |
| Aire développée commune en m² | 1,743073728 | 1,743073728 |
| Écart maximal au plan local en m | 2,1533×10⁻¹⁶ | 2,1200×10⁻¹⁶ |
| Déterminant minimal au point de Gauss en m² | 0,00235789 | 0,000590737 |
| Rapport maximal des côtés | 1,09447 | 1,09213 |
| Pli signé intérieur du petit arc | +15° | +7,5° |
| Pli au raccord | +5,15625° | +2,578125° |
| Pli signé intérieur du grand arc | −4,6875° | −2,34375° |

La numérotation commence à zéro. Pour largeur discrète w, le sommet initial est i(w+1)+j. Les décalages de la face sont 0, w+1, w+2, 1. Les quatre sommets sont deux copies d'une corde séparées par B/w suivant G. Le quadrilatère est un rectangle, son application bilinéaire est affine et son déterminant est constant. La vérification combine sommets physiques, deux constructions de normale, Jacobiennes et bases de la wheel. Aucun déplacement de nœud. Les bras du transport de B4a sont nuls à l'arrondi près. La courbure globale subsiste entre cordes. Les résultats B4 sur géométries gauchies restent distincts.

## Rotations et changements de base

Pour un vecteur axial global θ et des bases directes orthogonales R, on lit θ_f = R_f θ puis θ_s = R_s R_fᵀ θ_f. Une différence de composantes normales de facettes adjacentes donne exactement 2 sin(Δψ/2) θ·t_bissecteur. La bissectrice au raccord peut différer de la tangente analytique. Le saut RMS maximal avant transport vaut 4,837 puis 2,915 mrad. Le résidu après transport reste sous 4,1×10⁻¹⁷ rad. Cette identité vérifie le changement de base d'un même DDL global. Elle ne force aucune continuité des gradients ni des contraintes.

Sur la section de centre c, on écrit r = z − B/2. Pour la trace linéaire par morceaux U(z), la moyenne est l'intégrale divisée par B. La pente ajustée p vaut 12/B³ fois l'intégrale de rU. La rotation ajustée est G × p. La RMS non rigide porte sur U − moyenne(U) − (G × p) × (rG), en conservant l'allongement éventuel. Les moments d'ordre zéro, un et deux sont intégrés exactement. La colonne fit_G vaut zéro par convention de solution de norme minimale. La composante autour de G est inobservable dans la trace de translation seule. On donne à part les trois moyennes de θ et la dispersion sur la largeur.

![Ajustement et déformation de section](figures/03-rotations.png)

| Lecture de section | N1 | N2 |
|---|---:|---:|
| Rotation ajustée autour de t au raccord, mrad | −11,783 | −15,646 |
| Rotation nodale moyenne autour de t au raccord, mrad | −13,941 | −18,228 |
| Rotation nodale moyenne moins ajustée autour de n au raccord, mrad | +25,005 | +59,053 |
| Rotation ajustée autour de t en bout, mrad | +31,285 | +38,215 |
| Maximum de déformation non rigide de section, µm | 5,294 | 9,332 |

Les 222 différences N2−N1 sont exprimées dans les bases analytiques des nœuds communs (i,j) et (2i,2j). La hausse de flèche de 30,515 mm en A s'accompagne d'une modification de la rotation ajustée de section. Les micromètres indiquent le défaut à un ajustement de la seule génératrice. Ils ne mesurent ni la flèche ni l'erreur par rapport au continuum.
