# Audit des solides 3D · QF Solver 0.3.0

Le [tableau des 77 portées](portees.md) consigne les preuves et les contrôles restants au commit `a8eb56161582f71fdab9788681a5987bfaed56ba`. Les statuts techniques ont été confrontés à la CLI et à l’API de wheels installées hors checkout. Les décisions de portée restent celles des [capacités déclarées](../../../capabilities/index.md), des [exigences de qualification](https://github.com/emptiesvoid-cloud/QF_solver/blob/a8eb56161582f71fdab9788681a5987bfaed56ba/qualification/requirements.json) et des registres cités dans le tableau. J7 et les coques restent des chantiers séparés dans la [campagne multi-modèles](../../campagne-multi-modeles-0.3.0.md).

## Résultats à préserver

- **VV3D.** Les douze cas manufacturés couvrent TET4, TET10, HEX8 et HEX20. Les huit cas L1/L2 ont un transfert de post-traitement à état imposé sur la wheel locale a8 v7. Le diagnostic historique TET4-L3 conserve l’échec d’énergie scalaire relative `0,0615360686271 > 0,05`. Les contrôles de cas archivés et le critère de précision de la famille sont évalués séparément. Le double au volume réel L3 est un contrôle rétrospectif du collecteur.
- **HEX20 R4 / QUAD8.** L’archive C1 avec l’ancienne intégration donne 32 DDL libres hors tolérance. Dans la résolution R4 historique, le déplacement archivé est conforme au contrat d’affinité. Son moment relatif à l’origine du repère reste en échec, `5,8535610343e−9 > 1e−12`. L’accumulation exacte des entrées binaires réduit la valeur à `5,7224377446e−9`. La régression QUAD8 a8 v7 avec déplacement imposé assemble la rigidité et appelle le solveur global zéro fois. La tête auditée contient déjà [l’intégration QUAD8 et ses limites](https://github.com/emptiesvoid-cloud/QF_solver/blob/a8eb56161582f71fdab9788681a5987bfaed56ba/research/quad8_nodal_integration/README.md).
- **HEX20 regular-L2.** Le [modèle exact](https://github.com/emptiesvoid-cloud/QF_solver/blob/a8eb56161582f71fdab9788681a5987bfaed56ba/examples/hex20_regular_l2/regular-l2.json) a sa propre [qualification bornée](https://github.com/emptiesvoid-cloud/QF_solver/blob/a8eb56161582f71fdab9788681a5987bfaed56ba/qualification/hex20_regular_l2/owner_promotion.json), avec 128 HEX20 et forces nodales, sous l’identité gelée. Le `qualification-scope` des wheels locales v7/v8 rend ce scope pour le cas exact. Une variation de géométrie est hors portée. Ce résultat porte sur la flexion nodale et son contrat.
- **C48×4×4.** La trajectoire complète à 471 facteurs est celle de l’archive indépendante DOLFINx/Basix. Les résidus aux pas 1 et 12, ainsi que l’énergie terminale, sont relus sur des états imposés à la wheel locale v8. Les seuils restent ceux des preuves historiques. Au terminal, la comparaison directe de Cauchy conserve 768 composantes hors limite sur 580 608, réparties sur 424 sites. L’écriture du rapport s’est arrêtée après les captures primaires. La réduction hors ligne a été scellée et contre-vérifiée. La CLI et l’API classent le C48 exact expérimental avec un scope nul et la variante à quadrature inconnue comme non supportée.
- **Autres solides.** Les transferts A1, WP11 et les admissions J23 sont consignés par identité dans le tableau. La dynamique explicite possède une ligne dédiée. La comparaison d’une sortie archivée par rapport à une wheel qualifie le contrôle décrit sur la ligne. Le verdict d’une trajectoire ou d’un changement de matériau exige sa propre preuve.

## Rejeu depuis un checkout

Depuis la racine du dépôt, avec Python ≥ 3.11 et NumPy, exécuter les comparaisons hors solveur.

```sh
python -I -B docs/verification/0_3_0/solid3d-audit/replay.py
```

Le script vérifie les empreintes des extraits publiés, recalcule l’erreur d’énergie scalaire TET4-L3 à partir des deux énergies, compare les 60 valeurs C1/R4 à l’état affine et recalcule les bilans R4 à partir des forces et réactions nodales. La reproduction des échecs historiques est une réussite du rejeu. Sans les fichiers externes, la section C48 contrôle seulement le résumé de l’addendum et ses valeurs. Le script ne lance aucune résolution native.

Le contrôle d’identité et l’oracle analytique déjà livrés avec regular-L2 se rejouent indépendamment.

```sh
python examples/hex20_regular_l2/check.py
```

## Archives externes et vérification

Le détenteur des archives est le mainteneur Owner de ce dépôt. Les répertoires ci-dessous désignent les dossiers de la revue locale. Pour vérifier une pièce depuis une autre machine, copier le dossier correspondant en conservant les chemins relatifs du champ `external_sha256` dans [evidence.json](evidence.json). Les archives hors Git doivent être obtenues auprès du détenteur. Les wheels, les états volumineux et le dossier complet de revue sont conservés dans ces archives.

| Option du rejeu | Dossier conservé chez le mainteneur | Pièces vérifiées |
| --- | --- | --- |
| `--audit` | `qf_solids030_evidence` | Manifeste complet `SHA256SUMS.txt`, rapport `SOLIDES-030.md`, dossier d’entrée Owner, deux diffs, deux wheels, réductions et notes Terra |
| `--r4` | `evidence/r4-hex20-quad8-20261203` | Contrat de portée, manifeste d’exécution, observables, réduction et ledger final de la campagne historique |
| `--c1` | Sous `evidence/wp12-elements-loads-corrective-r1/wp12b`, dossier du nœud `test_wp12b_hex20_uniaxial_traction_patch` | Capture des 60 DDL antérieure au correctif |
| `--vv3d` | `evidence/wp12-vv3d-tet4-l3-optimized-diagnostic/VV3D-TET4-L3/diag-fd5eae09ff44-attempt-1` | Sidecar d’observables du diagnostic TET4-L3 |
| `--c48` | `QF-C48-Relative-Jacobian-Capture` | NPZ et reçus QF v8 des pas 1, 12 et 471 |
| `--dolfinx` | Dossier `capture` de `c24-dolfinx-c48x4x4-degree4-p15-r1` | États et journaux DOLFINx appariés |

Chaque option vérifie les octets contre les SHA-256 publiés. En fournissant les deux dossiers C48, le script recalcule les normes libres aux pas 1 et 12, l’énergie terminale et le nombre de composantes Cauchy hors limite. L’appariement passe par l’ID de cellule et la position du point de Gauss dans la cellule. Le seuil demeure `1e−4 Pa + 1e−10 × abs(σ_archive)` par composante.

```sh
python -I -B docs/verification/0_3_0/solid3d-audit/replay.py --c48 "$C48_CAPTURE" --dolfinx "$DOLFINX_CAPTURE"
```

Dans `--audit`, le manifeste d’origine contient 2 458 empreintes. Son SHA-256 est `9f5c51e2953ca0c4b41c8f03a6cfc1fd04c697d41aac2a83e1676901903a9c74`. Depuis la racine de l’archive et sur une copie intégrale, `sha256sum --check SHA256SUMS.txt` vérifie les pièces octet par octet. Le manifeste public de ce répertoire couvre la version LF des deux extraits publiés.

## Examen séparé des diffs et décisions Owner

| Candidat local | SHA-256 du diff | SHA-256 de la wheel d’essai | Périmètre observé |
| --- | --- | --- | --- |
| v7 sur `a8eb5616` | `d27ec3bc4e231e55f22deeea555970f9cf7e35eae4372910e050ef54c1505814` | `5015297cb6c374a4d588e6f08d88a27e32d560e82f3296674129b99b36b56d21` | Admission du cas regular-L2, traçabilité orthotrope, port expérimental Basix degré 4, diagnostics de moment et récupération TET10 StVK. Les modifications de charge de ce diff concernent les bras du bilan, tandis que l’intégration de face QUAD8 est déjà dans la base. |
| v8 sur `a8eb5616` | `0359a1b1c1b353682d61f1d479db63880638f4a9680700b5c15ca2d5bbb5e743` | `2b2129d5b1dfc17a3012ee09b7dcdeef8ce47da67d16982262f15c571b08e8e4` | En plus de v7, centrage des coordonnées du Jacobien pour la seule règle Basix degré 4 du TET10 lagrangien total. Le test ciblé échoue sur v7 et passe sur v8. Dans les deux wheels, seuls le module TET10 concerné et `RECORD` diffèrent. |

Les diffs ont été vérifiés chacun par application inverse à blanc dans leur worktree d’origine. Pour vérifier qu’un diff s’applique sans intégrer de code, se placer sur la base historique dans un worktree propre et lancer `git apply --check` sur chacun des deux fichiers externes. Le dossier `owner-review-a8/inputs.json` lie les pièces et critères déjà identifiés pour VV3D L3, C48, J23 et l’harmonique réduit TET4. Les mandats de résolution et les décisions de portée suivent les contrôles manquants de chaque ligne. Les corrections de code, le registre et les seuils historiques suivent leurs propres décisions.
