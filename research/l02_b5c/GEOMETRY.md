# B5c · Géométrie, orientation et témoins

[Protocole](PROTOCOL.md) · [Dérivation](DERIVATION.md) · [Fichier de géométrie](GEOMETRY.json) · [Provenance](PROVENANCE.json)

## Mesure historique

Dans le [modèle B5-N1](https://github.com/emptiesvoid-cloud/QF_solver/blob/bee544960da6120c5d5ff09725b0224d2820f641/research/l02_b5/B5-N1/model.json), les 33 stations du grand arc commencent au nœud 24 et se suivent par pas de six nœuds. Leur centre XY est (30√3, −16) pouces. Le rayon est 46 pouces à 4,45×10⁻¹⁶ m près. Les 32 incréments polaires valent −150°/32 à 4,31×10⁻¹⁶ rad près. La première maille du grand arc, élément 20 de connectivité [24,30,31,25] en numérotation depuis zéro, mesure quatre pouces suivant Z. L'épaisseur vaut deux pouces. La bande reprend **une seule** de ces largeurs de maille.

| Invariant | Valeur |
|---|---:|
| Rayon R | 1,1684 m |
| Largeur B | 0,1016 m |
| Épaisseur e | 0,0508 m |
| Module E | 22 752 699,06745559 Pa |
| Coefficient de Poisson ν | 0,35 |
| Ouverture Θ | 37,5° = 5π/24 |
| Longueur développée L = RΘ | 0,7647160117613154 m |
| Coefficient de cisaillement | 5/6 |
| Facteur de stabilisation de perçage | 10⁻⁴ |

## Cylindre

Le parcours B5 historique est horaire. B5c mesure s dans le sens trigonométrique pour avoir la normale radiale **sortante** avec G = +Z. Le module du pas N1 est celui du grand arc historique. Les angles signés de B5b sont conservés indépendamment dans le contrôle de pli.

Avec q = s/R, X = (R cos q, R sin q, z), N = (cos q, sin q, 0), t = (−sin q, cos q, 0), t × G = N. À la station i, s = iL/M et z = ±B/2. Les axes locaux de la facette i sont t et N pris à q = (i+1/2)Θ/M, avec G inchangé. Les connectivités sont [2i, 2i+2, 2i+3, 2i+1]. Les nœuds de deux stations successives forment un rectangle, avec déterminant constant ℓB/4 > 0. Les deux nœuds communs sont partagés physiquement.

| Niveau | M | Nœuds | DDL imposés | Demi-angle h | Corde ℓ en mm | Aire des faces en m² |
|---|---:|---:|---:|---:|---:|---:|
| N1 | 8 | 18 | 108 | 2,343750° | 95,562845 | 0,077673481 |
| N2 | 16 | 34 | 204 | 1,171875° | 47,791418 | 0,077689730 |
| N3 | 32 | 66 | 396 | 0,5859375° | 23,896959 | 0,077693793 |

Le prévol contrôle toutes les coordonnées dans la base attendue à 10⁻¹³ m, l'orthonormalité à 10⁻¹⁴, les déterminants positifs, les connectivités et l'emboîtement exact des stations. Les points correspondants ont la même fraction longitudinale λ et la même cote z. La vitesse physique le long de la corde est ρ = ℓM/L par unité de s. Le rapport d'aire est ρ. L'application équivaut à une interpolation des positions de deux nœuds du cercle, sans projection sur une autre géométrie.

## Témoins à deux rectangles

FLAT et FOLD reprennent bit à bit les six positions de FLAT et FOLD-N1 de [B5b](https://github.com/emptiesvoid-cloud/QF_solver/blob/159908493bbc03ebc40afe1fb7a2c1caeddc839a/research/l02_b5b/GEOMETRIES.json) et leur ordre local. La direction centrale de corde est +X, la normale centrale −Y. Les angles des deux cordes sont 0° pour FLAT et +2,34375° puis −2,34375° pour FOLD. Les trois directions servant à **prescrire** les rotations suivent les angles +4,6875°, 0° et −4,6875° par rapport à la base centrale du pli. Il n'existe pas de directeur physique unique à son arête. Les calculs de variation du directeur y sont unilatéraux.

Les amplitudes nodales variables des témoins sont [0,1,0]. Entre nœuds, le comparateur physique est l'interpolation linéaire de ces rotations vectorielles sur chaque plan, avec directeur constant de ce plan. G2 est exactement PLUS de B5b, vérifié sur les 36 composantes de chaque témoin. Les autres profils sur le pli servent de contrôles, sans leur attribuer la neutralité attendue sur le cylindre. Les deux témoins sont exclus des rapports de raffinement.
