# L02-B2a · Récupération nodale des coques planes

**Décision proposée pour 0.3.0.** Intégrer la correction de repère pour les coques planes compatibles. Les 24 états B1 ont été relus à déplacement fixé. Les trois champs nodaux sont désormais exprimés dans un repère tangent commun explicite. Les résultats des 16 176 éléments, leurs centres et leurs faces sont identiques aux exports B1. Les cas incompatibles portent un statut d’indisponibilité.

[Contrat de repère](REPERE.md) · [Critères gelés](contract.json) · [Métriques des 24 états](replay-results.json) · [Reproduction avant correction](before-baseline.json) · [Provenance et limites de reproduction](EVIDENCE.md). L’archive intégrale historique n’est pas redistribuée.

## Cause et preuve

Les nœuds de chaque élément reçoivent une copie de la récupération centrale ou barycentrique. Le regroupement historique par numéro de nœud écartait le repère du parent. Il additionnait des composantes exprimées suivant des axes différents. La correction retient ce repère et transforme chaque contribution avant la moyenne. La pondération reste arithmétique.

Au nœud 12 du patch MITC3 régulier, en microdéformations :

| Lecture | εxx | εyy | γxy |
|---|---:|---:|---:|
| Export brut B1 | 0,643902 | 0,156098 | −0,140244 |
| Moyen transformé corrigé | 1 | −0,2 | 0,5 |
| Référence analytique | 1 | −0,2 | 0,5 |

Les maxima des patchs comparent la membrane à son champ analytique et sont rapportés à `10⁻⁶`. Pour les deux plaques distordues, l’écart à l’oracle compare le champ nodal à la moyenne des contributions archivées transformées. Chaque grandeur est rapportée à la plus grande composante absolue de toutes ses contributions dans le repère XY, avant annulation.

| Témoin | Grandeur | Avant, fraction | Après, fraction |
|---|---|---:|---:|
| MITC3-P-R | Membrane analytique | 1,2804878 | 8,3645×10⁻¹⁵ |
| MITC3-P-D | Membrane analytique | 1,2032318 | 1,0588×10⁻¹⁴ |
| MITC4-P-R | Membrane analytique | 8,1527×10⁻¹⁵ | 8,1527×10⁻¹⁵ |
| MITC4-P-D | Membrane analytique | 0,2195002 | 3,5999×10⁻¹⁵ |
| MITC3-T20-D | Courbure | 1,5801173 | 2,8614×10⁻¹⁶ |
| MITC3-T20-D | Cisaillement transverse | 0,9308395 | 1,3701×10⁻¹⁶ |
| MITC4-T20-D | Courbure | 0,1095306 | 1,4229×10⁻¹⁶ |
| MITC4-T20-D | Cisaillement transverse | 0,0807592 | 1,5121×10⁻¹⁶ |

Les quatre patchs satisfont le seuil analytique de `10⁻⁸`. L’écart maximal à la transformation indépendante est de `2,9393×10⁻¹⁶` en relatif sur les 44 comparaisons d’échelle non nulle, pour une limite de `10⁻¹⁰`. Les 28 autres comparaisons ont une échelle nulle et un écart absolu nul. Les écarts absolus maximaux valent `2,118×10⁻²²` pour la membrane, `2,169×10⁻¹⁹ m⁻¹` pour la courbure et `8,272×10⁻²⁵` pour le cisaillement. L’oracle indépendant développe les tenseurs en trois dimensions par produits dyadiques depuis les contributions de B1. La récupération produit emploie la rotation tangentielle entre deux bases. Les deux calculs partagent les mêmes conventions physiques et NumPy.

