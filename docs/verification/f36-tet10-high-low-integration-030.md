# Revue locale d’intégration TET10 high/low pour QF Solver 0.3.0

## Décision

**A — Prêt pour intégration serveur expérimentale**, avec activation explicite. Le code distribué est identique à celui qui a exécuté HL01–HL08. La campagne vaut `PASS_DEVELOPMENT` dans le périmètre des témoins. Une qualification scientifique de release relève de la procédure `QUALIFICATION_RELEASE`.

## Ascendance et périmètre

| Élément | Identité vérifiée |
|---|---|
| Tête distante `origin/0.3.0` | `47767e67ff996c94ef81adf67874fce26f071d6e` |
| Branche d’intégration locale | `emptiesvoids-cloud/f36-high-low-integration-030` |
| Profil exact supervisé | `f2f641301e5beeb2a4a54e6dfbd73af0e582d682` |
| Arithmétique high/low dans Newton et l’assemblage | `2c2e512b4a34ed457f36156be2ba240c75c96ef7` |
| Transition de checkpoint explicite | `5099328b9360d58bb8b97bdd34aee3dcbb85f222` |
| Candidat effectivement exécuté et base immédiate de cette revue | `f5e894cc8cd3ebf1ecd1e592051693e4e51fb21f` |
| Contrôleur externe de la campagne | `149f788aba7d2df45197ce840a4d04857455edb1` |
| Manifeste global | SHA-256 `d5e0f96d8c251349cf6596f30ffe6562df572b0ab2290e381e6c8df677fac300` |
| Rapport de campagne | SHA-256 `d81a03e22bb47c0273e909213f74144489aaa77cfedcf743560a7743c534c636` |

La tête relevée par `git ls-remote` est déjà le parent du lot. La branche locale reprend les quatre commits dans leur ascendance native. Le diff de port compte 14 fichiers Python produit, quatre fichiers de tests et une note de vérification. La présente revue ajoute seulement ce document. Le diff des noyaux élémentaires, des matériaux, du garde historique dans `core/solvers/linear.py`, des registres de qualification et de `pyproject.toml` est vide. Les contrôleurs de campagne, préflights, réservations, ledgers et contrats HL restent dans leur espace de recherche.

## Audit du code produit

| Sujet | Contrôle effectué |
|---|---|
| Activation et route historique | La compensation, le prédicteur et le complément exact restent désactivés dans une configuration ordinaire. Les routes actuelles hors périmètre refusent les options incompatibles. Le chemin binary64 continue de transmettre le vecteur nodal à l’assemblage et le couple de mots reste propre à la branche compensée. |
| Prédicteur sécant | Les deux états acceptés sont vérifiés et copiés. Le rapport est calculé à partir des facteurs absolus et de l’écart des deux charges sources. La direction combine la soustraction du mot haut, son erreur d’arrondi et l’écart des mots bas. Le prédicteur construit un essai distinct de l’état accepté. Les reprises refusent un état incompatible avec les déplacements imposés nuls. |
| Évaluation mécanique | `DisplacementPair.local` forme les différences relatives à un nœud en tenant compte des deux mots. L’assemblage, l’énergie, les forces, la tangente, les champs et det(F) emploient cette même représentation locale. La loi mécanique, les points et poids Hammer4 restent les mêmes. |
| Recherche linéaire et promotion | Chaque alpha évalue un essai indépendant construit depuis la paire courante. Le même essai alimente le contrôle de résidu et de det(F). La correction autorisée copie la paire complète dans l’essai Newton. La transaction promeut l’état après convergence et conserve le dernier état accepté après refus. Une recherche linéaire active et la convergence par résidu sont requises en mode compensé. |
| Checkpoints et post-traitement | Le format NPZ v2 lie les deux mots via le composant `tet10_displacement_low_v1`. Reprise vérifiée par identité, charge, acceptation, finitude, normalisation et appuis. Le schéma générique décrit un segment par deux checkpoints et une borne sur la grille absolue du modèle. La promotion d’un état attesté binary64 exige un accord explicite. Les checkpoints v1 restent lisibles selon leur contrat historique. `displacements` expose le mot haut et le mot bas est accessible dans `solver.tet10_displacement_low_v1` et dans le checkpoint. |
| Contrôle exact supervisé | Seul `REJECTED_BOUND` éligible au seuil historique de 1e-7 peut déclencher le complément. Le verdict du garde est conservé. Le vérificateur lie les valeurs de A, b, x, la structure, les types, le seuil et le profil. Le contrôle complémentaire et son budget de 8 par défaut, au plus 48 par appel, restent distincts de la politique de campagne. Absence de psutil, délai, réponse incohérente ou FAIL maintiennent le refus. |
| Enveloppe F36 | Le profil explicite `f36_hammer4` exige Newton géométrique TET10 à pas fixes avec SciPy, sans contact, sans raffinement direct et avec Hammer4. Plafonds de 12 000 DDL, 1 000 000 de termes, 512 par ligne et 16 Mio d’entrées. Le parent impose 20 s et surveille un RSS échantillonné de 192 Mio. Le profil standard garde 4 096 DDL et 300 000 termes. |

