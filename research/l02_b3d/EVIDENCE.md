# Dossier de preuve B3d

Le [rapport scientifique](REPORT.md) et la [revue HTML](REVUE.html) réunissent le verdict et les sept figures. Le [protocole](PROTOCOL.md), [les méthodes](METHODS.md), [la provenance](MATRIX_PROVENANCE.md), [le conditionnement](CONDITIONING.md) et [les limites](LIMITATIONS.md) donnent le périmètre et les scellés. Les sources scientifiques de résolution ont été gelées avant les deux factorisations.

## Intégrité

L’[archive publique reproductible](evidence.tar.xz) contient 185 fichiers indexés et pèse 84 648 744 octets. SHA-256 `4fa2410eaa344badcc181854ceb66db9c16d41b92bb82e50bb099e734d06085f`. [Inventaire d’archive](archive.json) et [manifeste du dossier](SHA256SUMS.txt). La preuve B3c d’origine est imbriquée à l’octet. Les chemins locaux de 28 journaux ou fichiers de commande reçoivent des alias. L’inventaire embarqué conserve leurs empreintes originales. Les tableaux numériques, opérandes et sources gardent leurs octets.

## Relecture reproductible

Dans un espace dédié, avec Python 3.13 et les dépendances épinglées dans [requirements.txt](requirements.txt), les commandes suivantes vérifient et extraient un nouveau dossier puis exécutent uniquement des contrôles de lecture. Les prérequis incluent Python 3.13 pour `math.fma`, NumPy et SciPy. Aucune wheel QF n’est nécessaire.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:BLIS_NUM_THREADS = '1'
python -I -B archive_io.py unpack evidence.tar.xz preuve-b3d
python -I -B archive_io.py replay preuve-b3d verification-b3d
```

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
