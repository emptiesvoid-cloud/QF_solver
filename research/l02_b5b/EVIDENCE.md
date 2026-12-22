# Dossier de preuve et reproduction Windows

Le [dossier B5b, PR #205](https://github.com/emptiesvoid-cloud/QF_solver/pull/205) étudie deux facettes à angle contrôlé. Il compare rotation de normale, cisaillement et perçage sur des champs imposés. Les contrôles portent sur ce microtémoin. Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.

## Identités

| Source | Référence vérifiée |
|---|---|
| Cible 0.3.0 à la préparation | [82933d3906d670647dacb82406e70c2cf8af81a6](https://github.com/emptiesvoid-cloud/QF_solver/commit/82933d3906d670647dacb82406e70c2cf8af81a6) |
| B5, PR 199 | [bee544960da6120c5d5ff09725b0224d2820f641](https://github.com/emptiesvoid-cloud/QF_solver/tree/bee544960da6120c5d5ff09725b0224d2820f641/research/l02_b5) |
| B5a, PR 202 | [54d844d3654759026ace03508d5db586992af06e](https://github.com/emptiesvoid-cloud/QF_solver/tree/54d844d3654759026ace03508d5db586992af06e/research/l02_b5a) |
| Construction du produit B2a | [0bf5612c2a99108897b9654d5383bd568d784457](https://github.com/emptiesvoid-cloud/QF_solver/tree/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/elements/shell/mitc4) |
| Wheel historique, SHA-256 | `ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39` |
| ZIP public B5, SHA-256 | `7393733714c97be0c6ee9a5cccc3e041643b42e3218895bf3dbddc8445317dc6` |
| ZIP public B5a, SHA-256 | `c4511de906480e5e6e42078928725307cbe041d8dff379d2000dba359682c1c7` |
| ZIP Owner B5a, SHA-256 | `037fdd94410bd9430241377f74ef5194b5175df6ef92c19fae7838bfbfdc25fe` |

Le contrôle historique B5b a rapproché 56 et 64 objets Git de B5 et B5a et leurs manifestes. Il a vérifié 104, 127 et 375 entrées indexées et comparé 570 fichiers des paquets produit entre construction, wheel et installation. Les modèles et fichiers de transfert sont identifiés dans le dossier historique. Voir [PR #205](https://github.com/emptiesvoid-cloud/QF_solver/pull/205). Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.

## Chaîne de lecture

1. [FREEZE.json](FREEZE.json) et [son empreinte](FREEZE.sha256) fixent les entrées, les expressions, les décisions et les sources scientifiques avant l'évaluation. Les horodatages sont ceux du poste. Ils n'ont pas valeur d'horodatage certifié par un tiers.
2. [oracle.py](oracle.py) évalue les polynômes et intégrales fermées avec la bibliothèque standard. [ORACLE_SEAL.json](ORACLE_SEAL.json) lie [les prédictions](ORACLE.json) et le gel avant la première lecture native.
3. [native.py](native.py) lit les bases, matrices locales, quatre blocs, attaches, opérateurs liés et rigidité complète de la wheel. Le brut et le spin sont reconstruits avec ses fonctions de forme. Les forces, moments, énergies et travaux proviennent de produits matriciels directs. La matrice maximale du témoin a 36 lignes. [NATIVE.npz](NATIVE.npz) conserve les tableaux, dont les attaches covariantes, les opérateurs et les actions.
4. [independent.py](independent.py) reconstruit les positions, les DDL, les axes par les côtés, les polynômes sur le carré unité et les dérivées par rapport aux 24 composantes de chaque face. Il évalue directement les traces à mi-arête et intègre par Simpson tensoriel 3 × 3. [INDEPENDENT.npz](INDEPENDENT.npz) est obtenu sans importer QF, le lecteur natif ou l'oracle fermé. Les deux intégrations sont exactes en arithmétique réelle pour les produits de ces champs affines ou bilinéaires.
5. [review.py](review.py) confronte les trois lectures, y compris les annulations, la symétrie, les actions de coupe élémentaires, la somme des blocs et la réciprocité. [PROTOCOL.md](PROTOCOL.md) définit les unités et les échelles de zéro. [illustrate.py](illustrate.py) et [html_report.py](html_report.py) rendent les figures et le rapport à partir des données. Ils n'interviennent pas dans la décision.

Les processus et codes de calcul sont distincts. La conception est commune. Les lectures partagent les mêmes paramètres, les mêmes conventions physiques, Python 3.13.1 et, sauf l'oracle scalaire, NumPy 2.2.6. Aucune indépendance d'équipe, d'agent, de modèle ou de référence physique n'est revendiquée.

## Lecture des fichiers

- Les trois géométries, les treize états par géométrie, les faces entrante et sortante puis les blocs membrane, flexion, cisaillement et perçage suivent l'ordre de [GEOMETRIES.json](GEOMETRIES.json), [PRESCRIBED_FIELDS.json](PRESCRIBED_FIELDS.json) et [ORACLE.json](ORACLE.json). Les DDL sont regroupés par nœud, translations XYZ puis rotations XYZ.
- Les points suivent l'ordre Gauss 1 à 4, A, C, B, D, centre et quatre coins. Les quinze composantes de values sont p, q, r, trois déformations de membrane, trois courbures, deux cisaillements bruts, deux liés, spin et d. Les unités sont SI. Les travaux signés sont en J.
- [Repères](FRAMES.csv), [projections](PROJECTION_CHECKS.csv), [cisaillements](TIED_SHEAR.csv), [courbures](TWIST_CURVATURE.csv), [perçage](DRILLING_FIELDS.csv), [traces](TRACE.csv), [directeurs](DIRECTORS.csv) et [linéarité](LINEARITY.csv) décrivent la cinématique. [Actions](NODAL_ACTIONS.csv), [résultantes](RESULTANTS.csv), [énergies](ENERGY_BREAKDOWN.csv), [travaux](VIRTUAL_WORK.csv) et [croisements](CROSS_TERMS.csv) décrivent les formes quadratiques. Les [écarts bruts et normalisés](ERRORS.csv) sont conservés sans arrondi de présentation.

## Rejeu public

Le rejeu historique B5b utilisait un environnement Windows supervisé, avec un plafond de 2 Gio de commit et un fil BLAS. Il comparait les CSV et JSON à l’octet et les tableaux NPZ par valeur. Les différences de rendu et les écarts liés aux bibliothèques étaient distingués. Les commandes et entrées retirées ne sont pas redistribuées. Les contrôles portent sur le microtémoin enregistré.

## Supervision et contrôles

Les reçus historiques regroupaient les empreintes des scripts et journaux, les temps, les pics de commit et les descendants. Le superviseur imposait un verrou et vérifiait leur extinction. Les journaux complets et les sources privées restent hors distribution.

Les contrôles hébergés GOV-030-C sont distincts de cette intervention scientifique. Les statuts et les liens de qf-030-software-complete, qf-030-distribution-complete et qf-030-l01-complete sont consignés sur le brouillon de PR lié à ce commit. Aucun statut de CI ne vaut qualification mécanique.


La [notice sur les archives de rejeu](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md) précise les limites de diffusion et de vérification des pièces natives. Les résultats décrits ici conservent leur statut historique.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`REPORT.md`](REPORT.md)
- [`REPORT.html`](REPORT.html)
- [`SHA256SUMS`](SHA256SUMS)
- [`PUBLIC_REPLAY.json`](PUBLIC_REPLAY.json)
- [`PROVENANCE.json`](PROVENANCE.json)
- [`RECEIPTS.json`](RECEIPTS.json)
