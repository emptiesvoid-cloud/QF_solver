# L03-A · preuves et reproduction

## Relecture hors FEM

Conserver le dossier entier, y compris les deux volumes d'états et SHA256SUMS. Dans un environnement dédié Python 3.13 avec NumPy 2.2.6, SciPy 1.15.2 et threadpoolctl 3.6.0, la commande suivante vérifie les empreintes, décompresse dans un répertoire temporaire, exécute les lectures indépendantes et compare les CSV. Prévoir environ 1 Gio disponible pour les fichiers temporaires et la mémoire du lecteur. Aucun produit QF installé n'est nécessaire.

```powershell
python -I -B research/l03_a/replay.py
```

La commande ne contient aucun appel à un solveur, aucune construction de wheel et aucune écriture dans les archives. Sur l'environnement de mesure, les dix tables régénérées sont identiques octet par octet. Le script distingue un accord numérique à 10⁻¹² relatif pour des sorties non identiques de l'identité binaire. Il n'accorde aucune tolérance absolue autour de zéro. Un autre ordre d'accumulation BLAS ou CSR peut empêcher la reproduction binaire. La relecture exacte du dernier état vérifie également les deux empreintes du supplément rationnel. La reproduction indépendante de la campagne d'origine est limitée aux opérandes rendus publics. Les 32 fichiers bruts L01 et les artefacts internes entiers restent dans l'archive privée de référence.

Sur Windows, l'exécution enregistrée a utilisé le lanceur [job.py](job.py) depuis un worktree nommé repo, enfant d'un répertoire de campagne vierge. Le lanceur attend un environnement venv frère du worktree, psutil 7.0.0, un fichier vide campaign.lock et clock.json portant l'époque de début et l'empreinte de scripts/ci_windows_job_synthetic.py. Son adaptateur vaut `d4a4366efa60b711e80e58ee885ed5f73e3630325213bb9736e03ec398702584`. Le superviseur scripts/development_autonomous_l01_windows.py vaut `b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1`. Dans ce dispositif, l'équivalent supervisé du rejeu est `python -B research/l03_a/job.py offline02 replay.py` sur une arborescence neuve. Le registre de la campagne exécutée est clos. Le script native.py décrit uniquement l'appel déjà consommé. Il est exclu du rejeu.

## Volumes, provenance et intégrité

| Fichier | SHA-256 | Contenu |
|---|---|---|
| evidence.tar.xz | `8128e4e60b4dce0ddc49fae773d6758befcedf142657343f664445946f531185` | 143 membres et CONTENTS.json. Entrées historiques, modèle exact, matrices CSR, identité de distribution, sortie native complète, état terminal, réservations, reçus et diagnostics |
| states-001.zip | `00e58c8ec69e2846338e5e33466199176f486332e567e368860e1eb94f748e19` | 400 fichiers NPZ natifs, pas 1 à 400 |
| states-002.zip | `98d13f0de99bf528993dd3a722332b4ae28a1d8553768288dd2345906af7bbef` | 400 fichiers NPZ natifs, pas 401 à 800 |
| receipts.zip | `1e1a380c324ccc8ed9d2db99ac17af1f41ef91ad0072d9219acc8b24d2a886fc` | Sources gelées, incidents et reçus jusqu'au rejeu élargi offline02, dont les journaux de construction |

Le [manifeste](SHA256SUMS) couvre tous les fichiers publics de ce répertoire sauf lui-même. Les empreintes unitaires des 800 NPZ sont dans checkpoint-hashes.json. Les opérandes et historiques de travail sont conservés sans arrondi de publication. Les chemins privés des commandes et journaux ont été remplacés par des racines logiques. Les hashes de commandes et journaux dans les reçus se rapportent aux originaux privés. Les hashes des versions publiques sont couverts par leurs volumes. La wheel et les journaux originaux restent dans le ZIP Owner, avec un inventaire et une empreinte externes. Le dossier scientifique ne distribue pas de wheel.

La [provenance](PROVENANCE.json) donne la révision, l'arbre produit, les environnements, les empreintes d'entrée, les deux gels et la réservation. La tête distante initiale de 0.3.0 est `dfdd3cfd053312ab2da4d66870b8cc31c782d1c0`. La consolidation de #202 a ensuite porté cette branche à `1bba1fb5cbbd17ff88073df2dc7eb39a447c25f1` avec 64 changements sous research/l02_b5a seulement. L'arbre src est identique à la référence initialement communiquée. Le commit de la PR scientifique, la base effective et les résultats CI sont consignés sur la PR et dans la livraison Owner après publication, sans fabriquer de résultat de contrôle à l'avance.

| Étape | Commit ou empreinte |
|---|---|
| Premier gel, rejeté au prévol | `d2196d7108ab19ce286babf4366ec182f850f093` |
| Prévol corrigé, avant assemblage | `1e1a4347ec4689c609bcc2e7dfcc5f6db3fb06ec` |
| Comparateur gelé avant l'appel | `c4bf0ba422a70c83773597df83529d16d6a0180c` |
| SHA-256 de ready.json | `ca58854231b490f7a39fb3ed44d23de8b5a888976ffddd84034133f643103390` |
| Résultat natif brut JSON | `304eee92037da53063b348fd9982b9f3ed87b9b0bb4f8cb6ffac54e09239a98d` |

