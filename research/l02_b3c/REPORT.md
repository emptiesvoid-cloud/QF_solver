# L02-B3c · Le défaut AC se resserre avec la maille

> Les fichiers de résultats cités restent dans l’arbre Git complet de la même révision et sont omis des exports allégés. La lecture d’un export allégé ne permet pas de vérifier ces données ou de rejouer les contrôles correspondants.

**Sur les déplacements obtenus**, la zone AC qui contient 80 % de l’erreur quadratique passe de **16,41–17,19 mm** à **7,81–8,59 mm** quand le pas passe de 25 à 12,5 mm. Son épaisseur reste proche de deux tiers de maille. L’amplitude diminue aussi. L’erreur L² globale de cisaillement descend de **31,1756 % à 17,5046 %**. Elle dépasse toujours la limite de 10 %. Sur DAM, elle reste à **66,9692 %** et le motif en damier explique 99,9073 % de son carré.

**Les deux états fins échouent au contrôle historique du résidu libre.** Les appels publics ont abouti avec la politique active. Les écarts d’équilibre normalisés en norme infinie valent 3,1911 × 10⁻⁸ et 2,6266 × 10⁻⁸ pour une limite de 10⁻⁸. Les mesures décrivent donc les champs archivés, sans certifier la même précision sur les solutions discrètes exactes. Aucune qualification, aucune correction de formulation.

[Contrat](contract.json) · [Protocole antérieur aux appels](PROTOCOL.md) · [Phase A](PHASE_A.md) · [Prévol](PREFLIGHT.md) · [Méthodes](METHODS.md) · [Preuves et relecture](README.md)

## 1. Deux résolutions publiques au total

Plaque sinusoïdale de Reissner–Mindlin de 1 × 0,8 m et 2 mm d’épaisseur. MITC3 sur triangles rectangles, mêmes appuis et même wheel B1. AC emploie la diagonale sud-ouest / nord-est partout. DAM alterne les deux orientations sur les carrés voisins. Le suffixe 40 indique 40 × 32 carrés, 80 indique 80 × 64. Seuls AC80 et DAM80 sont nouveaux, une tentative chacun. COL40 intervient uniquement lors de la relecture historique.

| Erreurs relatives en % | Centre | Flèche L² | Travail | Moments L² | Cisaillement L² |
|---|---:|---:|---:|---:|---:|
| Limite B1 | 1 | 1 | 2 | 5 | 10 |
| AC40 | 0,2299 | 0,3751 | 0,3615 | 2,9788 | **31,1756** |
| AC80 | 0,0570 | 0,0934 | 0,0899 | 1,4729 | **17,5046** |
| DAM40 | 0,2663 | 0,4078 | 0,3974 | 3,5311 | **74,8049** |
| DAM80 | 0,0655 | 0,1010 | 0,0984 | 1,7109 | **66,9692** |
| COL40 | 0,2744 | 0,4155 | 0,4054 | 3,4819 | **107,3915** |

Les quatre autres erreurs de précision baissent dans les deux familles. AC80 donne une flèche centrale de −30,4700 µm et un travail de 6,09199 µJ. DAM80 donne −30,4674 µm et 6,09147 µJ. La référence centrale vaut −30,4874 µm. Les décisions figurent séparément dans decisions.json (`results/decisions.json`, arbre complet), les valeurs non arrondies dans states.csv (`results/states.csv`, arbre complet).

Figure « Erreur de cisaillement intégrée sur chaque triangle natif » (`results/facets.png`, arbre complet)

## 2. Largeur et amplitude

La largeur wα contient la fraction α de **toute** l’intégrale E = ∫‖Qₕ − Q‖² en partant du périmètre. Chaque intervalle est la tranche d’intégration qui contient la fraction, sans interpolation. Les rapports utilisent les bornes les plus défavorables. Les valeurs affichées sont arrondies.

| AC | 40 × 32 en mm | 80 × 64 en mm | Rapport fin / initial | 40 × 32 en h | 80 × 64 en h |
|---|---:|---:|---:|---:|---:|
| w50 | 8,594–9,375 | 3,906–4,688 | 0,417–0,545 | 0,344–0,375 | 0,313–0,375 |
| w80 | 16,406–17,188 | 7,813–8,594 | 0,455–0,524 | 0,656–0,688 | 0,625–0,688 |
| w90 | 21,875–22,656 | 9,375–10,156 | 0,414–0,464 | 0,875–0,906 | 0,750–0,813 |

