# Proposition documentaire bornée · MITC4, QF Solver 0.3.0

**Pour décision Owner.** Les statuts ci-dessous expriment la vérification des preuves, avec la route générique `EXPERIMENTAL_ROUTE`. Les preuves historiques sont rattachées à leurs versions et à leurs modèles. Pour une nouvelle adoption, l’Owner statue séparément sur les preuves acceptées, l’identité du modèle, les observables autorisées, la voie d’exécution et la présentation publique.

## A · Portée démontrée par les archives

| Capacité et état | Géométrie et appuis | Matériau, cinématique, charge et grille | Référence, observables et critères | Limites et identité |
| --- | --- | --- | --- | --- |
| Membrane affine, vérification bornée | Rectangle 1×0,8 m, coplanaire, rives droites, UZ, RX et RY fixés, jauges B1 | MITC4 Q4 à facettes, isotrope homogène E=70 GPa, ν=0,30, κ=5/6, t=20 mm, traction de rive Nn, patch 4×4 régulier et distordu B1 | État affine et loi de contrainte plane. Déplacement membranaire, N L² et énergie à 10⁻⁸. Les deux patchs MITC4 passent. RZ est diagnostique | Ni flexion du patch, ni effort concentré, ni transfert à un assemblage non coplanaire. Wheel B1 et entrées par empreinte dans I1. |
| Flexion, flèche, travail et cisaillement de la plaque régulière, vérification bornée | Rectangle 1×0,8 m, plan XY, UZ sur les quatre bords, RX sur x fixe et RY sur y fixe, jauges membranaires B1, RZ libre | Même matériau, Q4 linéaire Reissner–Mindlin, N3 régulier 40×32, t ∈ {2,20,200} mm, charge cohérente issue de `qz=−sin(πx)sin(πy/0,8)` Pa | Oracle analytique B1, centre/w L² ≤1 %, travail ≤2 %, M L² ≤5 %, Q L² ≤10 %. Bilans ≤10⁻⁸. Quinze objectifs atteints sur l’ensemble N3 | Les normes distribuées utilisent une reconstruction de l’état sauvegardé. Les empreintes exactes T2/T20 lot07 disposent déjà d’une adoption. La correction spécifique au T2 et le cas T200 référence plaque restent séparés. |
| Récupération élémentaire dans le cas plan, vérification bornée | Centres et faces aux points natifs contrôlés des cas B1 | Matériau et axes parents B1, état sauvegardé | Accord natif avec la reconstruction au même point et dans les mêmes axes. Norme tensorielle et convention de signe documentées | Disponible aux centres et faces contrôlés. Les intégrales Q8/Q12 hors ligne ne constituent pas une preuve d’exposition des champs natifs distribués. |
| Récupération nodale et exports B2a, vérification bornée | Contributions coplanaires, normales cohérentes, famille, section et axes compatibles | Relecture des déplacements B1 à état fixé sur wheel B2a. Matériaux et charges des états B1 | Accord des champs transformés et de la moyenne des centres, invariance des 16 176 contributions élémentaires, six témoins d’export relus | Statut indéfini ou omission en cas d’incompatibilité. Le VTU de B2a expose les scalaires de face avec masques. Le contrat B1 de moyennes brutes est distinct. |
| Scordelis–Lo 40×40, portée historique adoptée | Toit R=25 m, L=50 m, 80°, facettes planes 40×40, diaphragmes et jauge du fichier exact | MITC4 Q4, isotrope E=432 MPa, ν=0, t=250 mm, qz=−90 Pa global non suiveur | Deux UZ signés à A−/A+, bande −302,04 à −302,00 mm, distance normalisée ≤1 %. Mesures à −302,608736 mm, distance 0,188311 % | `SIGNED_OBSERVATIONS_ONLY` de la décision historique. Le verdict du modèle reste `NOT_QUALIFIED_BY_SCOPE`. Les champs et la convergence de série restent exclus. |

