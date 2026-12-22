# L03-A · Journal d'intégration de la PR #210

Le [rapport scientifique](REPORT.md) mesure la wheel construite sur `dfdd3cfd053312ab2da4d66870b8cc31c782d1c0`. Les mouvements de 0.3.0 et les identités de vérification sont suivis séparément. Les dix tables reproduites, les quatre volumes, la wheel mesurée et le rapport n'ont pas changé depuis la première publication. Les campagnes automatiques GitHub sont distinctes de l'unique appel manuel J23.

## Contrôles conservés

| Tête | qf-030-software-complete | qf-030-distribution-complete | qf-030-l01-complete |
|---|---|---|---|
| `f232a6af4c` | [FAIL](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49600486401/job/152742930087) | [FAIL](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49600487230/job/152745016243) | [FAIL](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49600486513/job/152754605454) |
| `fe3b72efc4` | [PASS](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49601250638/job/152746216302) | [PASS](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49601250693/job/152747904903) | [FAIL](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49601250509/job/152767324729) |

Les deux fusions synthétiques, `5d013031d225f507f0de83259db54451dc206ebf` et `ea31909732caa501dc7e58d8ffd5cf381b73cbb1`, avaient pour premier parent `1bba1fb5cbbd17ff88073df2dc7eb39a447c25f1` après la consolidation de #202.

1. Sur `f232a6af4c20ce6edc455614b34a8e2c53e8e468`, le [contrôle de confidentialité](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49600486401/job/152742113234) a interprété une branche d'expression régulière de pack.py comme un profil personnel. L'édition suivante regroupe explicitement les noms de répertoires à détecter. La seule autre ligne modifiée est l'empreinte de pack.py. Les règles du dépôt restent intactes. Le contrôle a ensuite réussi sur le diff complet et la lecture locale de 342 contenus textuels. Sur cette première tête, le travail de distribution a été annulé pour une cellule après actualisation. Les 26 tâches L01 ont réussi, puis leur agrégateur a refusé la tête entre-temps remplacée.
2. Sur `fe3b72efc404fbd5d3f4ffc3d9869dcd3ea4b9f7`, le logiciel et les huit cellules de distribution ont réussi. L01 a de nouveau obtenu 26 succès sur les tâches préalables, y compris la revue indépendante. Le contrôle terminal a signalé le déplacement de la cible après intégration de #203. Ce refus d'identité ne modifie aucun résultat du banc.

## Coordination avec CONS-030-L02-B

La cible a avancé à `e45e0c5365558ca6fb61fb2699f8193ffac226df` avec #203. Le diff depuis #202 compte 63 fichiers de recherche B3e et l'enregistrement de son lanceur dans scripts/development_autonomous.py. Les sources du solveur et les deux composants du superviseur L03-A restent identiques.

La consolidation suivante a intégré #204 au commit `97dc84e80c8d24b9725672b2e3a12499a3157d91`. Le diff depuis #203 se limite à 72 fichiers sous research/l02_b4c. L'arbre src vaut toujours `b60d0c3b331f5e320a0bf038f2606135c1926e44`. Les fichiers de construction, les workflows et le superviseur L03-A sont inchangés. La tête du candidat de #200 n'est pas ancêtre de cette cible. Aucun élément de ces branches n'a été importé dans le banc de recherche.

La publication de cette note donne aux workflows standard une nouvelle identité à contrôler dans la même PR brouillon. Les résultats de cette tête seront consignés dans [la PR #210](https://github.com/emptiesvoid-cloud/QF_solver/pull/210) et dans le ZIP Owner. Ils ne sont jamais présumés. Aucune fusion ni modification de protection dans L03-A.
