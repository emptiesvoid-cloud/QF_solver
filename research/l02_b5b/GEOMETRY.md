# D'où viennent les deux angles et les dimensions

[Rapport](REPORT.md) · [Géométries exactes](GEOMETRIES.json) · [Provenance](PROVENANCE.json) · [Contrôles des bases](FRAMES.csv)

## Extraction sur les modèles B5

Les modèles [B5-N1](https://github.com/emptiesvoid-cloud/QF_solver/blob/bee544960da6120c5d5ff09725b0224d2820f641/research/l02_b5/B5-N1/model.json) et [B5-N2](https://github.com/emptiesvoid-cloud/QF_solver/blob/bee544960da6120c5d5ff09725b0224d2820f641/research/l02_b5/B5-N2/model.json) sont lus à leur commit scientifique. Les numéros commencent à zéro. Le grand arc, de rayon 46 pouces, est centré en (30√3, −16) pouces dans XY. Le parcours des nœuds par génératrice est orienté du raccord vers la rive libre.

La différence déroulée des angles polaires de deux génératrices consécutives vaut −150°/32 sur N1 et −150°/64 sur N2. On vérifie séparément les directions de toutes les cordes adjacentes et les demi-angles de STRIP_TRANSFER.csv de B5a. Le défaut maximal des angles entre cordes reste sous 1,23×10⁻¹⁴ rad. La géométrie se construit avec les fractions exactes, sans ajustement à un résultat mécanique.

| Donnée | N1 historique | N2 historique |
|---|---:|---:|
| Première face du grand arc | 20 | 80 |
| Nœuds de cette face | 24, 30, 31, 25 | 88, 99, 100, 89 |
| Corde en mm | 95,5628451672 | 47,7914184881 |
| Largeur de la face en mm | 101,6 | 50,8 |
| Demi-angle signé en rad | −5π/384 | −5π/768 |

Le microbenchmark reprend **les deux dimensions de l'élément 20 N1** pour ses trois géométries. B désigne ici la largeur d'un seul rectangle, soit 4 pouces. La génératrice complète de B5 mesurait 20 pouces. Le suffixe N2 de B5b identifie seulement la provenance de l'angle. Cette géométrie ne reprend ni la longueur ni la largeur de la maille N2 du crochet.

![Profils et numérotation](figures/01-geometry.png)

## Construction à six nœuds

La base centrale est t = +X, G = +Z et n = −Y. Le centre de la génératrice commune est l'origine. Une rotation de direction δ dans XY donne la tangente (cos δ, sin δ, 0), puis la normale (sin δ, −cos δ, 0). L'orientation des deux connectivités suit la corde puis la largeur et conserve la base directe.

| Nœuds | Centre de génératrice | Positions axiales z |
|---|---|---|
| 0, 1 | −ℓ t₋ | −B/2, +B/2 |
| 2, 3 | (0,0,0) | −B/2, +B/2 |
| 4, 5 | +ℓ t₊ | −B/2, +B/2 |

Le rectangle entrant utilise [0,2,3,1] et le sortant [2,4,5,3]. Les nœuds 2 et 3 sont physiquement les mêmes pour les deux faces. Il n'y a ni duplication, ni liaison artificielle, ni projection des sommets. La coïncidence s'applique à leurs trois translations et à leurs trois rotations globales. La corde de la face entrante a pour angle δ₋ = −h et celle de la face sortante δ₊ = h.

| Cas | h | δ₋ | δ₊ | Variation orientée | Angle entre normales |
|---|---:|---:|---:|---:|---:|
| FLAT | 0° | 0° | 0° | 0° | 0° |
| FOLD-N1 | −2,34375° | +2,34375° | −2,34375° | −4,6875° | 4,6875° |
| FOLD-N2 | −1,171875° | +1,171875° | −1,171875° | −2,34375° | 2,34375° |

L'angle entre normales est le dièdre de déviation par rapport au plan. L'angle intérieur égal à 180° moins cette déviation n'est pas utilisé. Une lecture avec h pris positif exigerait un changement de convention d'orientation pour préserver les signes.

![Trièdres physiques](figures/02-frames.png)

## Contrôles de recevabilité

Chaque face est engendrée par une corde de longueur ℓ et une translation B G. Son application Q4 est affine. Le quatrième sommet ferme le parallélogramme, la corde est orthogonale à G et le déterminant signé est constant. L'aire par rectangle est 0,009709185068986319 m² et le déterminant dans le carré naturel vaut 0,00242729626724658 m², positif dans tout le domaine. Les 13 points vérifiés par face incluent les quatre coins, les attaches, le centre et la règle 2 × 2. Écart maximal au plan de 3,59×10⁻¹⁹ m. Les bases historiques par diagonales et la reconstruction par côtés concordent.

Le matériau des modèles B5 est isotrope, avec E = 3 300 psi soit 22 752 699,0675 Pa, ν = 0,35 et e = 50,8 mm. La densité d'entrée vaut 1, sans rôle inertiel dans ces formes statiques. Le coefficient de correction du cisaillement vaut 5/6 et le coefficient de perçage vaut 10⁻⁴ E e. Les deux rectangles sont intrinsèquement plans dans tous les cas. La brisure de normale est interélémentaire.
