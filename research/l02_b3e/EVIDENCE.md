# Dossier de preuve B3e

Les [résultats](REPORT.md), la [méthode](METHODS.md), les [hypothèses](HYPOTHESES.json) et les [incidents](LIMITATIONS.md) sont indépendants du statut d’intégration de la PR. Le [rapport HTML](REVUE.html) se lit localement après téléchargement. Le [contrat](contract.json) et le [manifeste d’exécution](EXECUTION_MANIFEST.json) sont les références avant appel.

## Provenance contrôlée

| Objet | Référence |
|---|---|
| Cible 0.3.0 à l’ouverture | `fdb56ef3d2c6e2d65e66319e88cb91567a14f1c9` |
| Cible observée après la série | `451b6e124701248142513a3226d949123c7c0b9d` |
| Produit B1 | `9221c810d1b25f668c22eb4ef34606a7672dfaad` |
| [B1](https://github.com/emptiesvoid-cloud/QF_solver/pull/189) | `aa3edf541a14dc27da97c71a10d585f68bc20402` |
| Archive B1, SHA-256 | `ece99a88307cff843d2425a4fa504c777dabcf380cf20c441ac8ccb65b1ea541` |
| Wheel qf_solver-0.3.0-py3-none-any.whl, SHA-256 | `0559e9c321dc8b21c8e7b94bf174a6a335a778d8759c7dcf305301ab243480f2` |
| [B3ab](https://github.com/emptiesvoid-cloud/QF_solver/pull/192) | `52b6941ad76eb58b054ef4ce5531efccefd69abf` |
| [B3c](https://github.com/emptiesvoid-cloud/QF_solver/pull/198) | `52f665e989e235a2cc8b7aea87e94f151e7fa853` |
| B3c public, SHA-256 | `1ccf6f0a0d43ba1a49808be044d7f014404a8807ef5cad30c41bc37ed07a0c7f` |
| B3c Owner, SHA-256 | `9eaecc1ddef3ea5bba2d618bfde9993f544d6efda5e699d9996b1f0707b28255` |
| [B3d](https://github.com/emptiesvoid-cloud/QF_solver/pull/201) | `54e25e2d7212d6df09e7399b986e79f92aa830fb` |
| B3d public, SHA-256 | `4fa2410eaa344badcc181854ceb66db9c16d41b92bb82e50bb099e734d06085f` |
| B3d Owner, SHA-256 | `e811e26bf9d162761be114fcc8725b1f21fd9e5419dfbbf2cba05cece79fb44e` |
| Gel des sources et critères B3e | `b7688a4254cb169d4150d2033070ba03b3c167ed` |
| Commit des quatre invocations | `b6da0d8f6c8fa69d5d61e55ddfbd427d50bb8886` |
| Manifeste du 15 décembre à 13 h 01 min 05 s UTC | `4113d86ef15e4cd66ac8dd40fc3403c7f69a017f3407f9f2562a401f5b6d4740` |

Les 925 entrées Owner B3c et 404 entrées B3d, les 110 et 53 fichiers Git publiés, les 552 et 185 membres indexés des archives publiques ont été vérifiés. Les dépendances du venv dédié sont celles de B3c et les fichiers installés de la wheel sont comparés à leurs octets archivés et à leurs sources. Les quatre MIXTE ont reproduit sans écart les métriques numériques contrôlées. Les résidus multi-termes B3d sont reproduits par produits compensés. Aucune factorisation hors route publique. L’identité de modèle attestée par `UserPromptSubmit.event.model` est `gpt-6.3-astra`. Aucun niveau d’effort attesté.

## Exécution surveillée

Un seul nœud enregistré à la fois via `scripts/development_autonomous.py l02-b3e` dans le worktree dédié. Ce routage additionnel est local au mandat. Les autres sélecteurs et les workflows n’ont pas changé. Le superviseur Windows SHA-256 `b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1` et son adaptateur sont vérifiés avant chaque Job. Les verrous de campagnes existants sont pris sur des handles en lecture. Les reçus tracent versions, commandes, fils, pics, sorties et erreurs. Limite de 4 Gio de commit, 256 processus, BLAS à un fil, 1 800 s par Job, 7 200 s cumulées. Python 3.13.1, NumPy 2.2.6, SciPy 1.15.2, paramètres directs vides et politique active.

| TRACE | API en s | Assemblage en s | Linéaire en s | Job en s | Pic commit en octets | Pic RSS observé | Descendants restants |
|---|---:|---:|---:|---:|---:|---:|---:|
| AC40 | 25,089 | 6,894 | 0,355 | 30,414 | 402145280 | 367562752 | 0 |
| DAM40 | 26,447 | 6,997 | 0,384 | 31,934 | 397746176 | 363319296 | 0 |
| AC80 | 101,906 | 28,546 | 1,717 | 109,272 | 1089576960 | 1050599424 | 0 |
| DAM80 | 101,020 | 27,719 | 1,689 | 108,160 | 1074036736 | 1034829824 | 0 |

Quatre réservations, quatre entrées `started.json` et quatre retours, sans reprise. Les 27 Jobs jusqu’à la relecture publique, dont deux incidents de préparation, totalisent 643,18 s supervisées et 1 595,75 s écoulées depuis l’ouverture. Aucun descendant actif à la sortie. Les [reçus de campagne](receipts/jobs.json) comprennent la production de l’archive et sa relecture. Le dossier Owner complète les durées de mise en forme et de livraison. Les CI sont externes au budget.

## Archive publique autonome

[Archive](evidence.tar.xz) de 39 869 360 octets, 439 fichiers indexés et un inventaire interne. SHA-256 `af8166aa31fefacaca7453c7233c34da3f06506a5bc493adfc77bf4e8149617d`. [Descripteur](archive.json) et [empreintes du répertoire](SHA256SUMS). Le lecteur vérifie l’empreinte, la taille, les chemins, l’unicité, l’inventaire et les reçus. Les noms d’hôtes et chemins privés sont neutralisés dans 39 fichiers de transport. Les deux empreintes, originale et diffusée, sont conservées. Les grands exports JSONL, les informations locales d’installation et les sorties redondantes restent dans le dossier Owner. Les NPZ natifs, modèles et opérandes arithmétiques sont conservés sans transformation.

| Chemin dans l’archive | Contenu |
|---|---|
| `preflight01/models/<cas>/` | Modèle TRACE exact, empreintes, contrôle des charges, vecteurs imposés et action continue |
| `input/` | K et vecteurs natifs MIXTE issus des archives, plus sources historiques. AC40 sous `prior/campaign/AC`, DAM40 sous `history/campaign/MITC3-T2-N3` et les deux états fins sous `campaign` |
| `campaign/<cas>/` | Réservation, démarrage, API, évaluation, K, système réduit, transformation, vecteurs, champs aux points natifs et reçu |
| `imposed01/` et `history/` | Reconstruction de I, cohérence, relecture MIXTE, décompositions et régions |
| `results/` et `counter/` | Données TRACE, profils, décompositions, contrôles et résultats du second processus |
| `jobs/` et `incidents/` | Journaux, reçus et incidents de préparation |
| `tables/` et `scripts/` | Données et scripts reproductibles. `dproof/scripts` fournit les lecteurs historiques importés lors du contrôle |

## Relecture sans autorisation de résolution

Avec Python 3.13.1 et les [versions épinglées](requirements.txt), depuis le présent dossier, choisir un dossier de sortie neuf. Les deux commandes suivantes n’importent aucun produit et n’ouvrent aucun appel mécanique. Pour la campagne Windows ces deux actions sont passées par `job.py`.

```text
python -I -B archive.py unpack evidence.tar.xz B3e-check
python -I -B archive.py replay B3e-check
```

Le contrôle numérique prend les opérandes directement dans l’extraction. Il vérifie les quatre états, les deux routes de résidu, les énergies, les erreurs, les profils et les produits croisés. La comparaison finale des quatre JSON à l’octet est spécifique à l’environnement épinglé. Les tolérances scientifiques sont contrôlées au préalable. [Journal de relecture](receipts/public-replay.log). Les chemins relatifs aux entrées Owner dans `bootstrap.py` décrivent la provenance initiale. La collecte publique des quatre appels est close.

Le [relevé de la tête scientifique](INTEGRATION.md) conserve les trois contrôles et le refus pour évolution de la cible. Les résultats réels des trois contrôles finaux GOV-030-C de la tête documentaire sont consignés dans la description de la PR et le reçu Owner après observation de la tête publiée. Ce procédé évite de changer le commit testé en lui ajoutant son propre résultat de CI.
