# Port expérimental du J7 HEX8-SRI distordu pour 0.3.0

**Intégré à titre expérimental dans 0.3.0 pour le témoin distordu à 108 DDL libres et ν = 0,495.** Dans la wheel, chacun des deux bras reconstruit sa rigidité à partir du maillage, calcule le déplacement avec trois corrections de raffinement et retrouve 4/4 après relecture. Le nouveau point d’entrée reste expérimental. La référence mécanique indépendante de flèche reste à établir pour QUALIFICATION_RELEASE. [Comparaison de la wheel](wheel-comparison.json)

## Comparaison distincte sous traction répartie

Pour le bras `mean` sur ce maillage, la [comparaison avec le continu sous traction répartie](../../qualification/studies/j7_distorted_sri_mean_030/README.md) retrouve 4/4 en équilibre et exclut une précision de 2 % sur la flèche pondérée. La charge et la lecture ont les mêmes neuf poids de 1/9 sur la trace de bout. Cette décision conserve le statut expérimental et les verdicts historiques. Elle ne s’étend pas à une charge ponctuelle dans le continu.

## Port et activation

Le serveur annonçait `a8101383622e58b0acfce20959af31703a222e8d` avant l’intégration. Le push en avance rapide et la lecture distante de contrôle donnent `bfe0ad9dc5e9e5ef73e393141b3878f2ac27fd73` pour `refs/heads/0.3.0`. Le commit produit `bc7c79149783fd0fe85112d9f64a468673c5b255` ajoute six fichiers expérimentaux identiques à ceux exécutés au HEAD prototype `9dfbae48beca38f93db1c280f869c16f80c0edd2`. Les sources de l’élément HEX8 commun au prototype et au port concordent également. [Interface expérimentale](../../src/qf_solver/experimental/j7_distorted.py)

Pour le maillage figé de 16 éléments et 45 nœuds, appeler `qf_solver.experimental.j7_distorted.solve_distorted_j7(coordinates, cells, formulation="mean")`. Les 27 DDL imposés, le matériau et les charges font partie de ce cas fixe. La variante `formulation="centre"` sert de témoin de régression. L’activation requiert un choix de formulation. La sauvegarde se fait avec `state.save(path)`. Pour recalculer les observables à partir du NPZ public, utiliser `DistortedResult.load(path).observables()`.

## Vérification d’intégration

La wheel construite depuis `bfe0ad9d` contient les mêmes 614 fichiers, avec les mêmes octets, que la wheel vérifiée depuis `bc7c7914`. Les deux inventaires `RECORD` ont été vérifiés. Les horodatages ZIP expliquent la différence d’empreinte des conteneurs. La wheel candidate a le SHA-256 `585e3cda39520123c52d4cb7fe53e5aba9f30b244682ef5cd447081aa10ca65d`.