Sur les 20 plaques, le champ de membrane reste nul et les courbures et cisaillements sont comparés séparément. La récupération MITC3 passe par ses rotations internes condensées. L’égalité canonique des résultats élémentaires couvre les repères, N/M/Q, les faces, les valeurs centrales et les copies locales aux nœuds. Les champs et métriques primaires B1 restent référencés par leurs empreintes. L’écart mécanique de Q à N3 demeure **74,8049 % à 2 mm** et **15,8114 % à 20 mm** pour MITC3. Les références et les réserves mécaniques du [rapport B1](https://github.com/emptiesvoid-cloud/QF_solver/blob/aa3edf541a14dc27da97c71a10d585f68bc20402/research/l02_b1/REPORT.md) restent applicables à ses états. Le FAIL L01 `49389136044` et TET4 N3 dans A3 restent inscrits dans leurs dossiers historiques.

## Vérification fonctionnelle

La même sélection de 18 tests sur la wheel B1 donne **16 échecs et 2 réussites**. Sur la wheel candidate, les 18 réussissent, ainsi que huit contrôles existants de récupération élémentaire et de sérialisation. Les transformées synthétiques ont une tolérance relative de `10⁻¹²`. Les essais couvrent les axes à 45° et 90°, un patch tourné globalement de 28° et translaté, la permutation des éléments et des nœuds, les champs de flexion et de cisaillement non nuls, les contributions alignées ou uniques et les cas indéfinis du [contrat](REPERE.md). Les déformations et contraintes de pli sont vérifiées dans leurs sorties élémentaires distinctes.

Les trois exporteurs publics ont été utilisés sur les six témoins centraux. Les lecteurs indépendants Python JSON, CSV et XML ont relu axes, champs, méthode et compte de contributions en JSON/CSV, et les scalaires par face avec leurs masques en VTU. JSON du rejeu conserve les métadonnées et les autres données de calcul archivées. Les preuves publiques contiennent une projection nodale de ces JSON et l’empreinte des fichiers complets. L’archive locale contient les six JSON, CSV et VTU complets. Le test d’export synthétique distingue une valeur zéro valide d’un champ absent. Les tenseurs et vecteurs nodaux de coque ne font pas partie de cette sortie VTU. Les champs distribués natifs aux points Q12 restent `NOT_VERIFIED_NATIVE_POST`.

La route harmonique complexe conserve son contrôle d’alignement historique. Le banc n’a lancé **aucune résolution globale**. Les seules opérations de résolution autorisées sont celles du bloc interne local dans la récupération MITC3. Les CI automatiques existantes forment une campagne séparée.

## Recommandation B2b

Prendre le toit Scordelis–Lo comme candidat et relire le [contrat 40×40 existant](../../qualification/studies/mitc4_static_030_scordelis_lo_40x40/README.md) ainsi que son calcul courbe Code_Aster archivé. Geler les deux observations verticales signées A− et A+, la version d’oracle et les points physiques avant la campagne. Les autres grandeurs (rotations, N/M/Q, équilibre et énergie) restent diagnostiques tant qu’une référence indépendante à positions et axes comparables manque.

Employer deux tailles communes prédéfinies, avec la même géométrie cylindrique paramétrique et les mêmes sommets. Documenter les tailles, les diagonales MITC3, la géométrie bilinéaire MITC4, la facettisation, les normales locales orientées et l’écart au cylindre théorique. Dériver les appuis par les composantes physiques du contrat souple aux diaphragmes et aux éventuels plans de symétrie, puis vérifier leur équivalence en base globale et locale. Reprendre le chargement du témoin et contrôler forces et moments sur les deux familles avant résolution. Le témoin MITC4 reconnu par empreinte peut bénéficier d’un statut borné propre à son identité. Une entrée équivalente remeshed garde une identité distincte.

Le mandat B2b pourra borner la comparaison à quatre appels publics. Les champs entre facettes seront comparés en des points et axes documentés. Le transport des composantes sur la surface courbe fera l’objet d’un contrat propre. Aucun calcul B2b n’a été lancé.


La [notice sur les archives de rejeu](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md) précise les limites de diffusion et de vérification des pièces natives. Les résultats décrits ici conservent leur statut historique.


**Portée des documents publics.** Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.
