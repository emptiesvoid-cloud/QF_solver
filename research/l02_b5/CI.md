# Intégration continue de B5

## Exécution à l'ouverture du brouillon #199

Dépôt `emptiesvoid-cloud/QF_solver`. La [tête scientifique](https://github.com/emptiesvoid-cloud/QF_solver/commit/002253bedf82a7f29f423d863f29a7512cf502ee) appartient au brouillon #199. L'événement pull_request utilise la base `0ba501209eae907586f7a1db06766318930f2d9f` et le commit de test synthétique `bd6182172dda5499c5a292e0c72fa5362ef7640f`. Les travaux hébergés sont indépendants des deux tentatives manuelles E3.

| Workflow | Résultat observé |
|---|---|
| [Logiciel](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49524992851) | SUCCESS, 175 tests réussis, 1 ignoré avec corpus documentaire optionnel absent |
| [Distribution](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49524992760) | SUCCESS, 8 cellules Ubuntu et Windows sur Python 3.10 à 3.13 |
| [L01 automatique](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49524992788) | SUCCESS, 26 jobs, dont la [revue indépendante](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49524992788/job/152483246209) |
| [Documentation](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49524992814) | SKIPPED |
| [Quality](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49524992765) | SKIPPED |

La matrice L01 téléchargée et relue donne 128 enregistrements. Les 112 verdicts mécaniques sont WARNING. Les 16 autres entrées sont les rejets attendus de connectivité invalide sans verdict mécanique. [Copie du rapport indépendant](l01-matrix-opening.json), SHA-256 `424699ed6405fe14b6bf38e9fb265ef29ae170431a1388f33470a1fdb9ab5f1c`. L'[échec historique L01](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49389136044) reste attaché à son exécution.

## Évolution de la base

La [PR de gouvernance #195](https://github.com/emptiesvoid-cloud/QF_solver/pull/195) a avancé la cible à `69841812d1f9c9f76eec5a017dff1a72c1cbe530` pendant cette exécution. La différence se limite à sept fichiers de gouvernance et de workflows. Les trois contrôles terminaux de cette révision sont absents de la première tentative. Les résultats après ajout du présent reçu sont consignés dans la [description de la PR #199](https://github.com/emptiesvoid-cloud/QF_solver/pull/199) par identité de tentative. Le gel et les deux états E3 restent rattachés à la base scientifique initiale.