Les versions éditées pour publication diffèrent de certains scripts gelés par la mise en forme. release_evidence.py compare les arbres syntaxiques Python et les textes hors fin de fichier. Les originaux et leurs empreintes sont conservés. Le champ policy nul du résumé technique recorded-statistics.json correspond à une clé absente au premier niveau. La politique effective se lit sous qualification_summary de native/result.json. Le contrôle complémentaire supplement.json l'extrait explicitement.

## Chaîne expérimentale

1. **Entrées.** intake.py authentifie la clôture Owner et appelle le [rejeu public J23](../../examples/j23_tet10_transient/replay.py) hors FEM. acquire.py vérifie les manifestes imbriqués et extrait les opérandes L01 ainsi que les NPZ J13 du commit `b2f4c09ab0f0308fd7f6aaf775141deb7a263dbf`. Le contrat ancien de préparation externe n'est pas le reçu d'exécution de Code_Aster. C'est l'archive tentative-002 qui porte ce dernier. Le champ source J13 est `1965fac7430dc88c232e24eb5fafaf12eb08585f`. Les historiques fournis ne contiennent aucun nouveau calcul Aster ou Abaqus.
2. **Distribution.** bootstrap.py et distribution.py isolent les dépendances, extraient les blobs Git des entrées de construction, vérifient leurs identifiants puis construisent et installent la wheel depuis cette copie. L'archive a 658 entrées. Les 657 fichiers hors RECORD correspondent octet par octet après installation. Les entrées hachées de RECORD sont vérifiées avant et après installation, y compris les 662 empreintes du RECORD installé. Tous les modules QF chargés sont issus du site-packages dédié, avant et après l'appel. Environnement et versions se trouvent dans build/wheel.json.
3. **Mesures.** capabilities.py interroge le contrôle installé sans solve. l01.py recalcule les historiques binaires et rationnels. model.py relit les cartes et construit le JSON à partir des tableaux exacts. seal.py impose les manifestes avant assemblage et avant appel. preflight.py compare les opérateurs creux sans les résoudre. Le point d'entrée de production de native.py est qf_solver.solve_model, avec une seule réservation exclusive.
4. **Indépendance.** compare.py relit la sortie installée et les 800 sauvegardes dans un autre processus, sans import QF. Le calcul du résidu et du travail est distinct, les matrices et les données de départ sont communes, NumPy et SciPy sont partagés. supplement.py utilise des produits dyadiques et des rationnels pour le dernier état. context_metrics.py et balances.py enrichissent la lecture descriptive, sans critère ajouté. La seconde intégration élémentaire repose sur les mêmes coordonnées et constantes que le produit et sur des moments polynomiaux indépendants. L'historique Code_Aster provient d'un autre solveur. Aucune indépendance de modèle IA n'est revendiquée.
5. **Rapports.** figures.py produit les six figures, render.py assemble le rapport autonome. pack.py conserve les volumes d'origine, release_evidence.py vérifie les gels et les reçus. Le rejeu final se fait à partir des trois volumes de données et des scripts revus.

## Incidents conservés

Les [29 reçus](JOB_RECEIPTS.csv) jusqu'à offline02 totalisent 449,75 s de Job, 935 096 320 octets de commit maximal et zéro descendant actif à chaque sortie. Les traitements de livraison sont tracés séparément dans l'archive Owner. Le plafond de 7 200 s ne donne aucun crédit pour une nouvelle résolution.

| Job sorti en erreur | Cause constatée | Suite hors résolution |
|---|---|---|
| intake | La note CLOSEOUT extraite avait été complétée après la fusion | Vérification du ZIP et distinction des deux versions |
| intake02 | NumPy absent de l'interpréteur système isolé | Environnement dédié puis rejeu confirmé |
| build | Comparaison brute erronée du RECORD réécrit par pip, après construction et installation réussies | Lecture des deux RECORD sur la même wheel, aucun second build |
| acquire | Argument de chemin du ZIP absent après expansion PowerShell | Passage du chemin entre guillemets |
| l01 | Hypothèse incorrecte d'un unique pas de reprise 10 | Lecture du pas réel par checkpoint, de 2 à 13 |
| model | Hypothèse d'égalité binaire des deux anciens vecteurs de charge | Inventaire modelinspect et vérification de l'écart déjà contractualisé, copie stricte du vecteur public J23 |
| preflight | Association erronée des poids de FPG15 aux points du banc | Rejet avant assemblage, correction du signe du radical des poids et nouveau gel |
| balances | Nom de colonne historique employé pour le nouveau tableau | Relecture de la colonne effective, doublon terminal authentifié |

Le registre des tentatives et la totalité des contrôles de préparation distinguent ces échecs de l'unique exécution native réussie. Les CI usuelles du dépôt ont un budget séparé.
