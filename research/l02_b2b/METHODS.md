# L02-B2b · Protocole, filiation et relecture

[Résultats et décision](REPORT.md) · [Critères prospectifs](contract.json) · [Manifeste des cas](manifest.json) · [Preuves publiques](L02-B2b-public.zip)

## Identités immuables

Le worktree B2b a été créé sur `38f11b67e2c545748c978869f082a86fb2a1f490`, tête distante de `0.3.0` au démarrage après #188. Aucun écart sous `src/` ni dans `pyproject.toml` avec la référence historique `9221c810d1b25f668c22eb4ef34606a7672dfaad`. La campagne utilise l’artefact publié de [#190](https://github.com/emptiesvoid-cloud/QF_solver/pull/190), indépendamment de l’intégration de cette branche. La base Git de la PR et le produit ayant fourni les déplacements ont donc des identités distinctes.

| Objet | Référence |
|---|---|
| Tête [B2a](https://github.com/emptiesvoid-cloud/QF_solver/tree/a07bbdba93d70a5eb1c6ca6f3752d13eef785eb9/research/l02_b2a) | `a07bbdba93d70a5eb1c6ca6f3752d13eef785eb9` |
| Construction de la wheel | `0bf5612c2a99108897b9654d5383bd568d784457` |
| [Archive B2a](https://github.com/emptiesvoid-cloud/QF_solver/blob/a07bbdba93d70a5eb1c6ca6f3752d13eef785eb9/research/l02_b2a/L02-B2a-public.zip) | SHA-256 `70085225b084ed6bc5b1795013cb2a3af987d911232c39a411f79980fa7cdaab` |
| Wheel `qf_solver-0.3.0-py3-none-any.whl` | SHA-256 `ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39` |
| [Gel B2b](https://github.com/emptiesvoid-cloud/QF_solver/commit/7a5eff03ce3f7ae2c73c5f57fb9959ff61eaac24) | `7a5eff03ce3f7ae2c73c5f57fb9959ff61eaac24` |
| [Scellé des sources originales](source-seal.json) | SHA-256 `446fa59dad363a78a9af7d116dd745655ef4be85a102971ebd35bd6c76efbb74` |
| [Scellé des modèles et du prévol](model-seal.json) | SHA-256 `97827f8d9401b85d87b5fa6d7b8c2c14947b27a6dec8713298fc3feff6e04684` |

L’adaptateur [Windows](../../scripts/development_autonomous_l01_windows.py) a l’empreinte B1 `b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1`. La base d’exécution antérieure est décrite dans le [rapport B1](https://github.com/emptiesvoid-cloud/QF_solver/blob/aa3edf541a14dc27da97c71a10d585f68bc20402/research/l02_b1/REPORT.md), ses [méthodes](https://github.com/emptiesvoid-cloud/QF_solver/blob/aa3edf541a14dc27da97c71a10d585f68bc20402/research/l02_b1/METHODS.md) et ses [preuves](https://github.com/emptiesvoid-cloud/QF_solver/blob/aa3edf541a14dc27da97c71a10d585f68bc20402/research/l02_b1/EVIDENCE.md). Le [contrat des repères](https://github.com/emptiesvoid-cloud/QF_solver/blob/a07bbdba93d70a5eb1c6ca6f3752d13eef785eb9/research/l02_b2a/REPERE.md) et son [implémentation](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/post/shell_nodal_frames.py) fournissent les conventions de récupération. Face à la référence historique, les seules différences produit de la wheel concernent `stress.py`, `shell_nodal_frames.py` et `vtu_writer.py`. Aucun changement de produit entre sa construction et la tête B2a.

L’archive B2a a été extraite depuis le blob Git indiqué. Les 116 entrées inventoriées, 658 identités de blobs source et la wheel concordent. L’interpréteur neuf Windows x64 CPython 3.13.1 a installé cette wheel avec les [versions épinglées](requirements-windows.txt), dont NumPy 2.2.6 et SciPy 1.15.2. `pip check` a réussi. Le contrôle dans l’enfant compare les fichiers source, wheel et installation, dont 570 membres sous les deux paquets et aucun module Python source manquant. Les origines des imports et les pools BLAS sont enregistrés pour chaque appel. Aucun build local de substitution.

L’identifiant de routage relevé au démarrage est `gpt-6.3-astra`. Le niveau d’effort n’est pas attesté. La contre-vérification emploie une autre implémentation dans un autre processus, élaborée par le même agent. Aucune attestation d’une revue par un second modèle.

Au contrôle précédant la publication, la fusion de [#189](https://github.com/emptiesvoid-cloud/QF_solver/pull/189) a porté la cible à `28b89f361ced7faaf71db3ed2534c542a832428d`. Elle ajoute notamment la sélection B1 au lanceur, sans modification de `src/` ni du fichier `pyproject.toml`. La tête intermédiaire de #190 `be55dd692917165478e0cd3131b6d2abf8c0bbb2` conserve ces mêmes fichiers produit que la construction B2a. Aucune mise à jour distante n’est entrée dans les calculs. Le commit de gel conserve le lanceur exact. La CI automatique peut inclure des changements ultérieurs de la cible.

## Référence physique

[Krysl et Chen, *Benchmarking Computational Shell Models*, §6.1 et fig. 2](https://link.springer.com/article/10.1007/s11831-022-09798-5) décrivent le toit sur diaphragmes, la charge de poids rapportée à la surface et le déplacement de milieu de rive dans le sens de cette charge. Ils proposent une plage probable de 0,30200 à 0,30204 pied pour les modèles déformables au cisaillement. Le cas rigide au cisaillement et l’ancienne valeur de 0,3024 sont écartés pour ce contrat.

On applique une similitude. Les nombres exprimant les longueurs en pieds sont repris en mètres et les nombres exprimant les forces en livres-force sont repris en newtons. Les rapports L/R = 2, t/R = 0,01, l’ouverture de 80°, ν = 0 et la charge rapportée au module 90/(4,32×10⁸) restent identiques. Ainsi u/R conserve sa valeur pour le problème linéaire de même convention. Une conversion directe de la flèche en pieds vers des millimètres décrirait une autre taille de toit. Le chargement global descend suivant −Z. Les deux points du toit entier correspondent aux deux images symétriques du point de contrôle. La jauge UX ôte une translation axiale. Les diaphragmes souples du modèle historique n’immobilisent aucune rotation. Le coefficient de cisaillement 5/6 vient du modèle QF et du contrat de calcul. La bande publiée ne certifie pas le traitement de chaque détail d’appui ou de cinématique par le code.

Pour chaque déplacement signé `w` en mm, le score est `max(−302,04 − w, w + 302,00, 0) / 302,02`. La limite est 0,01 pour chacun des deux points. La vérification a été fixée avant les appels. Le précédent historique du 40×40 était connu.

## Du toit lisse au modèle

Le [prévol](preflight.py) utilise le [modèle initial](../../qualification/studies/mitc4_static_030_scordelis_lo_40x40/model.json) avec R = 25 m, L = 50 m, t = 0,25 m, E = 432 MPa, ν = 0 et une traction globale constante de −90 N/m² en Z, non suiveuse. Aucune gravité additionnelle. Pour chaque niveau, k = i(n+1)+j, x = 50i/n, θ = −40° + 80°j/n, y = 25 sin θ et z = 25 cos θ. Les sommets sont copiés à pas 1 ou 2 du fichier 40×40. La [copie MITC4-40](models/MITC4-40/model.json) conserve `effc99b2357b40b97fab58770d2c3d9ce9357471b17c7153e4d69b4b80dbe85e` et l’identité après chargement `760cd5acd7945da23d111439d77336c04b6fad7c71dcd1064192cf65c3c4facc`. Les modèles [MITC3-40](models/MITC3-40/model.json), [MITC4-20](models/MITC4-20/model.json) et [MITC3-20](models/MITC3-20/model.json) sont dérivés sans arrondir les coordonnées.

Les deux coupes x = 0 et 50 m imposent UY et UZ nuls. Le seul UX fixé est celui du nœud 0. Le masque des appuis est comparé aux indices du produit. Les points A− et A+ ont les indices 210 et 230, puis 820 et 860. Dans la cellule ordonnée A = (i,j), B = (i+1,j), C = (i+1,j+1), D = (i,j+1), les triangles sont ABC et ACD si i+j est pair, ABD et BCD sinon.

L’abscisse développée circonférentielle est j fois la corde `50 sin(40°/n)`. Les cellules sont affines. On vérifie les coins convexes, l’orientation extérieure de chaque normale, l’égalité des mesures développées et 3D, l’appariement orienté des arêtes intérieures et la couverture du contour rectangulaire. La partition indicée, l’injectivité du développement par bandes et la somme des aires excluent le recouvrement. Le jacobien constant minimal à 20 puis 40 vaut 1,09061 et 0,272694 m² sur le carré de référence [−1,1]², 4,36244 et 1,09078 m² sur le triangle unité. Le plus grand rapport d’arêtes est inférieur à 1,748. Le sinus minimal des angles dépasse 0,572. Détails et prédictions de diagnostics dans le [prévol enregistré](preflight.json).

L’aire développée vaut `Ah = 2500 n sin(40°/n)` en m². L’intégration indépendante des fonctions de forme donne des poids de 1/4 sur chaque rectangle et 1/3 sur chaque triangle pour la charge constante. Elle est confrontée au vecteur f capturé après assemblage, y compris les nœuds contraints. Les seules composantes analytiques non nulles du torseur sont Fz = −90 Ah et My = −25 Fz. Limite de 10⁻¹⁰ pour le pic nodal rapporté au pic indépendant et les deux écarts de torseur aux échelles ci-dessous.

## Bilans mécaniques

[Capture](test_native.py) par observation des arguments et retours de `ConstraintReduction.from_system`, `SolverAudit.from_state` et `StressPostProcessor.nodal_results`. Leurs fonctions originales sont déléguées avec les arguments d’origine. Aucune reconstruction de K. Chaque état conserve les matrices creuses K, réduite et de transformation, la charge, les indices de DDL, le déplacement, les efforts internes, les réactions et le résidu. La sérialisation JSON vient de `save_result`. Les seuils de petits diagnostics denses analysés dans le code sont 180 DDL totaux pour le rang, 256 libres pour Cholesky et 200 pour l’audit. Aucune des dimensions du toit n’y est éligible. Cette conclusion vient de la lecture statique des chemins.

La [première relecture](post.py) vérifie à 10⁻⁸ les grandeurs suivantes.

- Le résidu libre est le maximum absolu de Ku−f sur les lignes libres divisé par le plus grand des deux pics libres de Ku et f. Les couples sont divisés par 1 m.
- Les forces et moments d’appui sont sommés avec la charge externe. Pour l’origine O, les moments incluent x × F et le couple nodal. Les normes euclidiennes sont divisées par 90 Ah et 50 × 90 Ah. Les réactions sont comparées aux lignes contraintes, à l’échelle de charge nodale. Réactions libres et déplacements prescrits doivent être nuls.
- L’écart absolu entre fᵀu et uᵀKu est rapporté au plus grand de leurs modules. L’énergie de déformation est uᵀKu/2. Les dénominateurs sont physiques et non nuls.
- La symétrie est diagnostique. On compare aux images par x ↦ 50−x et y ↦ −y. Pour les translations, le décalage axial constant dû à l’ancrage est publié puis retranché. Pour les rotations, la réflexion est multipliée par son déterminant. Les écarts maximaux sont divisés par les pics des composantes du champ concerné. Ni u ni les mesures A− et A+ ne sont modifiés.

La [contre-vérification](crosscheck.py) repart des binaires primaires, de la CSR et du JSON. Elle déduit les rives des coordonnées et les jonctions du nombre d’ordonnées distinctes dans chaque voisinage. Les aires proviennent des deux côtés courts de chaque triangle rectangle, ou de leur produit pour un rectangle. Les rapports entiers de chaque binary64 donnent des dénominateurs communs en puissances de deux. Les produits et sommes de Ku, du travail et des torseurs sont effectués sur entiers. Seules les normes finales, divisions et métriques géométriques reviennent en flottant. L’exactitude des produits concerne les nombres archivés. Elle n’établit aucune borne rigoureuse sur l’erreur de la solution. Cette implémentation ne réutilise ni SciPy, ni QF, ni le module de première relecture. Le problème physique et les données de départ restent communs.

## Contrat nodal

La distance entre normales et l’écart au plan rapporté à la longueur locale doivent rester sous 10⁻¹⁰. Aux rives libres, le plan est celui d’une seule bande. À toute jonction intérieure, les normales des deux bandes diffèrent de 4° ou 2°. On attend donc 2(n+1) nœuds compatibles et n²−1 jonctions. La relecture contrôle les clés absentes, les indices des parents, le nombre de contributions, l’accessibilité des six composantes cinématiques et l’identité des données élémentaires avant et après la moyenne et dans le JSON.

Pour les nœuds compatibles, la base indépendante est (X, normale × X, normale). Les tenseurs de membrane et courbure sont reconstruits dans l’espace par produits extérieurs des axes parents avec demi-cisaillement d’ingénieur. Le cisaillement transverse est un vecteur tangent. Chaque contribution est projetée avant la moyenne. Les scalaires de von Mises par face sont moyennés séparément. Écart maximal absolu par champ divisé par le plus grand module de composante projetée avant moyenne, limite 10⁻¹⁰. Une échelle exactement nulle exige une différence nulle.

## Commandes et limites

L’installation vient de `scripts/development_autonomous.py l02-b2b --worktree-id l02-b2b provision`, lancée par `py -3.13 -B`. Après formatage et commit, le même lanceur a exécuté séparément `freeze`, `synthetic`, `preflight`, les quatre phases `case` avec leur nodeid et motif, puis `close`. Le [script de séquencement](run_matrix.ps1) décrit ces commandes. Les quatre réservations ont été consommées. **La relecture seule suffit pour vérifier les chiffres.** Aucun appel natif supplémentaire n’est autorisé par cette campagne.

Le [contrôleur](../../scripts/development_autonomous_l02_b2b.py) vérifie branche, worktree, ascendance, empreintes, identité des enfants et gardes, sous verrou Windows de campagne. Dix tests synthétiques ont réussi. L’expiration volontaire d’un processus avec descendant a donné `WALL_TIMEOUT_EXCEEDED` et zéro survivant. Le prévol réalise zéro résolution. La [supervision](../../scripts/l02_b2b_job.py) utilise un Job Object de 4 Gio engagés et 256 processus, un fil BLAS, 1 200 s par cas incluant sa relecture, 7 200 s cumulées. Limites de 8 Mio par flux, 16 Mio au total, 2 Gio de réserve disque, seuils surveillés de 2 Gio pour temporaires et archives, RSS observée avec seuil souple de 4 Gio. Le pic d’effectif échantillonné sur les 30 reçus est de six processus. Le [chronomètre](clock.json) agrège les quatre tâches d’installation et le temps mural depuis les synthétiques, attentes comprises. Les CI sur la fusion synthétique sont distinctes de ces calculs.

`solve_model(model, enforce_policy=True)` est appelé en statique linéaire, profil `engineering`, paramètres vides, méthode demandée et effective `direct`, backend `auto` résolu à SciPy sans repli. Aucun raffinement direct, correction de plaque lot07 ou voie factorisée expérimentale MITC3. L’éligibilité lot07 est négative dès le prévol. Les avertissements portent sur l’état de préparation du périmètre générique de chaque famille, avec en plus la maturité expérimentale de MITC3. Les bilans externes n’effacent aucun avertissement.

## Rejeu sans analyse mécanique

Depuis ce dossier, avec Python 3.13 et les dépendances épinglées disponibles, choisir un dossier d’extraction neuf. L’archive utilise ZIP/LZMA. Le module Python `zipfile` le prend en charge.

```powershell
Get-FileHash -Algorithm SHA256 .\L02-B2b-public.zip
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
python -I -B replay.py --archive .\L02-B2b-public.zip --extract .\relecture
```

Le [rejeu](replay.py) vérifie les 227 membres puis recalcule les métriques et les tableaux sans importer QF. Le contrôle de reproduction des sorties numériques admet un écart absolu de 10⁻¹⁴ ou relatif de 10⁻¹¹ pour les flottants. Les booléens et statuts doivent concorder. Ce contrôle de portabilité n’intervient pas dans les seuils scientifiques. Les [journaux de rejeu](delivery/public-replay/stdout.log) documentent la vérification effective. Les données détaillées sont sous `campaign/<cas>/`, les modèles sous `campaign/models/<cas>/` et les commandes, sorties et reçus sous `campaign/jobs/`. L’archive contient les scripts gelés et les sources de supervision. La [mise en page des déformées](illustrate.py) relit les mêmes états pour dégager les légendes. Le tracé d’origine est conservé dans le ZIP.

| Archive | Fichiers inventoriés | Octets | SHA-256 |
|---|---:|---:|---|
| [Publique](L02-B2b-public.zip) | 227 | 33 000 544 | `fc590c0d01ff3a7c0a76aa795a49dba7bb20096bbe8dbf2bdb1eace953f7461a` |
| Complète locale | 228 | 77 460 619 | `97aa3719413ee2b0c7fa98c9d7d39b085fdb182750593d724973258ba2c91a2e` |

Le [conditionnement](deliver.py) préserve localement les originaux. Les chemins de profil et les noms d’hôtes JUnit de 41 pièces sont occultés dans le ZIP public. La wheel reste accessible dans B2a. [La correspondance](redactions.json) donne les empreintes des fichiers originaux et publics, dont `sources.json`. Les scellés internes pointent sur les octets originaux. [L’inventaire public](SHA256.json) vérifie les octets diffusés. Les quatre commandes postérieures d’emballage, revue publique, vérification privée et illustration conservent leur double empreinte dans [jobs.json](jobs.json). La [preuve d’emballage](delivery.json) et le [reçu de l’illustration](illustration.json) sont extérieurs au ZIP.
