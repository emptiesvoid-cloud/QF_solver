# Port expérimental HEX8-SRI / J7 vers 0.3.0

La revue est favorable au port local **pour le seul cas régulier J7 à 432 DDL libres**. La confirmation physique scellée porte le verdict `PASS_EXPERIMENTAL_EXACT_GATE` au commit `720579b3a5b01e86482caf7e4938fc98f898f4f0`. Le rejeu du port conserve ce verdict sur les données capturées. Le garde historique continue de rejeter les deux candidats.

## Périmètre du port

La tête distante vérifiée de `refs/heads/0.3.0` est `0982d21ccc29bf84fc14f765be4f8f86b85d8f44`. La branche isolée `integration/hex8-sri-j7-030` part de ce commit. Le port ajoute sept fichiers sous `src`, tous dans les paquets expérimentaux, ainsi que les outils hors ligne et ce rapport. L'entrée construit le cas fixe de 64 HEX8-SRI, 153 nœuds, 459 DDL et 27 appuis. Elle vérifie l'empreinte de l'opérateur confirmé avant la résolution.

L'appel explicite est `qf_solver.experimental.j7_regular.solve_regular_j7()`. Pour sauvegarder, utiliser `qf_solver.save_result(result, chemin)`. Pour relire, appeler `qf_solver.experimental.j7_regular.load_regular_result(chemin)`, puis `observables()`. Le registre d'éléments, le solveur statique partagé, la façade stable et le writer standard proviennent intégralement de la base `0982d21c`.

La source scientifique est le rapport `research/j7_refinement/official-confirmation-720579b3.md` au commit `38599e89` du worktree ASTRA. L'archive physique `attempt-0001` a un SHA-256 d'inventaire `d163fba7069da60f287109bf2247fa0dc0df19e6086394b27a4eeef841d9137c`.

## Comparaison aux sources exécutées

| Composant | Comparaison avec `720579b3` | Contrôle sur données |
|---|---|---|
| Cas et assemblage | L'entrée dédiée construit le cas fixé par le contrat. Elle reprend la dispersion COO de `dev + vol`, déjà comparée exactement à l'assemblage général pendant la confirmation. Le script de confirmation construisait le modèle avec un registre temporaire et un catalogue externe. | Rigidité binary64 de correction identique à la rigidité historique capturée. Même empreinte des trois canaux mécaniques. CSR réduite, indices, pointeurs et b égaux à la capture physique. |
| Garde et raffinement | Code de `refine`, du capteur du direct et de la correction à deux mots identique après retrait des docstrings. Le port reprend les opérandes capturés au rejet initial. Borne de quatre corrections et seuil `1e-7`. | Une correction reproduit mot pour mot le candidat admis en exact. Le rejeu historique s'arrête sur stagnation après la seconde correction. |
| Restitution | `result.py` est identique. Le calcul conserve les deux mots de déplacement et les contributions déviatorique et volumiques séparées jusqu'au calcul des observables. Les fonctions de relecture et de contrôle rationnel sont identiques. | JSON régénéré identique octet pour octet. En processus neufs, les relectures de la sortie officielle et du JSON régénéré reproduisent l'archive, y compris les empreintes des deux mots, les réactions et les quatre observables. |
| Chemins historiques | Aucun fichier existant de `0982d21c` modifié. Les noyaux HEX8, le solveur linéaire et le garde exact partagés, les contraintes, le résultat de base et les entrées/sorties comparés sont aussi identiques à `720579b3`. | Tests des exports, signatures, écrasement du fichier, refus de seuil par défaut et frontière binaire. Le JSON historique à un mot est régénéré avec son SHA-256 d'origine. |

Les essais utilisent la graine directe de la tentative scellée à la frontière du solveur. Ils recalculent l'assemblage et rejouent les corrections sur les données figées, sans nouvelle résolution FEM directe. Les changements de préparation du cas n'ont entraîné aucun écart mesuré de calcul ou de verdict. Une nouvelle confirmation FEM n'est donc pas nécessaire pour conclure à l'équivalence dans cette revue locale. Pour obtenir une preuve physique propre au nouveau point d'entrée, le témoin minimal sous mandat Owner serait une seule exécution de `solve_regular_j7()` sur le même cas, avec capture de A, b, x, des décisions, puis sauvegarde et relecture. Cette exécution reste hors du périmètre de la revue.

## Résultats reproduits

Les deux gardes reçoivent les mêmes A, b et x pour chaque ligne. Les deux ratios emploient `‖Ax − b‖₂ / max(‖b‖₂, ‖Ax‖₂)` au seuil de `1e-7`.

| Candidat | Ratio brut | Ratio exact | Décision historique | Décision exacte |
|---|---:|---:|---|---|
| Direct | 1,535002317828021e-7 | 1,0999404135545621e-7 | Rejet | Rejet |
| Après une correction | 1,2051779513351118e-7 | 2,0559089311776212e-8 | Rejet | Admission |

| Critère après relecture | Dénominateur | Ratio | Seuil | Résultat |
|---|---:|---:|---:|---|
| Énergie | 1 J | 0 | 1e-10 | PASS |
| Résidu libre | 1 N | 9,024938892213946e-13 | 1e-10 | PASS |
| Force | 1 N | 1,890976482043412e-11 | 1e-10 | PASS |
| Moment | 6,666666666666666 N·m | 3,963929058667332e-11 | 1e-10 | PASS |

Le JSON public donne un SHA-256 `da837e4e0a7b376d0983e401d4daa52ad4da1a3e8a0cff66d59d7086d3634209`. Le contrôle rationnel vérifie 459 lignes internes, 432 lignes libres et 27 réactions. Il trouve un écart d'énergie de 3,73430087236759e-20 J avant arrondi des observables. Le SHA-256 du format historique à un mot est `c98c02aba37a96b5031eaa49959ae8adb530e50772f146b11af5b80fa824f8e0`.

## Reproduction

Rejeu vérifié sur Windows avec Python 3.13.1, NumPy 2.2.6, SciPy 1.15.2 et un thread BLAS. Il lit l'archive physique d'ASTRA et la capture antérieure de l'assemblage historique dans les worktrees voisins. Les tests existants ci-dessous exercent un seul nodeid par commande, sans assemblage FEM.

```powershell
python -E -B research/j7_port/verify.py ../qf_j7_astra_20261206
python -B -m pytest -q -p no:cacheprovider tests/unit/test_public_api_contract.py::test_public_facade_matches_documented_export_inventory
python -B -m pytest -q -p no:cacheprovider tests/unit/test_public_api_contract.py::test_critical_workflow_signatures_are_stable
python -B -m pytest -q -p no:cacheprovider tests/unit/test_public_api_contract.py::test_public_save_result_refuses_to_overwrite_an_existing_path
python -B -m pytest -q -p no:cacheprovider tests/unit/test_public_api_contract.py::test_public_save_result_can_explicitly_overwrite_an_existing_path
python -B -m pytest -q -p no:cacheprovider tests/unit/test_newton_exact_residual.py::test_cancellation_above_exact_threshold_preserves_rejection
python -B -m pytest -q -p no:cacheprovider tests/unit/test_eas_exact_residual.py::test_boundary_and_adjacent_binary64_values
git diff 0982d21c..HEAD -- src research/j7_port
```
