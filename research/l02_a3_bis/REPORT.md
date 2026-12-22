> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# L02-A3-bis — six cellules VV3D complétées

**Disposition : campagne native complète sur le cube manufacturé, sans promotion de qualification.** Les six cellules auparavant non invoquées ont chacune consommé une invocation publique et retourné `status=PASS`. Avec les six états A3 préservés, les douze états API sont disponibles. Les deux ordres prescrits sur chacune des deux transitions sont satisfaits pour les quatre familles. Au niveau 3, TET10, HEX8 et HEX20 satisfont les quatre limites de précision ; TET4 échoue toujours sur l'énergie scalaire : **0,061536068627070124 > 0,05**. Ses autres limites de niveau 3 et les ordres proposés sont satisfaits dans la portée diagnostique de son contrat propre. Ces faits ne changent aucun statut de qualification ni WARNING antérieur.

![Convergence VV3D selon les DDL totaux et libres](convergence.png)

## Douze cellules et quatre erreurs

Les valeurs sont les erreurs relatives Q12, sans dimension. `e_u` est l'erreur L² de déplacement, `e_E` l'erreur en norme d'énergie, `e_s` l'erreur de l'énergie scalaire et `e_sigma` l'erreur L² des contraintes **reconstruites depuis le déplacement natif** par le post-traitement indépendant. Ce lot ne vérifie pas le champ de contraintes récupéré ou exporté nativement par QF. Le statut API ne constitue pas un verdict de précision ou de qualification.

| Famille | Niv. | Éléments / DDL totaux / libres | Origine | API | e_u | e_E | e_s | e_sigma |
|---|---:|---:|---|---|---:|---:|---:|---:|
| TET4 | 1 | 48 / 81 / 3 | A3-bis | PASS | 0,660635770 | 0,791694127 | 0,626779590 | 0,788912729 |
| TET10 | 1 | 48 / 375 / 81 | A3-bis | PASS | 0,124003838 | 0,293721556 | 0,086272352 | 0,288421500 |
| HEX8 | 1 | 8 / 81 / 3 | A3-bis | PASS | 0,270078182 | 0,461206927 | 0,212711829 | 0,461206927 |
| HEX20 | 1 | 8 / 243 / 21 | A3-bis | PASS | 0,041403238 | 0,124156935 | 0,015414944 | 0,123132047 |
| TET4 | 2 | 384 / 375 / 81 | A3-bis | PASS | 0,250934579 | 0,470144971 | 0,221036294 | 0,465771919 |
| TET10 | 2 | 384 / 2 187 / 1 029 | A3 | PASS | 0,016770630 | 0,086921981 | 0,007555431 | 0,085712617 |
| HEX8 | 2 | 64 / 375 / 81 | A3-bis | PASS | 0,067633377 | 0,226678946 | 0,051383344 | 0,226353633 |
| HEX20 | 2 | 64 / 1 275 / 405 | A3 | PASS | 0,004935186 | 0,024395268 | 0,000595129 | 0,024211172 |
| TET4 | 3 | 3 072 / 2 187 / 1 029 | A3 | PASS ; e_s FAIL | 0,074416128 | 0,248064646 | **0,061536069** | 0,246877631 |
| TET10 | 3 | 3 072 / 14 739 / 10 125 | A3 | PASS | 0,002052301 | 0,023280502 | 0,000541982 | 0,023142967 |
| HEX8 | 3 | 512 / 2 187 / 1 029 | A3 | PASS | 0,017116214 | 0,113317163 | 0,012840780 | 0,113254376 |
| HEX20 | 3 | 512 / 8 019 / 4 557 | A3 | PASS | 0,000609086 | 0,005817087 | 0,000033839 | 0,005794864 |

Chaque ligne provient d'une seule tentative native de sa campagne ; aucun des six états A3 n'a été recalculé. Les valeurs complètes, empreintes des fichiers primaires, paramètres observés et contrôles de chaque cellule sont dans [results.json](results.json) et les archives. Les copies JSON lisibles du dépôt utilisent des fins de ligne LF ; les octets originaux des sorties et leurs empreintes sont conservés dans les archives. Les limites de précision s'appliquent au niveau 3, pas à chaque ligne intermédiaire.