Au relevé du 6 décembre 2026, GitHub liste zéro check run, zéro suite, zéro statut individuel et zéro exécution Actions pour le SHA intégré. L’API des statuts renvoie `pending` avec zéro statut enregistré. Les workflows de qualité et de documentation ciblent `main` pour leurs événements push. [Checks GitHub](https://github.com/emptiesvoid-cloud/QF_solver/commit/bfe0ad9dc5e9e5ef73e393141b3878f2ac27fd73/checks)

## Registre des preuves

Chaque ratio est sans dimension. Les dénominateurs valent 1 J, 1 N, 1 N et 6,666666666666666 N·m. La limite historique vaut 1e-10 pour chaque critère.

| Provenance | Bras | Énergie | Résidu libre | Force | Moment | J7 |
|---|---|---:|---:|---:|---:|---:|
| Archives historiques binary64, `31ed66c8` | Centre | 5,6099e-10 | 2,5805e-7 | 1,2175e-7 | 2,2238e-7 | **0/4** |
| Archives historiques binary64, `31ed66c8` | Moyenne | 1,6419e-9 | 2,1932e-7 | 2,4157e-7 | 5,7814e-7 | **0/4** |
| Confirmation du prototype `9dfbae48`, rapport `efdfb17d` | Centre | 2,5089e-25 | 7,0463e-24 | 3,3289e-24 | 7,9410e-24 | **4/4** |
| Confirmation du prototype `9dfbae48`, rapport `efdfb17d` | Moyenne | 1,1690e-25 | 4,8877e-24 | 8,0083e-25 | 7,2189e-25 | **4/4** |
| Wheel locale `bc7c7914` | Centre | 2,5089e-25 | 7,0463e-24 | 3,3289e-24 | 7,9410e-24 | **4/4** |
| Wheel locale `bc7c7914` | Moyenne | 1,1690e-25 | 4,8877e-24 | 8,0083e-25 | 7,2189e-25 | **4/4** |

La vérification de la wheel est une exécution de développement hors checkout. Le rapport du prototype au commit efdfb17d et les archives physiques historiques sont conservés avec les preuves de recherche accessibles séparément. Le producteur reçoit uniquement les coordonnées et la connectivité régénérées. Chaque lecteur s’exécute dans un nouvel interpréteur et reçoit uniquement la sortie publique de son bras. Le comparateur ouvre ensuite les références scellées. Les contrôles concordent par étape et par bras sur le maillage, F et les appuis, les blocs déviatoriques et volumiques, la matrice assemblée et sa réduction, le raffinement, les deux mots de déplacement, le NPZ et les observables relues. Les NPZ locaux et ceux de la confirmation du prototype sont identiques octet pour octet. Les sceaux et inventaires des archives historiques conservent leurs résultats à 0/4.

### Réactions, coupes et forces affines

Les 27 composantes de réaction conservent les mêmes deux mots qu’au prototype. Les deux bras donnent, à l’arrondi affiché, une résultante d’appui de (0, 0, 1) N et un moment à l’origine de (0,5, −20, 0) N·m. Pour le tronçon à droite de chacune des coupes de 5, 10 et 15 m, la composante verticale vaut 1 N et les moments autour de y valent respectivement −15, −10 et −5 N·m. L’écart aux références statiques reste sous 5,56e-17 N et 8,34e-16 N·m. Le comparateur vérifie également les vecteurs complets et leurs écarts, composante par composante. En supprimant uniquement le mot bas du déplacement après relecture, les réactions et les efforts de coupe changent. Le résidu libre remonte à 2,6419e-8 N au centre et 2,1101e-8 N pour la moyenne.

Le témoin à dilatation affine compare les 24 composantes nodales de chaque élément à l’intégration indépendante des tractions de bord à 80 chiffres. Les forces locales et assemblées de la wheel concordent mot pour mot avec le prototype, pour les deux formulations.

| Bras | Erreur nodale maximale par élément (N) | Erreur relative locale maximale | Norme de l’erreur assemblée (N) |
|---|---:|---:|---:|
| Centre | 0,044414595 | 2,5104e-4 | 0,077434448 |
| Divergence moyenne | 8,4946e-30 | 4,8013e-32 | 2,1670e-29 |

### Contrôle du J7 régulier déjà intégré

La wheel produit la solution régulière à 432 DDL libres sans graine fournie. Le direct est rejeté par les deux gardes au seuil de 1e-7. Après une correction, le garde brut rejette encore et le garde exact admet. Le JSON public égale octet pour octet celui de la confirmation régulière. Après relecture, les quatre ratios sont 0, 9,0249389e-13, 1,8909765e-11 et 3,9639291e-11. Le verdict expérimental régulier est `PASS_EXPERIMENTAL_EXACT_GATE`.

| Candidat régulier | Ratio brut | Ratio exact | Décision brute | Décision exacte |
|---|---:|---:|---|---|
| Direct | 1,5350023e-7 | 1,0999404e-7 | Rejet | Rejet |
| Après une correction | 1,2051780e-7 | 2,0559089e-8 | Rejet | Admission |

Le premier passage du comparateur a rencontré une différence de schéma au contrôle final du régulier. Le comparateur attendait une clé `status` au lieu de la clé `verdict` du format régulier. Les trois lecteurs avaient déjà produit leurs fichiers. Le comparateur corrigé a validé ces sorties, puis le parcours de vérification complet a été rejoué dans un nouveau répertoire. Le port et la wheel sont restés identiques.

## Reproduction

La wheel testée a le SHA-256 `ceb21e37f5d18df62cce23a3bea6a01e809061fe5623efb8eb125a0677dffb4b`. La vérification a utilisé Python 3.13.1 sur Windows, NumPy 2.2.6, SciPy 1.15.2 et un thread par bibliothèque BLAS. `pip check` réussit. La wheel a été construite au commit produit. Le commit de preuves ajoute uniquement ce registre, le comparateur et les mesures.

Depuis le worktree du port, utiliser un répertoire extérieur neuf. La commande finale attend le répertoire externe contenant les archives, le rapport du prototype, le rapport historique et l’intégration des tractions de bord selon l’arborescence et les empreintes vérifiées par le comparateur. Les pièces archivées sont disponibles séparément.

~~~powershell
$evidence = Join-Path $env:TEMP ("j7-distorted-wheel-" + [guid]::NewGuid())
python -B -m build --wheel --outdir (Join-Path $evidence 'dist')
Copy-Item -LiteralPath 'research/j7_distorted_port/verify_wheel.py' -Destination $evidence
Set-Location $evidence
$researchArchiveRoot = (Resolve-Path -LiteralPath (Read-Host 'Répertoire externe des archives J7')).Path
python -m venv ./venv
./venv/Scripts/python.exe -m pip install ./dist/qf_solver-0.3.0-py3-none-any.whl numpy==2.2.6 scipy==1.15.2 threadpoolctl==3.6.0
./venv/Scripts/python.exe -m pip check
./venv/Scripts/python.exe -I -B ./verify_wheel.py exercise $researchArchiveRoot ./run --wheel ./dist/qf_solver-0.3.0-py3-none-any.whl
~~~

[Test de la wheel](verify_wheel.py)
