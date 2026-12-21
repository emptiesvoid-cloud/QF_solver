# J23/C3D10 sur le maillage J13

Base distante vérifiée `origin/0.3.0` à `0e9bcbf25b7d290315f5db8947f6332d52f391af`.
Branche `emptiesvoids-cloud/j23-c3d10-time-coverage`. Le contrat externe historique
`J23-ABAQUS-TET10-FLEXURE-001` se lit avec
`git show c4ce0c8d:research/j23/transient_flexure_reference/contract.json`.
Il prévoit des métriques descriptives. Les seuils de corrélation de la campagne
demeurent prospectifs. Contrat public ([`research/j23/transient_flexure_reference/contract.json`](https://github.com/emptiesvoid-cloud/QF_solver/blob/1a554fbddda001d610e07f93f492c24faf1301fb/research/j23/transient_flexure_reference/contract.json)) · [Campagne](campagne-multi-modeles-0.3.0.md#comparabilite-j23-verifiee-hors-fem)

## Grilles et règle d'appariement

| Série | Temps physiques exacts en secondes | Provenance |
|---|---|---|
| Déplacements UZ | `n/10000`, pour `n = 1…800`. De 0,1 à 80 ms, pas de 0,1 ms. | Pas et durée de `TRANSIENT`, 800 intervalles `TIME MARKS=YES` du deck, confirmés par les 800 entrées de `times_s` du NPZ historique J13. |
| Réactions d'appui | `8k/10000`, pour `k = 1…100`. De 0,8 à 80 ms, pas de 0,8 ms. | Les 101 objets `checkpoint_wrenches` du résultat J13, reproduits dans l'équilibre public, donnent les incréments 8, 16, …, 800 et une répétition exacte de 80 ms. |

Le temps est le temps écoulé depuis le début de l'unique étape `TRANSIENT`.
Le CSV QF conserve son état initial à zéro. L'extracteur omet l'éventuelle
première frame à zéro. Le comparateur tolère une première ligne externe à zéro
et la retire de la comparaison. Les pics et les normes portent sur la grille
positive. La répétition QF est présente en tête et en fin de l'archive JSON.
L'export QF trie les lignes. Le comparateur retire au plus une répétition
exacte du dernier point, après vérification de toutes les colonnes.

La grille QF réutilise la tolérance absolue de `1e-12 s` de
`export_qf_reference`. Le contrat historique ne fixe aucune tolérance numérique
pour l'export ODB. Le CSV écrit `frameValue` à 17 chiffres significatifs.
L'API C++ expose `frameValue()` en `float`. Sur cet intervalle, une demi-ULP
binary32 vaut au plus 3,726 ns. Sur les 800 marques, l'écart maximal mesuré
après conversion en binary32 vaut 3,720 ns. La tolérance ODB absolue retenue est
de 5 ns. Deux fenêtres d'appariement couvrent au plus 10 ns face aux
100 000 ns qui séparent deux frames voisines. Un test parcourt les 800 marques.
[API OdbFrame](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEKERRefMap/simaker-c-odbframecpp.htm)

Chaque frame ODB fournit deux UZ globaux signés en mètres et un RF global à
trois composantes pour chacun des 81 nœuds de l'encastrement. L'extracteur vérifie
les labels et l'unicité par nœud dans la frame avant d'écrire une ligne avec
`Fx,Fy,Fz,Mx,My,Mz`. Plusieurs nœuds partagent légitimement le même temps.
Le torseur représente l'effort de l'appui sur le solide, en N et N·m.
Le moment est `Σ x_ref × RF` à l'origine. QF conserve le torseur calculé avec
`K u + M a − f` aux DDL bloqués.

Le comparateur exige les six composantes finies sur les 800 lignes du
CSV externe et sur les 100 points QF. Il utilise un torseur externe sur huit
pour les écarts de réaction. Les deux UZ doivent être présents à chaque temps.
Une grille incomplète, supplémentaire, ambiguë ou désordonnée donne un code 2
en CLI avec les temps concernés, avant calcul des écarts. Une paire valide
compare directement les valeurs de sa frame aux valeurs QF du temps attendu.
Les formules d'écart et de normalisation sont celles du contrat descriptif.

## Rejeux hors FEM

Le cas complet synthétique reprend les valeurs archivées de réaction et
multiplie les deux UZ QF par 1,003 et 0,998, respectivement. Les résultats
proviennent des deux comparateurs exécutés sur les mêmes CSV.

| Rejeu | Sur `0e9bcbf2` | Avec le contrôle de couverture |
|---|---|---|
| Complet, 800 temps positifs | `DESCRIPTIVE_EXTERNAL_COMPARISON`, 800 UZ / 100 réactions | Même statut, mêmes comptes, mêmes temps et égalité exacte de tous les résultats numériques |
| Arrêt à 59,9 ms | `DESCRIPTIVE_EXTERNAL_COMPARISON`, 599 UZ / 74 réactions | Refus avant calcul, 201 temps absents de 60 à 80 ms |
| Décalage de +10 µs, 800 temps | | Refus avec temps absents et inattendus |
| Trou à 9,6 ms | | Refus avec le temps absent |
| Trou à 9,6 ms et deuxième ligne dans la fenêtre de 9,5 ms | | Refus avec le temps absent et le temps ambigu |
| `reaction_fz_n` vide à 9,6 ms, temps présent | | Refus avec la composante, la série et le temps |

Sur le cas complet, le RMS normalisé vaut 0,1970899244 % et le maximum
0,3000000000 % à mi-portée. Au bout, ils valent 0,1332641772 % et
0,2000000000 %. Les écarts de force et de moment sont nuls. Les 17 cas pytest
passent sur sept nodeids de fonction, avec zéro saut. Ils couvrent aussi le
temps supplémentaire, l'inversion d'ordre, une sonde manquante, un point QF
de réaction manquant, un doublon terminal contradictoire et la couverture
nodale RF à un même temps. `compileall`, `ruff check` et `git diff --check`
passent sur les fichiers concernés.

## Identités vérifiées hors FEM

- Les deux NPZ historiques ont les SHA-256 du contrat public. Le JSON d'équilibre
  public reproduit les 101 enregistrements du JSON J13 complet à l'identique.
  Les deux grilles dérivées des archives diffèrent de leur temps décimal
  nominal d'au plus `1,39e-17 s`.
- Les 1 377 coordonnées et les 768 connectivités du deck correspondent aux
  archives de maillage et d'historique après conversion des labels +1.
  Les déterminants sont positifs et les milieux d'arêtes suivent l'ordre C3D10
  1–2, 2–3, 3–1, 1–4, 2–4 et 3–4. La masse géométrique vaut 156 kg avec
  `ρ = 7800 kg/m³`, `E = 210 GPa` et `ν = 0,30`.
- Les 81 nœuds à `x=0` fixent les trois translations, soit 243 DDL imposés et
  3 888 libres. Les sondes UZ sont QF 112 / Abaqus 113 à
  `(1, 0.05, 0.05) m` et QF 116 / Abaqus 117 à `(2, 0.05, 0.05) m`.
- Les 56 CLOAD en +Z reproduisent le vecteur QF à `8,89e-16 N` par composante.
  La face chargée comporte 32 triangles sur 0,01 m². Au pic, la résultante
  vaut `(0, 0, 100) N` et le moment à l'origine `(5, −200, 0) N·m`. Au centre
  de la face, le moment est inférieur à `2e-16 N·m`. Les points de l'amplitude
  sont 0, 10, 20 puis 80 ms avec facteurs 0, 1, 0, 0.
- Le deck historique régénéré a le SHA-256
  `dfd394d87bde65ef3e264ff5b5871def30ff0453cf1fb2af0d9c935a31d8da12`.
  La copie de lancement ajoute uniquement `INC=800` à `*STEP` et a le
  SHA-256 `0363fe9cf21ce30170d15af679d324eafcf5c520f08d140a13e964d774f8b9ff`.
  Le plafond implicite documenté de 100 incréments est inférieur aux
  800 incréments demandés. La copie et son SHA doivent figurer dans le futur
  manifeste d'exécution.
  [Paramètre INC](https://docs.software.vt.edu/abaqusv2025/English/SIMACAEKEYRefMap/simakey-r-step.htm) · [Incrémentation dynamique implicite](https://docs.software.vt.edu/abaqusv2026/English/SIMACAECAERefMap/simacae-t-simconfiguredynamicimplicit.htm)

## Préflight local et tests

Depuis la racine du worktree, définir `QF_RESEARCH_ARCHIVE_ROOT` sur la racine
de l'archive historique J23 qui contient les deux NPZ sous `research/j23/…/data`.
Si l'objet historique est déjà disponible localement, la commande Git prépare
la même arborescence d'entrée.

~~~powershell
$rel = 'research/j23/transient_flexure_reference'
$out = Join-Path (Get-Location) 'tmp/j23-time-coverage'
New-Item -ItemType Directory -Force $out | Out-Null
if (-not $env:QF_RESEARCH_ARCHIVE_ROOT) {
    $archive = Join-Path $out 'archive'
    $zip = Join-Path $out 'j13-npz.zip'
    git archive --format=zip "--output=$zip" c4ce0c8d "$rel/data/j13_tet10_8x4x4_model_inputs.npz" "$rel/data/j13_tet10_8x4x4_qf_history.npz"
    if ($LASTEXITCODE -ne 0) { throw 'Archives J13 indisponibles' }
    Expand-Archive -LiteralPath $zip -DestinationPath $archive
    $env:QF_RESEARCH_ARCHIVE_ROOT = $archive
}
$pkg = Join-Path (Get-Location) $rel
$data = Join-Path $env:QF_RESEARCH_ARCHIVE_ROOT "$rel/data"
$preflight = Join-Path $out 'preflight'
python "$pkg/prepare_abaqus_case.py" --data-dir "$data" --output-dir "$preflight"
if ($LASTEXITCODE -ne 0) { throw 'Échec de la préparation J13' }

@'
import hashlib
import sys
from pathlib import Path

directory = Path(sys.argv[1])
raw = (directory / "j23_tet10_transient_flexure.inp").read_bytes()
legacy_step = b"*STEP, NAME=TRANSIENT, NLGEOM=NO\n"
expected = "dfd394d87bde65ef3e264ff5b5871def30ff0453cf1fb2af0d9c935a31d8da12"
if hashlib.sha256(raw).hexdigest() != expected or raw.count(legacy_step) != 1:
    raise SystemExit("Unexpected historical deck")
candidate = raw.replace(legacy_step, b"*STEP, NAME=TRANSIENT, NLGEOM=NO, INC=800\n")
expected = "0363fe9cf21ce30170d15af679d324eafcf5c520f08d140a13e964d774f8b9ff"
if hashlib.sha256(candidate).hexdigest() != expected:
    raise SystemExit("Unexpected launch deck")
(directory / "j23_tet10_transient_flexure_800.inp").write_bytes(candidate)
print(expected)
'@ | python - "$preflight"
if ($LASTEXITCODE -ne 0) { throw 'Identité du deck non conforme' }

$testFile = 'tests/unit/test_j23_transient_reference.py'
foreach ($name in (rg '^def test_' $testFile) -replace '^def (\w+)\(.*$', '$1') {
    python -m pytest -q "$($testFile)::$name"
    if ($LASTEXITCODE -ne 0) { throw "Échec de $name" }
}
~~~

## Exécution externe sous mandat distinct

Les commandes Abaqus sont à soumettre au dispositif de supervision retenu par
le mandat externe. Le contrat prévoit au plus un datacheck et un calcul, 1 CPU,
1 800 s, 4 GiB RSS souple, 512 MiB de temporaire et 1 GiB de sorties.
Préserver les logs, les fichiers de contrôle et les sorties partielles en cas
d'arrêt. En local, `abaqus information=release` renvoie le code 1, car le
wrapper pointe vers `abq2019.bat`, absent.

~~~powershell
$releaseLog = Join-Path $out 'abaqus-release.log'
abaqus information=release 2>&1 | Tee-Object -FilePath $releaseLog
if ($LASTEXITCODE -ne 0) { throw 'Version Abaqus indisponible' }

$check = New-Item -ItemType Directory (Join-Path $out 'abaqus-datacheck')
$solve = New-Item -ItemType Directory (Join-Path $out 'abaqus-solve')
$deck = Join-Path $preflight 'j23_tet10_transient_flexure_800.inp'
Push-Location $check.FullName
try {
    $scratch = (New-Item -ItemType Directory 'scratch').FullName
    abaqus job=j23_c3d10_check "input=$deck" "scratch=$scratch" datacheck cpus=1 interactive
    if ($LASTEXITCODE -ne 0) { throw 'Datacheck Abaqus en échec' }
} finally { Pop-Location }
~~~

Examiner le `.dat` et les messages du datacheck avant le solve. Confirmer le
deck effectivement lu, l'absence d'erreur, les appuis, les sondes, le schéma
et la grille. La masse assemblée de 156 kg (écart relatif ≤ `1e-8`) et
le caractère consistant de la masse sont à contrôler sur les traces Abaqus.
La masse calculée sur la géométrie seule ne valide pas l'assemblage.

~~~powershell
Push-Location $solve.FullName
try {
    $scratch = (New-Item -ItemType Directory 'scratch').FullName
    abaqus job=j23_c3d10 "input=$deck" "scratch=$scratch" cpus=1 interactive
    if ($LASTEXITCODE -ne 0) { throw 'Solve Abaqus en échec' }
} finally { Pop-Location }
~~~

Après confirmation du succès dans les traces du solve et de l'identité des
sorties, exécuter l'extraction et le comparateur dans le répertoire du calcul.

~~~powershell
Push-Location $solve.FullName
try {
    abaqus python "$pkg/extract_abaqus_history.py" j23_c3d10.odb abaqus_history.csv
    if ($LASTEXITCODE -ne 0) { throw 'Extraction ODB en échec' }
    python "$pkg/compare_external_history.py" --qf-csv "$preflight/site_assets/qf_euler_bernoulli_probe_histories.csv" --qf-reactions-csv "$preflight/site_assets/qf_support_reaction_checkpoints.csv" --external-csv abaqus_history.csv --output-json comparison.json --output-plot comparison.png
    if ($LASTEXITCODE -ne 0) { throw 'Comparaison J23 refusée' }
} finally { Pop-Location }
~~~

Le JSON attendu porte `DESCRIPTIVE_EXTERNAL_COMPARISON` avec 800 et 100
échantillons et donne les écarts sur les mêmes temps physiques. L'équilibre
dynamique externe et l'appréciation mécanique selon les budgets prospectifs
relèvent de la validation de campagne. La réservation, le datacheck et le
calcul externe restent `NOT_RUN`. La couverture temporelle et le paquet
ont été vérifiés hors FEM. Le lanceur, le build et la licence Abaqus sont à
vérifier sur l'hôte retenu. [Revue et dépendances de l'hôte](j23-c3d10-revue-preflight-abaqus.md)
