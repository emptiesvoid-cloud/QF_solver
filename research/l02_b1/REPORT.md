# L02-B1 · Plaques planes MITC3 et MITC4

**Décision de développement pour 0.3.0.** Sur le rectangle sinusoïdal étudié, retenir MITC4 comme premier choix pour calculer conjointement flèche, moments et cisaillement. L’erreur sur le cisaillement de MITC3 à N3 atteint **74,80 % à 2 mm** et **15,81 % à 20 mm**, pour une limite de 10 %. Les quatre autres objectifs N3 sont atteints dans ces deux cas. À 200 mm, les deux familles atteignent les cinq objectifs du modèle de Reissner–Mindlin. Aucune qualification supplémentaire n’est proposée.

**Réserve d’exploitation commune.** Une déformation nodale obtenue en moyennant des composantes dans plusieurs repères locaux ne se lit pas comme un tenseur XY. Le patch régulier MITC3 en donne un contre-exemple directement dans l’export JSON. Pour cette étude, utiliser les résultats élémentaires avec leurs axes et la reconstruction en repère commun.

[Tableaux des 24 cellules](summary/TABLES.md) · [Données CSV](summary/cells.csv) · [Agrégat JSON](summary/results.json) · [Résidus dyadiques et nœud témoin](READBACK.md) · [Méthode](METHODS.md) · [Provenance historique](EVIDENCE.md)

## Ce que les calculs ont établi

| Contrôle | Constat |
|---|---|
| Budget public | 24 réservations, 24 appels, 24 états `PASS`, aucun refus, aucune interruption, aucun cas manquant, aucune relance |
| Décision du profil `engineering` | 22 `WARNING` sur `EXPERIMENTAL_ROUTE`. Les deux `PASS` de politique correspondent aux modèles MITC4 lot07 exacts de 2 et 20 mm à N3 |
| Contrôles élémentaires | 72 géométries échantillonnées par cas et par parité, doublons géométriques possibles. Six modes nuls dans chacun des 120 spectres stabilisés |
| Charges, appuis et mécanique | 24/24 pour les charges, les appuis, le résidu libre, les résultantes, les moments et le travail. Les 24 actions CSR ont également été relues en arithmétique dyadique |
| Patchs | 12/12 objectifs sur le déplacement, N et l’énergie. Réserve séparée sur la lecture des valeurs nodales |
| Précision des plaques régulières à N3 | 28/30 objectifs, dont 15/15 pour MITC4 et 13/15 pour MITC3. Les deux échecs concernent Q |
| Intégration de contrôle | Sur les 20 plaques, les écarts Q8/Q12 directs sont sous `10⁻⁴`. Sur les quatre patchs, les rapports bruts de certaines intégrales quasi nulles dépassent cette limite. Les comparaisons rapportées aux échelles physiques gelées satisfont le critère dans les 24 cas |
| Distorsion | Deux mesures à 20 mm et N2. Aucun verdict N3 ne leur est appliqué |

Le calcul utilise exclusivement la wheel issue de `9221c810d1b25f668c22eb4ef34606a7672dfaad`. Le [contrat](contract.json) et le [manifeste](manifest.json) identifient chaque nœud pytest, l’entrée, les variables internes, la route et les diagnostics attendus. Les marqueurs d’appel, les reçus et les JUnit distinguent l’état du logiciel de la précision scientifique.

## Plaques régulières

Erreurs relatives à N3 en pourcentage. Le travail est `fᵀu`. Les normes L² de w, M et Q proviennent de l’intégration Q12 des champs reconstruits depuis les déplacements natifs. Les rotations sont diagnostiques.

| Famille | t (mm) | Centre ≤ 1 | w ≤ 1 | Travail ≤ 2 | M ≤ 5 | Q ≤ 10 | Rotations | Objectifs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MITC3 | 2 | 0,2663 | 0,4078 | 0,3974 | 3,531 | **74,805** | 0,2783 | 4/5 |
| MITC3 | 20 | 0,2327 | 0,3754 | 0,3641 | 2,952 | **15,811** | 0,2490 | 4/5 |
| MITC3 | 200 | 0,1739 | 0,3278 | 0,3151 | 2,910 | 4,152 | 0,2426 | 5/5 |
| MITC4 | 2 | 0,05505 | 0,1914 | 0,1866 | 2,116 | 2,627 | 0,1259 | 5/5 |
| MITC4 | 20 | 0,05472 | 0,1911 | 0,1863 | 2,116 | 2,627 | 0,1259 | 5/5 |
| MITC4 | 200 | 0,02865 | 0,1658 | 0,1603 | 2,116 | 2,627 | 0,1256 | 5/5 |

