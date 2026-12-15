# L02-B3a et L02-B3b · Dossier de revue

**Résultat principal.** À 2 mm, N3, l’erreur de cisaillement MITC3 vaut 74,8049 % sur le damier historique, 31,1756 % sur AC uniforme et 107,3915 % sur les colonnes alternées. Le seuil B1 de 10 % reste dépassé. La campagne de développement est close, avec deux appels publics et aucune relance de modèle.

[Rapport B3b](REPORT.md) · [Méthode](METHODS.md) · [Protocole prospectif](PROTOCOL.md) · [Contrat quantitatif](contract.json) · [Rapport B3a](../l02_b3a/REPORT.md) · [Dérivation B3a](../l02_b3a/METHODS.md) · [Carte historique](../l02_b3a/results/parite.png)

## Ce que contient le dossier

| Entrée | Usage |
|---|---|
| [États](results/states.csv) · [Synthèse](results/summary.json) | Erreurs en fractions, énergies, réactions, ressources, décompositions et décisions séparées. |
| [DAM](results/DAM/metrics.json) · [AC](results/AC/metrics.json) · [COL](results/COL/metrics.json) | Mesures B1 sur les états natifs. Dans les mêmes répertoires, `diagnostic.json` et `crosscheck.json`. |
| [Projections](results/projections.csv) · [Rotations](results/rotation_terms.csv) · [Croisements](results/crossed.json) | La première partie du nom désigne la connectivité, la deuxième les déplacements. Six croisements hors équilibre. |
| [Lecture par zone et par paire](readout.json) · [Calcul](readout.py) | Tables arithmétiques complémentaires, sans appel au produit. |
| [Facettes](results/facettes.png) · [Phases](results/phases.png) · [Effets](results/effets.png) | Normes et erreurs signées, compensation et interactions. |
| [Modèle AC](models/AC/model.json) · [Modèle COL](models/COL/model.json) · [Gel des sources](sources.json) · [Gel des entrées](manifest.json) | Les fichiers exacts des deux appels et leurs contrôles de prévol. |
| [Archive publique combinée](evidence.tar.xz) · [Empreinte et éditions](archive.json) · [Manifeste du dossier](SHA256SUMS.txt) | 26 718 908 octets, 297 fichiers inventoriés en plus de `SHA256.json`. |
| [Reçu AC](receipts/AC-receipt.json) · [Reçu COL](receipts/COL-receipt.json) · [Clôture](receipts/closed.json) · [Supervision et livraison](receipts/delivery.json) | Appels, journaux, exception de relecture, pics, durée et vérifications après conditionnement. |

L’archive contient l’édition publique B3a, `campaign/frozen`, modèles, charges, contrôles et prédictions, puis les deux dossiers `campaign/AC` et `campaign/COL`. Chacun contient notamment l’export JSON natif intégral, `product.json`, `native-fields.npz`, `primary.npz`, les trois matrices creuses, le relevé d’observation et les reçus. Sous `campaign/results`, chaque état comprend aussi les champs indépendants, les lignes de rigidité évaluées, les données nodales et de carré, les rotations et les contrôles à 60 chiffres. Les commandes et sorties de supervision sont sous `jobs`. La wheel d’origine se trouve dans l’archive B1, sans duplication de distribution dans ce dossier.

## Provenance

