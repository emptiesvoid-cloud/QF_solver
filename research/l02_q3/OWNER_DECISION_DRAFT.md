# Projet de décision de Quentin Farinazzo pour QF Solver 0.3.0

**État proposé — à approuver par l’Owner.** La clôture documentaire proposée est `SHELL_RESEARCH_CLOSED_FOR_030`. Elle décrit l’état des preuves au terme du programme L02.

## Décision soumise à approbation

Adopter la fiche documentaire suivante pour MITC4 en statique linéaire isotrope, aux seules observables et configurations désignées. La maturité générique inscrite par le produit est `EXPERIMENTAL_ROUTE`. Une nouvelle reconnaissance par empreinte dans le produit relève d’une décision distincte sur le modèle, la route, les observables et la version de transfert.

| Domaine | Fiche à approuver | Critères et pièces |
|---|---|---|
| Membrane affine coplanaire | Deux patchs B1 4×4 Q4 sur 1 × 0,8 m, régulier et distordu, t=20 mm, E=70 GPa, ν=0,30, cisaillement corrigé par 5/6. Tractions de rive Nn, UZ/RX/RY fixés et jauges B1. | Déplacement membranaire, résultantes N en axes communs et énergie à 10⁻⁸. Les deux patchs passent. RZ reste diagnostique. |
| Plaques régulières | Rectangle XY 1 × 0,8 m, 40×32 Q4, E=70 GPa, ν=0,30, κ=5/6, t = 2 ou 20 ou 200 mm. Charge cohérente de densité qz = −sin(πx) sin(πy/0,8) Pa. UZ sur les quatre bords, RX sur x fixe et RY sur y fixe, jauges membranaires B1, RZ libre. | Reissner–Mindlin, quinze résultats au seuil. Flèche centrale et relative L² ≤1 %, travail ≤2 %, M L² ≤5 % et Q L² ≤10 %. Bilans ≤10⁻⁸. Les normes M/Q distribuées utilisent la reconstruction de l’état sauvegardé. |
| E1, seule distorsion de plaque proposée | Même plaque à 20 mm et 40×32 Q4 coplanaires, nœuds intérieurs perturbés par dx = 0,1hx(−1)^(i+j) et dy = 0,1hy(−1)^i. Bords, appuis et charge B1. Wheel B1 historique, statique linéaire direct, options vides, SciPy, politique engineering. | Modèle exact Q2. Erreurs centre, w L², travail, M L² et Q L² de 0,144449 %, 0,221986 %, 0,215223 %, 2,344926 % et 4,172471 %. Bilans ≤2,7070×10⁻¹⁰. API PASS avec WARNING. |
| Récupération nodale B2a | Contributions compatibles en famille, normale, plan tangent, section et axes selon le contrat. Transformation dans le repère tangent commun avant moyenne arithmétique. Statut indéfini ou omission pour contributions incompatibles. | Validation fonctionnelle à déplacement fixé. Tolérances 10⁻⁸ au patch et 10⁻¹⁰ à l’oracle de moyenne, 16 176 résultats élémentaires préservées sur l’ensemble des deux familles. Repères, comptes, méthode et masques dans les sorties documentées. |

Le modèle E1 a un SHA-256 JSON `06c85a645c048a431b68afcb83a38addcb404d31c1a88db86d444bb0773896f4` et une empreinte chargée `5ceb2574c3c3e5d58318d07e8f9c8dd1bff37b115ae0b49e791ab578ce3c8e99`. Les identités des cinq témoins B1 et de la wheel sont indexées dans la matrice JSON et la provenance. [Matrice et empreintes](QUALIFICATION_MATRIX.json) · [Q2](https://github.com/emptiesvoid-cloud/QF_solver/blob/286526958edfe000cb1ce1ee0954b845c069ebe8/research/l02_q2/DOCUMENTARY_QUALIFICATION_PROPOSAL.md) · [B2a](https://github.com/emptiesvoid-cloud/QF_solver/blob/a07bbdba93d70a5eb1c6ca6f3752d13eef785eb9/research/l02_b2a/REPERE.md)

## Décisions historiques

- Les empreintes Lot07 T2 et T20 sont déjà adoptées. La correction automatique du résidu du témoin exact T2 a été appliquée une fois historiquement, avec un résidu exact relu de 4,36634×10⁻¹⁰ après correction. Cette condition d’exécution appartient au témoin.
- Le toit Scordelis–Lo `MITC4-SCORD-SOFT-030-A-40x40` est déjà `QUALIFIED_BOUNDED / SIGNED_OBSERVATIONS_ONLY` pour A− et A+, UZ global signé aux nœuds 820 et 860. L’empreinte chargée est `760cd5acd7945da23d111439d77336c04b6fad7c71dcd1064192cf65c3c4facc`. Le verdict du modèle demeure `NOT_QUALIFIED_BY_SCOPE`. La série conserve `FAIL_SERIES`. Un autre JSON, y compris à 40×40, relève d’une autre identité.
- Les autres décisions par empreinte, y compris MITC3 membrane et WP04 ainsi que les témoins dynamiques nommés, relèvent de leurs manifestes propres. [Index des décisions](QUALIFICATION_MATRIX.json)

## Portée exclue

Épaisseurs intermédiaires, autres appuis ou chargements, maillages non identiques aux témoins, distorsions autres que les cas cités, quadrilatères gauchis, autres géométries courbes et rayons, torsion structurelle générale, stratifiés, non-linéarités et dynamique. Les points de quadrature reconstruits ne sont pas assimilables à des champs natifs distribués. Leur statut reste `NOT_VERIFIED_NATIVE_POST`. La plaque de 200 mm se réfère à Reissner–Mindlin. Une précision face au continuum tridimensionnel reste à établir.

Les éléments MITC3 conservent leurs décisions historiques, les succès bornés de membrane, déplacement et moments ainsi que les limitations de cisaillement. Le candidat mécanique #200 relève d’un dossier de recherche avec ses deux échecs de précision. La capacité documentaire de MITC4 sur les plaques planes ne présume aucune précision de ce candidat en géométrie gauche ou de la formulation historique sur Raasch.

## Choix de l’Owner

| Décision possible | Portée publique |
|---|---|
| Approuver le présent texte | Publier la fiche et les limites dans la documentation de release. Les qualifications officielles sont celles du registre au moment de la publication. |
| Reporter la fiche | Publier les mêmes résultats comme preuves de développement et les restrictions comme avis d’usage. |
| Instruire plus tard une reconnaissance par empreinte | Décision individuelle précisant le fichier, le chargement, l’analyse, la wheel ou le transfert vérifié, les observables et les garde-fous. |

**Visa de Quentin Farinazzo — décision en attente.** [Rapport](SHELL_FINAL_REPORT.md) · [Texte de release](RELEASE_SHELL_LIMITATIONS.md)
