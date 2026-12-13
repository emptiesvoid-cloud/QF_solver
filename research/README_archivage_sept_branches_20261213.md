# Archivage des sept branches historiques — 13 décembre 2026

Cette décision complète les [instantanés de consolidation](README_consolidation_finale_030.md) et de [nettoyage](README_nettoyage_distant_20261213.md). Leurs indications antérieures de conservation des branches ci-dessous décrivent l'état de leur relevé, pas l'état opérationnel actuel. La référence de départ était `0.3.0@8a7e7d1dd5bed9f0aa8f2d53751436b7b4474150`.

Les sept branches ont été supprimées en une opération atomique, chacune avec un bail sur le SHA indiqué, après publication et vérification de son tag annoté. Aucune fusion des branches historiques n'a été effectuée. Les tags sont des références d'archive, pas des versions publiées ni des qualifications.

| Ancienne branche | Tag annoté | SHA de l'objet tag | Commit source résolu |
|---|---|---|---|
| `qfusion-method` | `archive/20261213/qfusion-method` | `5ff2e8bdd7d63abd59f964f717e107aa8fb6d61e` | `b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf` |
| `work/0.3.0-j22` | `archive/20261213/j22` | `3d47ace35873b5952711a7af9c9fc32650ea084a` | `8c3e927a7c7cd51be9a5c2cb76fb72ceabf8b579` |
| `work/0.3.0-j24d` | `archive/20261213/j24d` | `18a56eebf13d44ea6ce528eea358f7b5a283e6be` | `9970fcbaa949166ef01f1b88e7f70bbb529481dd` |
| `work/0.3.0-j5c-clean` | `archive/20261213/j5c` | `1d52cb8fb31dee452a652e8015bfe914ece76669` | `65925d0ff4fae1114c858a77ad024b9c5123a42a` |
| `fix/0.3.0-total-lagrangian-green-stable` | `archive/20261213/green-stable` | `31594d10ce35c20689514720fc73c1fc6e03ea48` | `927dd4b0e5320b780d6afaccca7eca3a6697c89d` |
| `archive/consolidation-030-afe1217b` | `archive/20261213/consolidation-afe1217b` | `39f59ddb703e311d2946c3c695affea3155cba3f` | `afe1217b6745c5a709e3506cf24d694622778c6b` |
| `archive/consolidation-030-781c4894` | `archive/20261213/consolidation-781c4894` | `7b8c4f5fe3959eb41568f27f9e6082616228c05a` | `781c48940c158feb7b693bc1d6ff9dca33be6aef` |

Avant suppression, chaque objet tag a été relu depuis GitHub dans un dépôt isolé restauré de la sauvegarde, vérifié de type `tag`, comparé à la référence distante et résolu vers son commit exact. Les sources J8 `737538d8a72e2a5d55d1bfc7a37b09d3e8a44776` et J24B `de3f39c536da73cf43cd19bae58b27a78bb528b2` sont respectivement ancêtres des tags qfusion et J24D. Les deux anciens commits de consolidation sont aussi ancêtres de `0.3.0`.

Après suppression, les récupérateurs épinglés par SHA ont téléchargé et vérifié les collections qfusion/J19/J21 (14 fichiers), J8 (12), J24B (un ZIP de 25 473 419 octets) et J5C (10), soit 37 fichiers. Ces contrôles valident l'accès et les empreintes des données, pas une évaluation mécanique.

La sauvegarde Git autonome `E:/QF-remote-cleanup-20261213/remote-heads.bundle` couvre les sept têtes ; son SHA-256 est `ad67ebc4de26dcb7921f08b256933197425dee12709dff89db9a006197dab087`. `git bundle verify`, une restauration, `git fsck --full --no-reflogs` et la vérification des sept références ont réussi.

Le prototype J5C reste **différé**, sans intégration ni qualification : fichier local `E:/QF-audit-branches-20261213/repo/scripts/j5c_archive_mode_gallery.py`, SHA-256 `ab8eb53474b18c35681ce3d3f2847c81020ea73753b7c9a9a0f0512adf733b2a` ; patch local `E:/QF-audit-branches-20261213/proposition-j5c.patch`, SHA-256 `22f6ac65dd4b339a345366ebd6e11204aa9265aab8be1b0e86fbe4fa2a3e7f6d`. La proposition documentaire antérieure est conservée à `E:/QF-audit-branches-20261213/proposition-recovery.patch`, SHA-256 `e8fb6147f548a766786ba14b719ca415dd475d16c5e2d799bf46367bf20bd77c`.

Le relevé après suppression indiquait les trois branches `0.3.0`, `main` et `emptiesvoids-cloud/0.2.12`. Aucun calcul scientifique, seuil, résultat historique ou politique d'exécution n'a été modifié.
