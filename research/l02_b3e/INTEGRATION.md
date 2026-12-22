# Contrôles d’intégration de la PR [#203](https://github.com/emptiesvoid-cloud/QF_solver/pull/203)

## Première publication scientifique

La tête scientifique `7af21a5f1e98d2c6a12dd7cc98f2031c3f398e6d` et le contenu du banc ont été conservés. Le [manifeste initial](https://github.com/emptiesvoid-cloud/QF_solver/blob/7af21a5f1e98d2c6a12dd7cc98f2031c3f398e6d/research/l02_b3e/SHA256SUMS) a pour empreinte SHA-256 `de4dc23ee313fcb8c42a97822c6604fdf402b5288b886162192b9acde2f6d8ee`. Les 62 objets du répertoire scientifique publiés sur GitHub correspondent aux fichiers contrôlés sur disque.

Le 15 décembre 2026, la première série a donné **37 réussites, 1 échec et 5 contrôles ignorés**. Les trois contrôles obligatoires ont tous extrait la même fusion synthétique `68c2ce70d87469c0cebf4f93340162ec907b2bd2`. Son arbre est `cb54796c11068a770454a1a20543032bf730344a` et ses parents, dans l’ordre, sont `451b6e124701248142513a3226d949123c7c0b9d` et `7af21a5f1e98d2c6a12dd7cc98f2031c3f398e6d`.

| Contrôle obligatoire | Résultat observé | UTC |
|---|---|---|
| [qf-030-software-complete](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49550459937/job/152564113867) | Réussite, 1 tâche attendue sur 1 | 13 h 26 min 51 s |
| [qf-030-distribution-complete](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49550460195/job/152565603828) | Réussite, 8 tâches sur 8 | 13 h 29 min 00 s |
| [qf-030-l01-complete](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49550460172/job/152572483918) | Échec de la validation de la cible après 26 tâches réussies | 13 h 39 min 04 s |

La [consolidation de #194](https://github.com/emptiesvoid-cloud/QF_solver/commit/f023d0f9cc971d641d83fc18dc1d19d5042509fc) a porté la cible `0.3.0` à `f023d0f9cc971d641d83fc18dc1d19d5042509fc` à 13 h 29 min 32 s UTC. Le contrôle final de L01 a signalé `Target branch moved`. Le premier parent de la fusion synthétique et la référence distante ne concordaient alors plus. Le contrôle `verify_current_pull` du [vérificateur](https://github.com/emptiesvoid-cloud/QF_solver/blob/7af21a5f1e98d2c6a12dd7cc98f2031c3f398e6d/.github/gov-030/verify.py#L151-L157) exige cette concordance. L’échec est conservé. Ce diagnostic porte sur l’identité Git et ne constitue pas un résultat de mécanique des plaques.

## Édition documentaire

Le relevé d’intégration et le manifeste documentaire sont mis à jour en conservant la tête scientifique dans l’historique, les sources gelées, les quatre reçus et l’archive numérique à l’identique. Aucun changement de cible, de workflow, de protection, de modèle ou de décision scientifique. Aucune nouvelle invocation TRACE.

Les résultats des contrôles de cette édition sont consignés dans la description de la [PR brouillon](https://github.com/emptiesvoid-cloud/QF_solver/pull/203) et le dossier Owner pour conserver les identités effectivement testées.