| Référence | Identité |
|---|---|
| Baseline historique | `9221c810d1b25f668c22eb4ef34606a7672dfaad` |
| [B1, PR #189](https://github.com/emptiesvoid-cloud/QF_solver/pull/189) | Scientifique `aa3edf541a14dc27da97c71a10d585f68bc20402`, tête consolidée `d3820e576b5dcc35d97517ad4f7342d04c14177c` |
| [B2a, PR #190](https://github.com/emptiesvoid-cloud/QF_solver/pull/190) | Scientifique `a07bbdba93d70a5eb1c6ca6f3752d13eef785eb9`, tête consolidée `be55dd692917165478e0cd3131b6d2abf8c0bbb2` |
| Branche distante `0.3.0` au départ | `28b89f361ced7faaf71db3ed2534c542a832428d`, intégration B1 |
| Évolution distante pendant la revue | `0d8da2f6069dbcd718cc209435b0a96d61ecd2be` après #190, puis `cf06504fc3f75ce771b2a365560e60e4cb986da1` après #191. Aucun de ces changements n’entre dans la wheel testée. |
| Sources, hypothèses et nœuds B3b | `9179a13def39efb71a2fd109bb5055c31f796b5e` |
| Modèles scellés et tête des deux appels | `6686a7f6e5535dd2344f4f6d9b910c4a6c59bfbd` |
| Vérification hors résolution après incident | `3c7b2994738fc4a728f83157824e20495cafc82c` |

Le corps de la PR brouillon indique la tête de publication et les résultats GitHub Actions pour cette tête. La CI logicielle n’attribue aucune qualification scientifique. Le modèle attesté par l’événement de session est `gpt-6.3-astra`. Aucun niveau d’effort n’est attesté.

### Entrées et scellés SHA-256

| Objet | SHA-256 |
|---|---|
| [Archive B1](../l02_b1/evidence.tar.xz) | `ece99a88307cff843d2425a4fa504c777dabcf380cf20c441ac8ccb65b1ea541` |
| Wheel B1 `qf_solver-0.3.0-py3-none-any.whl` | `0559e9c321dc8b21c8e7b94bf174a6a335a778d8759c7dcf305301ab243480f2` |
| ZIP Owner B3a original | `0d29ae6748f25b612ebb4aa395ce88d150b769eef91103d3ce66ce7fa427a7d3` |
| B3a `RAPPORT.html` | `81ae0fbd62c5b32450693af695527af42932486148660597d84256cc8fa02609` |
| B3a `METHODS.md` | `d1d56381f60f1e0b8e6ae35d9c6a7c4c3007859e7cd6ffcc2f638c544fb2ed7d` |
| B3a `results/parite.png` | `f30f6c6b55b35517bf67ae87ddb0afc6630b3f07f4f2adce288d2847ca92cf92` |
| B3a `SHA256SUMS.txt` | `78d3e2e94d82b12680ec17a2fcaedd5404e85b7adcb68b1d00fda19925d4cce4` |
| Scellé des sources B3b | `6b687cfd53d4693bb8c3ea76ba65fff3caa5b21d615605f1f55261114b57a20b` |
| Manifeste B3b avant appel | `2115968532327933bdc9524ece29f2f0bffec826fb676be2a59923b967b3da3c` |
| Modèle AC | `92d8834fb78c47908eb3a96a5b7e47c05d0ac16a98727c488451406707b41994` |
| Modèle COL | `389bbb3c015a2ceee75ad024492ee712265dc05de9c3e05510b0a835bd3f2c05` |
| Archive publique B3a + B3b | `2d4c79cc8e15d7e91027078013e3c5f7b1d32ebde5ebcebbdc167b2fb13ccedd` |

[Le contrôle d’entrée](intake.py) a confronté avant calcul les 77 fichiers au ZIP Owner, son empreinte latérale, les 76 lignes du manifeste et les dix reçus. Le [relevé d’origine](receipts/b3a.json) conserve les empreintes des fichiers. Les originaux et le ZIP sont restés intacts en local. Pour la [copie publique B3a](../l02_b3a/provenance.json), les préfixes locaux ont été remplacés et le README porte un avertissement. Le manifeste historique reste celui du paquet privé. Les 18 différences d’édition y sont reliées par leurs deux empreintes. Le ZIP privé n’est pas requis pour vérifier la copie publique. Le recalcul de son empreinte propre exige naturellement le fichier original.

Dans l’archive combinée, `SHA256.json` relie les empreintes des fichiers de travail aux empreintes publiées. 34 entrées ont des substitutions de chemins ou de noms de machine. Les modèles, vecteurs, exports natifs, scripts gelés, matrices et tables numériques des trois états sont intacts. Le contrôle public vérifie les empreintes directement recalculables et les liens aux empreintes d’origine enregistrées. Il ne reconstitue pas les noms locaux supprimés.

## Exécution sous Windows

Le prévol débute avec une extraction contrôlée de B1, 837 fichiers inventoriés, 70 reçus et 24 appels historiques. La wheel provient de cette extraction. Le venv dédié CPython 3.13.1 reproduit les versions B1, avec contrôle d’installation, d’origine de modules, de bibliothèque BLAS et des fichiers de la distribution. Le gel comprend 40 fichiers, 23 entrées historiques et les prédictions sur les trois connectivités aux déplacements DAM. Les scellés UTC sont datés de 09 h 28 min 59 s et 09 h 29 min 24 s, avant la première réservation de 09 h 29 min 46 s. Aucun échec de prévol. Aucune résolution des témoins historiques.

Les nœuds exacts `research/l02_b3b/native.py::test_state[AC]` et `research/l02_b3b/native.py::test_state[COL]` ont été appelés une fois chacun via `scripts/development_autonomous.py l02-b3b`, avec le worktree dédié `l02-b3b`. Aucun lancement direct du test mécanique. Les commandes filles, gardes, motifs de diagnostic et identités Git sont conservés dans l’archive. Le banc est clos. Ces scripts documentent l’exécution historique et ne confèrent aucune autorisation de la répéter.

| Mesure | DAM, archive B1 | AC | COL |
|---|---:|---:|---:|
| Assemblage natif (s) | 6,9754 | 6,9376 | 6,9299 |
| Résolution linéaire native (s) | 0,3961 | 0,3645 | 0,3691 |
| Appel public (s) | 25,8179 | 25,2163 | 25,2949 |
| Job complet (s) | 32,9505 | 32,0464 | 31,9982 |
| Pic de commit Job Object (octets) | 915 595 264 | 925 638 656 | 915 607 552 |
| Pic RSS échantillonné (octets) | 821 448 704 | 870 817 792 | 869 429 248 |

Limites inchangées de 4 Gio de commit, 256 processus et 1 200 s au maximum par invocation. BLAS limité à un fil et vérifié dans les processus. Les deux Jobs mécaniques sont séquentiels, trois processus observés au plus par cas, zéro processus actif en sortie. Temps depuis le premier contrôle, attentes incluses, 1 199,37 s à la clôture arithmétique et 1 569,10 s au reçu de livraison, pour 3 600 s autorisées. Le cumul des 19 Jobs achevés vaut 227,83 s, avec six processus observés au maximum et un pic de commit de 925 638 656 octets. Les temps de rédaction et la CI distante sont distincts des mesures de calcul.

**Incident conservé.** Après la réussite de l’analyse principale, le superviseur de la première relecture purement arithmétique a échantillonné un répertoire de sortie encore inexistant. Il a arrêté ce Job avec `FileNotFoundError`. Sa commande, son exception et ses flux vides sont dans `jobs/replay`. Faute de reçu de sortie normal, son pic et sa durée propre ne sont pas inclus dans les maxima ni la somme des Jobs achevés. Le temps mural inclut cet incident. [finish_replay.py](finish_replay.py) utilise le même analyseur scellé, un parent surveillé déjà créé et une feuille de sortie neuve. Aucun paramètre mécanique, aucune entrée, aucun critère et aucun résultat natif n’a été modifié. La comparaison a retrouvé les quatre empreintes requises. Une relecture distincte depuis l’archive publique a reproduit aussi les trois images.

## Relecture sans QF et sans résolution

Depuis la racine du dépôt, avec Python 3.13 et un répertoire de travail neuf extérieur au dépôt. Les deux vérificateurs d’archives utilisent la bibliothèque standard. L’analyse arithmétique requiert NumPy 2.2.6, SciPy 1.15.2, Matplotlib 3.10.3, threadpoolctl 3.6.0 et leurs dépendances. Les versions complètes sont dans `setup/requirements.txt` de l’archive combinée. Le code de lecture ne nécessite pas l’installation de la wheel. La procédure suivante n’invoque ni le banc natif ni le solveur.

```powershell
$work = Join-Path ([System.IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $work | Out-Null
$b1 = Join-Path $work 'B1'
$b3 = Join-Path $work 'B3'
$out = Join-Path $work 'tables'
$more = Join-Path $work 'readout.json'
python -I -B research/l02_b3b/verify_delivery.py
python -I -B research/l02_b1/verify_archive.py research/l02_b1/evidence.tar.xz $b1
python -I -B research/l02_b3b/verify_archive.py $b3 --history $b1
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:BLIS_NUM_THREADS = '1'
$env:MPLBACKEND = 'Agg'
$env:MPLCONFIGDIR = Join-Path $work 'mpl'
python -I -B "$b3/campaign/frozen/research/l02_b3b/analyse.py" "$b3/campaign" "$b1/campaign" $out
python -I -B research/l02_b3b/readout.py "$b3/campaign" $more
python -I -B research/l02_b3b/verify_delivery.py --replay $out --readout $more
```

Le dernier contrôle exige une reproduction binaire stricte sur la plateforme de publication. Les polices, le moteur graphique, les bibliothèques et l’ordre des opérations flottantes peuvent changer des octets sur une autre plateforme. Les tolérances scientifiques restent celles du contrat. `--wheel-points` est réservé à la lecture locale scellée des opérateurs de la wheel. Leurs tableaux et les écarts mesurés sont déjà dans l’archive. La relecture sans QF ne régénère pas ces matrices.

Le [vérificateur public](verify_archive.py) a contrôlé les 297 entrées, les 77 identités B3a, les deux appels sérialisés, les reçus, les scellés et les 23 entrées B1. [Sortie du contrôle](receipts/verify-public/stdout.log) · [Journal de relecture](receipts/read-public/stdout.log) · [Sommes de la relecture](receipts/delivery.json).
