# Registre d’intégration de la flexion HEX20 à forces nodales dans 0.3.0

Le 6 décembre 2026, `origin/0.3.0` est passé en avance rapide de `6004ba5fa228a1d2ffd2ffbb4baeeabde627d9bc` à `600ba0f396ac9b9cdd54ab7baafd8698abab171a`. La relecture distante a confirmé le SHA produit. Le diff correspond ligne par ligne au patch revu, de SHA-256 `838f494e98c421916439d0d605b69041e83fe3aeeb1dd2648e351833857f1755`.

## Périmètre du correctif

La nouvelle activation concerne la statique linéaire exécutée par SciPy en mode `direct` ou `spsolve`. Elle requiert un maillage exclusivement HEX20 en isotrope 3D, au moins une force nodale non nulle et l’absence de charge distribuée, masse concentrée, ressort, contact ou contrainte linéaire multipoint, y compris les RBE qui génèrent ces contraintes. La voie existante des tractions nodales QUAD8 reste disponible avec ses gardes propres. [Prédicat et correction](../../src/solveur/core/solvers/hex20_refinement.py)

Le résidu est évalué par travail virtuel aux points de Gauss à 40 chiffres. Le système réduit fournit au plus une correction sur les DDL libres. Le déplacement corrigé stocké est retenu lorsque la norme du résidu libre diminue. Les forces internes et les réactions utilisées par l’audit sont cohérentes avec l’état retenu. Les appuis et les seuils historiques sont conservés.

## Trois confirmations sur assemblage neuf

Chaque modèle a assemblé son propre système, calculé son déplacement initial avec SciPy et appliqué une correction. Chaque processus et solveur a donné PASS, l’API publique a accepté avec WARNING et l’archive est COMPLETE et validée. Les verdicts FAIL restent ceux des trois exécutions historiques de flexion.

| Cas | DDL libres | API historique | Confirmation publique | Critères | Défaut de force avant → après (N) | SHA-256 du manifeste de capture |
|---|---:|---|---|---:|---:|---|
| regular-l3 | 6 815 | FAIL | ACCEPTED, WARNING | 12/12 | 1,581652168e-8 → 1,626016336e-12 | `dc679529d3d869cfd11e292f36d9410840b4dcf6f6f5437fb65bbfc5edee57a4` |
| regular-l2 | 2 287 | FAIL | ACCEPTED, WARNING | 12/12 | 1,739953108e-8 → 3,842662315e-12 | `40da975185224fb23c6c0156301f95080186b84d21c9704c33ed4e130753f358` |
| distorted-l2 | 2 287 | FAIL | ACCEPTED, WARNING | 10/10 | 1,453985119e-8 → 1,906271252e-12 | `4572d05aec03e1c2472e2774d15519ab741791c6954bd422ff0e931efab8e779` |

Les témoins réguliers portent l’avertissement de readiness associé à `unscoped`. Le cas `distorted-l2` porte aussi le WARNING d’audit `mesh_validation`, qui regroupe 128 avertissements géométriques. La flèche et l’erreur L² relative des réactions nodales sont des diagnostics pour les cas distordus. Pour `distorted-l2`, elles valent 70,57131550 µm et 0,227451637.

## Six acceptations sur la wheel installée hors checkout

Le vérificateur a réassemblé chaque modèle et vérifié la matrice réduite et les deux seconds membres contre les captures. Il a fourni les vecteurs linéaires archivés. La wheel a exécuté le déclenchement produit, la réévaluation aux points de Gauss, l’application de la correction et la qualification publique. Les déplacements, réactions, résultats aux points de Gauss, rapports de maillage et lignes d’audit concordent exactement avec les captures de référence. Les comparateurs gelés ont été recalculés.

| Cas | API historique | Référence du rejeu wheel | API wheel | Critères | Audit PASS / WARNING / FAIL | Avertissements de géométrie |
|---|---|---|---|---:|---:|---:|
| regular-l3 | FAIL | Confirmation sur assemblage neuf | ACCEPTED, WARNING | 12/12 | 96 783 / 0 / 0 | 0 |
| regular-l2 | FAIL | Confirmation sur assemblage neuf | ACCEPTED, WARNING | 12/12 | 28 687 / 0 / 0 | 0 |
| distorted-l2 | FAIL | Confirmation sur assemblage neuf | ACCEPTED, WARNING | 10/10 | 28 686 / 1 / 0 | 128 |
| regular-l1 | WARNING | Rejeu corrigé du déplacement historique | ACCEPTED, WARNING | 12/12 | 3 599 / 0 / 0 | 0 |
| distorted-l1 | WARNING | Rejeu corrigé du déplacement historique | ACCEPTED, WARNING | 10/10 | 3 598 / 1 / 0 | 16 |
| distorted-l3 | WARNING | Rejeu corrigé du déplacement historique | ACCEPTED, WARNING | 10/10 | 96 782 / 1 / 0 | 432 |

Sur les trois cas historiquement acceptés, deux lignes WARNING passent à PASS par cas. Aucune ligne ne se dégrade. Les six verdicts publics restent WARNING. Les métriques des confirmations sur assemblage neuf et les verdicts de la campagne initiale restent rattachés à leurs archives d’origine. Les rejeux wheel sont des preuves locales de port.

Les six rejeux complets ont été exécutés sur la wheel du commit `d0e8fe965119201a7c52235082a30a4aad5474d6`. Les 614 entrées décompressées de cette wheel sont identiques octet pour octet à celles de la wheel reconstruite au SHA intégré. Le SHA-256 de la wheel finale vaut `129425d801fb9e95f4a8e0e66967a87e54a1431b5e6c6f22b5dd383c56521723`. Après réinstallation hors checkout, `pip check` et les contrôles d’activation nodale, QUAD8 et de charge mixte ont réussi.

## Régressions et contrôles locaux

- Le témoin à dix tractions nodales QUAD8 reproduit sa confirmation, avec solveur PASS dans la capture et retour public WARNING. Les 465 lignes d’audit concordent, dont 460 PASS, 5 WARNING et aucun FAIL. Les six critères QUAD8 de la confirmation restent satisfaits. La traçabilité `unscoped` reste FAIL. Le manifeste de capture COMPLETE a le SHA-256 `dcc2402588a874b1d11db7302fa1b47f975dd380f8fbe0cbc989237cb1ecb858`.
- Sur le HEX20 chargé par les forces de `regular-l1` et une traction surfacique ordinaire nulle, la correction reste inactive. Le second membre est non nul. Les déplacements et le bilan des réactions égalent la capture historique, avec retour public WARNING. Le cas HEX20 déchargé conserve lui aussi la correction inactive et des déplacements et réactions nuls.
- Neuf tests ciblés passent. Ils couvrent le correctif, les appuis, les charges QUAD8, la propagation du rejet public et les gardes de routage TET10. Le diff du candidat passe `git diff --check`.

## Checks GitHub

Au relevé du 6 décembre 2026 après le push, GitHub renvoyait zéro check run, zéro suite, zéro statut individuel et zéro exécution Actions pour le SHA intégré. L’agrégat des statuts valait `pending` avec zéro entrée. Ce relevé établit l’état des checks à cette date. [Checks du commit intégré](https://github.com/emptiesvoid-cloud/QF_solver/commit/600ba0f396ac9b9cdd54ab7baafd8698abab171a/checks)
