# Revue J23/C3D10 et préflight Abaqus

**BLOQUÉ pour Luna.** Le paquet hors FEM est vérifié. Il manque un exécutable
Abaqus/Standard accessible, une version et un build identifiés, et une licence
Abaqus/Standard dont l'accès est vérifiable. Réservation, datacheck et calcul
restent `NOT_RUN` et relèvent du mandat suivant.

Révision revue `5058e7ca5233720d6a85026d12f246245cb548e7`. Son parent est
`0e9bcbf25b7d290315f5db8947f6332d52f391af`, confirmé par
`git ls-remote --exit-code origin refs/heads/0.3.0`. La revue porte sur les
quatre fichiers du diff et sur les entrées décrites dans le dossier J23.
[Dossier J23](j23-c3d10-couverture-temporelle.md) · [Manifeste SHA-256](j23-c3d10-preflight-sha256.json)

## Rejeux et grilles

- **17 réussis, zéro échec, zéro saut** sur sept nodeids de fonction,
  exécutés séparément avec Python 3.13.1 et pytest 8.4.1. Ruff, compileall
  et le contrôle de blanc du diff passent.
- **Troncature à 59,9 ms.** Le parent publie 599 échantillons UZ et 74 points
  de réaction. Le comparateur revu refuse avant l'interpolation et la création
  du graphique, avec les 201 instants manquants de 60 à 80 ms. La CLI renvoie
  2 et ne produit ni JSON ni PNG.
- **Cas complet.** Les deux versions rendent exactement les mêmes métriques
  numériques et le même statut descriptif sur 800 UZ et 100 réactions.
- **Appariement.** Le contrôle matriciel indépendant trouve une seule paire pour
  chacun des 800 instants UZ et des 100 instants RF. Les 100 paires RF pointent
  vers les frames 8, 16, …, 800. L'écart maximal aux temps QF est
  `1,39e-17 s` sur les deux grilles. Après représentation des marques en
  binary32, il est de `3,720 ns` pour UZ et `3,696 ns` pour RF, à comparer
  à la tolérance ODB de 5 ns.
- **Appuis RF.** L'extracteur complet a été exercé avec une simulation de l'API
  ODB et les 81 labels du vrai deck à un même temps. Le torseur nominal
  concorde avec le calcul indépendant. Un nœud absent, dupliqué ou étranger est
  refusé avant la première lecture des composantes RF et avant écriture du CSV.

## Environnement contrôlé

Lors de la revue sous Windows, le seul lanceur repéré, `abaqus.bat`,
appelait `abq2019.bat`, absent de l'installation examinée. Les raccourcis
CAE et Viewer pointaient vers le même lanceur. La mention 2019 provient du
nom du fichier visé. La version installée et le build restent indéterminés.

| Contrôle hors FEM | Observation |
|---|---|
| `abaqus information=release` | Code 1, appel à `abq2019.bat` impossible |
| `abaqus licensing lmstat` et `abaqus licensing dslsstat` | Code 1 pour chaque commande, avant le contrôle de la licence. Accès Abaqus/Standard indéterminé |
| `abaqus python -c "import odbAccess"` | Code 1, avant le démarrage de Python Abaqus |
| PATH, emplacements d'installation Windows, volumes locaux accessibles, registre et menu Démarrer | Aucun autre lanceur Abaqus utilisable repéré |
| WSL Ubuntu, C24-DOLFINx-Apt et C24-DOLFINx, inventaire Docker local | Aucun runtime Abaqus repéré dans les emplacements sondés ni image ou conteneur Abaqus identifié |

