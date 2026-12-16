# Provenance, intégrité et rejeu

## Sources immuables

La branche de travail est `work/0.3.0-l02-b3f-mitc3-polynomial-consistency`. La tête distante de `0.3.0` était `82933d3906d670647dacb82406e70c2cf8af81a6` à l’ouverture. Une nouvelle lecture directe du serveur avant livraison donne `5899bb07e6aaca1cc465dd7605652f4b718ad7e0`. Le banc reste sur sa base gelée. Le diff à trois points est limité à ce dossier.

| Pièce | Référence |
|---|---|
| [B1](https://github.com/emptiesvoid-cloud/QF_solver/tree/aa3edf541a14dc27da97c71a10d585f68bc20402/research/l02_b1) | `aa3edf541a14dc27da97c71a10d585f68bc20402` |
| [B3a/b](https://github.com/emptiesvoid-cloud/QF_solver/tree/52b6941ad76eb58b054ef4ce5531efccefd69abf/research/l02_b3a) | `52b6941ad76eb58b054ef4ce5531efccefd69abf` |
| [B3c](https://github.com/emptiesvoid-cloud/QF_solver/tree/52f665e989e235a2cc8b7aea87e94f151e7fa853/research/l02_b3c) | `52f665e989e235a2cc8b7aea87e94f151e7fa853` |
| [B3d](https://github.com/emptiesvoid-cloud/QF_solver/tree/54e25e2d7212d6df09e7399b986e79f92aa830fb/research/l02_b3d) | `54e25e2d7212d6df09e7399b986e79f92aa830fb` |
| [B3e](https://github.com/emptiesvoid-cloud/QF_solver/tree/9f64377274f649c2cc87bfff9aa57ba300daec97/research/l02_b3e) | Science `7af21a5f1e98d2c6a12dd7cc98f2031c3f398e6d`, documentation `9f64377274f649c2cc87bfff9aa57ba300daec97` |
| Wheel B1 historique | SHA-256 `0559e9c321dc8b21c8e7b94bf174a6a335a778d8759c7dcf305301ab243480f2` |
| B3e public, 439 pièces indexées | SHA-256 `af8166aa31fefacaca7453c7233c34da3f06506a5bc493adfc77bf4e8149617d` |
| B3e Owner, 1 696 entrées | SHA-256 `50f9a0637b865b97ea839fcb03382308c342f47438c6a1dc7eaab275cf0e2fb8` |

[INTAKE.json](INTAKE.json) consigne les identités vérifiées, les 63 objets du dossier scientifique B3e et les sources des vecteurs. [READING.json](READING.json) couvre les six documents et les sept tableaux demandés, soit 4 716 lignes de données hors en-têtes. Les matrices et blocs absents de l’archive publique B3e proviennent de son inventaire Owner contrôlé. [SELECTION.json](SELECTION.json) donne les empreintes des fichiers élémentaires, les indices depuis zéro, l’ordre des coins, les coordonnées et les triangles. Les seules tranches utiles et les tables de moyennes sont republiées dans l’archive, sans chemin de poste ni wheel.

La wheel a été vérifiée contre le contrat et les reçus historiques, pour la base `9221c810d1b25f668c22eb4ef34606a7672dfaad`. Ses 556 sources Python ont été contrôlées dans l’environnement dédié. L’instrumentation de [capture.py](capture.py) lit une fois les matrices, échantillons, repères et projections locaux. Les 16 marqueurs de début et 16 jeux de coefficients sont conservés. [OPERATOR_SEAL.json](OPERATOR_SEAL.json) lie ces coefficients aux contrôles de matrices et de mouvements rigides. Aucun état de plaque supplémentaire n’est produit.

## Chronologie et incidents

| Étape | Commit ou pièce |
|---|---|
| Protocole, support et entrées avant capture | `34ee41c0bb6d0dcec0a638a59813f9d32c9f6619`, [EXECUTION_MANIFEST.json](EXECUTION_MANIFEST.json) |
| Développement et prédiction avant validation | `2f9857727ca8179887bb41390ecd446339e48ebc`, [PREDICTION_MANIFEST.json](PREDICTION_MANIFEST.json) |
| Correction circonscrite des cas G | `47ea886847d599098f0758dc95b7142eb1c48511`, [ERRATUM.json](ERRATUM.json) |
| Vérification des différences | [CORRECTION_AUDIT.json](CORRECTION_AUDIT.json) |

Les six sorties en erreur sont conservées dans [RUNS.json](RUNS.json) et les journaux de l’archive. Les reprises n’impliquent aucune nouvelle capture de la wheel.

1. `bootstrap` a rencontré un répertoire Lib déjà créé dans l’environnement isolé. La copie a été rendue compatible avec sa présence.
2. `poly` a échoué à l’écriture d’une ligne de tableau, par passage de deux arguments à update.
3. `poly02` a détecté un défaut de 0,6667 θ dans la lecture diagnostique de la bulle. Une indexation de la moyenne des deux rotations internes a été corrigée dans le banc. Le contrôle final vaut 2,21 × 10⁻¹⁵ θ au plus.
4. `independent` a détecté une écriture qui écrasait la rotation constante de Kirchhoff au lieu de lui ajouter la cisaille de Gx_10, Gxy_10, Gy_01 et Gxy_01. Le changement de calcul se limite à ces additions. La vérification des empreintes reconnaît explicitement les deux versions. [audit_change.py](audit_change.py) borne les lignes modifiées à ces quatre identifiants et aux maxima de contrôle. Prédictions, agrégats, champs K et développements de Taylor sont identiques octet par octet. Les premiers résultats, y compris les échecs, restent dans `incidents`.
5. `pack` a rejeté le texte de son propre motif de détection de chemins. La détection des chemins personnels a été précisée.
6. `play` a rencontré une colonne de chaînes lors de la comparaison des tableaux avec un test réservé aux nombres. Le rejeu final compare types, formes et octets de chaque tableau, y compris les chaînes.

## Deux voies de calcul

La première voie emploie les circulations, le changement de repère explicite, les produits de déformations et la quadrature. La seconde, [independent.py](independent.py), ne charge ni la wheel ni les modules de calcul de la première. Elle construit les coordonnées barycentriques par déterminants, calcule les six prises covariantes sur les polynômes, intègre les monômes par moments rationnels convertis en binaire64, inverse le bloc interne 2 × 2 par cofacteurs et utilise les exponentielles complexes pour les dérivées du mode. Elle retrouve les efforts virtuels des polynômes et du Taylor par moments et les actions liées du mode complet. Pour le travail continu trigonométrique, la première voie contrôle l’intégration par parties et le test P1 archivé.

[INDEPENDENT_CHECKS.csv](INDEPENDENT_CHECKS.csv) donne les maxima par triangle. Écarts normalisés de 1,44 × 10⁻¹⁴ pour P1, 8,67 × 10⁻¹⁴ pour les cinq champs, 1,12 × 10⁻¹⁴ pour Taylor, 1,58 × 10⁻¹⁴ pour δ, 8,27 × 10⁻¹³ pour la courbure, 1,89 × 10⁻¹⁵ pour les travaux, 2,89 × 10⁻¹⁵ pour les moyennes orientées et 2,23 × 10⁻¹⁶ pour les facteurs. Les bibliothèques et conventions communes sont indiquées dans [LIMITATIONS.md](LIMITATIONS.md).

## Archive publique et contrôle de reproduction

[evidence.tar.xz](evidence.tar.xz) contient 287 entrées, inventaire compris, et pèse 37 790 252 octets. SHA-256 `07db91a83250e36bbfb2b9a85a033bc0232b48dfd13fabec8963ef37de1cb70c`. [ARCHIVE.json](ARCHIVE.json) lie son inventaire à l’archive. [SHA256SUMS](SHA256SUMS) couvre tous les fichiers livrés sauf le manifeste lui-même.

- `source` contient les tranches archivées, `native` les seize captures et `scripts` les sources du calcul.
- `expected` contient les tables, les NPZ de points et les actions de travail. `incidents` conserve les comparaisons antérieures. `receipts` contient les reçus et journaux dont les chemins privés ont été remplacés. Les empreintes de journaux et commandes dans les reçus originaux désignent les originaux locaux. INDEX.json authentifie les copies publiques.
- [replay.py](replay.py) extrait dans un dossier neuf après contrôle du SHA-256, de l’inventaire et des chemins. Il compare les scripts exécutés, vérifie les entrées, recalcule les tables et contrôle toutes les sorties. Le seul mode employé pour capture est `audit`, qui lit les tableaux existants. Ne pas exécuter capture sans cet argument.
- [REPLAY.json](REPLAY.json) atteste 32 fichiers CSV/JSON identiques octet par octet et 167 tableaux identiques dans 17 NPZ. Le rejeu n’a pas besoin de la wheel. Aucune commande ne demande l’API du produit.

Pour reproduire dans un espace Windows de revue vide, utiliser un dépôt isolé dans `repo`, une venv Python 3.13.1 dans `venv` à côté du dépôt, avec [requirements.txt](requirements.txt) et les scripts de supervision historiques. Le lanceur refuse une identité de superviseur différente, une horloge expirée ou l’occupation des verrous contrôlés. Les commandes suivantes partent du répertoire de revue neuf et créent sa propre horloge. Ne jamais réinitialiser celle d’une campagne en cours.

```powershell
$study = 'repo/research/l02_b3f'
$adapter = 'd4a4366efa60b711e80e58ee885ed5f73e3630325213bb9736e03ec398702584'
if ((Test-Path clock.json) -or (Test-Path campaign.lock) -or (Test-Path jobs)) { throw 'Espace déjà utilisé' }
New-Item -ItemType File -Path campaign.lock
@{adapter=$adapter; epoch=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()} | ConvertTo-Json | Set-Content -Encoding utf8NoBOM clock.json
& ./venv/Scripts/python.exe -B "$study/job.py" review replay.py verification
if ($LASTEXITCODE) { throw 'Échec de la vérification' }
Get-Content verification/REPLAY.json
```

Le superviseur [job.py](job.py) contrôle un Job Windows à la fois, le commit à 2 Gio, la durée cumulée de 3 600 s et un fil BLAS. Les reçus du paquet jusqu’au premier rejeu représentent 80,12 s supervisées. Le [conditionnement final](PACK_RECEIPT.json) et le [rejeu final](REPLAY_RECEIPT.json) ajoutent 14,95 et 11,09 s. À ce stade le pic de commit vaut 173 371 392 octets, le pic RSS observé 147 898 368 octets et le nombre de descendants en sortie vaut zéro. Les opérations de publication et les journaux complets sont conservés côté Owner. La tête Git publiée, l’état de la PR et les contrôles CI réels sont enregistrés après création de la PR pour éviter une référence au propre commit d’un fichier.
