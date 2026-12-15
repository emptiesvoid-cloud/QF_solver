# L02-B3d · Incertitude algébrique et cisaillement MITC3

Sur les matrices archivées, la correction algébrique représente **9,18 × 10⁻¹⁰ de l’erreur L² initiale de cisaillement pour AC80** et **2,84 × 10⁻¹⁰ pour DAM80**. Les deux erreurs globales restent à **17,5046 %** et **66,9692 %**. L’incertitude de la résolution linéaire observée dans B3c ne rend donc pas compte des défauts de cisaillement. Le défaut de bord AC et le motif DAM restent des propriétés des solutions discrètes de ces deux systèmes.

| Grandeur | AC80 initial | AC80 corrigé | DAM80 initial | DAM80 corrigé |
|---|---:|---:|---:|---:|
| Résidu B1 sur K global | 3,1911e−8 | **8,4832e−12** | 2,6266e−8 | **4,1783e−12** |
| Résidu réduit, arithmétique étendue | 3,1733e−8 | 2,9679e−39 | 2,5724e−8 | 1,1028e−41 |
| Erreur rétrograde normwise réduite | 3,3651e−17 | 3,1472e−48 | 4,3424e−17 | 1,8616e−50 |
| Flèche centrale (µm) | −30,4699930952 | −30,4699930943 | −30,4673974892 | −30,4673974892 |
| Erreur L² de flèche | 0,093352429 % | 0,093352432 % | 0,101036029 % | 0,101036029 % |
| Travail (µJ) | 6,09199075516 | 6,09199075499 | 6,09147359002 | 6,09147359003 |
| Erreur L² des moments | 1,47293156 % | 1,47293156 % | 1,71087212 % | 1,71087212 % |
| Erreur L² de cisaillement | 17,5046233602 % | 17,5046233597 % | 66,9691899370 % | 66,9691899371 % |
| Erreur de cisaillement à d ≥ 25 mm | 3,15168727 % | 3,15168727 % | 67,31794887 % | 67,31794887 % |
| Énergie de cisaillement (pJ) | 90,845763872 | 90,845763867 | 127,581095140 | 127,581095139 |
| Largeur w50 (mm) | 3,906–4,688 | 3,906–4,688 | 112,5–125 | 112,5–125 |
| Largeur w80 (mm) | 7,813–8,594 | 7,813–8,594 | 200–212,5 | 200–212,5 |
| Projection alternée en damier, part quadratique | 1,1771e−13 | 1,1771e−13 | 99,90725755 % | 99,90725755 % |

Le résidu initial B1 reprend l’évaluation CSR historique. Le résidu corrigé B1 est évalué sur la somme des termes du déplacement avant arrondi à un vecteur. Les [séries complètes](RESIDUAL_HISTORY.csv) couvrent les deux arithmétiques. Les petites différences de flèche, d’énergie, de rotations et de phases sont conservées sans arrondi dans [FIELD_COMPARISON.csv](FIELD_COMPARISON.csv). L’erreur de travail reste à 0,0899181 % pour AC et 0,0983998 % pour DAM. Les énergies de membrane et de stabilisation sont nulles pour les deux états. La flexion reste à 3,04590 et 3,04561 µJ.

![Résidu et arrondi en un seul vecteur](figures/residus.png)

## Qualité de la référence algébrique

Une factorisation creuse de chaque système réduit, trois substitutions par système et une contre-vérification sans factorisation. Le résidu dyadique final coïncide exactement, au dernier arrondi, avec une évaluation indépendante qui décompose chaque produit par FMA puis somme les termes. Sur un seul vecteur corrigé binary64, les résidus réduits remontent à 9,26e−10 et 6,16e−10 en évaluation dyadique, ou 2,31e−9 et 1,67e−9 en CSR. Les coordonnées corrigées incluent donc la représentation en plusieurs termes. Son résidu B1 sur la matrice globale satisfait la cible 10⁻¹⁰ pour chaque cas. Le résidu CSR de B3c et son échec à 10⁻⁸ restent ceux des états historiques.

La première correction suffit pour atteindre 1,53e−19 et 1,05e−20 sur les systèmes réduits. Pour les deux dernières, les perturbations de cisaillement sont au plus 5,20e−21 de la norme analytique, puis 8,08e−31. Les identités énergétiques de la correction donnent 6,31059e−27 J et 1,88692e−27 J pour ΔuᵀAΔu. Le produit Δuᵀr₀ donne les mêmes valeurs à l’arrondi. Les tests de [conditionnement](CONDITIONING.md) rendent la référence suffisamment précise empiriquement pour départager les hypothèses. Une borne d’erreur directe certifiée reste indisponible.

## Erreur mécanique et effet de la correction

L’erreur quadratique E₀ est l’intégrale de ‖Q₀ − Q_exact‖². La correction y ajoute une interférence et le carré de sa propre amplitude.

| Terme intégré (N²) | AC80 | DAM80 |
|---|---:|---:|
| E₀ | 2,423103235720e−4 | 3,546634771793e−3 |
| 2⟨e₀, ΔQ⟩ | −1,287643e−14 | +1,363432e−14 |
| ‖ΔQ‖² | 2,040028e−22 | 2,868214e−22 |
| E_ref | 2,423103235592e−4 | 3,546634771807e−3 |
| ‖ΔQ‖/‖Q_exact‖ | 1,6061e−10 | 1,9045e−10 |
| ‖Δu‖₂/‖u₀‖₂ (ordre natif) | 2,9727e−11 | 7,5960e−12 |