## Ordres et critères fixés

`p = log2(e_n / e_2n)`. Tous les ordres affichés passent leur minimum. Les valeurs de TET4 restent diagnostiques selon son contrat propre, sans lui attribuer la qualification des trois autres familles.

| Famille | p_u 1→2 | p_u 2→3 | Minimum p_u | p_E 1→2 | p_E 2→3 | Minimum p_E |
|---|---:|---:|---:|---:|---:|---:|
| TET4 | 1,396544 | 1,753624 | 1,2 | 0,751837 | 0,922390 | 0,7 |
| TET10 | 2,886376 | 3,030622 | 2,1 | 1,756656 | 1,900599 | 1,4 |
| HEX8 | 1,997570 | 1,982372 | 1,2 | 1,024764 | 1,000284 | 0,7 |
| HEX20 | 3,068567 | 3,018387 | 2,1 | 2,347492 | 2,068233 | 1,4 |

Les quatre limites L3 `(e_u,e_E,e_s,e_sigma)` sont `(0,10 ; 0,35 ; 0,05 ; 0,35)` pour TET4 et HEX8 et `(0,03 ; 0,15 ; 0,05 ; 0,15)` pour TET10 et HEX20 ; elles correspondent au manifeste A3 antérieur. Les erreurs diminuent aux deux raffinements, mais trois points et deux pentes ne démontrent pas à eux seuls un régime asymptotique général. La comparaison numérique A3 à ses six sidecars historiques donne un écart absolu maximal de 1,08×10⁻¹⁴ pour les quatre erreurs ; pour TET4 L3, l'écart de `e_s` est −1,46×10⁻¹⁵ par rapport à `0,06153606862707159`. Cet accord ne prouve pas l'identité générale des opérateurs ni la validité de tous les exports.

## Contrat commun et prévol

Les douze cellules utilisent la même wheel SHA-256 `1345ad2eb9ec1ae5c7f722d7e55d5bfdceba0f7d3d21709fa40e5350d8a9fce8`, le cube unité, E = 10⁶ Pa, ν = 0,30, les six faces bloquées et `u*=(0,0,10⁻⁴ sin(πx) sin(πy) sin(πz))`. Les trois composantes de la charge volumique proviennent de l'oracle historique indépendant ; charges et erreurs utilisent Q8/Q12, sans construire de charges à partir de la rigidité ou du résultat testé. Les maillages et leur empreinte sont ceux d'A3. Le prévol sans appel `solve_model` a reconstruit les six modèles, recompté nœuds, éléments, DDL, appuis et maillages, et repris les contrôles historiques d'orientation, Jacobiennes et équivalence synthétique des calculs de charge et post-traitement. Les réservations A3 portaient zéro tentative pour ces six cellules et restent intactes.

Les douze sorties indiquent une méthode demandée et utilisée `direct`, un backend demandé `auto`, le backend effectif SciPy, sans fallback, et un garde résiduel natif de 10⁻⁷. Les six nouveaux modèles utilisent les paramètres par défaut inchangés, le profil `engineering`, `solve_model(..., enforce_policy=True)` et un seul fil BLAS. Aucun `assume_spd` ni contournement de politique n'a été ajouté. Le raffinement direct optionnel est resté à son paramètre par défaut ; les corrections internes natives ne sont pas désactivées. Le nombre d'invocations publiques, et non celui d'éventuelles opérations internes, constitue le budget.

L'analyse statique des chemins de cette baseline prévoit le contrôle de rang réduit pour les modèles d'au plus 180 DDL totaux, le diagnostic SPD jusqu'à 256 DDL libres et l'audit dense pour chaque matrice carrée éligible d'ordre au plus 200. Pour les six modèles autorisés, ces tableaux sont de dimension au plus 81×81, soit 52 488 octets pour un unique tableau float64, hors temporaires et mémoire du processus. Les sorties observent pour les six nouveaux cas une recommandation `cg` accompagnée de `positive_definite_evidence=dense_cholesky`, tandis que la méthode utilisée reste `direct`. Les dimensions ci-dessus sont des prédictions statiques de chemins, pas une trace instrumentée de chaque conversion. Le veto général d'A3 était lié à son interdiction des conversions denses ; il a été levé uniquement dans les nouvelles sources A3-bis pour ces six cellules. Les gardes, seuils et sources produit sont inchangés.

