# J23 Code_Aster sur la maille J13

**Préflight hors résolution transitoire.** Code_Aster transitoire et la
corrélation historique J23/Abaqus restent `NOT_RUN`. La comparaison physique
Code_Aster relève du mandat suivant. Le dossier Aster s'ajoute au
[candidat de couverture J23](j23-c3d10-couverture-temporelle.md).

## Runtime

Le banc utilise Code_Aster **18.1.0, spack-local, linux/amd64** dans
`qf-solver/code-aster-headless@sha256:df70aa569db65f952cdfd4b1391acac4819d0afa46d0788ee756683b87fac579`.
Ce digest est celui du reçu du pilote J7 (SHA-256 du reçu
`8574dd7b788ca3bb0033dd876d8b5ec536527f54a21a3cb840a5c502b0e9b94c`).
Le label OCI du dérivé pointe sur la base
`simvia/code_aster@sha256:4629a21a109309bb97fbdc27d750445cc869e151e2e2ed6290f69539614e4435`,
qui est le digest de l'exécution F36 (SHA-256 de son manifeste
`c53334e38e4cab40623800a90156aae6fde8e43265556dc425f8eb91609fca01`).
Les deux images exécutent le même préflight J23. Les commandes de calcul
ci-dessous retiennent le dérivé J7. [Registre du pilote J7](campagne-multi-modeles-0.3.0.md#hex8-sri-j7) · [Dossier F36](../../examples/f36_tet10/README.md)

## Correspondance mécanique

| Quantité | QF / Abaqus historique | Code_Aster |
|---|---|---|
| Nœud \(i\) | Index QF \(i\) à partir de zéro, label Abaqus \(i+1\) | `N{i+1}`, mêmes coordonnées SI. Écart maximal de relecture `1,11e-16 m`. |
| Élément \(e\) | TET10 QF index \(e\), C3D10 label \(e+1\) | `M{e+1}`, TETRA10 en `3D`. Connectivité relue à l'identique, sommets 1–4 et arêtes 1–2, 2–3, 3–1, 1–4, 2–4 et 3–4. |
| Appui | 81 nœuds de \(x=0\), trois translations nulles | `CLAMP`, `DDL_IMPO DX=DY=DZ=0`. 243 DDL physiques bloqués, 3 888 libres. Les 486 multiplicateurs de la double dualisation donnent 4 617 entrées dans le système assemblé. |
| Sonde à mi-portée | QF 112 / Abaqus 113, \((1;\,0{,}05;\,0{,}05)\,\mathrm m\) | `MIDSPAN`, `N113`, `DEPL.DZ` global signé. |
| Sonde en bout | QF 116 / Abaqus 117, \((2;\,0{,}05;\,0{,}05)\,\mathrm m\) | `TIP`, `N117`, `DEPL.DZ` global signé. |
| Charge | 56 CLOAD en \(+Z\) sur \(x=2\,\mathrm m\) | 56 `FORCE_NODALE FZ` avec les mêmes amplitudes que le deck régénéré. Le RHS assemblé donne \((0,0,100)\,\mathrm N\) et le moment \((5,-200,0)\,\mathrm{N\,m}\) à l'origine. |
| Temps et état initial | 0, 10, 20, 80 ms, facteurs 0, 1, 0, 0. Repos initial. | `DEFI_FONCTION` linéaire par morceaux et état \(u=v=a=0\). Sans amortissement physique ou amortissement de Rayleigh. |

Le mailleur source contient 1 377 nœuds et 768 tétraèdres droits. Le préflight
vérifie la lecture native, le matériau isotrope \(E=210\,\mathrm{GPa}\),
\(\nu=0{,}30\), \(\rho=7\,800\,\mathrm{kg/m^3}\), les orientations du
maillage J13 et la masse géométrique de 156 kg. L'application de la masse
assemblée à chaque translation rigide retrouve 156 kg à
`1,7e-13 kg` près. Une entrée hors diagonale entre milieux de deux arêtes
adjacentes vaut `0,007738095238095244 kg`, en accord avec l'intégrale
polynomiale sur ces éléments et avec une masse consistante.

Le catalogue Aster 18.1.0 fixe `RIGI=FPG5` et `MASS=FPG15`. QF J13 emploie
Hammer4 et Duffy d'ordre 5. Avec des tétraèdres droits et un matériau constant,
le produit des gradients de forme a le degré 2 et celui des formes le
degré 4. Les règles visent donc les mêmes intégrales de raideur et de masse,
avec des points et des poids différents. Le témoin permet une comparaison
de la réponse discrète sur la même maille et au même pas. Il reste descriptif
et les champs aux points de Gauss des deux solveurs ne sont pas directement
appariables. L'intégrateur Aster est `DYNA_VIBRA` en base physique,
Newmark \(\beta=1/4,\ \gamma=1/2\), avec 800 pas fixes de 0,1 ms et archivage
à chaque pas. C'est le même schéma à accélération moyenne que QF J13. Le deck
C3D10 demande ce comportement avec \(\alpha=0\). Sa réponse reste inconnue.
[Catalogue Aster 18.1.0](https://gitlab.com/codeaster/src/-/raw/18.1.0/catalo/cataelem/Elements/meca_3d.py#L1562) · [DYNA_VIBRA sur base physique](https://code-aster.org/doc/v17/manuals/man_u/u4/u4.53.03/Calcul_de_r_ponse_transitoire_sur_base_physique.html)

## Extraction et couverture

Les scripts préservent les temps natifs, les UZ et le vecteur de réaction
de chaque nœud d'appui dans des CSV binary64 à 17 chiffres significatifs.
Les réactions utilisent \((K u + M a - f)\) projeté sur les DDL physiques
bloqués. Les entrées non physiques sont mises à zéro lors de l'action des
matrices. Le torseur est la force de l'appui sur le solide et
\(\sum \mathbf x_\mathrm{ref}\times\mathbf R\) à l'origine, en N et N·m.
Le facteur de charge est évalué par la fonction Aster linéaire par morceaux.
Les mesures de réponse n'utilisent ni interpolation ni réalignement temporel.

Les marques UZ sont les 800 temps positifs jusqu'à 80 ms. Les 100 marques RF
occupent les incréments 8, 16, …, 800. L'extracteur conserve les RF sur toutes
les frames. Le validateur exige une ligne par sonde et un vecteur fini pour
chaque appui à chaque temps, valide les deux grilles à `1e-12 s` et appelle le
comparateur J23 figé. Une éventuelle frame initiale à zéro reste dans la
capture native et est exclue des écarts. Le JSON garde les métriques
descriptives, les 100 torseurs aux temps natifs, l'identité Code_Aster et
l'origine du jeu de données. Le
préflight écrit `PRESCRIBED_SYNTHETIC_FIELDS`, le futur transitoire
`DYNA_VIBRA`.

Le préflight assemble \(K\), \(M\) et le RHS et contrôle les mots-clés
`DYNA_VIBRA` sans exécuter cet opérateur. Il crée un résultat natif
`DYNA_TRANS` à partir de champs imposés pour vérifier les accès réels aux
temps, aux déplacements et aux accélérations. Une série synthétique de 800
temps passe par le même export et le même comparateur. La troncature à
59,9 ms et le retrait d'un nœud de réaction à un temps présent sont rejetés
avant les écarts. Ces cas synthétiques exercent le logiciel et ne servent
pas de référence mécanique.

## Commandes PowerShell

Depuis le worktree Aster, définir `QF_RESEARCH_ARCHIVE_ROOT` vers la racine
de l'archive historique J23 contenant les NPZ d'entrée. La
[fiche de couverture](j23-c3d10-couverture-temporelle.md#préflight-local-et-tests)
donne aussi la commande d'extraction des NPZ depuis l'objet Git `c4ce0c8d`.

### Préparer et contrôler hors résolution

~~~powershell
$case = Join-Path (Get-Location) 'tmp/j23-aster-case'
python -m research.j23.code_aster.prepare --archive-root "$env:QF_RESEARCH_ARCHIVE_ROOT" --output "$case"
if ($LASTEXITCODE -ne 0) { throw 'Transfert J13 en échec' }
$image = 'qf-solver/code-aster-headless@sha256:df70aa569db65f952cdfd4b1391acac4819d0afa46d0788ee756683b87fac579'
docker image inspect $image --format '{{.Id}} {{.Os}}/{{.Architecture}}'
if ($LASTEXITCODE -ne 0) { throw 'Image épinglée indisponible' }
$check = (New-Item -ItemType Directory 'tmp/j23-aster-preflight' -ErrorAction Stop).FullName
docker run --rm --pull=never --network none --cpus 1 --memory 3g --mount "type=bind,source=$case,target=/case,readonly" --mount "type=bind,source=$check,target=/results" --env OMP_NUM_THREADS=1 --env OPENBLAS_NUM_THREADS=1 $image --no-mpi /case/preflight.export
if ($LASTEXITCODE -ne 0) { throw 'Préflight Code_Aster en échec' }
python -m research.j23.code_aster.validate --case "$case" --native "$check" --output "$check/synthetic-metrics.json"
if ($LASTEXITCODE -ne 0) { throw 'Rejeu synthétique en échec' }
~~~

### Transitoire sous mandat distinct

~~~powershell
python -c 'from pathlib import Path; import sys; from research.j23.code_aster.validate import verify_bundle; verify_bundle(Path(sys.argv[1]))' "$case"
if ($LASTEXITCODE -ne 0) { throw 'SHA-256 du paquet incorrect' }
$run = (New-Item -ItemType Directory 'tmp/j23-aster-transient' -ErrorAction Stop).FullName
docker run --rm --pull=never --network none --cpus 1 --memory 4g --mount "type=bind,source=$case,target=/case,readonly" --mount "type=bind,source=$run,target=/results" --env OMP_NUM_THREADS=1 --env OPENBLAS_NUM_THREADS=1 $image --no-mpi /case/transient.export
if ($LASTEXITCODE -ne 0) { throw 'Transitoire Code_Aster en échec' }
~~~

### Valider la sortie du calcul autorisé

~~~powershell
python -m research.j23.code_aster.validate --case "$case" --native "$run" --output "$run/comparison.json"
if ($LASTEXITCODE -ne 0) { throw 'Comparaison J23 refusée' }
~~~

Le lot préparé contient `j13.mail`, `model.json`, les deux tables de
correspondance, les scripts et decks Aster, les grilles J23 et les références
QF. `manifest.json` consigne le SHA source, les SHA des deux historiques,
du deck, du comparateur, des scripts et des fichiers générés, ainsi que
l'identité des deux images. Conserver les traces natives et le fichier
`native-origin.json` avec le résultat comparatif.

Pour rejouer le préflight avec l'image F36, ajouter `--image "$image"`
à la préparation avec le digest de la base Simvia, dans un répertoire
distinct. Dans la commande Docker de préflight, ajouter
`--entrypoint bash` avant `$image` et passer
`-lc 'source /opt/activate.sh; run_aster --no-mpi /case/preflight.export'`
après `$image`. La validation des CSV suit la même commande.
