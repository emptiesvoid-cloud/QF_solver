# L02-Q2 — Qualification documentaire MITC4 et distorsion plane N3

**Verdict A · PASS pour une proposition documentaire bornée.** La relecture des archives suffit pour proposer la membrane affine coplanaire et les observables des plaques isotropes régulières étudiées. Les décisions officielles existantes conservent leurs empreintes et leurs portées. Les épaisseurs 2, 20 et 200 mm sont trois témoins, avec une référence Reissner–Mindlin à 200 mm.

**Verdict B · PASS pour le modèle E1 exact.** Une seule invocation publique et une seule résolution globale ont été effectuées. Le modèle MITC4 40×32, 20 mm, coplanaire et distordu selon B1 passe les cinq critères de précision et les bilans. L’API a retourné `PASS` sur `EXPERIMENTAL_ROUTE` avec politique `WARNING`. La proposition E1 porte sur les observables et le modèle scellé, y compris le chargement, l’appui, la famille de distorsion utilisée à ce niveau et la route direct/SciPy. Le statut générique reste expérimental.

Le [dossier Q2, PR #196](https://github.com/emptiesvoid-cloud/QF_solver/pull/196) présente la proposition documentaire, la portée E1 et les comparaisons bornées. Le modèle MITC4 40×32, 20 mm, coplanaire et distordu a satisfait les critères étudiés avec un statut de route expérimentale. Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique. Documents conservés. [Proposition](DOCUMENTARY_QUALIFICATION_PROPOSAL.md) · [Méthodes et rejeu](METHODS.md).

## Précision E1 et comparateurs

Les trois premières colonnes sont des erreurs relatives face à l’oracle analytique B1. Les variations sont `(erreur E1 / erreur historique) − 1`. Une variation positive face au maillage régulier indique une sensibilité à la distorsion. Le verdict E1 est issu de la comparaison directe à sa limite prospective.

| Observable | N2 distordu | N3 régulier | N3 distordu E1 | Limite E1 | Variation vs N2 distordu | Variation vs N3 régulier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Flèche centrale | 0,571402 % | 0,054718 % | **0,144449 %** | 1 % | −74,72 % | +163,99 % |
| Flèche L² | 0,878212 % | 0,191103 % | **0,221986 %** | 1 % | −74,72 % | +16,16 % |
| Travail | 0,852333 % | 0,186292 % | **0,215223 %** | 2 % | −74,75 % | +15,53 % |
| Moments L² | 4,677553 % | 2,116073 % | **2,344926 %** | 5 % | −49,87 % | +10,81 % |
| Cisaillement L² | 10,432575 % | 2,627386 % | **4,172471 %** | 10 % | −60,01 % | +58,81 % |

Au centre physique, UZ vaut −30,530439 nm face à −30,574604 nm, soit 0,044165 nm d’écart. Le travail vaut 6,101760×10⁻⁹ J face à 6,114921×10⁻⁹ J, soit 1,3161×10⁻¹¹ J d’écart. Les écarts absolus L² valent 3,0353×10⁻¹¹ m² en flèche, 4,3291×10⁻⁴ N·m en M et 3,7104×10⁻³ N en Q. Le cisaillement E1 augmente de **1,5451 point** face au N3 régulier et diminue de **6,2601 points** face au N2 distordu. Les deux maillages distordus ne donnent qu’une transition de raffinement. N2 distordu garde son statut diagnostique historique. [Métriques brutes](METRICS.json)

## Géométrie, mécanique et lecture native

Les nœuds de bord, les appuis, le matériau, le chargement continu et l’oracle sont ceux de B1. Le nombre de nœuds intérieurs perturbés vaut 1 209. Les déplacements de position en X et Y sont de module 0,0025 m. Le contrôle indépendant des coordonnées donne un écart maximal d’1,644×10⁻¹⁶ m. Les 1 280 cellules sont orientées, convexes et coplanaires, de couverture un, pour 0,8 m² au total. Les 295 DDL fixés et 7 823 DDL libres concordent avec N3 régulier.

| Indicateur | N2 distordu | N3 régulier | E1 |
| --- | ---: | ---: | ---: |
| Aire minimale d’élément, m² | 0,0022500 | 0,0006250 | 0,0005625 |
| Aire maximale d’élément, m² | 0,0027500 | 0,0006250 | 0,0006875 |
| Jacobienne minimale, m² | 4,375×10⁻⁴ | 1,5625×10⁻⁴ | 1,09375×10⁻⁴ |
| Jacobienne minimale rapportée au rectangle nominal du même niveau | 0,70 | 1,00 | 0,70 |
| Condition maximale du jacobien aux points du contrôle B1 | 1,661174 | 1,000000 | 1,661174 |
| Angles internes | 69,228°–115,346° | 90° | 69,228°–115,346° |

La Jacobienne E1 est positive aux coins naturels, aux points opérateur, aux points de liaison, au centre et aux points Q8/Q12, soit 221 points distincts par cellule pour l’union des règles. La géométrie native est `VALID`. L’écart maximal de charge est 2,5734×10⁻¹⁵ pour 10⁻¹². Le modèle chargé est `5ceb2574c3c3e5d58318d07e8f9c8dd1bff37b115ae0b49e791ab578ce3c8e99`, le modèle JSON `06c85a645c048a431b68afcb83a38addcb404d31c1a88db86d444bb0773896f4`. La correction lot07 T2 n’est pas éligible. [Prévol](PREFLIGHT.json) · [Modèle](model.json)

| Bilan, limite 10⁻⁸ | Mesure principale | Seconde lecture |
| --- | ---: | ---: |
| Résidu libre normalisé | 2,7070×10⁻¹⁰ | 2,6393×10⁻¹⁰ |
| Force | 4,1604×10⁻¹⁴ | 4,1003×10⁻¹⁴ |
| Moment | 6,6858×10⁻¹⁴ | 6,7032×10⁻¹⁴ |
| Identité de travail | 6,3051×10⁻¹³ | 6,4474×10⁻¹³ |

Les déplacements des DDL imposés et les réactions libres valent exactement zéro. Les réactions d’appui de la lecture primaire sont égales aux lignes bloquées de Ku−f et opposées aux charges à l’échelle des bilans. Le résidu L² natif rapporté vaut 8,4516×10⁻¹¹ pour le garde distinct 10⁻⁷. La reconstruction des énergies élémentaires avec la quadrature native satisfait l’identité d’énergie avec un écart relatif 6,6508×10⁻¹³. L’écart maximal Q8/Q12 aux échelles physiques vaut 5,5511×10⁻¹⁶ et celui des rapports bruts définis 6,3897×10⁻¹⁴. Les dénominateurs nuls restent indéfinis dans le tableau brut. L’écart de l’énergie Q12 à l’énergie opérateur vaut 2,1124×10⁻⁶ relativement à l’énergie opérateur. Ces comparaisons répondent à trois contrôles distincts. [Métriques](METRICS.json) · [Contre-lecture](COUNTERCHECK.json)

Les 1 280 centres et faces E1 étaient disponibles dans l’export natif. L’accord relatif aux centres avec la reconstruction valait 1,2043×10⁻¹⁵ pour M et 3,3431×10⁻¹³ pour Q. La lecture B2a à état fixé marquait 1 353 nœuds compatibles. Les intégrales Q12 sont reconstruites et les champs natifs distribués restent `NOT_VERIFIED_NATIVE_POST`. Voir [PR #196](https://github.com/emptiesvoid-cloud/QF_solver/pull/196). Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.

## Provenance et intégrité

Au relevé, `0.3.0=cf06504fc3f75ce771b2a365560e60e4cb986da1`. La comparaison avec la baseline produit Q1 `0d8da2f6069dbcd718cc209435b0a96d61ecd2be` montre l’ajout de la campagne B2b et de ses lanceurs dans #191. `src/`, `pyproject.toml`, `qualification/` et les workflows sont identiques entre ces deux révisions. La tête Q1 `07d4d347631010cc302c08d81335ade096c1c4b9` a été relue avec ses sept empreintes et ses 67 lignes. Le calcul E1 est rattaché à la wheel B1 `0559e9c321dc8b21c8e7b94bf174a6a335a778d8759c7dcf305301ab243480f2` et à son produit `9221c810d1b25f668c22eb4ef34606a7672dfaad`. Il conserve ainsi les sources mécaniques et la version de produit des deux comparateurs. B2a facilite la lecture nodale, et les trois fichiers ajoutés ou modifiés dans `src/` entre B1 et la cible relèvent du post-traitement ou de l’export.

La phase I1 a utilisé 44,612 s et 883 388 416 octets de pic de commit dans un Job de 2 Gio. Le prévol a utilisé 4,564 s. Le seul Job natif a duré 11,156 s avec un plafond de 120 s et un pic de commit **769 081 344 octets** sur 4 Gio. Le retour API est intervenu après 5,053 s. Aucun descendant ne subsiste. SciPy a été utilisé sans fallback, sans correction lot07 ni ajout de conversion dense. Les deux bibliothèques BLAS détectées utilisaient un fil. [Reçus](EXECUTION_RECEIPTS.json) · [Gel avant réservation](FREEZE.json)

La première lecture postérieure au solve a écrit les métriques et les bilans puis s’est arrêtée sur une clé de métadonnée appelée au mauvais niveau. Le script de relecture postérieure expose cette valeur contractuelle à l’emplacement attendu. L’échec, le reçu et la métrique initiale sont conservés. Une seconde implémentation a recalculé les cinq erreurs et les bilans de l’état sauvé dans un processus distinct. L’écart maximal entre implémentations sur les cinq erreurs est 6,80×10⁻¹⁶. J’ai également extrait l’archive publique et répété les deux lectures, sans autre invocation native. Les deux implémentations ont été exécutées et évaluées par le même agent. [Méthodes](METHODS.md)

## Contrôles d’intégration

Sur `cf06504f`, les résultats réels sont `SUCCESS` pour [logiciel, 175 tests et 1 ignoré](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49509778977), [distribution, 8 cellules](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49509778940) et [L01, 26 jobs](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49509778970). [Quality](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49509778942) est `SKIPPED` sur ce push. Les CI exactes de Q1 et leurs `SKIPPED` restent tracés, avec [L01 historique FAIL](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49389136044). La PR Q2 documentaire est publiée avec `[skip ci]` pour respecter la limite d’une nouvelle résolution globale. Ce marqueur ne vaut ni contrôle exécuté ni succès de CI sur la PR. L01 s’abonne à l’ouverture des PR, y compris en brouillon. [Règle GitHub](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs)

**Suite proposée, B5.** Le crochet de Raasch sous charge répartie répond à la torsion transmise et au cisaillement parasite sur une géométrie différente de la poutre vrillée. Préparer les deux arcs, la section 20×2 in, E=3 300 psi, ν=0,35, la charge de 0,05 lbf/in sur toute la rive et le déplacement signé suivant Z. La référence 5,022 in est une estimation extrapolée en 3D. Geler appui, orientation de la charge, critères de moment et de travail, et arrêter au prévol si les facettes ou la route ne permettent pas cette comparaison. Aucun B5 n’est lancé. Une décision Owner et une discussion disponible précèdent la nouvelle campagne. [Krysl et Chen §6.6](https://doi.org/10.1007/s11831-022-09798-5)


**Portée des documents publics.** Consulter [`l02_q2-projection.tar.xz`](../../docs/evidence/g03_public_archives/l02_q2-projection.tar.xz), [`l02_q2-projection.tar.xz`](../../docs/evidence/g03_public_archives/l02_q2-projection.tar.xz). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`OWNER_DECISION_DRAFT.md`](OWNER_DECISION_DRAFT.md)
- [`EVIDENCE_MATRIX.csv`](EVIDENCE_MATRIX.csv)
- [`EVIDENCE_MATRIX.json`](EVIDENCE_MATRIX.json)
- [`COMPARISON.json`](COMPARISON.json)
- [`SHA256SUMS`](SHA256SUMS)
- [`E1_DECISION.json`](E1_DECISION.json)