Les deux premières lignes satisfont la fenêtre H1 [0,35 ; 0,65] et excluent la fenêtre H2 [0,80 ; 1,25]. La queue w90 se contracte davantage en unités de maille. Les profils ne se superposent donc pas exactement. Le témoin DAM conserve w50 entre 112,5 et 125 mm et w80 entre 200 et 212,5 mm aux deux niveaux. Son erreur est répartie dans le domaine.

Figure « Profils cumulatifs et RMS en distance physique et rapportée à la maille » (`results/distance.png`, arbre complet)

| Part de E dans la bande en % | 1 couche | 2 couches | 4 couches | 12,5 mm | 25 mm | 50 mm | 100 mm | 200 mm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| AC40 | 92,875 | 94,150 | 95,084 | 65,227 | 92,875 | 94,150 | 95,084 | 96,801 |
| AC80 | 96,241 | 97,132 | 97,356 | 96,241 | 97,132 | 97,356 | 97,752 | 98,506 |
| DAM40 | 10,578 | 21,168 | 42,044 | 5,298 | 10,578 | 21,168 | 42,044 | 77,450 |
| DAM80 | 5,294 | 10,593 | 21,197 | 5,294 | 10,593 | 21,197 | 42,098 | 77,522 |

Les colonnes sont emboîtées. Chacune a son propre complément intérieur. Les intégrales régionales (`results/regions.csv`, arbre complet) incluent les aires, les deux normalisations, les quantiles et les maxima. Les tranches physiques (`results/distance.csv`, arbre complet) et anneaux natifs (`results/native_rings.csv`, arbre complet) sont disjoints au sein de chaque profil.

| AC, premier anneau | Aire (m²) | E (N²) | RMS (N/m) | L² local | Part de E |
|---|---:|---:|---:|---:|---:|
| 40 × 32 | 0,087500 | 7,13829e−4 | 0,090322 | 88,531 % | 92,875 % |
| 80 × 64 | 0,044375 | 2,33202e−4 | 0,072493 | 71,543 % | 96,241 % |

La part du premier anneau augmente alors que son erreur intégrée baisse de 67,33 %. Le rapport des aires vaut 0,50714 et le rapport des amplitudes vaut 0,80261. Leur combinaison donne 0,50714 × 0,80261² = 0,32669 pour E. À aire **fixe** sur 25 mm, la RMS passe de 0,090322 à 0,051864 N/m, soit −42,58 %. Sur la plaque entière, E passe de 7,68590e−4 à 2,42310e−4 N². Le maximum RMS par triangle reste localement plus élevé pour AC80 (0,15965 N/m) que pour DAM80 (0,11629 N/m).

## 3. Intérieur, côtés et coins

| Domaine physique fixe | AC40 | AC80 | DAM40 | DAM80 | Rapport AC/DAM initial → fin |
|---|---:|---:|---:|---:|---:|
| d ≥ 25 mm | 8,8465 % | 3,1517 % | 75,2007 % | 67,3179 % | 0,11764 → 0,04682 |
| d ≥ 50 mm | 8,5911 % | 3,2427 % | 75,6728 % | 67,7337 % | 0,11353 → 0,04787 |
| Cœur central fixe | 13,6434 % | 5,2438 % | 75,0564 % | 67,0305 % | 0,18178 → 0,07823 |

Les rapports des erreurs L² relatives intérieures changent d’un facteur 2,513 et 2,371. L’avantage d’AC s’accentue. La référence exacte est plus faible au centre, ce qui explique en partie l’écart entre erreur relative et amplitude. La RMS absolue du cœur AC descend de 0,010461 à 0,004021 N/m.

La comparaison utilise les mêmes 5 120 carrés physiques de 12,5 mm et intègre le carré de l’erreur **avant** regroupement. En passant d’AC40 à AC80, 5 106 carrés s’améliorent, dont les 4 560 de l’intérieur à 25 mm. Les 14 dégradations sont au pourtour. À pas fin, AC améliore 4 556 de ces 4 560 carrés intérieurs face à DAM, contre seulement 318 sur 560 dans la bande. Le gain est donc étendu et ne résulte pas d’une moyenne de vecteurs opposés. Les pertes locales subsistent. Voir changements par zone (`results/tile_changes.csv`, arbre complet).