## Preuves de campagne et transférabilité

La revue en lecture seule a recalculé les SHA des 19 contrats, les références incluses dans le manifeste, les contenus des 19 inventaires et les empreintes des préflights. Elle a suivi les dépendances entre archives et vérifié les identités de demande, la réservation initiale à partir du ledger conservé, le marqueur de prise en charge et les limites supervisées. Le contrôleur d’origine a validé chaque archive. La revue a relu tous les NPZ attendus, appliqué les critères numériques gelés aux mesures restaurées et recalculé les comparaisons terminales avec les références. Les tableaux de l’archive Code_Aster, ses charges et la présence du MED ont été contrôlés. Le rapport complet se trouve dans `campaign-report.md` et le détail des 19 contrats dans `contract-results.csv`, associés au manifeste ci-dessus.

Les 19 processus et archives passent. Les statuts Newton sont 13 `CONVERGED`, trois `PAUSED` aux frontières prévues et trois `NOT_APPLICABLE`. Le ledger totalise 193 contrôles réservés et 37 exécutés et débités. Le profil F36 passe sur le triplet capturé après `REJECTED_BOUND`, avec un résidu exact relatif de 7,6347434e-9 et une borne historique de 1,7315456e-6. Le témoin C24 HL06 conserve ses 36 rejets de borne et les 36 PASS exacts complémentaires. Le juge de l’archive a réutilisé le validateur et les critères de campagne. L’indépendance mécanique repose sur les cas analytiques et les références externes identifiées dans la matrice.

L’arbre Git `src` est `8401c41bb2b122eba7d6b079bd5bebba3c86b111`. L’inventaire des 516 fichiers sources du worktree reproduit le SHA-256 gelé `b0fa000bfd5ac60945f7dc855a1b462c82a7e6d80a81b53a94ab3cd1cdd8c20a`. Les 600 membres décompressés de la wheel reconstruite sont identiques, octet pour octet, à ceux de la wheel utilisée par la campagne. Les preuves existantes s’appliquent directement à cette branche et à son périmètre, sans confirmation FEM due au port. Pour un futur changement de noyau ou d’assemblage, cibler HL01, HL02, HL03, HL04 et HL07. Pour un futur changement de promotion, de prédicteur ou de schéma, cibler HL02, HL05, HL06 et HL08. Une modification de l’éligibilité ou de la supervision exacte appelle HL05-exact et HL06 ainsi que les tests de refus. Toute extension de ce périmètre passe par un contrat distinct.

## Matrice consolidée