## Bilans, coûts et budgets

Sur les douze résultats, tous les contrôles mécaniques prévus passent : maximum du résidu libre relatif `2,09848×10⁻¹⁴`, fermeture de force `3,48230×10⁻¹⁵`, fermeture de moment `6,7568364342×10⁻¹⁶`, identité de travail `8,03723×10⁻¹⁶`, écart maximal des charges Q8/Q12 et résultantes analytiques `1,16300×10⁻¹²`, écart maximal du post-traitement Q8/Q12 `1,43112×10⁻¹¹`. Les appuis sont à zéro. Seuils inchangés : 10⁻⁸ pour résidu et fermetures, 10⁻⁶ pour travail et charges, 10⁻⁴ pour le post-traitement.

La fermeture de force utilise `||F_ext+F_reac||/max(||F_ext||+||F_reac||,10⁻³⁰)` ; celle de moment utilise `||M_ext+M_reac||/max((||F_ext||+||F_reac||) L_ref,10⁻³⁰)` avec `L_ref=1 m`. L'identité de travail est `|2U−W|/max(|2U|,|W|,10⁻³⁰)`. Les numérateurs et dénominateurs sont dans `results.json` ; la longueur explicite ne modifie pas les nombres du cube unité.

| Nouveau cas | Assemblage natif s | Résolution native s | Post Q8/Q12 s | Job total s | Pic commit Mio | Pic RSS observée Mio |
|---|---:|---:|---:|---:|---:|---:|
| TET4 L1 | 0,009 | 0,002 | 0,099 | 2,769 | 169,6 | 136,3 |
| TET10 L1 | 0,086 | 0,007 | 0,168 | 3,482 | 186,4 | 153,3 |
| HEX8 L1 | 0,026 | 0,002 | 0,161 | 2,770 | 170,9 | 136,9 |
| HEX20 L1 | 0,270 | 0,675 | 0,301 | 7,175 | 183,4 | 149,1 |
| TET4 L2 | 0,060 | 0,007 | 0,714 | 4,155 | 187,2 | 154,4 |
| HEX8 L2 | 0,186 | 0,007 | 0,237 | 3,544 | 183,8 | 150,9 |

Le temps natif de résolution peut inclure les opérations internes ; le Job comprend préparation, API et post-traitement. Le commit Job Object est une limite, la RSS une observation échantillonnée. Les jobs ont un plafond de 4 Gio de commit, 256 processus et 1 200 s, sont séquentiels, et ne laissent aucun descendant actif. Les reçus A3 établissent `939,3489903 s` jusqu'au dernier contrôle historique. Le dernier contrôle supervisé de la reprise donne `354,7345878 s` murales depuis son prévol, temps d'attente compris, soit `1 294,0835781 s` cumulées sur 7 200 s et moins de 6 260 s pour A3-bis. Les CI sont extérieures à ce budget. Une première lecture Decimal de vérification des archives publiques a été lancée hors Job : elle n'importait ni solveur ni BLAS ; elle a ensuite été rejouée sous Job Object et son temps est compris dans cette borne murale conservatrice.

## Correctif du superviseur et contre-vérification

Le run historique L01 `49389136044` reste **FAIL** : JUnit mécanique réussi, reçu de supervision incomplet après `FileNotFoundError [WinError 2]`. Le traceback historique n'est pas disponible ; une disparition d'entrée temporaire entre énumération et inspection est un mécanisme probable, pas une reconstruction certaine. `sampled_size` ignore seulement `FileNotFoundError` pour une entrée éphémère et revérifie le dossier surveillé ; une disparition de la racine, une erreur de permission et les autres erreurs significatives restent propagées. Les limites, l'arrêt et la collecte des descendants restent en place. Avant les appels, les tests synthétiques ciblés ont vérifié fichiers et sous-dossiers disparus, énumération, tailles normales, permission et racine disparue ; les tests existants de délai/descendants, mémoire, processus et capture sont passés. Les six fonctions de test du correctif ont été rejouées sur les sources gelées sous Job après la campagne : reçus, JUnit et logs sont archivés. Après ces calculs, le fichier de test du checkout a reçu uniquement une garde de collecte pour ignorer le module Windows sur les autres systèmes ; la version réellement exécutée reste conservée, octet pour octet, dans les sources gelées. Aucun run L01 historique n'a été modifié ni relancé manuellement.

