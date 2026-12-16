# B5c · Sources, contrôles et reproduction

[Rapport](REPORT.md) · [Dossier de provenance](PROVENANCE.json) · [ZIP public](L02-B5c-public.zip) · [SHA-256 externes](SHA256SUMS) · [Reçu du rejeu](PUBLIC_REPLAY.json)

## Sources historiques

| Source | Identité Git | SHA-256 du ZIP public |
|---|---|---|
| [B5, PR 199](https://github.com/emptiesvoid-cloud/QF_solver/pull/199) | [bee544960da6120c5d5ff09725b0224d2820f641](https://github.com/emptiesvoid-cloud/QF_solver/tree/bee544960da6120c5d5ff09725b0224d2820f641/research/l02_b5) | `7393733714c97be0c6ee9a5cccc3e041643b42e3218895bf3dbddc8445317dc6` |
| [B5a, PR 202](https://github.com/emptiesvoid-cloud/QF_solver/pull/202) | [54d844d3654759026ace03508d5db586992af06e](https://github.com/emptiesvoid-cloud/QF_solver/tree/54d844d3654759026ace03508d5db586992af06e/research/l02_b5a) | `c4511de906480e5e6e42078928725307cbe041d8dff379d2000dba359682c1c7` |
| [B5b, PR 205](https://github.com/emptiesvoid-cloud/QF_solver/pull/205) | [159908493bbc03ebc40afe1fb7a2c1caeddc839a](https://github.com/emptiesvoid-cloud/QF_solver/tree/159908493bbc03ebc40afe1fb7a2c1caeddc839a/research/l02_b5b) | `14044479dd55eb2e14c26518f2ee58f0353a88ad5259924b89d8b8726bca4792` |

La base distante initiale [5899bb07e6aaca1cc465dd7605652f4b718ad7e0](https://github.com/emptiesvoid-cloud/QF_solver/commit/5899bb07e6aaca1cc465dd7605652f4b718ad7e0) correspond à la clôture de la consolidation. La tête d'intégration de #199, a9026fbc8b25eb51d86d985991edba85ef175c06, contient le même dossier B5 que le commit scientifique. Les têtes #202 et #205 correspondent aux références de départ.

Le [prévol](prepare.py) rapproche 56, 64 et 57 fichiers de leurs objets Git et des trois manifestes, puis vérifie individuellement 104, 127 et 80 entrées de leurs archives publiques. Les 303 entrées de l'archive Owner B5b sont authentifiées localement. Son SHA-256 vaut `e953cd8921105fb550c4311d0c6df02cd5e974cd3cadc8dbbe70804046634b48`. Les fichiers des trois dossiers scientifiques concordent avec cette copie.

L'unique wheel utilisée est la copie B2a archivée dans B5b. SHA-256 `ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39`. Les 570 membres des paquets solveur et qf_solver ont été confrontés par empreinte aux blobs du [commit de construction 0bf5612c2a99108897b9654d5383bd568d784457](https://github.com/emptiesvoid-cloud/QF_solver/tree/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/elements/shell/mitc4) puis aux fichiers installés. Aucun opérateur candidat B4b n'est chargé.

## Ordre et indépendance

1. [FREEZE.json](FREEZE.json) et [FREEZE.sha256](FREEZE.sha256) scellent les champs, les géométries, le budget, les documents et les deux sources de prédiction. Les résultats historiques sont connus avant le gel. Les horodatages du poste ne sont pas certifiés par un tiers.
2. [oracle.py](oracle.py) utilise les projections trigonométriques, les intégrales affines fermées et les lois exactes de raffinement. [ORACLE_SEAL.json](ORACLE_SEAL.json) lie le gel et [ORACLE.json](ORACLE.json), qui identifie ANALYTIC.npz.
3. [independent.py](independent.py) repart des noms de champs, des rotations globales et des positions. Il évalue les deux termes de la dérivée par produits vectoriels et les formes symétriques du continu. Il déduit les axes des côtés des rectangles, reconstruit les polynômes bilinéaires et intègre les travaux par Simpson 3 × 3. Le calcul du continu utilise huit points longitudinaux par intervalle. Ni l'oracle fermé ni la bibliothèque produit ne sont importés. [SECOND_SEAL.json](SECOND_SEAL.json) lie cette lecture à [SECOND.json](SECOND.json) et à INDEPENDENT.npz.
4. Les deux prédictions ont été scellées avant l'installation et la lecture des routines mécaniques B2a. [READER_SEAL.json](READER_SEAL.json) fixe ensuite [native.py](native.py) et [review.py](review.py) avant évaluation. Les déformations brutes, variations et dérivées sont reconstruites avec la base et les fonctions de forme historiques. Les opérateurs liés, matrices de déformation, quatre rigidités et rigidité complète sont lus sur chaque élément. Seuls les jacobiens locaux 2 × 2 requièrent l'inversion géométrique normale de l'élément. Les actions locales sont des produits Kⱼ u et ne sont pas des réactions d'un système résolu.
5. Les contrôles comparent des codes et processus distincts. Ils partagent les mêmes paramètres, CPython 3.13.1, NumPy 2.2.6, les DDL et les conventions physiques. Il n'y a pas d'indépendance d'équipe, d'agent, de modèle ou d'expérience physique. [illustrate.py](illustrate.py) et [page.py](page.py) rendent les mesures déjà évaluées.

## Carte des fichiers

| Fichier | Lecture |
|---|---|
| [FIELDS.json](FIELDS.json), [GEOMETRY.json](GEOMETRY.json), [FRAMES.csv](FRAMES.csv) | XYZ, six DDL par nœud, axes t, G, N, aire, déterminants, rapport corde sur arc |
| [DIRECTOR_COMPARISON.csv](DIRECTOR_COMPARISON.csv) | Variations en XYZ, deux termes de la dérivée, erreur de R1/R2 relativement à R0, R3, spin et d. dx par mètre de corde, ds par mètre de référence |
| [CURVATURE_COMPARISON.csv](CURVATURE_COMPARISON.csv), [SHEAR_COMPARISON.csv](SHEAR_COMPARISON.csv) | Courbures en m⁻¹, termes d'ingénieur, cisaillements sans dimension et écarts de discrétisation signés |
| [STATISTICS.csv](STATISTICS.csv), [TRACE_JUMPS.csv](TRACE_JUMPS.csv) | Intégrale, moyenne, RMS et maximum aux sites contrôlés. Les vecteurs comportent aussi les moyennes XYZ. Saut sortant moins entrant au même nœud de section |
| [ENERGY_SCALING.csv](ENERGY_SCALING.csv), [RATIOS.csv](RATIOS.csv) | J et J/m² selon les deux conventions d'aire. twist_J est l'intégrale du terme mixte inclus dans bending_J. normal_bending_J est leur différence brute, avec le bruit de soustraction éventuel. Les cases analytiquement sans objet sont laissées vides |
| [POLARIZED_WORK.csv](POLARIZED_WORK.csv), [LOCAL_CROSS_WORK.csv](LOCAL_CROSS_WORK.csv) | Travaux en J par paire ordonnée, termes propres et croisés, valeurs locales pour les paires normales et tangentielles |
| [IDENTITIES.csv](IDENTITIES.csv), [HYPOTHESES.json](HYPOTHESES.json) | Écarts bruts, dénominateurs, maxima, seuils et conclusions. Les contrôles portent sur des scalaires ou des normes de tableaux homogènes |

Les tableaux NPZ sont préfixés par le nom de géométrie. Les axes suivent l'ordre des faces, des champs et des points de ORACLE.json. Les points Q1 à Q8 sont les sites d'intégration longitudinale à z nul, D et B les traces gauche et droite, A et C les autres attaches, g1 à g4 les points de la règle 2 × 2 native. Les points R0 et R1/R2 sont reliés par leur fraction de corde et d'arc et leur cote. Les valeurs sont exprimées en SI. Les conventions de colonnes des champs sont décrites dans ORACLE.json et SECOND.json. NATIVE.npz contient notamment les K de taille 24 × 24 par élément et bloc, les vecteurs locaux et globaux de chaque face, les actions, les quatre attaches covariantes, les travaux et les polarisations. Le tableau director regroupe δd en XYZ, ses dérivées suivant la corde puis la largeur et le spin. Aucune matrice de la bande assemblée n'existe dans le dossier.

## Rejeu public

Télécharger l'archive, vérifier sa ligne dans le manifeste externe et l'extraire dans un nouveau dossier court hors checkout sur Windows x64. Utiliser CPython 3.13.1 et les dépendances épinglées. Le premier appel contrôle INDEX.json avant l'installation. Le second lance uniquement les cinq lecteurs et rendus à partir des entrées gelées.

```powershell
py -3.13 -m venv .\venv
.\venv\Scripts\python.exe -I -B study\supervise.py
.\venv\Scripts\python.exe -I -B -m pip install -r inputs\requirements-windows.txt
.\venv\Scripts\python.exe -I -B -m pip install --no-deps --no-index inputs\qf_solver-0.3.0-py3-none-any.whl
.\venv\Scripts\python.exe -I -B study\supervise.py --replay
```

Le rejeu public ne requiert pas les données privées de provenance Owner. Les sources de B5, B5a et B5b restent identifiables aux commits ci-dessus. La wheel historique est incluse à l'identique. La vérification d'origine de prepare.py utilise les trois instantanés Git et le ZIP Owner local. Cette étape initiale est documentée et exclue du rejeu public.

Le [superviseur](supervise.py) contrôle les empreintes des deux scripts Windows du dépôt, fixe le plafond de commit du Job Object à 2 Gio, verrouille le dossier, limite BLAS à un fil et vérifie l'extinction des descendants. [RECEIPTS.json](RECEIPTS.json) rassemble les reçus de préparation et de mesure. Le budget total de 1 800 s s'applique au temps scientifique supervisé. Les CI hébergées sont distinctes.

Les résultats du rejeu se trouvent dans output et le bilan dans comparison.json. Les CSV et JSON sont comparés à l'octet et les NPZ tableau par tableau. Les deux NPZ prédictifs sont aussi liés à leurs empreintes. Des différences de bibliothèque mathématique peuvent rompre un rejeu strict sur une autre machine. Les écarts de rendu sont distingués. Le manifeste SHA256SUMS, le ZIP et PUBLIC_REPLAY.json sont extérieurs au contenu indexé pour éviter toute autoréférence.

Les liens et statuts effectifs des trois contrôles obligatoires GOV-030-C figurent dans la PR brouillon, avec les identités Git testées. La copie Owner locale conserve les sources historiques, les reçus complets, les contrôles de publication et les vérifications de CI. Aucun contrôle logiciel n'accorde une qualification mécanique.
