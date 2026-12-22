> **Édition publique.** Les racines de travail sont anonymisées. Les sommes de SHA256SUMS.txt et le vérificateur de livraison concernent le paquet Owner original. Pour cette édition, voir [le registre des correspondances](provenance.json) et [la vérification publique](../l02_b3b/README.md).

> Les fichiers de résultats cités restent dans l’arbre Git complet de la même révision et sont omis des exports allégés. La lecture d’un export allégé ne permet pas de vérifier ces données ou de rejouer les contrôles correspondants.

# Dossier de revue Owner · L02-B3a

Ouvrir [le rapport illustré](RAPPORT.html) ou lire [le rapport Markdown](REPORT.md) et [la dérivation](METHODS.md). Le HTML contient les cartes en local, sans appel réseau. Les tableaux détaillés sont dans le sous-répertoire `results`. Le présent dossier couvre le diagnostic de développement. Il ne modifie aucun statut de qualification.

## Provenance et intégrité

- Dépôt [QF_solver](https://github.com/emptiesvoid-cloud/QF_solver) · [PR B1 nº 189](https://github.com/emptiesvoid-cloud/QF_solver/pull/189) · [commit scientifique](https://github.com/emptiesvoid-cloud/QF_solver/commit/aa3edf541a14dc27da97c71a10d585f68bc20402). Référence vérifiée localement à partir des objets Git. Le diagnostic n’exige aucune branche distante active.
- Worktree détaché `WORK_B3a/ref` au commit `aa3edf541a14dc27da97c71a10d585f68bc20402`. Extractions et sorties séparées dans `work` puis `repro`. Les résultats livrés proviennent de `repro`. Le produit de la wheel B1 est issu de `9221c810d1b25f668c22eb4ef34606a7672dfaad`. Aucun écart Git sur `src` entre ces deux commits.
- Sources lues dans `research/l02_b1` au commit demandé, notamment `REPORT.md`, `METHODS.md`, `EVIDENCE.md` et `contract.json`. Le contrat local et sa version gelée dans l’archive concordent. Les sources pertinentes de la wheel ont été vérifiées. L’archive reste dans ce worktree et n’est pas dupliquée dans le ZIP de revue.
- `evidence.tar.xz`, 49 998 756 octets, SHA-256 `ece99a88307cff843d2425a4fa504c777dabcf380cf20c441ac8ccb65b1ea541`. Vérification avant extraction par le script B1. Inventaire [SHA256.json archivé](receipts/B1-SHA256.json), empreinte `ea1b6f1a45f3c77d78441c9cff188b0f452cb0c8e87692adcc4f86e12fd33278`. Ensemble exact de 837 membres et de l’inventaire lui-même. Tailles, empreintes et liens d’origine vérifiés, 108 occultations reliées, 70 reçus et 24 appels historiques identifiés. Les 837 empreintes sont recalculées après la reconstruction. L’archive publique comporte les omissions et occultations décrites par B1.
- Le plan `plan.json`, SHA-256 `ba40227db7a0f7162688e1f1aee7d5d5651dc4ff2d8e1d22421793ae5f71e949`, figure dès le premier reçu de vérification. Il fixe notamment l’échantillon avant l’extraction. L’étude de la projection croisée reste exploratoire.
- [Manifeste SHA-256](SHA256SUMS.txt) de tous les fichiers livrés sauf le manifeste lui-même. Depuis ce dossier, `python -I -B tools/check_delivery.py` vérifie les empreintes, les liens de reçus et les scripts de la reprise. La somme du ZIP est placée à côté du ZIP.

## Exécution constatée

L’horodatage du premier contrôle local est le 15 décembre à 08 h 40 min 44 s UTC. Première horloge supervisée à 08 h 42 min 02,700 s. Dernier Job terminé à 08 h 51 min 45,086 s. **582,39 s** de la première horloge à la dernière sortie, attentes et mise au point comprises. Le fichier [bilan de supervision](receipts/summary.json) donne aussi la durée depuis le premier contrôle jusqu’au conditionnement. Les deux horloges de répertoire ne sont pas additionnées ni utilisées pour prolonger la limite commune de 1 800 s.

| Étape finale | Durée du Job (s) | Pic de commit (octets) | Sortie |
|---|---:|---:|---|
| Vérification et extraction | 15,946 | 49 594 368 | 0 |
| Reconstruction et précision étendue | 3,491 | 119 193 600 | 0 |
| Audit des mécanismes et Q24 | 3,85 | 123 478 016 | 0 |
| Cartographies | 3,751 | 200 466 432 | 0 |

Les dix Jobs sont séquentiels. Le pic sur l’ensemble est de **200 466 432 octets** pour une limite Windows de 2 147 483 648 octets par Job. Le lanceur s’appuie sur `scripts/development_autonomous_l01_windows.py` du commit B1 et affecte le processus suspendu avant reprise. Un verrou Windows dédié est acquis sans attente. Le lanceur vérifie au moins 2 Gio de mémoire physique disponible. Aucun conflit de verrou ou manque de mémoire observé. Un fil OpenBLAS contrôlé par `threadpoolctl`, aucun descendant actif après chaque Job. La RSS et les tailles des répertoires sont sondées. Les contrôles Git, la rédaction et le conditionnement documentaire ne sont pas des Jobs numériques.

**Journal de mise au point.** Les six premiers reçus, les commandes et les flux sont conservés dans le dossier historique privé. Un audit intermédiaire s’est arrêté sur `NameError: s` après une réorganisation des imports. L’import explicite de la constante analytique a corrigé le problème. L’audit corrigé a abouti. La [reprise finale](receipts/repro/) depuis une extraction neuve a réussi en quatre Jobs avec les huit scripts scientifiques remis. La version finale fixe exactement à zéro le terme entre triangles sans objet sur Q4, vérifie aussi le prévol et ajuste les légendes. Les anciennes commandes conservent les empreintes historiques des versions intermédiaires. Leurs sources intermédiaires ne font pas partie du paquet final.

Aucun appel à QF, à un test FEM, à une résolution globale ou à un outil de qualification. Les seules inversions scientifiques sont des blocs 2 × 2 locaux. Aucune écriture dans B1, B2b ou le code produit, aucune publication et aucune fusion. L’interpréteur de l’environnement B1 est utilisé en lecture seule, sans bytecode, avec cache Matplotlib et temporaire propres à chaque Job.

## Reproduire sous Windows

CPython 3.13.1 x64, NumPy 2.2.6, Matplotlib 3.10.3, psutil 7.0.0 et threadpoolctl 3.6.0. Les scripts ne nécessitent pas l’installation de QF. Le worktree doit contenir `research/l02_b1`, `scripts` et `src/solveur` au commit demandé. Le chemin de sortie doit être neuf. Les commandes suivantes partent du dossier de revue local. Pour une autre machine, adapter les chemins. Le mode isolé ignore les bibliothèques du profil utilisateur.

```powershell
$python = 'WORK_B1/venv/Scripts/python.exe'
$ref = 'WORK_B3a/ref'
$run = 'WORK_B3a/owner-replay'
foreach ($phase in @('verify', 'analyse', 'audit', 'maps')) {
    & $python -I -B ./run.py $ref $run $phase
    if ($LASTEXITCODE -ne 0) { throw "Échec de $phase" }
}
```

Le contrôleur exige HEAD détachée, propre et exacte. Il pilote uniquement l’extraction vérifiée et les trois scripts locaux. Les résultats sont dans `$run/results`. Les horodatages, les chemins et les reçus changent à la reprise. Les tolérances scientifiques de reproduction sont celles du plan. Le vérificateur de livraison s’applique au paquet original.

## Index des preuves

| Fichier | Contenu et unités |
|---|---|
| États (`results/states.csv`, arbre complet) | 18 lignes. Ratios sans facteur 100. `Q_abs` et `Q_exact` en N, `err2` en N². `elem_mean` = M+B, `between` = B, `within` = V, `macro_mean` = M, `partXY` = projection à deux coefficients. `part` impose un coefficient commun. |
| Facettes (`results/elements.csv`, arbre complet) | 15 120 lignes. Aire en m², position en m, Q central et moyennes en N/m. `total`, `mean2`, `variance`, `perp2`, `raw_variance` et `exact2` sont intégrés en N². Rotations internes et écarts en radians pour T3. |
| Carrés (`results/macrocells.csv`, arbre complet) | 10 080 lignes. `variance` = `within` + `between` en N². `sign` est la parité, également sur le quadrilatère témoin. |
| Zones (`results/zones.csv`, arbre complet) · Arêtes (`results/adjacency.csv`, arbre complet) · Groupes (`results/neighbors.csv`, arbre complet) | Le cœur et l’intérieur se recouvrent. `ratio` des arêtes compare la contribution moyenne de paire à celle des deux moyennes séparées. Les groupes de carrés voisins sont disjoints dans chaque direction. |
| Mécanisme (`results/mechanism.csv`, arbre complet) · Termes (`results/terms.csv`, arbre complet) | Facteurs de condensation, coefficients du sinus, projections et contributions signées par origine. `r_smooth` désigne Xr sans σ explicite et peut contenir une alternance des rotations discrètes. |
| Précision (`results/precision.csv`, arbre complet) · Opérateur (`results/operator.csv`, arbre complet) | 648 points chacun. Écarts absolus vectoriels de Q en N/m, écart maximal de composante interne en radians. Les points hors centre n’ont pas de valeur native exportée. |
| Quadrature (`results/quadrature.csv`, arbre complet) · Contrôles (`results/checks.json`, arbre complet) · Audit (`results/audit.json`, arbre complet) | Q12/Q24, environnement, précision effective, inventaire et maxima. |
| Parité (`results/parite.png`, arbre complet) · N1 (`results/atlas-N1.png`, arbre complet) · N2 (`results/atlas-N2.png`, arbre complet) · N3 (`results/atlas-N3.png`, arbre complet) | Cartes sans interpolation. L’erreur RMS est la racine de l’intégrale quadratique divisée par l’aire sous la racine. |

Les scripts `run.py`, `analyse.py`, `mechanics.py`, `precise.py`, `audit.py`, `controls.py`, `rows.py` et `maps.py` forment la chaîne scientifique. Les outils de conditionnement dans `tools` sont indépendants de cette chaîne.
