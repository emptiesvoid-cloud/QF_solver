# L02-B5 · Crochet de Raasch sous traction de rive

**Échec de précision et de raffinement.** Le MITC4 retourne une flèche trop grande. Sur N2, UZ(A) atteint **179,705 mm** pour une estimation 3D de **127,559 mm**. L'écart augmente de 30,515 mm entre les niveaux. Les deux appels publics aboutissent avec les bilans requis et un transfert de moment équilibré. Le domaine de qualification reste celui des décisions antérieures. Conserver la route générique expérimentale et exclure ce témoin de toute proposition de précision.

Le [dossier B5, PR #199](https://github.com/emptiesvoid-cloud/QF_solver/pull/199) décrit le contrat de Raasch, les deux niveaux et leurs bilans. Les deux appels ont abouti. La flèche N2 de 179,705 mm dépasse l’estimation 3D de 127,559 mm, et le raffinement échoue au critère de 2 %. La route MITC4 reste expérimentale. Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique. Documents conservés. [Méthodes et rejeu](METHODS.md).

## Décision par observable

| Contrôle | N1 · 5×36 | N2 · 10×72 | Verdict |
|---|---:|---:|---|
| Géométrie, quadrilatères plans | 180 | 720 | VALID, emboîtement exact |
| DDL libres / totaux | 1 296 / 1 332 | 4 752 / 4 818 | MITC4, même wheel |
| API / politique | PASS / WARNING | PASS / WARNING | EXPERIMENTAL_ROUTE |
| UZ(A) signé | +5,873608 in | +7,074989 in | +149,190 et +179,705 mm |
| Écart relatif à +5,022 in | +16,9575 % | **+40,8799 %** | N1 diagnostique, **FAIL** N2 à 2 % |
| Variation absolue divisée par 5,022 in | — | **23,9224 %** | **FAIL** à 2 % |
| Résidu libre | 5,601×10⁻¹⁰ | 3,980×10⁻⁹ | PASS à 10⁻⁸ |
| Force | 4,728×10⁻¹⁰ | 8,714×10⁻¹⁰ | PASS à 10⁻⁸ |
| Moment | 2,904×10⁻¹⁰ | 5,270×10⁻¹⁰ | PASS à 10⁻⁸ |
| Identité énergétique | 1,203×10⁻¹¹ | 3,678×10⁻¹⁰ | PASS à 10⁻⁸ |
| Raccord, plus grand écart normalisé | 4,639×10⁻¹⁰ | 1,025×10⁻⁹ | PASS à 10⁻⁸ |
| Récupération nodale définie / incompatible | 12 / 210 | 22 / 781 | PASS sur présence et repères |
| Précision de Mxy et Q | NOT_VERIFIED | NOT_VERIFIED | Référence de champ manquante |
| Champs natifs distribués | NOT_VERIFIED_NATIVE_POST | NOT_VERIFIED_NATIVE_POST | Centres et faces disponibles |

![Écart de flèche suivant les degrés de liberté](refinement.png)

L'estimation de Krysl et Chen est extrapolée à partir de volumes à vingt nœuds. L'incertitude sur le point de lecture dans les différentes sources est négligeable pour cette décision sur les états QF. Le plus grand écart coin–milieu QF vaut 0,00161 mm, devant un excès de **52,146 mm** au coin N2. Le modèle Abaqus de référence C3D20R donne +5,020 in sur la ligne médiane. Les deux niveaux QF restent aussi trop souples face à cette référence. Deux niveaux donnent une tendance locale et ne permettent pas d'identifier une limite asymptotique. [Références et jeux d'entrée](REFERENCES.md)

| Mesure de bout en pouces | N1 | N2 |
|---|---:|---:|
| Coin supérieur A, figure 7 | 5,873608 | 7,074989 |
| Coin inférieur | 5,873608 | 7,074989 |
| Milieu de rive | 5,873564 | 7,074926 |
| Moyenne arithmétique nodale, convention du script Julia | 5,873586 | 7,074956 |
| Moyenne intégrée, travail divisé par la force | 5,873582 | 7,074953 |
| Écart au milieu par rapport à 5,020 in | +17,0033 % | +40,9348 % |
| S4 au milieu, déduit des ratios publiés arrondis | ≈4,955 | ≈5,010 |
| S4R au milieu, même convention | ≈4,965 | ≈5,015 |

![Crochet initial et déformé](deformed.png)

![Six composantes en ligne médiane](dofs.png)

Les profils sont extraits par interpolation dans la largeur et exprimés dans le repère global. À A sur N2, UX = −9,709 mm, UY = +24,277 mm, RX = −95,716 mrad, RY = −38,261 mrad et RZ = +0,159 mrad. Les composantes UX et UY au coin incluent la rotation de la section. [Profils](profiles.csv) · [Nœuds et réactions N1](B5-N1/nodes.csv) · [Nœuds et réactions N2](B5-N2/nodes.csv)

## Transfert de torsion

On coupe au raccord géométrique des deux arcs, au milieu de la génératrice. Le torseur transmis au premier arc par le deuxième doit reproduire la charge de bout. Dans le repère global, la force vaut (0, 0, +4,448222) N et le moment (−2,598651, −9,698298, 0) N·m. La composante de torsion est la projection sur la tangente analytique commune. La composante suivant la normale commune vaut +2,598651 N·m. Les deux côtés ferment en action et réaction. Les bilans globaux incluent les couples nodaux.

