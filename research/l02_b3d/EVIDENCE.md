# Dossier de preuve B3d

Le [rapport scientifique](REPORT.md) et la [revue HTML](REVUE.html) réunissent le verdict et les sept figures. Le [protocole](PROTOCOL.md), [les méthodes](METHODS.md), [la provenance](MATRIX_PROVENANCE.md), [le conditionnement](CONDITIONING.md) et [les limites](LIMITATIONS.md) donnent le périmètre et les scellés. Les sources scientifiques de résolution ont été gelées avant les deux factorisations.

## Intégrité

La [projection publique partielle](../../docs/evidence/g03_public_archives/l02_b3d-projection.tar.xz) conserve les seuls membres retenus après revue. Les journaux, commandes et reçus retirés empêchent de reconstituer l’archive historique. Les anciens SHA-256 et manifestes ne valident pas cette projection. Le rejeu complet exige les originaux authentifiés.

## Relecture reproductible

La relecture historique utilisait Python 3.13 et les dépendances épinglées dans [requirements.txt](requirements.txt). Le rejeu exact nécessite la collection initiale. Les prérequis incluent Python 3.13 pour `math.fma`, NumPy et SciPy. Aucune wheel QF n’est nécessaire.

La procédure de relecture historique dépend de l’archive complète et de ses reçus. Elle n’est pas autonome dans cet arbre.

Le lecteur retrouve les résidus FMA et dyadiques, la reconstruction des champs, les énergies, les largeurs et les phases, sur les résultats corrigés enregistrés. Cette commande n’exécute pas de factorisation. L’environnement de production a fait passer ces opérations dans le Job Object Windows. Les commandes de résolution du banc sont conservées comme reçus d’exécution, avec les réservations consommées. Les méthodes locales ne chargent aucun module du produit.

| Fichier | Contenu |
|---|---|
| [RESIDUAL_HISTORY.csv](RESIDUAL_HISTORY.csv) | Trajectoires exactes et arrondies, erreurs rétrogrades, temps de substitution. |
| [ALGEBRAIC_CORRECTION.csv](ALGEBRAIC_CORRECTION.csv) | Correction relative, polarisation, énergie de la correction et temps de calcul. |
| [FIELD_COMPARISON.csv](FIELD_COMPARISON.csv) | Déplacements, travail, énergies, erreurs, largeurs, compensations et phases. |
| [REGIONAL_METRICS.csv](REGIONAL_METRICS.csv) | Erreurs avant/après sur coupes fixes et anneaux B3c. |
| [RESIDUAL_ZONES.csv](RESIDUAL_ZONES.csv) et [ROTATIONS.csv](ROTATIONS.csv) | Résidus par type de DDL et zone. Rotations physiques, contributions et stationnarité. |
| [HYPOTHESES.json](HYPOTHESES.json) | Décisions appliquées aux cinq signatures prospectives. |
| [receipts](receipts/) | Liste de Jobs, phase A, audits, facteurs, contrôles et reçus de relecture publique. |
| `solves/{AC80,DAM80}` dans l’archive | Représentation corrigée en plusieurs termes, plus copie arrondie, incréments, résidus et appels individuels. |
| `fields/{AC80,DAM80}` dans l’archive | Tranches, côtés, coins, figures numériques, projections et identité de polarisation par région. |

Le paquet privé Owner joint les logs complets, les copies authentifiées, les figures, le SHA-256 et les résultats CI réels. Les contrôles GitHub sont également consignés dans la description de la PR et rattachés à la tête effectivement vérifiée. Aucune modification du produit ne fait partie du diff.