| Part de E global en %, découpage à 25 mm | Gauche | Droite | Bas | Haut | Coins réunis | Intermédiaire | Cœur |
|---|---:|---:|---:|---:|---:|---:|---:|
| AC40 | 27,484 | 27,484 | 18,916 | 18,916 | 0,0761 | 4,277 | 2,848 |
| AC80 | 28,754 | 28,754 | 19,788 | 19,788 | 0,0465 | 1,534 | 1,334 |
| DAM40 | 3,803 | 3,803 | 1,485 | 1,485 | 0,0037 | 74,454 | 14,968 |
| DAM80 | 3,808 | 3,808 | 1,487 | 1,487 | 0,0037 | 74,512 | 14,895 |

Chaque côté exclut ses deux coins. Sur AC, la RMS des côtés verticaux passe de 0,10614 à 0,06096 N/m et celle des horizontaux de 0,07824 à 0,04493 N/m. Les maxima se situent vers le milieu des côtés. Les marches alternées du profil AC40 proviennent aussi du découpage de chaque carré de 25 mm en demi-largeurs de mesure, qui traversent des triangles de niveaux d’erreur différents.

Figure « RMS le long des quatre côtés, hors coins » (`results/sides.png`, arbre complet)

Dans les quatre coins de 25 × 25 mm, l’erreur relative AC passe de 153,97 à 67,56 %, mais leur RMS agrégée descend de 0,01530 à 0,00671 N/m. La norme analytique locale y est faible. Sud-ouest et nord-est passent chacun de 0,02072 à 0,00796 N/m, sud-est et nord-ouest de 0,00622 à 0,00518 N/m. La symétrie par paires suit la diagonale. Les coins ne dominent pas l’intégrale. Voir les profils de distance aux coins (`results/corner.csv`, arbre complet).

Figure « Détail des coins dans le repère physique de la plaque » (`results/corners.png`, arbre complet)

## 4. Mécanismes observés

Figure « Moyenne signée de la composante X de l’erreur » (`results/signed.png`, arbre complet)

Les trois premières colonnes de la décomposition ci-dessous ferment E. Les deux dernières représentent chacune une lecture différente de la même erreur. La moyenne élémentaire seule est la somme des deux premières colonnes.

| Parts de E en % | Moyenne du carré | Écart entre triangles | Variance intratriangle | Orthogonale à Q | Projection damier |
|---|---:|---:|---:|---:|---:|
| AC40 | 42,8436 | 56,0670 | 1,0894 | 81,1781 | < 10⁻⁸ |
| AC80 | 45,7148 | 53,5318 | 0,7534 | 83,8527 | < 10⁻⁸ |
| DAM40 | 99,6578 | 0,1729 | 0,1693 | 72,9184 | 99,6578 |
| DAM80 | 99,9073 | 0,0427 | 0,0500 | 72,9727 | 99,9073 |

Le contraste AC/DAM persiste. Sur AC80, la dispersion au sein des paires de triangles représente plus de la moitié de E. Dans l’intérieur à 25 mm, la moyenne de carré ne représente que 0,171 % de l’erreur intérieure, l’écart entre les deux triangles 76,23 % et la variance intratriangle 23,60 %. Dans la bande, la moyenne représente 47,06 %. Sur DAM80, chaque orientation porte la moitié de E. Regrouper les moyennes des carrés adjacents par paires conserve seulement 0,0385 % de leur énergie quadratique selon X et 0,0602 % selon Y, contre 65,30 % et 76,13 % sur AC80. Il s’agit d’un test de compensation. Toutes les normes mécaniques restent celles du champ brut.

### Rotations et différence mixte

La dérivation B3a donne deux termes dont le signe dépend explicitement de la diagonale. Le détail figure dans les [méthodes](METHODS.md) et les coefficients régionaux (`results/term_zones.csv`, arbre complet). La pente et la rotation moyenne de coin se compensent fortement dans p. Le terme r est la différence mixte des rotations aux quatre coins. La correction interne δ entre avec un poids 1/2 dans le cisaillement moyen du triangle.