![Erreurs en fonction du nombre de DDL libres](summary/errors-free.png)

[Graphique avec les DDL totaux](summary/errors-total.png) · [Les deux ordres par grandeur](summary/orders.csv)

### Pourquoi le déplacement seul ne tranche pas

Les pentes de w sont voisines de deux pour les six séries. Pour MITC4, celles des moments et du cisaillement sont voisines de un. Sur les rectangles réguliers, plusieurs courbes MITC4 se superposent presque. Les deux transitions sont calculées par `log₂(e_coarse/e_fine)` sur le pas divisé par deux, indépendamment de l’abscisse en DDL des figures.

| Famille | t (mm) | Q N1 (%) | Q N2 (%) | Q N3 (%) | p₁₂ | p₂₃ |
|---|---:|---:|---:|---:|---:|---:|
| MITC3 | 2 | 77,92 | 76,97 | 74,80 | 0,0176 | 0,0412 |
| MITC3 | 20 | 62,03 | 39,02 | 15,81 | 0,6688 | 1,303 |
| MITC3 | 200 | 16,57 | 8,303 | 4,152 | 0,9974 | 0,9996 |
| MITC4 | 2 | 10,51 | 5,254 | 2,627 | 0,9996 | 0,9999 |
| MITC4 | 20 | 10,51 | 5,254 | 2,627 | 0,9996 | 0,9999 |
| MITC4 | 200 | 10,50 | 5,254 | 2,627 | 0,9995 | 0,9999 |

À 2 mm, le cisaillement exact ne contribue qu’à 0,0028903 % de l’énergie. MITC3 donne 0,004519 % à N3. Son erreur relative sur Us **augmente** de 56,82 à 58,28 % entre N1 et N2, puis revient à 55,71 % à N3. L’erreur sur le travail descend pourtant sous 0,4 %. Une bonne fermeture énergétique peut donc coexister avec un champ Q très imprécis. La décroissance presque nulle de l’erreur de Q à 2 mm et l’évolution des pentes à 20 mm ne permettent pas d’affirmer un régime asymptotique général ou de diagnostiquer à elles seules la cause du défaut.

Les parts analytiques de cisaillement à 20 et 200 mm sont 0,2882054 % et 22,4228 %. À 200 mm, `|w_c| = 3,92982519 × 10⁻¹¹ m` et `U = 3,92982519 × 10⁻¹² J`. Les calculs gardent ces échelles. Avec `t/b = 0,25`, l’essai vérifie les équations de plaque choisies. La fidélité à un solide tridimensionnel reste hors périmètre.

![Parts énergétiques et sensibilité à la distorsion](summary/sensitivity.png)

### Effet de la distorsion à taille identique

À N2 et 20 mm, le rapport distordu/régulier des erreurs vaut 1,401 pour la flèche centrale MITC3 et 2,604 pour MITC4. Pour Q, le rapport vaut 1,103 et 1,986 respectivement. MITC4 conserve la plus petite erreur absolue de Q face à l’oracle en dépit d’une dégradation relative plus forte. L’erreur relative de Q atteint 10,43 % pour MITC4 et 43,04 % pour MITC3. Une seule distorsion déterministe a été essayée. Les [ratios complets](summary/distortion.csv), les [normes absolues](summary/cells.csv) et les positions physiques du centre dans les métriques sont conservés.

## Récupération et export

Le patch porte sur `N = (1446,153846, 153,846154, 269,230769) N/m` dans les axes XY, `RZ = −2,5 × 10⁻⁷ rad` et `U = 6,2 × 10⁻⁴ J`. Sur les quatre patchs, les maxima relatifs valent `7,563 × 10⁻¹⁵` pour le déplacement, `5,234 × 10⁻¹⁵` pour N et `2,099 × 10⁻¹⁵` pour l’énergie. L’erreur maximale de rotation de perçage vaut `7,984 × 10⁻¹⁴`. UZ, RX et RY sont bloqués sur ces essais de membrane.

