# Registre final de consolidation de 0.3.0

**État historique.** La décision du 13 décembre 2026 sur les références distantes complète cet instantané. La note opérationnelle relève de l’archivage interne et n’est pas diffusée. Les tableaux ne décrivent pas l’état actuel du serveur.

Revue des deltas sur la base historique de chaque PR. La tête distante de
départ était `8f5c5fb893e0a5afd17563a913c217da629f9861`, après #176 et
#177. Les [instantanés précédents](README_branch_consolidation_030.md)
restent consultables. Ce registre fait foi pour les destinations et les
actions de cette consolidation.

## Décisions sur les treize PR

Le commit `3be48bf80a0396b35e850b4e9a70c719218185ef` porte les adaptations
publiques. Les inventaires [J23–J24](README_j23_j24_original_pr_files.md)
et [J8–J22](README_j8_j22_original_pr_files.md) associent chaque fichier de
delta à une URL au commit d'origine, un blob Git, une taille et un SHA-256.
Les 596 fichiers ont été relus et vérifiés lors de #176/#177. Les
[procédures de récupération](archive_recovery/README.md) sélectionnent les
entrées des rejeux publics.

| PR et base historique | Destination des apports | Action et dépendance restante |
| --- | --- | --- |
| [#150](https://github.com/emptiesvoid-cloud/QF_solver/pull/150) J24B, `main` | Les quatre jeux maillage/configuration/charges sont identiques dans 0.3.0. Le générateur public conserve le traitement des états et vérifie le ZIP avec son contrat interne. Les contrats 001/002, contrôleurs et tests de campagne, préflights, journaux, checkpoints et visuels restent dans l'archive #176. | Clôturée avec référence à #173 pour télécharger le ZIP et à #176 pour les 34 fichiers originaux. `PYTEST_FAILED / INCONCLUSIVE` (001), le résultat H1–H4 (002) et le `WARNING` général restent propres aux exécutions historiques. |
| [#152](https://github.com/emptiesvoid-cloud/QF_solver/pull/152) J24C/D, #150 | Les routines de diagnostic d'arêtes et de courbure sont reprises avec chemins d'entrée et de sortie explicites. Le protocole prospectif H1, les rapports, les figures, les CSV et les diagnostics d'origine restent dans #176. | Clôturée. Rejeu public dépendant du ZIP de #173 et, pour J24D, de la sortie J24C. Sensibilité H1 prospective sans exécution. |
| [#149](https://github.com/emptiesvoid-cloud/QF_solver/pull/149) J23, `main` | Le deck Abaqus est identique. Les scripts de préparation, extraction ODB et comparaison ajoutent les chemins externes et vérifient les identités de nœuds, réactions et temps. Le modèle et les historiques nécessaires sont récupérables par #169. Le contrat original, l'animation, les checkpoints et le dossier de référence sont dans #176. | Clôturée. Abaqus reste `NOT_RUN`; une future corrélation requiert un exécutable utilisable, un Data Check et des sorties appariées. La préparation Code_Aster déjà présente est distincte du delta de cette PR. |
| [#142](https://github.com/emptiesvoid-cloud/QF_solver/pull/142) J16, #141 | `residual_guard_analysis.py` et son test sont identiques dans 0.3.0, comme le traceur de #141. Les essais multiprécision, l'équilibration/raffinement, les campagnes 6×6/8×8/10×10 et l'agrégateur restent avec leurs contrats et reçus fixes. Les figures et les tableaux agrégés sont consultables dans #177. | Clôturée. #169 récupère les trois systèmes J16 requis par J22. Les résultats près des pics restent rejetés par le garde. |
| [#143](https://github.com/emptiesvoid-cloud/QF_solver/pull/143) J17, `main` | `research/j17/exact_residual.py` prolonge le vérificateur de valeurs représentées avec CSR complexe et budgets, et intègre la validation de scalaires de #146. Le script J17 compare 15 lignes exactes, multiprécision et garde sur les matrices 175×175. Le rapport, les entrées, la correction du libellé et la galerie sont conservés dans #177. J22 contrôle une sélection de vecteurs stockés avec provenance et contrat public. | Clôturée. Une éventuelle adoption côté production exigerait une démonstration de la borne complexe pour le noyau CSR utilisé et des critères indépendants d'erreur avant. Les résultats exacts sur données représentées gardent leur portée d'origine. |
| [#144](https://github.com/emptiesvoid-cloud/QF_solver/pull/144) J18, #143 | Le vérificateur public traite le CSR complexe et retourne `INCONCLUSIVE` aux limites. Le script J18 reconstruit et résout des systèmes et compare l'arrondi du résidu du garde. Ces opérations, les contrats et les trois `GUARD_REJECTED` sont conservés dans #177. | Clôturée après #145, base d'origine préservée. La preuve complète de la borne complexe reste requise pour un changement du garde. |
| [#145](https://github.com/emptiesvoid-cloud/QF_solver/pull/145) J19, #144 | `research/j19/checkpoint.py` et des tests sélectionnés sont identiques. La validation des entrées et les budgets sont repris dans le vérificateur public. Les profils de coûts à sorties figées, l'audit, le rejeu de cinq points, ses contrats et ses échecs de harnais 001/002 restent dans #177. | Clôturée. #169 fournit le JSON et le contrat historiques nécessaires à J22. Le `PASS` du runner 003 porte sur l'achèvement, et le garde historique rejette les cinq points. |
| [#147](https://github.com/emptiesvoid-cloud/QF_solver/pull/147) J21, #146 | Superviseur, worker, entrées synthétiques et tests sélectionnés identiques. Le correctif `TypeError` est repris. Les profils synthétiques à sorties fixes, la course RSS, l'erreur d'étiquette de manifeste et leurs journaux sont conservés dans #177. | Clôturée avant cette passe. RSS échantillonné, terminaison au mieux et validation POSIX manquante pour une extension de la portée. |
| [#148](https://github.com/emptiesvoid-cloud/QF_solver/pull/148) J22, #147 | Le contrat public et `archive_provenance.py` prennent une racine d'archive externe et contrôlent les empreintes des données et des dépendances J19/J21. #169 récupère ces entrées. Le contrat figé, les journaux et la comparaison d'origine restent dans #177. | Clôturée avant cette passe. Le préflight des trois cas a réussi dans le lot précédent. L'évaluation supervisée reste hors de cette consolidation. Les trois verdicts historiques restent `GUARD_REJECTED`. |
| [#136](https://github.com/emptiesvoid-cloud/QF_solver/pull/136) J8, `main` | `diagnostics.py` et `recovery.py` reprennent la reconstruction des métriques et la vérification des identités de cas, en lisant les vecteurs sauvegardés. #178 ajoute l'accès aux douze entrées historiques par empreinte. Les solves comparatifs, le contraste de géométrie, le lanceur, ses seuils, reçus et rapports restent dans #177. | Clôturée après la fusion de [#178](https://github.com/emptiesvoid-cloud/QF_solver/pull/178) au commit `8edfc86297ffdb67cc6c031e45eeae3896cca925`. Les deux cas ont fourni leurs 7 et 8 vecteurs dans le rejeu arithmétique. Les `FAIL` J7 restent historiques. |
| [#137](https://github.com/emptiesvoid-cloud/QF_solver/pull/137) J9, #136 | La distorsion à domaine constant, le transitoire Newmark/oracle, la vérification par solve dense et l'outil de préparation des figures restent dans #177 avec les états et reçus figés. Le préparateur lit les sorties et reçus du contrôleur d'origine. Le chemin J10/J11 porte le cas ultérieur de charge fixe. | Clôturée après #138. Le modal J9 reste `PYTEST_FAILED` après refus de budget. L'oracle temporel porte sur les opérateurs semi-discrets QF. |
| [#138](https://github.com/emptiesvoid-cloud/QF_solver/pull/138) J10, #137 | Le transitoire TET10 à charge commune alimente J11 via les données récupérées par #169. Le balayage géométrique HEX8-SRI et son traceur ciblent un état figé et disposent déjà de figures archivées. Le smoke à 12 DDL et son correctif de harnais restent dans #177 avec les deux échecs HEX8 et l'échec modal initial. | Clôturée après #140. Le smoke est une comparaison sur les mêmes opérateurs. L'échec J9 à 108 DDL reste distinct. |
| [#140](https://github.com/emptiesvoid-cloud/QF_solver/pull/140) J11, #138 | Post-traitement HEX8 et référence axiale identiques. Le lecteur pairwise v3 garde la grille corrigée et prend des chemins explicites vers les historiques J10. #169 récupère aussi les états HEX8. Les variantes v1/v2, le montage axial, la reconstruction HEX8, les contrats, les animations et leurs reçus restent dans #177. | Clôturée. Les échecs de harnais et `COMPLETED_EXPLORATORY` de la reprise v3 sont conservés. La série axiale et l'oracle des historiques J10 gardent des périmètres différents. |

## Références distantes

Les suppressions de cette passe ont utilisé une opération atomique et un
bail par SHA. Chaque tête était ancêtre de `0.3.0@8f5c5fb8`. Les PR
ouvertes ont été contrôlées comme bases et comme sources avant
l'opération. L'absence des neuf références a été constatée après
l'opération. Les entrées « supprimée avant cette passe » rapprochent
l'instantané historique du relevé initial.

| Branche distante | SHA contrôlé | Décision et preuve |
| --- | --- | --- |
| `0.3.0` | [`8edfc86297ffdb67cc6c031e45eeae3896cca925`](https://github.com/emptiesvoid-cloud/QF_solver/commit/8edfc86297ffdb67cc6c031e45eeae3896cca925) | Conservée. Tête vérifiée après fusion de #178. |
| `archive/consolidation-030-781c4894` | [`781c48940c158feb7b693bc1d6ff9dca33be6aef`](https://github.com/emptiesvoid-cloud/QF_solver/commit/781c48940c158feb7b693bc1d6ff9dca33be6aef) | Conservée. Sauvegarde du registre au terme de #175. |
| `archive/consolidation-030-afe1217b` | [`afe1217b6745c5a709e3506cf24d694622778c6b`](https://github.com/emptiesvoid-cloud/QF_solver/commit/afe1217b6745c5a709e3506cf24d694622778c6b) | Conservée. Sauvegarde des premiers lots et des objets des anciennes branches fusionnées. |
| `codex/r4-frozen-owner-approved` | [`f9ba2b739fd7b4fe3b2a468798437fe4473f89a4`](https://github.com/emptiesvoid-cloud/QF_solver/commit/f9ba2b739fd7b4fe3b2a468798437fe4473f89a4) | Déjà absente à l'ouverture de cette passe. Commit de l'instantané conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `docs/mitc4-lot07-qualified` | [`0333d2b5abc370b064a2dc2862df02ad5c5be991`](https://github.com/emptiesvoid-cloud/QF_solver/commit/0333d2b5abc370b064a2dc2862df02ad5c5be991) | Déjà absente à l'ouverture de cette passe. Commit de l'instantané conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `docs/pages-current-version-2026-11` | [`9f683707fc1ff6d88d95d069e9617826a3c15161`](https://github.com/emptiesvoid-cloud/QF_solver/commit/9f683707fc1ff6d88d95d069e9617826a3c15161) | Conservée. Source complète de #139. Sélection intégrée par #171. |
| `docs/solid3d-audit-030` | [`f448decdff31a0b1fcaa4e95e3a7de457a35b0b6`](https://github.com/emptiesvoid-cloud/QF_solver/commit/f448decdff31a0b1fcaa4e95e3a7de457a35b0b6) | Déjà absente à l'ouverture de cette passe. Commit de l'instantané conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `emptiesvoids-cloud/0.2.12` | [`06fce7a47d41223955755c34e7238376b3c4a7b5`](https://github.com/emptiesvoid-cloud/QF_solver/commit/06fce7a47d41223955755c34e7238376b3c4a7b5) | Conservée. Corpus WP12/VV3D. #172 vérifie les objets sélectionnés. |
| `fix/0.3.0-conforming-tet-refinement` | [`9341c29f6cc9b8f5debf7b542768319b6d89fba0`](https://github.com/emptiesvoid-cloud/QF_solver/commit/9341c29f6cc9b8f5debf7b542768319b6d89fba0) | Conservée. Delta identique dans 0.3.0. Préservation du commit de #153. |
| `fix/0.3.0-j20-exact-scalar-validation` | [`ab27c564b6d43849078c1498c9f5c19faca58897`](https://github.com/emptiesvoid-cloud/QF_solver/commit/ab27c564b6d43849078c1498c9f5c19faca58897) | Conservée. Source de #146 et base historique de #147. |
| `fix/0.3.0-total-lagrangian-green-stable` | [`927dd4b0e5320b780d6afaccca7eca3a6697c89d`](https://github.com/emptiesvoid-cloud/QF_solver/commit/927dd4b0e5320b780d6afaccca7eca3a6697c89d) | Conservée. Correction portée dans 0.3.0. Préservation du commit de #154. |
| `fix/e01-hash-bound-line-endings` | [`0843df3330055c493ef4117535e95954915b4ea1`](https://github.com/emptiesvoid-cloud/QF_solver/commit/0843df3330055c493ef4117535e95954915b4ea1) | Conservée. Règles LF intégrées. Préservation du commit de #151. |
| `integration/mitc3-membrane-patch-030` | [`52f15b2b995caa2452faa73f4b95b25b0d9273a0`](https://github.com/emptiesvoid-cloud/QF_solver/commit/52f15b2b995caa2452faa73f4b95b25b0d9273a0) | Déjà absente à l'ouverture de cette passe. Commit de l'instantané conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `integration/mitc4-lot07-t2-030` | [`784253b7451dae580853d49135e73283f07a2fa7`](https://github.com/emptiesvoid-cloud/QF_solver/commit/784253b7451dae580853d49135e73283f07a2fa7) | Déjà absente à l'ouverture de cette passe. Commit de l'instantané conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `integration/mitc4-scordelis-lo-soft-40-observations` | [`07cdd265b0bdd7e9a393a5bb7a11b757c0f0983d`](https://github.com/emptiesvoid-cloud/QF_solver/commit/07cdd265b0bdd7e9a393a5bb7a11b757c0f0983d) | Supprimée pendant cette passe. Commit conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `main` | [`be455745f4a1c2cf81cb9448830223107dc39b66`](https://github.com/emptiesvoid-cloud/QF_solver/commit/be455745f4a1c2cf81cb9448830223107dc39b66) | Conservée. Référence de maintenance historique. |
| `owner/mitc4-lot07-40x32` | [`219fb42ac66955574394b1ebcadb839be96c5860`](https://github.com/emptiesvoid-cloud/QF_solver/commit/219fb42ac66955574394b1ebcadb839be96c5860) | Supprimée pendant cette passe. Commit conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `qfusion-method` | [`b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf`](https://github.com/emptiesvoid-cloud/QF_solver/commit/b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf) | Conservée. Corpus utilisé par #169. Le manifeste public référence son commit. |
| `qualification/j7-hex8-l1-native-16` | [`5faf685469b77c164165784e890027a57f9e9044`](https://github.com/emptiesvoid-cloud/QF_solver/commit/5faf685469b77c164165784e890027a57f9e9044) | Supprimée pendant cette passe. Commit conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `research/c48-aster-evidence` | [`d57f63116455a0bbe351b260f125d30e024cd136`](https://github.com/emptiesvoid-cloud/QF_solver/commit/d57f63116455a0bbe351b260f125d30e024cd136) | Supprimée pendant cette passe. Commit conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `research/j7-hexr8-traction-030` | [`b5f2198dea845b81ff3267345a9784003c0cbaab`](https://github.com/emptiesvoid-cloud/QF_solver/commit/b5f2198dea845b81ff3267345a9784003c0cbaab) | Supprimée pendant cette passe. Commit conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `research/j7-l1-16-evidence` | [`66028aa41fb2e6bb4db39458ee150fac74eff96a`](https://github.com/emptiesvoid-cloud/QF_solver/commit/66028aa41fb2e6bb4db39458ee150fac74eff96a) | Supprimée pendant cette passe. Commit conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `valide-element` | [`a687a2fb2ee4d459cb7d4a0c12d9f04960efc35b`](https://github.com/emptiesvoid-cloud/QF_solver/commit/a687a2fb2ee4d459cb7d4a0c12d9f04960efc35b) | Supprimée pendant cette passe. Commit conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `work/0.3.0-j10` | [`0d6b6384c7b334d664e7645d75c8413499b9036f`](https://github.com/emptiesvoid-cloud/QF_solver/commit/0d6b6384c7b334d664e7645d75c8413499b9036f) | Conservée. Source figée de #138, fichiers vérifiés par #177. |
| `work/0.3.0-j11` | [`bf981177f962eab10da572cfbc9cfa2e7b307c9f`](https://github.com/emptiesvoid-cloud/QF_solver/commit/bf981177f962eab10da572cfbc9cfa2e7b307c9f) | Conservée. Source figée de #140, fichiers vérifiés par #177. |
| `work/0.3.0-j16-plotter` | [`15bcc3a34f6323e1e4cb5f09d230ee0b4f3a8841`](https://github.com/emptiesvoid-cloud/QF_solver/commit/15bcc3a34f6323e1e4cb5f09d230ee0b4f3a8841) | Conservée. Source de #141 et base historique de #142. |
| `work/0.3.0-j16-science` | [`36b1bc4c67cdb9d990264864984856c306321f4d`](https://github.com/emptiesvoid-cloud/QF_solver/commit/36b1bc4c67cdb9d990264864984856c306321f4d) | Conservée. Source figée de #142, fichiers vérifiés par #177. |
| `work/0.3.0-j17` | [`bc821cf048ef8d083ef13e00c52d1227ecc2c02f`](https://github.com/emptiesvoid-cloud/QF_solver/commit/bc821cf048ef8d083ef13e00c52d1227ecc2c02f) | Conservée. Source figée de #143, fichiers vérifiés par #177. |
| `work/0.3.0-j18` | [`1f48e54bf287878847635310de178f086d4d4ed1`](https://github.com/emptiesvoid-cloud/QF_solver/commit/1f48e54bf287878847635310de178f086d4d4ed1) | Conservée. Source figée de #144, fichiers vérifiés par #177. |
| `work/0.3.0-j19` | [`8ac97e56fcfe2ff0e5d81c2aab4762c78b05562b`](https://github.com/emptiesvoid-cloud/QF_solver/commit/8ac97e56fcfe2ff0e5d81c2aab4762c78b05562b) | Conservée. Source figée de #145, fichiers vérifiés par #177. |
| `work/0.3.0-j21` | [`06d17854c61c311d593aaa724b3b588b066daff0`](https://github.com/emptiesvoid-cloud/QF_solver/commit/06d17854c61c311d593aaa724b3b588b066daff0) | Conservée. Source figée de #147, fichiers vérifiés par #177. |
| `work/0.3.0-j22` | [`8c3e927a7c7cd51be9a5c2cb76fb72ceabf8b579`](https://github.com/emptiesvoid-cloud/QF_solver/commit/8c3e927a7c7cd51be9a5c2cb76fb72ceabf8b579) | Conservée. Source figée de #148, fichiers vérifiés par #177. |
| `work/0.3.0-j23` | [`c4ce0c8dee95c557d10832076531238cb3ecee1e`](https://github.com/emptiesvoid-cloud/QF_solver/commit/c4ce0c8dee95c557d10832076531238cb3ecee1e) | Conservée. Source figée de #149, fichiers vérifiés par #176. |
| `work/0.3.0-j24b-targeted` | [`de3f39c536da73cf43cd19bae58b27a78bb528b2`](https://github.com/emptiesvoid-cloud/QF_solver/commit/de3f39c536da73cf43cd19bae58b27a78bb528b2) | Conservée. Source figée de #150, fichiers vérifiés par #176. Dépendance directe de la récupération #173. |
| `work/0.3.0-j24d` | [`9970fcbaa949166ef01f1b88e7f70bbb529481dd`](https://github.com/emptiesvoid-cloud/QF_solver/commit/9970fcbaa949166ef01f1b88e7f70bbb529481dd) | Conservée. Source figée de #152, fichiers vérifiés par #176. |
| `work/0.3.0-j5c-clean` | [`65925d0ff4fae1114c858a77ad024b9c5123a42a`](https://github.com/emptiesvoid-cloud/QF_solver/commit/65925d0ff4fae1114c858a77ad024b9c5123a42a) | Conservée. Contrats, résultats et errata de #135. Port sélectif #170. |
| `work/0.3.0-j8` | [`737538d8a72e2a5d55d1bfc7a37b09d3e8a44776`](https://github.com/emptiesvoid-cloud/QF_solver/commit/737538d8a72e2a5d55d1bfc7a37b09d3e8a44776) | Conservée. Source figée de #136, fichiers vérifiés par #177. |
| `work/0.3.0-j9` | [`8183d4eb74c6ad56ffb03fad62642ffd7cd6b0c9`](https://github.com/emptiesvoid-cloud/QF_solver/commit/8183d4eb74c6ad56ffb03fad62642ffd7cd6b0c9) | Conservée. Source figée de #137, fichiers vérifiés par #177. |
| `work/0.3.0-p0-ci-distribution` | [`c847c5d6da53775aad939dd760138756a491c266`](https://github.com/emptiesvoid-cloud/QF_solver/commit/c847c5d6da53775aad939dd760138756a491c266) | Déjà absente à l'ouverture de cette passe. Commit de l'instantané conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `work/030-consolidation-0212` | [`70f8da4e48eebb04bc8da9aca29ceeb728bb8058`](https://github.com/emptiesvoid-cloud/QF_solver/commit/70f8da4e48eebb04bc8da9aca29ceeb728bb8058) | Déjà absente à l'ouverture de cette passe. Commit de l'instantané conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `work/030-consolidation-archives` | [`a1e3ccbe2b70ca612d637cbd82ee54938fa694ec`](https://github.com/emptiesvoid-cloud/QF_solver/commit/a1e3ccbe2b70ca612d637cbd82ee54938fa694ec) | Déjà absente à l'ouverture de cette passe. Commit de l'instantané conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `work/030-consolidation-archives-j8-j22` | [`d69d56231609c2b1b29252dbfe25bfc0dddff0cd`](https://github.com/emptiesvoid-cloud/QF_solver/commit/d69d56231609c2b1b29252dbfe25bfc0dddff0cd) | Supprimée pendant cette passe. Commit conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `work/030-consolidation-docs` | [`83f6eb4228c3e8496ab68a369f0f7d4356e652b8`](https://github.com/emptiesvoid-cloud/QF_solver/commit/83f6eb4228c3e8496ab68a369f0f7d4356e652b8) | Déjà absente à l'ouverture de cette passe. Commit de l'instantané conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `work/030-consolidation-j24-archive` | [`900929c13141888e70777192fc82165aa0b7134f`](https://github.com/emptiesvoid-cloud/QF_solver/commit/900929c13141888e70777192fc82165aa0b7134f) | Déjà absente à l'ouverture de cette passe. Commit de l'instantané conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `work/030-consolidation-j5c` | [`ee195f456bb2e73cb74be7bb2fb758e76db04f4c`](https://github.com/emptiesvoid-cloud/QF_solver/commit/ee195f456bb2e73cb74be7bb2fb758e76db04f4c) | Déjà absente à l'ouverture de cette passe. Commit de l'instantané conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `work/030-consolidation-remaining` | [`ce2d0bb3b9207377a0654a3b95e89eedc15da9b3`](https://github.com/emptiesvoid-cloud/QF_solver/commit/ce2d0bb3b9207377a0654a3b95e89eedc15da9b3) | Supprimée pendant cette passe. Commit conservé dans [0.3.0 avant le port](https://github.com/emptiesvoid-cloud/QF_solver/tree/8f5c5fb893e0a5afd17563a913c217da629f9861). |
| `work/030-j8-archive-recovery` | [`d84e5c7735178a84f7793f8365454f5765d25b72`](https://github.com/emptiesvoid-cloud/QF_solver/commit/d84e5c7735178a84f7793f8365454f5765d25b72) | Port #178 fusionné. Référence conservée pour la traçabilité du port. |

## Branches et worktrees locaux

Le relevé privé de la machine d'origine couvre 625 références locales
regroupées en 597 têtes distinctes, dont 16 groupes d'alias. 142 têtes
étaient atteignables depuis une branche distante du relevé initial.
Parmi les 455 autres, 264 sont ancêtres d'une autre tête locale et 191
sont des têtes de développement locales sans descendant parmi les
branches locales. 571 commits sont propres à un seul groupe de tête.
872 commits sont partagés entre plusieurs groupes sans être atteignables
depuis le relevé distant. Ces décomptes portent sur les identités Git. La comparaison des arbres
indique un arbre identique à celui d'une autre tête locale pour 28 têtes.
51 têtes locales hors de l'ascendance distante partagent le même arbre
qu'un commit distant.

Le fichier privé `branches-locales.json` donne pour chaque branche son
nom, son SHA, son upstream, les têtes descendantes, les commits propres,
la présence d'un worktree et la décision de conservation. Il rattache les
historiques communs aux groupes de têtes dépendants. Les noms et les
chemins de ces environnements locaux sont conservés dans ce fichier.
Sur 657 worktrees, 592 ont un état Git propre, 64 contiennent des
modifications ou fichiers non suivis, et un worktree détaché sur D: est
inaccessible. Son SHA reste enregistré dans Git. Son répertoire et son
enregistrement de worktree ont été laissés en place. Seul un retour
d'accès à l'emplacement permettrait de vérifier ses fichiers hors Git.

Aucune nouvelle campagne FEM, aucun nouveau calcul spectral et aucune
évaluation J22 pendant cette consolidation. Les opérations d'archivage
et de clôture préservent les verdicts historiques.