| Contribution au moment tangent, N·m | N1 | N2 |
|---|---:|---:|
| Bras de levier des forces | −8,863062 | −7,619623 |
| Couples nodaux directs | −0,835236 | −2,078675 |
| Total | **−9,698298** | **−9,698298** |

La part portée directement par les couples augmente avec le raffinement. L'équilibre du torseur total est vérifié indépendamment des composantes locales de M. Le moment Mxy au centre d'un élément ne représente à lui seul ni le moment intégré de la coupe ni sa précision. [Actions des deux côtés N1](B5-N1/metrics.json) · [Actions N2](B5-N2/metrics.json)

## Cisaillement et perçage

| Énergie en J sauf mention contraire | N1 | N2 |
|---|---:|---:|
| Travail de rive | 0,663626 | 0,799362 |
| Énergie totale | 0,331813 | 0,399681 |
| Membrane | 0,002943 | 0,002991 |
| Flexion | 0,263759 | 0,270828 |
| Cisaillement | 0,047411 | 0,056819 |
| Stabilisation de perçage | 0,017701 | 0,069043 |
| Fraction en cisaillement | 14,29 % | 14,22 % |
| Fraction en perçage | 5,33 % | 17,27 % |
| Maximum de la norme de Q au centre, N/m | 123,73 | 222,33 |
| Maximum de la valeur absolue de Mxy au centre, N | 9,139 | 9,697 |

![Champs et énergies par abscisse développée](fields.png)

Le pic de Q se situe dans la dernière bande du petit arc aux deux niveaux, près d'un bord libre de largeur. Sur les mêmes 93,10 mm en amont du raccord, l'énergie de cisaillement passe de 4,376 à 8,199 mJ. Sur les 95,59 mm en aval, elle passe de 4,280 à 4,864 mJ. À la rive chargée, les maxima de Q sur la dernière zone passent de 0,899 à 2,069 N/m. La composante locale Qy représente un cisaillement transversal dans la coque. La traction en bout suivant Z est dans le plan des facettes. Une intégrale de Qy sur la largeur ne remplace donc pas la résultante extérieure. [Zones comparables](regions.csv) · [Bandes N1](B5-N1/strips.csv) · [Bandes N2](B5-N2/strips.csv)

La hausse d'énergie de perçage de 51,34 mJ représente environ 75,65 % de la hausse d'énergie totale. Sur N2, 63,51 mJ de perçage se trouvent sur le grand arc. Ces écarts proviennent de deux états d'équilibre différents. Ils ne mesurent pas la variation de souplesse imputable à un terme de rigidité isolé. **Cisaillement parasite non quantifié.** Les pics et les changements de répartition motivent une investigation. Les deux flèches et l'équilibre ne séparent pas le cisaillement physique, l'interpolation, les changements de normale et les effets de la stabilisation.

## Champs et limites

Les deux sorties contiennent 900 centres et 3 600 contributions élémentaires aux nœuds. Les composantes sont dans les axes de chaque facette. La moyenne B2a est définie sur les deux génératrices terminales. Aux jonctions non coplanaires, les indices parents sont disponibles, les tenseurs moyens et scalaires de face sont absents. Le masque 0 en CSV exprime cette absence. Les déplacements et réactions restent disponibles. Les amplitudes des champs au centre ont été reconstituées sur les mêmes états, avec accord maximal de 1,62×10⁻¹¹ rapporté au pic de chaque composante. Ce contrôle vérifie la lecture et les conventions. Il manque un oracle indépendant pour la précision spatiale de Mxy et Q. [Centres N1](B5-N1/centers.csv) · [Centres N2](B5-N2/centers.csv)

**Expérience minimale proposée sous mandat distinct.** Réutiliser les deux états archivés, sans résolution. Sur les nœuds communs, exprimer les rotations dans un repère de section continu. Sur chaque paire de bandes N2, décomposer les déformations de perçage et de cisaillement en moyenne et fluctuation, puis calculer séparément leurs travaux sur un champ virtuel de torsion unitaire des sections. Comparer les parts alternées dans les mêmes intervalles du raccord et du grand arc, avec fermeture préalable des quatre énergies à 10⁻⁸. Une fluctuation croissante et localisée désignerait le terme et la zone à isoler dans un futur essai. Une évolution dominée par les moyennes orienterait l'analyse vers le transfert entre sections. Toute conclusion causale ou validation de champ demanderait un autre témoin. Aucune suite engagée.

Les deux niveaux utilisent des rectangles intrinsèquement plans. Les refus B4 sur éléments gauchis restent applicables à leurs propres modèles. Les limites de Q2, des campagnes MITC3 et des qualifications historiques restent indépendantes de ce dossier. [Provenance, CI et budget](METHODS.md)


**Portée des documents publics.** Consulter [`l02_b5-projection.tar.xz`](../../docs/evidence/g03_public_archives/l02_b5-projection.tar.xz). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`contract.json`](contract.json)
- [`results.csv`](results.csv)
- [`results.json`](results.json)
- [`independent.json`](independent.json)
- [`SHA256SUMS`](SHA256SUMS)