| RMS sur la plaque | p | r | Rotation de coin | Rotation interne | δ |
|---|---:|---:|---:|---:|---:|
| AC40 | 4,496e−8 | 1,475e−7 | 7,657e−5 | 7,648e−5 | 6,446e−8 |
| AC80 | 1,101e−8 | 3,692e−8 | 7,665e−5 | 7,661e−5 | 1,548e−8 |
| DAM40 | 1,024e−8 | 1,581e−7 | 7,652e−5 | 7,646e−5 | 8,944e−8 |
| DAM80 | 3,561e−9 | 3,912e−8 | 7,664e−5 | 7,661e−5 | 2,145e−8 |

Les facteurs condensés le long et en travers de la diagonale passent de (0,05725, 0,09028) à (0,19544, 0,28415). Leur évolution module le passage des rotations à Q. Le conditionnement maximal du bloc interne passe de 1,036 à 1,124. La stationnarité normalisée reste inférieure à 1,18 × 10⁻¹⁶ et l’écart relatif entre rotations internes indépendantes et matricielles inférieur à 6 × 10⁻¹⁵. Aucune anomalie d’élimination mise en évidence.

Les rapports RMS bande de 25 mm / intérieur sont de 0,582 puis 0,833 pour p, 1,002 puis 1,002 pour r et 1,500 puis 1,217 pour δ. Aucun ne franchit la signature forte préétablie. La compensation des termes varie néanmoins. Dans la bande AC, le produit signé du terme orienté de r avec l’erreur moyenne, rapporté à E de la bande, vaut +0,946 puis +0,920. Celui du terme isotrope de p vaut −0,561 puis −0,481. À l’intérieur, la somme des cinq produits signés tombe de 0,0352 à 0,00171. Ces produits incluent des compensations et peuvent être négatifs. Isoler l’un d’eux ne permet pas de lui attribuer cette fraction du défaut.

Les côtés verticaux bloquent UZ et RX, les horizontaux UZ et RY. Les coins bloquent les trois et les jauges en plan sont conservées. Direction, portée, phase de la charge et conditions cinématiques varient ensemble dans une comparaison de côtés. La dépendance causale aux appuis reste indéterminée.

## 5. Équilibre et limites de l’expérience

La politique du profil engineering signale une maturité expérimentale, sans erreur bloquante. Les deux résolutions utilisent la voie directe SciPy, sans repli. La garde native reste à 10⁻⁷. Le contrôle mécanique B1 est distinct.

| Contrôles normalisés | AC40 | AC80 | DAM40 | DAM80 |
|---|---:|---:|---:|---:|
| Résidu natif L² | 3,356e−10 | 5,171e−9 | 2,610e−10 | 5,358e−9 |
| Résidu libre B1, limite 10⁻⁸ | 1,042e−9 | **3,191e−8** | 9,561e−10 | **2,627e−8** |
| Bord libre, sommation dyadique | 1,971e−12 | 5,438e−12 | 4,317e−13 | 2,882e−12 |
| Intérieur libre, sommation dyadique | 1,001e−9 | **3,173e−8** | 9,427e−10 | **2,572e−8** |
| Forces | 1,486e−10 | 8,310e−11 | 4,990e−11 | 2,912e−10 |
| Moments | 9,108e−11 | 6,116e−11 | 9,565e−12 | 2,340e−10 |
| Travail et forme quadratique | 6,689e−13 | 2,609e−11 | 4,550e−12 | 2,210e−11 |
| Énergie reconstruite / opérateur, écart | 1,827e−10 | 8,103e−11 | 2,741e−11 | 2,426e−10 |

Les maxima libres fins portent sur UZ à (0,7125, 0,4375) m pour AC et (0,6125, 0,5250) m pour DAM. Les valeurs absolues valent 4,9844e−12 et 5,4699e−12 N. Les échelles nodales B1 diminuent à 1,5620e−4 et 2,0825e−4 N. Le dépassement tient à la fois à des numérateurs plus élevés et à un dénominateur environ quatre fois plus petit. Les actions recomposées par élément donnent encore 3,2172e−8 et 2,6175e−8. L’arrondi de la dernière multiplication CSR ne suffit donc pas à expliquer les échecs. Les maxima du résidu et du champ d’erreur AC ne coïncident pas. L’effet éventuel du résidu sur Q reste sans borne démontrée.