Une relecture séparée a recalculé Q8 par l'ancien post-traitement scalaire depuis chacun des six déplacements A3-bis archivés, avec vérification de connectivité, coordonnées, appuis et résultantes ; l'écart relatif maximal aux métriques Q8 archivées est `3,07×10⁻¹⁴`. La revue des douze tables et ordres utilise aussi des logarithmes `Decimal` en précision 60 et a réussi sur les deux archives publiques. Un agent distinct a préparé ce second script ; son identité de modèle effective n'est pas attestée, donc aucune intervention de Luna High n'est revendiquée. Les relectures partagent les mêmes états et l'oracle historique ; elles ne sont ni une seconde résolution FEM ni une preuve indépendante de l'ensemble de la formulation.

## Sources et rejouabilité

Les scripts ont été formatés puis gelés avant le prévol et les appels : manifeste SHA-256 `eba189648d0b1be1f5bea3c765063c4094da599a2329c1f19f05795c4494eb14`, archive des sources gelées `5891ec455e025d6a3bbc08899bbc111641d20b471f821cb4dcaca2c5e9c736f4`. La baseline produit est `9221c810d1b25f668c22eb4ef34606a7672dfaad`, la tête de preuve A3 `a9dd9ad234e576aa2b8f4b5cb0ba26c699b06e6b`. La wheel exacte a été réutilisée hors checkout depuis l'environnement contrôlé ; `pip check` est passé. Son [inventaire des 569 fichiers produit](wheel-inventory.json) vérifie octet par octet la wheel, la révision Git et l'installation, ainsi que l'inventaire des dépendances. Il est rejouable avec le script gelé `wheel_inventory.py`. Le journal console du build A3 n'a pas été conservé ; cet inventaire ne l'invente pas et ne démontre pas à lui seul l'historique de construction.

L'archive historique A3-bis, non redistribuée dans cette version ([limites de la projection](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md)) a pour SHA-256 `1ddf64ceb42f6f9a2b4255aa91b2d100129a7720875914c74727db928a9dea64`. Elle contient les sources exactes, maillages, manifeste, reçus, états, logs, JUnit, résultats, inventaire et relectures ; les chemins personnels des seuls fichiers texte concernés sont remplacés, avec correspondance des empreintes dans `PUBLIC_REDACTIONS.json`. Chaque membre est vérifié par `SHA256SUMS.json`. L'archive historique A3, non redistribuée dans cette version préservée a pour SHA-256 `f363b374bd94c63f0e6a4edea10f7f3efc5c5b5892e05cd67dba73449d378e51`. L'archive locale complète `[LOCAL_PATH_WITHHELD_001]` contient également la wheel exacte et l'archive A3 complète inchangée ; son SHA-256 est `fa1ee060c664837f07e5df2f3af080f3efda1eae77b2285ce739acfe7674756a`.

Pour rejouer la revue arithmétique sans solveur, extraire séparément les deux archives publiques, vérifier leurs `SHA256SUMS.json`, puis lancer le script gelé `independent_review.py --campaign <extraction-A3> --campaign <extraction-A3-bis>/campaign` avec Python 3.13. La revue Q8 des six nouveaux états se rejoue avec `review.py <extraction-A3-bis>/campaign <FAMILLE-NIVEAU> <sortie.json>` et les dépendances NumPy archivées en inventaire. Ces commandes relisent des états existants : elles ne lancent aucun calcul FEM. Les commandes effectives, nœuds de test et réservations figurent dans les reçus de l'archive complète.

## Suite

Clore A3 dans le domaine effectivement testé du cube manufacturé, avec le FAIL TET4 L3, la limite sur les contraintes natives exportées et la réserve de provenance du build. Préparer séparément L02-B MITC3/MITC4 : matrice d'essais membranes, flexion, cisaillement, distorsion, modes rigides, charges et références indépendantes, avec ses propres contrats, identités et budgets. Aucun calcul L02-B ni J7 n'est lancé ici.