**Un exemple reproductible.** Au nœud intérieur 12 du patch régulier MITC3, la déformation exportée vaut `(0,643902 | 0,156098 | −0,140244)` en microdéformations. Chaque facette produit sa déformation centrale locale. La fonction [de récupération](../../src/solveur/post/shell_results.py) la copie aux nœuds, puis [le post-traitement natif](../../src/solveur/post/stress.py) regroupe les contributions. La moyenne arithmétique brute reproduit exactement l’export. En transformant chaque tenseur en XY avant moyenne, les mêmes données natives donnent `(1 | −0,2 | 0,5)`, comme l’oracle. Le demi-cisaillement est utilisé pendant la transformation.

| Patch | Erreur maximale si l’export est lu comme XY | Rotation de chaque contribution avant moyenne |
|---|---:|---:|
| MITC3 régulier | 128,05 % | 8,36 × 10⁻¹⁵ |
| MITC3 distordu | 120,32 % | 1,06 × 10⁻¹⁴ |
| MITC4 régulier | 8,15 × 10⁻¹⁵ en relatif | 8,15 × 10⁻¹⁵ |
| MITC4 distordu | 21,95 % | 3,60 × 10⁻¹⁵ |

Les écarts sont normalisés par le maximum absolu exact des composantes. La dernière colonne est une fraction. [La relecture S1](READBACK.md) s’appuie directement sur les contributions des quatre `native.json`. L’écart concerne l’interprétation du champ nodal dans un repère commun. Il ne remet pas en cause le patch en déplacement ni les résultantes élémentaires.

**Même point, mêmes axes.** Les points natifs sont le barycentre MITC3 et le centre paramétrique MITC4. L’écart relatif maximal avec la reconstruction indépendante, pondéré par les aires sur les champs de norme non nulle, est de `5,30 × 10⁻¹⁶` pour N, `1,22 × 10⁻¹⁵` pour M et `5,33 × 10⁻¹¹` pour Q. La comparaison des contraintes haut/bas `N/t ± 6M/t²` donne au plus `1,18 × 10⁻¹⁵`. Les [tableaux](summary/TABLES.md) distinguent cette concordance de l’erreur face à l’oracle. Par exemple, Q de MITC4 à 2 mm et N3 présente une erreur de 0,07167 % aux centres contre 2,627 % en intégrale L². La valeur de centre seule sous-estime ici l’erreur distribuée.

**Limites.** `NOT_VERIFIED_NATIVE_POST` pour les champs natifs distribués aux points Q12 absents de l’export, les autres formats dont VTU et une récupération nodale tensorielle générale. La cohérence du JSON, les faces aux points natifs et la contre-épreuve de moyenne de membrane ont été étudiées. Les courbures et cisaillements nuls des patchs ne testent pas leur transformation générale.

## Disposition et suite B2 proposée

Clore B1 avec les deux échecs de cisaillement MITC3, les réserves de quadrature et de repère nodal. Conserver MITC3 comme option de recherche pour la membrane, les moments et le déplacement sur les géométries testées, en signalant les limites sur Q. Pour MITC4, conserver la réserve de distorsion et le caractère particulier du témoin mince corrigé.

B2 peut d’abord traiter le repère nodal sans résolution globale. Réutiliser les quatre patchs et les deux plaques distordues archivés, comparer une moyenne en repère commun à la moyenne publiée, distinguer les scalaires des tenseurs et formuler un contrat explicite de repère pour les sorties. Ensuite seulement, sous mandat distinct, proposer au plus quatre calculs de coques courbes sur un témoin documenté, deux familles et deux tailles, avec oracle, conventions de rotations et budget fixés avant exécution. Aucun calcul B2 n’a été lancé.

Les douze états A3/A3-bis du cube restent inchangés. TET4 N3 conserve son échec `e_s = 0,061536068627070124 > 0,05`. Les limites des contraintes reconstruites, l’absence du journal de build A3 et le [FAIL L01 historique](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49389136044) demeurent. Aucun rejeu A3, calcul J7, changement produit, fusion ou publication de release.


**Portée des documents publics.** Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.