Les 583 valeurs prescrites sont nulles, les réactions libres sont nulles et les réactions bloquées reproduisent Ku−f. Les résultantes verticales sont +0,324227787682 N (AC) et +0,324227787561 N (DAM). Les moments d’appui en O valent respectivement (+0,129691115082, −0,162113893828, 0) et (+0,129691115025, −0,162113893752, 0) N·m. La [phase A](PHASE_A.md) distingue les actions croisées hors équilibre et vérifie l’identité en ΔK et Δf sans imputation causale.

| Énergie | AC40 | AC80 | DAM40 | DAM80 |
|---|---:|---:|---:|---:|
| Flexion en µJ | 3,03762 | 3,04590 | 3,03648 | 3,04561 |
| Cisaillement en pJ | 96,908 | 90,846 | 137,211 | 127,581 |
| Membrane et stabilisation en J, chacune | 0 | 0 | 0 | 0 |
| Erreur relative d’énergie totale | 0,3615 % | 0,0899 % | 0,3974 % | 0,0984 % |
| Erreur relative de sous-énergie de cisaillement | 9,976 % | 3,096 % | 55,713 % | 44,785 % |

La petite sous-énergie est calculée par les lignes de cisaillement. L’évaluation par la matrice de cisaillement déjà projetée s’en écarte de 7,92e−6 pour AC80 et 2,25e−6 pour DAM80 en relatif. Ce diagnostic d’annulation numérique est distinct de l’identité d’énergie totale. Sur les 71 680 points de rigidité de chaque état fin, l’écart L² entre opérateurs de rigidité et d’arêtes, normalisé par la norme exacte, reste sous 1,26e−10. Au centre des triangles, la récupération native coïncide avec la rigidité au même point. Une intégration limitée aux centres donnerait 17,4377 % et 66,9472 %. Les différences d’échantillonnage ne rendent pas compte de l’erreur constatée.

## 6. Verdict par hypothèse

Les statuts ci-dessous s’appliquent aux signatures prévues sur les champs retournés. Le contrôle de résidu B1 interdit de conclure à deux cellules mécaniquement réussies.

| Hypothèse | Statut | Ce que les mesures permettent d’affirmer |
|---|---|---|
| H1 · largeur liée à h | **CONFIRMÉE DANS LE PÉRIMÈTRE** | Les deux rapports prescrits et la majorité dans le premier anneau concordent. |
| H2 · largeur physique persistante | **RÉFUTÉE DANS LE PÉRIMÈTRE** | Les deux intervalles de rapports excluent la fenêtre de persistance pour la part dominante. Une composante intérieure subsiste. |
| H3 · proximité des appuis et rotations | **NON TRANCHÉE** | Contrastes locaux et compensations mesurables. Le facteur deux prévu manque pour p, r et δ. Les appuis n’ont pas été variés. |
| H4 · sensibilité du gain intérieur | **PARTIELLEMENT ÉTAYÉE** | Forte évolution de l’amplitude du gain selon les deux critères. Le classement reste favorable à AC. Aucune perte de robustesse observée sur ces deux niveaux. |
| H5 · structures distinctes | **CONFIRMÉE DANS LE PÉRIMÈTRE** | Le damier persiste sur DAM, tandis que le premier anneau domine AC. |

En résumé, la largeur dominante AC suit le raffinement et l’amplitude baisse sur les côtés, aux coins et à l’intérieur. Le cisaillement global reste hors limite. La condensation participe à la transmission des termes d’orientation sans défaut de stationnarité détecté. La différence de champ récupéré et de champ de rigidité ne fournit pas d’explication dominante. Deux niveaux, un chargement, une épaisseur et un seul jeu d’appuis ne démontrent ni loi asymptotique ni mécanisme causal unique.

### B3d proposé, sans lancement

Priorité à l’incertitude d’équilibre. Sous mandat distinct, comparer sur **les mêmes matrices et charges archivées** les deux déplacements fins à une référence algébrique creuse indépendante de précision contrôlée. Préenregistrer une cible de résidu et suivre l’effet de Δu sur Q brut, w50, w80, les quatre côtés, p, r et δ. Cela isolerait l’effet de la résolution à opérateur fixé. Si les contrastes persistent, une étude séparée avec solution manufacturée et traces cinématiques contrôlées serait nécessaire pour isoler la dépendance aux appuis. Aucun calcul B3d engagé. Les preuves actuelles ne justifient pas de modifier MITC3.
