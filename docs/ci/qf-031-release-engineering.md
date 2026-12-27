# CI/CD QF Solver 0.3.1

Cette voie est bornée au développement. Elle ne modifie ni les seuils et qualifications scientifiques, ni les sept contextes requis de main, ni les workflows et contrats historiques 0.2.12/0.3.0. Une CI verte ne constitue pas une qualification.

## Quatre niveaux

| Niveau | État et portée |
| --- | --- |
| Rapide développement | `qf-031-fast.yml` : PR vers `working_0.3.1` et push de cette branche ; une tentative, dix minutes maximum par job, checkout partiel, permissions `contents: read`. Catalogue fermé de tests d'infrastructure sur doubles, lecture des métadonnées et analyse syntaxique des sources Python du produit sans exécution ; imports solveur/numérique et création de processus enfants refusés pendant les tests. Aucune campagne FEM globale ni publication. |
| Référence intégration | Les workflows et seuils existants restent en place : couverture de branches globale 80 %, modules P0 90 %. `coverage_gate.py` vérifie des reçus et combine les données brutes complètes ; il ne lance aucun test ni calcul. Authentification et admission réelles restent séparées. |
| Scientifique | Sélection, source, événements, tentatives, quotas et autorisations propres ; aucun déclenchement ajouté. Les preuves historiques gardent leurs statuts. |
| Publication | `preflight.py release` contrôle un instantané et des octets fournis, mais laisse l'état `UNKNOWN` tant que les autorisations, sources publiques et reçus ne sont pas authentifiés. Aucun upload, tag ou webhook n'est manipulé. |

La protection de `working_0.3.1` n'est pas créée ici : le nouveau check est informatif tant qu'un ruleset ne l'exige pas. Proposition soumise à une décision Owner séparée : PR obligatoire, interdiction de suppression/non-fast-forward et contexte `qf-031-fast` attribué à GitHub Actions, avec résolution des conversations. Préserver les règles de `main`. Cette proposition n'est pas appliquée ; un nom de check seul ne prouve pas la provenance de son code.

## Identités et manifeste

`release-intent.json` versionne les branches, les seuils, le catalogue rapide et les restrictions ; il ne contient pas le SHA de son propre commit. `release-snapshot.schema.json` décrit un instantané externe de source, gouvernance, staging, distributions et reçus. `preflight.py snapshot` construit un instantané `DRAFT` à partir des octets de l'intention et de deux commits Git explicitement choisis ; la source et la gouvernance peuvent différer.

Les admissions PR, push et dispatch sont des objets distincts ; les événements futurs ne sont pas écrits dans un instantané déjà scellé. Le garde rapide lie la PR à sa base, sa tête, son commit synthétique, son arbre, ses parents ordonnés et au run/tentative. Pour un push de fusion sur working, il lie `before` au premier parent et `after` au commit exécuté. Il refuse un autre événement, dépôt, base ou une tentative supérieure à 1. Ce garde sans secret n'est pas un manifeste authentifié de qualification : les portes historiques et leur vérificateur authentifié restent distincts.

## Prévol avant push ou ouverture de PR

Installer uniquement les dépendances épinglées du contrôleur dans un environnement local adapté :

~~~powershell
python -m pip install -r scripts/qf_cicd_031/requirements.txt
~~~

Dans une branche propre issue de la ref de développement, remplacer les variables par les SHA complets et la branche à examiner :

~~~powershell
python -B scripts/qf_cicd_031/preflight.py plan --base <BASE_SHA> --candidate <CANDIDATE_SHA> --event push --target <FEATURE_BRANCH> --new-branch
python -B scripts/qf_cicd_031/preflight.py plan --base <BASE_SHA> --candidate <CANDIDATE_SHA> --event pull_request --target working_0.3.1 --pr-action opened
~~~

Le contrôleur compare l'ascendance, l'état propre, le delta autorisé, tous les workflows historiques et leurs déclencheurs, les événements `pull_request_target`/`create`/`workflow_run` potentiels, le workflow rapide, son catalogue et ses digests, la ref distante et les protections de main. Une expression ou un glob qu'il ne sait pas interpréter est refusé pour revue. Il ne garantit pas la réception future de l'événement ni l'état immuable de GitHub : recontrôler juste avant l'action.

Le profil par défaut `infrastructure` limite le delta à la présente infrastructure. Pour examiner une branche de développement ordinaire, ajouter `--profile development` aux commandes : les changements de produit sont alors admis comme données, avec la même revue conservative des workflows et sans importer ou exécuter le solveur. Cela ne remplace ni les tests de comportement ni une autorisation scientifique.

Les deux profils de prévol rapide bloquent une modification du catalogue de référence. Une revue Owner distincte est requise pour le delta correctif. La comparaison à un catalogue candidat ne prouve pas à elle seule son approbation ou l'authenticité des reçus.

