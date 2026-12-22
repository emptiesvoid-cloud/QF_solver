> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# L02-B4a · Méthodes, provenance et reproduction

[Décision](REPORT.md) · [Dérivation](DERIVATION.md) · [Critères](PROTOCOL.md) · [Environnement](installation.json) · [Registre des jobs](receipts.json) · [Livraison](delivery.json)

## Identités

La [PR B4 #193](https://github.com/emptiesvoid-cloud/QF_solver/pull/193) était ouverte en brouillon au contrôle. B4a part de la cible consolidée et consulte les objets B4 sans intégrer sa branche. Les arbres Git, les parents et les empreintes des fichiers lus figurent dans [inputs.json](inputs.json). Les références de départ et les limites sont dans [execution.json](execution.json).

| Objet | Révision ou empreinte SHA-256 |
|---|---|
| Cible 0.3.0 et parent direct du gel B4a | `cf06504fc3f75ce771b2a365560e60e4cb986da1` |
| Construction B2a | `0bf5612c2a99108897b9654d5383bd568d784457` |
| Gel B4, ancêtre de la tête B4 | `a730982383691767bc59dea40eea221db767bde2` |
| Tête B4 | `9b42c0659ed2922c2ce07d22b9ddc0316b67cffd` |
| Fusion synthétique B4, parents cible puis tête | `015fe5663773632ae886748151991b42eb954930` |
| Archive B2a historique, non redistribuée ([limites de la projection](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md)), 116 fichiers hors index | `70085225b084ed6bc5b1795013cb2a3af987d911232c39a411f79980fa7cdaab` |
| Wheel qf_solver-0.3.0-py3-none-any.whl | `ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39` |
| Archive B4 historique, non redistribuée ([limites de la projection](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md)), 418 fichiers hors index | `971b3a51755549f5e7f00e851f081e5902dad22daf2b6e8269872d64ddeea7f7` |
| Archive B4 locale complète, 419 fichiers hors index | `cd4b14413bec16d2e08a1bbf16b58c68db20389da037649af45711093533e352` |
| [Gel B4a](https://github.com/emptiesvoid-cloud/QF_solver/commit/2d9f61349226dfed208bc392f73206d6b02c0877) | `2d9f61349226dfed208bc392f73206d6b02c0877` |
| [Empreintes du gel](freeze.json) | `f3a9033273eb08866a7372e7b5c9e60cbcdc117e472f1d8aacc1b219ec87da1e` |
| [Résultats et code de lecture complémentaire](https://github.com/emptiesvoid-cloud/QF_solver/commit/4c40a11306f515300e68e24fd157958799dd9983) | `4c40a11306f515300e68e24fd157958799dd9983` |

La wheel provient du ZIP B2a, avec comparaison octet par octet à celle du ZIP complet B4. Les matrices, vecteurs, exports natifs et tableaux de gauchissement et d’énergie correspondants des deux ZIP B4 ont été comparés. Les 658 entrées de l’inventaire B2a concordent avec Git. Les 570 fichiers des paquets installés concordent avec la wheel et les sources inventoriées. La différence Git de `src/` et `pyproject.toml` entre B2a et la cible est vide. Seule la wheel installée fournit les modules de calcul. Aucune construction de remplacement.

Le dossier de campagne est `[LOCAL_PATH_WITHHELD_001]`, avec worktree `repo` et environnement `venv` distincts. L’archive locale d’origine est `[LOCAL_PATH_WITHHELD_002]`. Les documents [REPORT](https://github.com/emptiesvoid-cloud/QF_solver/blob/9b42c0659ed2922c2ce07d22b9ddc0316b67cffd/research/l02_b4/REPORT.md), [METHODS](https://github.com/emptiesvoid-cloud/QF_solver/blob/9b42c0659ed2922c2ce07d22b9ddc0316b67cffd/research/l02_b4/METHODS.md), le contrat, les résultats et le fichier de moments B4 restent des références historiques. Les décisions de B4a ne modifient aucun statut antérieur.

## Calcul et indépendance

1. [witness.py](witness.py) appelle la projection de la wheel avant calcul du candidat. Le [jeu gelé](witnesses.json) donne x, x′, les deux coordonnées locales, d = x′ − x, R, h, les connectivités, les origines, les sept vecteurs sur chacun des deux nuages et les sondes. Le témoin plan est un nouveau passage des coordonnées x′ de M1 dans la routine native, avec l’écart d’arrondi associé. Le contrôle distinct est un quadrilatère irrégulier en XY. Les données numériques sont en double précision.
2. [history.py](history.py) lit les quatre couples `primary.npz` et `elements.npz` du ZIP public, les repères du prévol, les exports, les tableaux et les verdicts. Il compare tous les indices et toutes les matrices locales disponibles aux calculs de la wheel. Les champs archivés `native_internal − f`, `native_residual` et les réactions aux appuis sont vérifiés avant lecture. Aucune matrice du système global ou réduit n’entre dans les opérations numériques. Les actions et les décalages de bras sont additionnés avant toute identification de nœuds communs.
3. [study.py](study.py), [geometry.py](geometry.py) et [mechanics.py](mechanics.py) opèrent sur des matrices 24 × 24. La projection est vérifiée contre le gel. Comparaison des blocs, des deux congruences, du spectre symétrisé et de l’asymétrie avant symétrisation. La distance d’un mode est ‖q − ZZᵀq‖/‖q‖, Z étant la base orthonormale des valeurs propres classées nulles de DᵀKD. Le conditionnement est le rapport des extrêmes strictement au-dessus de la bande des zéros. Le maximum d’action sur x est distinct de celui sur x′. Dans [decisions.json](data/decisions.json), un contrôle réussi de N concerne son plan projeté. Le défaut physique de N est consigné séparément.
4. Le centre est lu par la routine élémentaire B2a avec le vecteur d’origine puis, uniquement pour les sondes locales et les mouvements, avec Hq fourni en entrée. La comparaison directe avec B·Tq vérifie ces conventions. Les mesures aux points de Gauss utilisent les matrices de déformation de la même wheel. Ce contrôle ne reconstruit pas un champ nodal global.
5. [independent.py](independent.py) tourne dans un autre processus, sans import de solveur ni de code de la première lecture. Les tangentes bilinéaires centrales donnent le repère, les hauteurs normales donnent les décalages. Des listes de composantes, produits vectoriels explicites et sommes `math.fsum` reconstruisent les vecteurs, les couples, les travaux et les 24 colonnes par bloc. Le moment est le travail des trois rotations virtuelles. Les forces historiques sont recalculées depuis les matrices archivées. NumPy décode les NPZ. Le contrôle ne réimplémente pas la loi de matériau ou l’intégration MITC. Deux processus, deux codes cinématiques, **un seul agent** et les mêmes données. Identifiant de routage enregistré, niveau d’effort non attesté.
6. [verify.py](verify.py) valide les deux passages des 26 fichiers de calcul, les 1 008 lignes de modes et les maxima. Les [résultats du rejeu](readback.json) sont identiques à l’octet près sur cette installation. Le complément [roundoff.py](roundoff.py) intervient après les résultats initiaux. Les quatre lignes dont la force brute excède 10⁻⁸ P sont relues sans changer leur statut. Chaque composante de la force est calculée comme travail d’une translation virtuelle unitaire. Les nombres binary64 deviennent des fractions exactes avant produits et sommes. On compare somme de l’action stockée, produit de C stockée, chaîne Tᵀ Kplan T et intégrale Σ (BTδq)ᵀDmat(BTq) det J, avec B et det J stockés et coefficients isotropes reconstruits rationnellement. Seuls les résultats finaux et leurs normes sont arrondis. Ce complément, répété à l’identique, ne remplace aucune mesure du gel.

## Guide des données

Les unités sont m, N, N·m et J. Chaque nom de géométrie dans [geometry.json](data/geometry.json) donne le fichier NPZ homonyme. [M1](data/M1.npz), [plan M1](data/plane.npz), [contrôle](data/control.npz), [M2](data/M2.npz), [série et changements de repère](data/invariance.json). Les archives se lisent avec `numpy.load(path, allow_pickle=False)`.

| Donnée | Ordre ou contenu |
|---|---|
| x, xp, d, xy, R, D, A, H, T | Positions, décalage, coordonnées planes, repère en lignes, diagonale de mise à l’échelle et transformations. |
| local_*, N_*, C_* | Rigidités totales ou par contribution. Suffixes total, membrane, bending, shear, drilling. Valeurs propres et rangs dans [operators.json](data/operators.json). |
| strain, tying_ABCD | Treize points, lignes Bm(3), Bb(3), Bs(2), Bd(1). Quatre Gauss, centre, huit points périphériques. Les jacobiennes et normales suivent le même ordre. |
| *_action, *_ratio, *_distance, *_energy, *_origin | Nuage de mouvement physique puis projeté, origine 0 (centre), 1 (origine globale), 2 (décalée), mode TX TY TZ RX RY RZ RN, puis 24 composantes pour l’action. RN est la rotation normale. |
| *_wrench, *_work | Pour les modes, l’axe supplémentaire initial du torseur choisit les bras x ou x′. Les six composantes sont F puis M. Le travail se termine par l’indice de sonde. |
| *_f, *_local_f, *_dual, *_work_matrix, *_local_work | Actions des quatre sondes, efforts du plan et retour dual, matrices de travaux 4 × 4 avec la variation virtuelle en ligne. Les suffixes physical_wrench, projected_wrench, plane_wrench distinguent les bras et la provenance des efforts. |
| N_fields, C_fields, N_center, C_center | Points × 9 × 11 pour les déformations. Sept mouvements au centre de rotation barycentrique puis quatre sondes. Au centre, 11 × 2 × 8 avec déformations généralisées puis résultantes, sans perçage. |
| MITC4-M*-F*.npz | Une ligne par élément B4. Coordonnées, projections, connectivités, actions originales recalculées, moments de décalage, torseurs et quatre énergies. Les quatre colonnes rigid donnent les deux maxima de rotation historiques, le nombre de zéros et le nombre de valeurs négatives significatives. |

## Supervision et incidents

[supervise.py](supervise.py) prend le verrou de campagne sans le supprimer. Il vérifie les empreintes des deux adaptateurs Windows du dépôt, l’ascendance, l’absence de différence produit et les scellés. Un nouveau répertoire par job contient commande réservée avant exécution, environnement contrôlé, flux et reçu. L’adaptateur démarre le processus suspendu, l’assigne au Job Object puis le reprend. Limite de commit 2 147 483 648 octets, 32 processus au maximum, un seul job à la fois, au plus 300 s par job et 1 800 s cumulées. Un reçu manquant consomme la réservation majorée. Les relevés RSS, espace libre et tailles de fichiers sont échantillonnés. CPython 3.13.1, NumPy 2.2.6, SciPy 1.15.2 et deux bibliothèques OpenBLAS à un fil. L’interpréteur pilote dispose de psutil.

- Le premier inventaire a lu l’arbre Git depuis un sous-répertoire. Échec sur CHANGELOG.md avant tout essai. La commande, la source initiale et l’erreur sont dans [receipts.json](receipts.json). Le deuxième inventaire part de la racine. Aucune substitution de binaire.
- Deux demandes de verrou ont été refusées par Windows avant réservation du calcul. Aucun processus scientifique lancé à ces deux occasions. Attente de la libération, puis acquisition normale et exécution sous le même verrou.
- Quatorze jobs jusqu’au complément inclus, **83,84 s** cumulées et pic de commit 238 796 800 octets. Zéro descendant à chaque sortie. Les deux emballages et la durée cumulée finale sont dans [delivery.json](delivery.json). Les reçus d’emballage et le manifeste extérieur sont postérieurs au ZIP. Aucune relance du solveur. Les CI automatiques du dépôt sont suivies séparément sur la PR.

## Rejeu Windows sans résolution

Utiliser un checkout propre de cette PR avec les scripts du dépôt, les objets Git mentionnés ci-dessus et Python 3.13.1 avec psutil pour le pilote. Les objets des deux références de la PR #193 peuvent être récupérés par Git tant qu’elles les désignent. L’identité de la fusion synthétique est contrôlée par ses parents. Le ZIP B4 complet est facultatif pour le rejeu public. Les octets de la wheel et les opérandes publics suffisent. Les dépendances épinglées doivent être disponibles pour pip. Le code de présentation et d’empaquetage utilise les données déjà publiées. Aucune étape du rejeu n’exécute les tests natifs B4.

```powershell
$ErrorActionPreference = 'Stop'
$p = 'research/l02_b4a'
$run = Join-Path $env:TEMP ('L02-B4a-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $run | Out-Null
$index = Get-Content -Raw "$p/SHA256.json" | ConvertFrom-Json
foreach ($item in $index.PSObject.Properties) {
    $f = Join-Path $p $item.Name
    if ((Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash -ne $item.Value.sha256) { throw $f }
}
Copy-Item research/l02_b2a/L02-B2a-public.zip (Join-Path $run 'B2a.zip')
python -B "$p/supervise.py" $run inputs venv install check witness study independent
if ($LASTEXITCODE -ne 0) { throw 'campaign' }
python -B "$p/supervise.py" $run witness-replay study-replay independent-replay verify package
if ($LASTEXITCODE -ne 0) { throw 'readback' }
foreach ($name in 'roundoff.json','modes.svg','readback.json') {
    if ((Get-FileHash "$run/verify/$name").Hash -ne (Get-FileHash "$p/$name").Hash) { throw $name }
}
```

Le contrôle à l’octet vise l’installation décrite, y compris version Python, bibliothèque de compression et arithmétique. En cas d’écart, conserver les fichiers des deux exécutions. Examiner les composantes et les échelles avant toute conclusion. Les nouvelles commandes et leurs horodatages restent dans le répertoire de rejeu. L’archive reproduit les preuves d’origine par tri des noms et horodatage ZIP fixe. L’index interne `members.json` couvre les fichiers du ZIP hors lui-même. [SHA256.json](SHA256.json) couvre les fichiers livrés hors lui-même, ZIP et reçus finaux compris.

## CI et identité de livraison

Les contrôles sur `0.3.0` sont déclenchés par GitHub après publication. Le corps de la PR B4a indique la tête effectivement poussée, les parents de sa fusion synthétique, les liens d’exécution et les conclusions observées. Cette séparation évite de changer le commit contrôlé en lui ajoutant ses propres résultats de CI. Les workflows communs de distribution, logiciel et L01 restent autonomes. Aucun lancement manuel de CI, changement de protection ou élargissement de la campagne locale.