Les identités et empreintes des modèles, opérandes et pièces disponibles figurent dans [I1_REVIEW.json](I1_REVIEW.json) et [EVIDENCE_MATRIX.csv](EVIDENCE_MATRIX.csv). Aucun transfert continu d’épaisseur n’est proposé. Les épaisseurs régulières sont les valeurs discrètes 2, 20 et 200 mm. La plaque de 200 mm établit seulement les observables annoncées par l’oracle MR.

## B · Portée supplémentaire proposée à partir d’E1

**Candidat à l’adoption, preuve scientifique PASS.** Plaque coplanaire 1×0,8 m, isotrope homogène E=70 GPa, ν=0,30, κ=5/6, t=20 mm, MITC4 Q4 à 40×32. Coordonnées internes obtenues par `dx=0,1hx(−1)^(i+j)` et `dy=0,1hy(−1)^i`, bords inchangés. Conditions aux limites et charge compatibles avec la ligne régulière de A. Route publique normale statique linéaire direct, options vides, backend effectif SciPy, politique engineering appliquée, wheel B1 et absence de correction T2 sur ce modèle.

| Observable | Critère prospectif | Valeur | Statut de vérification scientifique |
| --- | ---: | ---: | --- |
| Flèche centrale | ≤1 % | 0,144449 % | PASS |
| Flèche L² | ≤1 % | 0,221986 % | PASS |
| Travail | ≤2 % | 0,215223 % | PASS |
| Moments L² | ≤5 % | 2,344926 % | PASS |
| Cisaillement L² | ≤10 % | 4,172471 % | PASS |
| Bilans, contraintes, réactions, énergie et quadratures | Contrat E1 | Bilans ≤2,7070×10⁻¹⁰, quadrature normalisée ≤5,5512×10⁻¹⁶ | PASS |

Le champ d’erreur M et Q résulte des opérations de reconstruction B1 aux points d’intégration de contrôle. Les résultats d’éléments et de faces natifs sont relus séparément aux centres. La lecture B2a compatible est une opération à état fixé, pas un champ public de la wheel B1.

La fiche E1 couvre uniquement le modèle identifié par SHA-256 `06c85a645c048a431b68afcb83a38addcb404d31c1a88db86d444bb0773896f4` et empreinte chargée `5ceb2574c3c3e5d58318d07e8f9c8dd1bff37b115ae0b49e791ab578ce3c8e99`. Une autre distorsion, un autre maillage, une autre épaisseur, d’autres bords, chargements ou wheels changent la portée. Voir [PR #196](https://github.com/emptiesvoid-cloud/QF_solver/pull/196). Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.

## C · Domaines expérimentaux et exclusions

- Les familles générales de distorsion et de maillages, les épaisseurs intermédiaires, les quadrilatères gauchis, la stabilité uniforme et le spectre global n’ont pas de preuve générale dans ce dossier. Le prévol valide la géométrie E1 exacte. Il ne valide pas toutes les géométries que le produit peut lire.
- Les champs natifs distribués demeurent `NOT_VERIFIED_NATIVE_POST`. Les contributions nodales incompatibles restent indéfinies selon le contrat B2a. La récupération complexe, les constitutions stratifiées, leurs axes et leur couplage, ainsi que l’équivalence d’une plaque épaisse à un continuum 3D, sont hors portée.
- La validation industrielle en exploitation, les transferts de route et la promotion des gardes restent hors de cette fiche. Préserver les quatre refus B4, les deux échecs MITC3 en cisaillement et les résultats B3b dans leurs dossiers propres. Les CI logiciels et les bilans ne remplacent pas les seuils de précision.


**Portée des documents publics.** Consulter [`l02_q2-projection.tar.xz`](../../docs/evidence/g03_public_archives/l02_q2-projection.tar.xz). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`model.json`](model.json)
- [`FREEZE.json`](FREEZE.json)
- [`contract.json`](contract.json)