| Fonctionnalité ou témoin | État sur cette branche | Mesure et portée |
|---|---|---|
| HL01 traction StVK homogène | Validé sur témoin en binary64 et high/low | Écart maximal à la solution analytique inférieur à 3,6e-17 m. |
| HL02 flexion C24 et prédicteur | Expérimental, validé au segment porté | Reprise terminale à p = 1,5, écart maximal à DOLFINx Hammer4 de 1,46e-15 m. Résidu restauré à 3,94e-10 avec les deux mots et 7,40e-10 avec le mot haut. |
| HL03 torsion | Validé sur témoin en binary64 et high/low | Écart relatif QF/Code_Aster de 7,47e-6 sur le déplacement et 1,23e-4 sur Cauchy aux points communs. Code_Aster résout avec FPG5 et les champs communs sont réévalués avec l’opérateur QF Hammer4. |
| HL04 géométrie distordue et champ affine manufacturé | Validé sur témoin en binary64 et high/low | Écart maximal à l’analytique inférieur à 8,4e-17 m. Le témoin couvre des tets droits distordus. |
| HL05 transition générique F36, prédicteur et checkpoints compensés | Expérimental, validé pour 1507 → 1630 | 10 584 mots bas non nuls. Résidu relatif restauré de 6,81e-11 avec les deux mots contre 1,36e-9 avec le mot haut seul au seuil Newton de 1e-9. Écart de flèche de 0,335 µm avec la référence Code_Aster à même charge. |
| HL05-exact et HL06 complément exact | Expérimental, validé sur les appels observés | Triplet F36 capturé en rejeu à 10 584 DDL et 753 342 termes. HL06 démontre le chemin standard de correction dans Newton pour C24. Dans la reprise physique F36 HL05, le garde a accepté directement les quatre corrections. |
| HL06 reprise historique | Validé pour la reprise C24 binary64 | Écart nodal nul à l’archive à l’étape 24, avec arrêt prévu. |
| HL07 objectivité à état fixé | Validé pour les mouvements testés | Écart de covariance tangentielle inférieur à 1e-12 dans les deux modes. |
| HL08 promotion, sauvegarde et restauration | Validé pour le parcours témoin dans les deux modes | Égalité bit à bit des champs et des mots disponibles entre le parcours continu et le parcours avec reprise. |
| Extension scientifique | Non qualifiée | Contact, histoire matériau, chargement suiveur, déplacements imposés non nuls, schémas adaptatifs internes et autres éléments sortent du périmètre évalué. Absence de conclusion générale sur les maillages courbes, le raffinement, les performances et la stabilité. |

La campagne F36 à p = 1,5 sur la branche de recherche garde sa provenance. La wheel intégrée a relu et évalué à déplacement fixé les états F36 1630, 3745 et 3768 et les états C24 3780, 4680 et 5760. Les forces internes F36 reproduisent les tableaux capturés et l’écart de tangente au terminal est nul. Le résidu F36 terminal restauré est de 5,19e-11 avec les deux mots et de 1,085e-9 avec le mot haut seul. L’écart maximal des réactions d’appui au terminal C24 est de 0 N. Les réévaluations de ces réactions utilisent l’opérateur QF. Le parcours indépendant DOLFINx F36/Hammer4 reste arrêté à son douzième incrément. La référence F36 Code_Aster à p = 1,5 emploie FPG5.

## Tests et packaging

- **231 tests réussis**, aucun écart ni exclusion implicite dans la sélection. Les fonctions qui résolvent des problèmes FEM dans le module de checkpoint n’ont pas été sélectionnées. Les tests de parcours Newton utilisent des opérateurs algébriques, les tests du TET10 évaluent le vrai noyau à état fixé et le contrôle exact utilise de vrais processus enfants sur des systèmes algébriques.
- `git diff --check` et Ruff ont passé sur le diff contrôlé. Les tests incluent les chemins et schémas d’archive, l’identité et les dépendances de packaging, la comparaison binaire et les cas de refus et de rollback.
- Wheel reconstruite à partir du commit produit ci-dessus avec `python -m build --wheel`, sous Python 3.13.1. SHA-256 `421a93b1a8e8a2e0c8129e5b56d8edf21f3dbdb26ebb4622d5f47ebaf6326f00`. L’empreinte ZIP de la campagne est `f43d191f9880babba3d78d1a9646a6b68114b39357e7b1af89723f1cf773b413` et le contenu installé est identique. Aucune dépendance obligatoire supplémentaire.
- Deux venv isolés hors checkout avec NumPy 2.5.5 et SciPy 1.18.1. `pip check`, `qf-solver --help` et la lecture d’un checkpoint à deux mots passent dans les deux. Les 516 modules distribués des deux installations correspondent aux fichiers de la wheel. Sans extra, le garde rejette le système algébrique choisi et le complément renvoie `INCONCLUSIVE / PSUTIL_UNAVAILABLE`. Avec `eas-diagnostic` et psutil 7.2.2, le complément passe dans un enfant réel sur le même système et la même identité. Les deux imports proviennent de `site-packages` et la wheel n’expose aucun paquet `research`.

Les deux premières hypothèses du script de lecture concernant la sérialisation des ledgers et les dépendances des contrats ont été corrigées dans le script de revue. Les vérifications finales portent sur les fichiers historiques d’origine. La revue conserve `audit-hl-r4.log` (SHA-256 `56e012e957dcca873596359dd296e5e9ae4d4e64741b2735a696df79b59cc305`), la sélection et le journal pytest, les sondes d’installation, la comparaison de la wheel et les réévaluations à déplacement fixé.