La variation de l’erreur provient essentiellement du terme signé d’interférence. Son effet fait baisser l’erreur AC d’environ 4,66e−10 point de pourcentage et fait augmenter l’erreur DAM d’environ 1,27e−10 point. Les écarts éventuels au dernier chiffre dépendent de la soustraction séparée des champs binary64. La décomposition ferme à 5,82e−17 au plus sur la plaque. La comparer par zone dans `quadratic.csv` de l’archive. Les intégrales régionales conservent la partition B3c et ferment à 10⁻¹⁰.

![Erreur quadratique initiale, correction et interférence](figures/interference.png)

La reconstruction d’arêtes et une application covariante des matrices de cisaillement à Δu concordent sur 71 680 points par état à 8,97e−13 et 1,93e−13 près en relatif à ‖ΔQ‖. Sur le champ entier, B3c avait mesuré un écart de reconstruction de 1,25e−10 et 1,22e−10 relativement à ‖Q_exact‖. Le champ initial et le champ corrigé sont si proches que leur soustraction après deux reconstructions et un arrondi nodal produit un écart de 7,9 % et 6,6 % de ‖ΔQ‖ par rapport à l’application directe à Δu. Cet écart vaut environ 1,27e−11 de ‖Q_exact‖. La perturbation algébrique est mesurée par l’application directe. Les deux contrôles de reconstruction sont à distinguer du défaut de discrétisation qui domine l’observable.

![Cisaillement initial et corrigé à la même échelle](figures/cisaillement.png)

![Composantes signées de la correction](figures/delta-q.png)

La stationnarité interne normalisée reste de l’ordre de 10⁻¹⁶. Le contrôle indépendant retrouve les incréments de rotations internes à 3,15e−16 près en relatif. Les valeurs de p, r et δ restent stables. La [table des rotations par domaine](ROTATIONS.csv) et les fichiers `term_zones.csv` du paquet donnent les termes signés et leurs compensations.

![Incréments de déplacement et de rotations de coin](figures/cinematique.png)

## Persistance spatiale

Pour AC, l’erreur intérieure reste à 3,1517 % à 25 mm, 3,2427 % à 50 mm et 5,2438 % au cœur. Le premier anneau porte 96,2412 % de E. Les deux premiers et les quatre premiers en portent 97,1316 % et 97,3564 %. La largeur w90 reste dans 9,375–10,156 mm. Les quatre côtés et coins, la variance par triangle et l’écart entre les deux triangles sont disponibles dans [REGIONAL_METRICS.csv](REGIONAL_METRICS.csv). Les profils cumulatifs se superposent à l’échelle de la figure. La part quadratique intra-triangle reste à 0,7534 % et la dispersion entre triangles à 53,5318 %.

Pour DAM, le damier représente 99,9073 % de E avant et après correction. La norme de sa composante projetée, divisée par ‖Q_exact‖, reste à 0,66938. Les compensations par paires de carrés gardent environ 0,0385 % de leur énergie moyenne quadratique selon X et 0,0602 % selon Y. Les résultats dans les coins, les anneaux et le cœur datés de B3c restent les mêmes à la précision affichée.

![Contraste AC et DAM avant et après correction globale](figures/comparaison.png)

![Profils cumulatifs depuis le bord et différence des cumuls](figures/profils.png)

## Hypothèses et portée

| Hypothèse prospectivement testée | Verdict |
|---|---|
| H1 — Erreur algébrique négligeable | **CONFIRMÉE DANS LE PÉRIMÈTRE**. Rapports ρ très inférieurs à 1 %, classement et profils conservés. |
| H2 — Erreur algébrique significative | **RÉFUTÉE DANS LE PÉRIMÈTRE**. Aucun seuil d’amplitude, de variation ou de structure franchi. |
| H3 — Persistance du défaut périphérique AC | **CONFIRMÉE DANS LE PÉRIMÈTRE**. Les trois tranches de largeur et la concentration au bord persistent. |
| H4 — Persistance du motif DAM | **CONFIRMÉE DANS LE PÉRIMÈTRE**. Part, amplitude et compensations stables. |
| H5 — Dépassement de 10 % | **CONFIRMÉE DANS LE PÉRIMÈTRE** pour AC80 et DAM80. |

Les cinq états B3c ont été reproduits exactement sur les métriques contrôlées avant toute correction. L’expérience affine la réserve formulée en B3c sur le résidu libre. Elle préserve le diagnostic de parité de B3a, le contraste de triangulation de B3b et la concentration périphérique AC de B3c. L’étude concerne uniquement la résolution de ces deux systèmes stockés. Une erreur de discrétisation comprenant une éventuelle erreur mécanique d’assemblage, l’effet des appuis et les propriétés générales du MITC3 restent à distinguer. L’incertitude numérique restante et la dépendance de CI figurent dans [LIMITATIONS.md](LIMITATIONS.md).

**B3e proposé** — Sous mandat distinct, construire une solution manufacturée et contrôler ses traces de flèche et de rotations pour isoler l’influence des appuis et des termes d’orientation près du bord. Comparer les signatures à opérateur et données manufacturées fixés. Cette étude reste une proposition.
