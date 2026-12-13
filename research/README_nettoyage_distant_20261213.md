# Nettoyage des références distantes — 13 décembre 2026

**État opérationnel ultérieur :** voir la [décision d'archivage des sept branches](README_archivage_sept_branches_20261213.md). Le tableau ci-dessous reste l'instantané historique de cette première opération.

Cette décision complète [le registre final précédent](README_consolidation_finale_030.md), dont les tableaux sont des instantanés historiques. Pour les références ci-dessous, elle prévaut sur les mentions antérieures « conservée ». Aucun worktree, fichier ou branche locale préexistante n'a été modifié.

La première lecture a relevé 28 branches et aucune PR ouverte ; toutes les têtes candidates correspondaient aux SHA du mandat. Pendant la préparation, les deux références du groupe A sont devenues absentes avant notre opération, sans que nous les ayons supprimées. Les 16 autres ont été supprimées en une opération Git atomique avec un bail explicite sur chaque SHA. Une seconde lecture avant l'opération ne montrait aucune PR ouverte.

## Décisions et preuves

Chaque lien compare la tête candidate au commit de la référence conservée : son ancêtre commun est la tête candidate et le nombre de commits en retard est nul. Les 18 relations ont également été vérifiées par `git merge-base --is-ancestor` dans le dépôt restauré depuis la sauvegarde.

| Ancienne référence | SHA | Référence conservant l'historique | Action | Preuve |
| --- | --- | --- | --- | --- |
| `work/030-consolidation-final-view` | `568ae5b039d3a9846770241bedb5b7bf8c6ce9a1` | `0.3.0` | Déjà absente avant notre opération | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/568ae5b039d3a9846770241bedb5b7bf8c6ce9a1...98ee70c9f03d14b7b655c2aed279b2593445d08a) |
| `work/030-j8-archive-recovery` | `d84e5c7735178a84f7793f8365454f5765d25b72` | `0.3.0` | Déjà absente avant notre opération | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/d84e5c7735178a84f7793f8365454f5765d25b72...98ee70c9f03d14b7b655c2aed279b2593445d08a) |
| `docs/pages-current-version-2026-11` | `9f683707fc1ff6d88d95d069e9617826a3c15161` | `qfusion-method` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/9f683707fc1ff6d88d95d069e9617826a3c15161...b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf) |
| `fix/e01-hash-bound-line-endings` | `0843df3330055c493ef4117535e95954915b4ea1` | `qfusion-method` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/0843df3330055c493ef4117535e95954915b4ea1...b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf) |
| `fix/0.3.0-conforming-tet-refinement` | `9341c29f6cc9b8f5debf7b542768319b6d89fba0` | `qfusion-method` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/9341c29f6cc9b8f5debf7b542768319b6d89fba0...b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf) |
| `work/0.3.0-j8` | `737538d8a72e2a5d55d1bfc7a37b09d3e8a44776` | `qfusion-method` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/737538d8a72e2a5d55d1bfc7a37b09d3e8a44776...b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf) |
| `work/0.3.0-j9` | `8183d4eb74c6ad56ffb03fad62642ffd7cd6b0c9` | `qfusion-method` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/8183d4eb74c6ad56ffb03fad62642ffd7cd6b0c9...b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf) |
| `work/0.3.0-j10` | `0d6b6384c7b334d664e7645d75c8413499b9036f` | `qfusion-method` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/0d6b6384c7b334d664e7645d75c8413499b9036f...b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf) |
| `work/0.3.0-j11` | `bf981177f962eab10da572cfbc9cfa2e7b307c9f` | `qfusion-method` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/bf981177f962eab10da572cfbc9cfa2e7b307c9f...b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf) |
| `work/0.3.0-j16-plotter` | `15bcc3a34f6323e1e4cb5f09d230ee0b4f3a8841` | `qfusion-method` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/15bcc3a34f6323e1e4cb5f09d230ee0b4f3a8841...b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf) |
| `work/0.3.0-j16-science` | `36b1bc4c67cdb9d990264864984856c306321f4d` | `qfusion-method` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/36b1bc4c67cdb9d990264864984856c306321f4d...b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf) |
| `work/0.3.0-j23` | `c4ce0c8dee95c557d10832076531238cb3ecee1e` | `qfusion-method` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/c4ce0c8dee95c557d10832076531238cb3ecee1e...b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf) |
| `work/0.3.0-j17` | `bc821cf048ef8d083ef13e00c52d1227ecc2c02f` | `work/0.3.0-j22` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/bc821cf048ef8d083ef13e00c52d1227ecc2c02f...8c3e927a7c7cd51be9a5c2cb76fb72ceabf8b579) |
| `work/0.3.0-j18` | `1f48e54bf287878847635310de178f086d4d4ed1` | `work/0.3.0-j22` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/1f48e54bf287878847635310de178f086d4d4ed1...8c3e927a7c7cd51be9a5c2cb76fb72ceabf8b579) |
| `work/0.3.0-j19` | `8ac97e56fcfe2ff0e5d81c2aab4762c78b05562b` | `work/0.3.0-j22` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/8ac97e56fcfe2ff0e5d81c2aab4762c78b05562b...8c3e927a7c7cd51be9a5c2cb76fb72ceabf8b579) |
| `fix/0.3.0-j20-exact-scalar-validation` | `ab27c564b6d43849078c1498c9f5c19faca58897` | `work/0.3.0-j22` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/ab27c564b6d43849078c1498c9f5c19faca58897...8c3e927a7c7cd51be9a5c2cb76fb72ceabf8b579) |
| `work/0.3.0-j21` | `06d17854c61c311d593aaa724b3b588b066daff0` | `work/0.3.0-j22` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/06d17854c61c311d593aaa724b3b588b066daff0...8c3e927a7c7cd51be9a5c2cb76fb72ceabf8b579) |
| `work/0.3.0-j24b-targeted` | `de3f39c536da73cf43cd19bae58b27a78bb528b2` | `work/0.3.0-j24d` | Supprimée avec bail | [ascendance](https://github.com/emptiesvoid-cloud/QF_solver/compare/de3f39c536da73cf43cd19bae58b27a78bb528b2...9970fcbaa949166ef01f1b88e7f70bbb529481dd) |

## Sauvegarde et contrôles

La sauvegarde Git autonome `E:/QF-remote-cleanup-20261213/remote-heads.bundle` contient les objets et l'historique des 26 branches présentes lors de sa création. Les deux têtes du groupe A y sont accessibles par l'ascendance de `0.3.0`. Son SHA-256 est `ad67ebc4de26dcb7921f08b256933197425dee12709dff89db9a006197dab087` (424792619 octets). `git bundle verify`, une restauration dans un dépôt vierge, `git fsck --full --no-reflogs` et les 18 contrôles d'ascendance ont réussi. Le manifeste local `E:/QF-remote-cleanup-20261213/manifest.json` consigne les identités et références de conservation.

La lecture après suppression confirmait dix branches : `0.3.0`, `main`, `qfusion-method`, `work/0.3.0-j22`, `work/0.3.0-j24d`, `work/0.3.0-j5c-clean`, `fix/0.3.0-total-lagrangian-green-stable`, `emptiesvoids-cloud/0.2.12`, `archive/consolidation-030-afe1217b` et `archive/consolidation-030-781c4894`. Leurs SHA étaient inchangés à cette lecture. Les références conservées contiennent donc toujours les anciennes têtes vérifiées.

Les manifestes de récupération et inventaires examinés utilisent des URL épinglées à des commits complets, non des noms de branches candidates. Le descriptif J24B a été clarifié en conséquence. Les verdicts et résultats scientifiques historiques sont inchangés ; aucun calcul scientifique n'a été exécuté.
