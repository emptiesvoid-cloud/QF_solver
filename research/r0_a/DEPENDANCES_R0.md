# Dépendances de la consolidation R0

Révision Git des preuves et des sources produit avant l’intégration de ce dossier. 9dfe4cb1571fa80279ca86796fb0448038b3c07d

| Dépendance | Décision et preuve |
| --- | --- |
| L02-B3f, B4e, B5c | Preuves intégrées. Diagnostics de cisaillement, membrane et couplage conservés. |
| L02-Q3 | Clôture documentaire approuvée. Le dossier Q3 conserve la proposition initiale. La décision Owner figure ici. |
| L03 | L’Owner a approuvé la clôture bornée pour 0.3.0 : `PASS_TRANSFER` J23, `PASS_ARCHIVED_MODAL_TRANSFER` TET4, `PASS_DISCRETE_HARMONIC_BENCHMARK` sur quatre fréquences et `PASS_BOUNDED_TEMPORAL_CONVERGENCE` sur TET4 non amorti à un DDL. Les WARNING Newmark, limites spatiales et expérimentales, la non-implémentation dynamique HEX8-L1 et l’absence de promotion générique restent applicables. |
| L03-B2 et B2 bis | BLOCKED historique et preuve corrigée intégrés. Provenance du paquet corrigée et mise à l’épreuve dans les huit cellules de distribution. |
| L03-C | Preuve de convergence temporelle intégrée. WARNING et absence de convergence spatiale démontrée conservés. |
| L04-A | C48 est une preuve historique. Transfert NOT_DEMONSTRATED et quadrature non affine PARTIAL. |
| L04-B | Témoin affine intégré. Localisation FAIL, récupération PARTIAL et réserve de supervision documentées. |
| L04-B-bis | PASS_GAUSS_POINT_LOCALIZATION_FIX dans les cas de restitution vérifiés. #218 intégré après #215 et avant #214 sur décision Owner distincte. Le FAIL de localisation et l’écart de supervision historiques restent consignés. |
| #200 | Candidat mécanique exclu. Référence historique externe. |
| Documentation et Quality | Consulter les conclusions GitHub du commit intégré. Les vérifications supplémentaires couvrent MkDocs strict, les contrats documentaires ciblés, les empreintes des preuves, les liens des pièces du dossier et la concordance CSV/JSON/HTML. |
| HEX8-L1 dynamique | `NOT_IMPLEMENTED` : descripteur statique sans masse ; le témoin J7 ne transfère aucune capacité dynamique. |
| M2 | Référence de comparaison archivistique. Lancement soumis à décision Owner distincte. |

[Référence produit avant intégration du dossier](REFERENCE_PRE_M2.json) · [Restrictions](RELEASE_LIMITATIONS.md) · [Décision Owner coques](OWNER_DECISION_L02_Q3.md)

## Identité et contrôles de la base

La référence pré-M2 décrit le produit **avant** intégration de #217 : commit `9dfe4cb1571fa80279ca86796fb0448038b3c07d`, arbre `d00586bd7eaea87ad813e59834537b04e140f8cf`, arbre `src/solveur` `c0b65dba4ce778a3557c7a8f15cda078e97e7536`. Elle reste attachée à ces identités si la documentation R0-A est ensuite intégrée.

Après #214, les contrôles GitHub Actions de cette base sont [logiciel](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49700636668/job/153097674465), [distribution](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49700636844/job/153098467697) et [L01](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49700636696/job/153104164340), tous réussis. Ils ne remplacent pas les contrôles requis sur la tête de #217. Le reçu des empreintes scientifiques répertorie 611 entrées vérifiées sur 611 à cette base ; il ne constitue pas un calcul nouveau ni une qualification générale. Noms et empreintes des reçus, identités des fusions et liens CI figurent dans [REFERENCE_PRE_M2.json](REFERENCE_PRE_M2.json).

L’intégration de #217, l’attestation de ses propres CI et les contrôles après fusion relèvent de R0-B. Aucune publication de release ni exécution M2 n’est autorisée par le présent dossier.

La décision Owner L03 provient du mandat du 15 décembre « MANDAT — CLÔTURE L03 ET PRÉPARATION M2-A », premier message utilisateur du fil `01a27bb9-170b-7250-ba7f-c95e9cffdfd8`, transmise à R0-A par la coordination R0-B. Elle ne modifie aucun registre de qualification et ne vaut aucune approbation de clôture L04.