Un événement `synchronize` vers `working_0.3.1` déclenche aussi l'ancien workflow `pr132-ci-supervisor-synthetic.yml`. Son unique job ne peut être considéré comme ignoré que si sa condition historique exacte est intacte et que la base réelle est `working_0.3.1` : elle exige notamment la PR 132 et la base `main`. Le prévol signale alors `SKIPPED_BY_EXACT_BASE_GUARD`, jamais un PASS de ce job ; toute condition différente bloque pour revue. Son script historique est un essai synthétique de superviseur, pas une campagne FEM. Vérifier après l'événement les états effectivement reçus.

`PASS` ne couvre que l'événement de développement prévu. `FAIL` donne cause et action ; `UNKNOWN`, y compris le mode `--offline` ou une API indisponible, interdit de déduire une autorisation. La sortie ne remplace ni les confirmations GitHub ni une décision Owner. Ne pas répéter automatiquement un run ni pousser une mise à jour de PR si l'événement supplémentaire n'est pas couvert par le mandat.

Autres sous-commandes :

- `snapshot --candidate <SHA> --governance <SHA>` écrit l'instantané DRAFT sur stdout.
- `coverage --bundle <fichier.json>` demande les reçus de toutes les partitions, identités/run/tentative, digests des fichiers Coverage.py, inventaire de source, configuration et liste P0. Il confronte les partitions et les omissions au catalogue de référence versionné dans le commit candidat, vérifie les omissions avec leur motif exact et combine les données de branches avant seuil. Le résultat global reste UNKNOWN tant que l'authenticité des producteurs et l'autorisation scientifique ne sont pas établies. Les données P0 isolées ayant une configuration différente ne sont pas fusionnées automatiquement.
- `checks --observations <fichier.json> --commit <SHA> --event <event> --attempt <n>` refuse un check manquant, dupliqué, issu d'une autre identité, `skipped` ou sans exécution démontrée. Les observations fournies ne sont pas elles-mêmes authentifiées.
- `budget --budget <fichier.json>` compare des quantités additives nommées `limits`, `used` et `planned`, dont `attempts`. Tout dépassement ou toute dimension absente bloque ; les unités, mesures et décisions Owner restent à vérifier, d'où `UNKNOWN` même si l'arithmétique est correcte. Ce contrôle ne crée aucun quota système.
- `release --snapshot <fichier.json> --artifact-dir <répertoire> --readme README.md` vérifie le schéma, la source, les SHA/tailles, les versions du projet et des artefacts, et les descriptions wheel/sdist. Il ne constitue pas une revue récursive complète des archives ou des droits et ne publie rien.

## Validation rapide et limites

Le catalogue `.github/release-data/0.3.1/fast-catalog.json` lie les octets du workflow, de ses scripts, de l'intention, du schéma et des tests. Le runner vérifie le catalogue, inspecte les imports Python, interdit les imports de solveur et les subprocess pendant les tests, refuse les tests manquants ou ignorés, et produit un reçu JSON avec durée, identité et résultats. Ces gardes ne sont pas un sandbox OS ni une preuve générale sur d'autres codes.

Le budget de dix minutes est un timeout de job GitHub, pas un quota prouvé de mémoire ou de disque. Le résultat observé concerne uniquement le catalogue rapide, sans élargir les preuves mécaniques.

## Approbation distante et WAITING

La CI rapide n'utilise aucun environnement protégé ni secret. Les anciennes campagnes de référence/science utilisent leurs propres manifestes et environnements : lire le run, l'événement, la tentative, la ref, le déploiement et les reviewers en attente ; vérifier source, catalogue, budgets et autorisation avant toute approbation. Si l'Owner l'a explicitement déléguée et que la session et les permissions effectives le permettent, l'agent peut procéder depuis la session existante. Sinon l'Owner doit réaliser l'authentification personnelle ou la confirmation imposée. Aucune modification de secret, protection ou contournement de confirmation n'est permise.

La PR #200 est hors périmètre : ne pas la modifier, rebaser ou fusionner. Une PR d'infrastructure ouverte sur working ne la valide pas et ne transfère aucun de ses anciens checks.

## Pré-admission de la campagne corrective

Les jobs « 0.3.1 reference admission » et « 0.3.1 documentation admission »
sont des prévols protégés sur dispatch, destinés au SHA intégré sur
`working_0.3.1`. Chaque manifeste authentifié lie le composant, le dépôt,
l’arbre, les parents, le run, la tentative 1 et les empreintes des deux
workflows. Le script `scripts/ci_031_admission.py` produit aussi la liaison
locale non signée. Il vérifie la conservation des identifiants historiques,
l’ordre de leurs lots et les motifs exacts d’omission.

Le budget de référence comporte 16 étapes sérielles et 8 400 secondes.
Le mandat effectif doit signer cette enveloppe et la revue de périmètre à
zéro crédit M2-J. Chaque prévol écrit un reçu distinct sous `RUNNER_TEMP`.
Son état `AUTHENTICATED_ADMISSION_PRECHECK` laisse la campagne à
`NOT_RUN`. Le droit de déploiement de la branche, les secrets 0.3.1 et
l’enchaînement supervisé des étapes restent à établir avant exécution.
Les contextes historiques protégés de `main` gardent leur portée.