Un service FlexNet tourne sur Windows. Cette observation ne confirme
ni le produit servi ni la disponibilité d'une licence Abaqus.
[Utilitaires officiels de licence](https://docs.software.vt.edu/abaqusv2025/English/SIMACAEEXCRefMap/simaexc-c-licproc.htm)

La revue statique recoupe les mots-clés `*STEP, INC=800`,
`*DYNAMIC, DIRECT, ALPHA=0.0, BETA=0.25, GAMMA=0.5` et
`*OUTPUT, FIELD, NUMBER INTERVAL=800, TIME MARKS=YES` avec la documentation
Abaqus/Standard. L'extracteur lit `FieldValue.data`. La procédure proposée
demande un ODB en simple précision pour cet accès. La compatibilité du parseur
et de l'API ODB n'a pas été vérifiée sur un runtime réel. Pour une version
différente de 2019, consigner le build, vérifier les mots-clés dans la
documentation de cette version et vérifier l'import et la lecture d'un ODB
préexistant en lecture seule avant de proposer un gel d'environnement.
[Pas implicite](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEKEYRefMap/simakey-r-dynamic.htm) · [Marques de sortie](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEKEYRefMap/simakey-r-output.htm) · [Exécution et précision ODB](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEEXCRefMap/simaexc-c-analysisproc.htm) · [FieldValue](https://docs.software.vt.edu/abaqusv2025/English/SIMACAEKERRefMap/simaker-c-fieldvaluecpp.htm)

## Gel des six empreintes

Le manifeste fixe les octets du deck historique, de la copie de lancement,
de l'extracteur, du comparateur et des deux CSV de grille. Le deck régénéré
est identique au blob historique. La seule différence dans la copie est
l'insertion de neuf octets `, INC=800` avant la fin de la ligne
`*STEP, NAME=TRANSIENT, NLGEOM=NO`. Le retrait de cette insertion restitue
exactement le deck historique. Les CSV des grilles contiennent l'incrément,
le temps nominal à quatre décimales et le temps d'archive à 17 chiffres
significatifs en ASCII avec fins de ligne LF. Ils reproduisent les CSV de la
préparation initiale octet pour octet.

Depuis la racine d'un checkout neuf, dans PowerShell, exécuter le bloc
**Préflight local et tests** de la fiche de couverture. Il régénère les références QF et la copie du deck à partir
des NPZ J13 dont les SHA sont contrôlés, à retrouver dans l'archive historique
ou dans l'objet Git `c4ce0c8d`. Le bloc suivant reconstruit ensuite les deux
CSV de grille et prépare tous les fichiers à vérifier. Il s'appuie uniquement
sur ces exports régénérés. [Préflight de la fiche de couverture](j23-c3d10-couverture-temporelle.md#préflight-local-et-tests)

~~~powershell
$root = (Get-Location).Path
$out = Join-Path $root 'tmp/j23-abaqus-preflight-review'
$generated = Join-Path $root 'tmp/j23-time-coverage/preflight'
New-Item -ItemType Directory -Force $out | Out-Null
Copy-Item -LiteralPath $generated -Destination $out -Recurse -Force -ErrorAction Stop
@'
import csv
import sys
from pathlib import Path

output = Path(sys.argv[1])
assets = output / "preflight" / "site_assets"
with (assets / "qf_euler_bernoulli_probe_histories.csv").open(newline="", encoding="utf-8") as source:
    uz = list(csv.DictReader(source))
with (assets / "qf_support_reaction_checkpoints.csv").open(newline="", encoding="utf-8") as source:
    rf = list(csv.DictReader(source))
if len(uz) != 801 or float(uz[0]["time_s"]) != 0:
    raise SystemExit("Unexpected QF initial state or UZ grid")
if len(rf) != 101 or float(rf[-1]["time_s"]) != 0.08 or rf[-1] != rf[-2]:
    raise SystemExit("Unexpected QF reaction grid or terminal repeat")
for name, stride, rows in (("displacement", 1, uz[1:]), ("reactions", 8, rf[:-1])):
    path = output / ("expected-" + name + "-times.csv")
    with path.open("w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("newmark_increment", "expected_time_s", "archived_time_s"))
        for index, row in enumerate(rows, start=1):
            increment = index * stride
            nominal = increment / 10000
            archived = float(row["time_s"])
            if abs(archived - nominal) > 1e-12:
                raise SystemExit(f"Unexpected {name} time at increment {increment}")
            writer.writerow((increment, f"{nominal:.4f}", f"{archived:.17g}"))
'@ | python - "$out"
if ($LASTEXITCODE -ne 0) { throw 'Échec de la reconstruction des grilles' }
~~~

## Fiche des dépendances de l'hôte

| Dépendance | Identité ou contrôle à consigner |
|---|---|
| Entrées J13/J23 | Deux NPZ J13 vérifiés lors de la préparation, équilibre QF public et six empreintes du manifeste |
| Préparation et comparaison | Python 3.13.1, NumPy 2.2.6, Matplotlib 3.10.3. Ajouter pytest 8.4.1 pour les 17 cas locaux |
| Calcul et extraction ODB | Hôte capable d'exécuter Abaqus/Standard, chemin absolu du lanceur, version et build exacts, Python Abaqus avec `odbAccess` du même build |
| Licence | Mode FLEXnet ou DSLS et accès Abaqus/Standard à vérifier sur l'hôte retenu |
| Supervision et fichiers | Espace pour le préflight, le datacheck et le solve dans des répertoires distincts, budgets et conservation des traces du contrat J23 |


## Commandes conditionnelles pour le mandat suivant

Exécuter les blocs ci-dessous depuis la racine du worktree, dans la même
session PowerShell, après la préparation décrite dans **Gel des six
empreintes**. Activer l'environnement Python du projet pour que `python`
sur le PATH dispose des dépendances de préparation et de comparaison. Le
paquet préflight se trouve dans `tmp/j23-abaqus-preflight-review`.

Sur un hôte équipé, renseigner `J23_ABAQUS` avec le chemin du lanceur
Abaqus/Standard voulu. Si ce lanceur est déjà sur le PATH, le résoudre ainsi.

~~~powershell
$env:J23_ABAQUS = Get-Command abaqus -CommandType Application -ErrorAction Stop | Select-Object -First 1 -ExpandProperty Source
~~~

Si le lanceur est hors du PATH, saisir son chemin complet via PowerShell.

~~~powershell
$env:J23_ABAQUS = Read-Host 'Chemin complet du lanceur Abaqus/Standard'
~~~

Le calcul et l'extraction ODB doivent employer le même build Abaqus. Le
manifeste fixe les entrées hors FEM. Le manifeste d'exécution liera ces
empreintes à l'hôte, au build Abaqus, au mode de licence et aux budgets du
contrat J23.

### Préflight sans calcul

~~~powershell
$root = (Get-Location).Path
$out = Join-Path $root 'tmp/j23-abaqus-preflight-review'
$pkg = Join-Path $root 'research/j23/transient_flexure_reference'
$preflight = Join-Path $out 'preflight'
$frozen = Get-Content (Join-Path $root 'docs/verification/j23-c3d10-preflight-sha256.json') -Raw | ConvertFrom-Json
$files = @{
    'j23_tet10_transient_flexure.inp' = Join-Path $pkg 'j23_tet10_transient_flexure.inp'
    'j23_tet10_transient_flexure_800.inp' = Join-Path $preflight 'j23_tet10_transient_flexure_800.inp'
    'extract_abaqus_history.py' = Join-Path $pkg 'extract_abaqus_history.py'
    'compare_external_history.py' = Join-Path $pkg 'compare_external_history.py'
    'expected-displacement-times.csv' = Join-Path $out 'expected-displacement-times.csv'
    'expected-reactions-times.csv' = Join-Path $out 'expected-reactions-times.csv'
}
foreach ($item in $frozen.files.PSObject.Properties) {
    $observed = Get-FileHash -LiteralPath $files[$item.Name] -Algorithm SHA256 -ErrorAction Stop
    if ($observed.Hash -ne $item.Value.sha256) { throw "SHA-256 mismatch: $($item.Name)" }
}
$deck = $files['j23_tet10_transient_flexure_800.inp']
$configuredAbaqus = $env:J23_ABAQUS
if (-not $configuredAbaqus -or -not (Test-Path -LiteralPath $configuredAbaqus -PathType Leaf)) {
    throw 'BLOQUE: renseigner J23_ABAQUS avec le chemin du lanceur Abaqus/Standard'
}
$abaqus = (Resolve-Path -LiteralPath $configuredAbaqus -ErrorAction Stop).Path
$python = Get-Command python -CommandType Application -ErrorAction Stop | Select-Object -First 1 -ExpandProperty Source
& $abaqus information=release
if ($LASTEXITCODE -ne 0) { throw 'Version Abaqus non vérifiée' }
~~~

Avec `J23_LICENSE_MODE` réglé à `FLEXNET` ou `DSLS` selon la configuration
déclarée, consulter le serveur de licence correspondant. Consigner le statut
de la fonctionnalité Abaqus/Standard dans le relevé d'environnement.

~~~powershell
switch ($env:J23_LICENSE_MODE) {
    'FLEXNET' { & $abaqus licensing lmstat }
    'DSLS' { & $abaqus licensing dslsstat }
    default { throw 'Mode de licence Abaqus indéterminé' }
}
if ($LASTEXITCODE -ne 0) { throw 'Contrôle de la licence Abaqus en échec' }
~~~

Vérifier `odbAccess` via un script exécuté avec le Python Abaqus. Si un ODB
compatible préexistant est disponible, renseigner `J23_ODB_SAMPLE` pour
confirmer l'ouverture en lecture seule, sans calcul.

~~~powershell
$probe = Join-Path $out 'probe-odb-runtime.py'
@'
from __future__ import print_function
import os
import sys
import odbAccess
print(sys.version)
print(odbAccess.__file__)
sample = os.environ.get("J23_ODB_SAMPLE")
if sample:
    odb = odbAccess.openOdb(path=sample, readOnly=True)
    try:
        print(list(odb.steps.keys()))
    finally:
        odb.close()
'@ | Set-Content -LiteralPath $probe -Encoding ascii
& $abaqus python $probe
if ($LASTEXITCODE -ne 0) { throw 'Import ou lecture odbAccess en échec' }
~~~

### Datacheck autorisé

Exécuter chaque lancement sous la supervision prévue par le mandat.
Le contrat donne au plus un datacheck et un calcul, 1 CPU, 1 800 s,
4 GiB RSS souple, 512 MiB de temporaire et 1 GiB de sorties.

~~~powershell
$check = New-Item -ItemType Directory -Path (Join-Path $out 'abaqus-datacheck') -ErrorAction Stop
Push-Location $check.FullName
try {
    $scratch = (New-Item -ItemType Directory -Path 'scratch' -ErrorAction Stop).FullName
    & $abaqus job=j23_c3d10_check "input=$deck" "scratch=$scratch" datacheck cpus=1 output_precision=single resultsformat=odb interactive
    if ($LASTEXITCODE -ne 0) { throw 'Datacheck en échec' }
} finally { Pop-Location }
~~~

Les traces du datacheck déterminent le passage au calcul. Examiner les
messages, l'identité du deck lu et les contrôles d'appuis, de pas et de masse
décrits dans le dossier J23.

### Calcul autorisé

~~~powershell
$solve = New-Item -ItemType Directory -Path (Join-Path $out 'abaqus-solve') -ErrorAction Stop
Push-Location $solve.FullName
try {
    $scratch = (New-Item -ItemType Directory -Path 'scratch' -ErrorAction Stop).FullName
    & $abaqus job=j23_c3d10 "input=$deck" "scratch=$scratch" cpus=1 output_precision=single resultsformat=odb interactive
    if ($LASTEXITCODE -ne 0) { throw 'Calcul Abaqus en échec' }
} finally { Pop-Location }
~~~

### Validation des sorties

Après lecture des traces de réussite du calcul, exécuter les commandes
suivantes. Le contrôle final exige les 800 temps et les 100 points de réaction
et rend un statut descriptif.

~~~powershell
Push-Location $solve.FullName
try {
    & $abaqus python $files['extract_abaqus_history.py'] j23_c3d10.odb abaqus_history.csv
    if ($LASTEXITCODE -ne 0) { throw 'Extraction ODB en échec' }
    & $python $files['compare_external_history.py'] --qf-csv "$preflight/site_assets/qf_euler_bernoulli_probe_histories.csv" --qf-reactions-csv "$preflight/site_assets/qf_support_reaction_checkpoints.csv" --external-csv abaqus_history.csv --output-json comparison.json --output-plot comparison.png
    if ($LASTEXITCODE -ne 0) { throw 'Comparaison J23 refusée' }
    $result = Get-Content comparison.json -Raw | ConvertFrom-Json
    if ($result.status -ne 'DESCRIPTIVE_EXTERNAL_COMPARISON' -or $result.sample_count -ne 800 -or $result.support_reactions.sample_count -ne 100) {
        throw 'Résultat J23 incomplet ou inattendu'
    }
} finally { Pop-Location }
~~~
