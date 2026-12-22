> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../../docs/evidence/g03_public_projection/NOTICE.md).

# Contre-vérification du modal MITC4 WP13-08

## Verdict sur le 16×4

**Échec reproduit au seuil gelé `1e−8`.** Les quatre empreintes des opérateurs reconstruits à `de837f9460bcdd0dccd3469935832b40723ea299` concordent avec WP13-08. Avec le premier couple propre archivé, le résidu vaut `2,6317020430528298e−8` en appliquant les matrices creuses, `2,631688525516191e−8` avec les matrices denses et `2,6316622889354633e−8` avec des produits en décimal à 70 chiffres. Le couple de comparaison dense archivé dépasse aussi le seuil. Le verdict historique demeure `KEEP_EXPERIMENTAL`.

Le rejeu reprend les 64 MITC4 du porte-à-faux isotrope `1 × 0,2 × 0,01 m`, `E = 70 GPa`, `ν = 0,3`, `ρ = 2 700 kg/m³`, coefficient de perçage `10⁻⁴`, masse cohérente, six DDL bloqués à `x = 0`. Les matrices ont été reconstituées sur ce cas unique avec l’assembleur et le réducteur de la tête auditée. L’identité des quatre opérateurs a conditionné toute interprétation numérique. Les deux ensembles de paires proviennent des archives. Aucune nouvelle extraction de valeurs propres, résolution par la route modale ou tentative de qualification n’a été exécutée.

## Identité et provenance

Les archives primaires se trouvent dans [WP13-08 final](../../../qualification/0_2_8/wp13_08_mitc4_modal_diagnostic/manifest.json) et [tentative 1](../../../qualification/0_2_8/wp13_08_mitc4_modal_diagnostic_attempt1/manifest.json). La source des deux producteurs est respectivement `eb027850c67c25839b9e066b54cfd7d3bb8915b0` et `292b4d85362885db59003c699b35099c8d3fad24`. Les manifestes gelés, le [contrat](../../../qualification/0_2_8/wp13_08_mitc4_modal_diagnostic_contract.json) et le [dossier WP04](../../../qualification/0_2_8/wp04_mitc_vnv.json) sont contrôlés par SHA-256. Les JSON en LF du dépôt correspondent aux empreintes des manifestes après conversion CRLF en mémoire. Les deux NPZ sont identiques, SHA-256 `29be07a3d93222c81b4565dce618e3e67521f912bd58295e61a96a3aca8c15ed`. Pour 4×1, 8×2 et 16×4, les tableaux persistés de la campagne et des deux rejeux concordent octet par octet. La tentative 1 garde ses deux indicateurs historiques faux. Elle comparait le maximum de campagne à la valeur de référence du 16×4 et incluait des champs non déterministes dans son empreinte sémantique. Le commit `eb027850` a corrigé ces deux points. Le maximum de campagne reste `4,307579448497758e−8` sur le 4×1.

| Opérateur | SHA-256 concordant avec l’archive |
|---|---|
| Rigidité globale CSR | `3e4db067ac096259bd80d236d0d02f46410438b2546b5e2b8e248aaee2ed865f` |
| Masse globale CSR | `4f941c35a77c95f9c27333ba1e89756ee92d966a9e5b3488b425373992fb5d27` |
| Rigidité réduite dense | `c806e1020234cbb83e44ddebd59f20bce7d87b1353cd80b67f0768ab90724dab` |
| Masse réduite dense | `b315b195bfbd699366ca3a2823226aa2b08594b29fce8baef9a79e96e24bd266` |

L’ordre global est `UX, UY, UZ, RX, RY, RZ` par nœud. Les 85 nœuds donnent 510 DDL globaux. Après blocage de 30 DDL sur les cinq nœuds de l’encastrement, les repères nodaux libres sont identiques au repère global. Les 80 `RZ` libres sont condensés, avec lignes de masse et couplage de masse nuls. Les 400 coordonnées restantes gardent `UX, UY, UZ, RX, RY` par nœud libre. Le script vérifie les indices. `K` et `M` réduites sont exactement symétriques à l’évaluation et la reconstruction à partir de leur triangle inférieur donne un écart maximal nul. Le choix du triangle lu par `eigh` est donc sans incidence sur l’opérateur évalué ici.

## Paires propres et précision

Le dénominateur gelé est `D = max(||Kφ||₂, |λ| ||Mφ||₂, 1)`. La colonne CSR teste l’application des opérateurs creux aux vecteurs sauvegardés. La colonne décimale recalcule chaque produit ligne par ligne à partir des coefficients et des paires float64. Elle mesure l’effet de la précision d’évaluation sur des données fixes.

| Mode | Fréquence archivée [Hz] | Résidu CSR64 | Résidu dense64 | Résidu décimal | Résidu décimal, paire de comparaison |
|---:|---:|---:|---:|---:|---:|
| 1 | 8,339361538 | `2,6317020e−8` | `2,6316885e−8` | `2,6316623e−8` | `3,2065469e−8` |
| 2 | 52,657869836 | `1,3793837e−9` | `1,3789907e−9` | `1,3789846e−9` | `1,7342930e−9` |
| 3 | 82,877130100 | `9,9474447e−10` | `9,9479150e−10` | `9,9477024e−10` | `4,4659103e−10` |
| 4 | 150,348619030 | `2,6355695e−10` | `2,6354189e−10` | `2,6354979e−10` | `2,2838479e−10` |

Pour le mode 1, le résidu décimal a une norme `1,9012365562e−5`, avec `||Kφ||₂ = 722,4470110251` et `|λ| ||Mφ||₂ = 722,4470116159`. L’erreur vectorielle normalisée du produit dense float64 est dominée par `Kφ` à `1,7561e−10`. Les contributions de l’évaluation de `Mφ`, de la multiplication par `λ` et de la soustraction sont respectivement `7,47e−17`, `5,35e−17` et `9,46e−25`. Le rapport d’annulation `|| |K| |φ| ||₂ / ||Kφ||₂` vaut `5,40e6`, celui de la masse `1,00`. L’erreur rétrograde normique en norme infinie `||r||∞ / ((||K||∞ + |λ| ||M||∞) ||φ||∞)` vaut `8,05e−16`. La mise à l’échelle par les actions du mode explique comment un résidu supérieur au seuil coexiste avec une erreur rétrograde de cet ordre. L’erreur rétrograde est un indicateur diagnostique.

La projection du résidu parallèlement à `Mφ` mesure la part pouvant être absorbée en ajustant `λ` pour `φ` fixé. Pour le mode 1 de production, la part parallèle sur `D` est `8,1770e−10` et la part transverse `2,6303916e−8`. En remplaçant seulement `λ` par le quotient de Rayleigh, le rapport à `D` vaut `2,6309407e−8`. L’angle entre `Kφ` et `Mφ` donne en outre une borne valable quel que soit `λ`, y compris quand `D` varie. Comme `||Kφ||₂ > 1`, chacune des deux branches du maximum conduit par projection au même sinus inférieur. Cette borne vaut `2,6303916e−8` pour la paire de production et `2,6687174e−8` pour la paire de comparaison. Un ajustement scalaire de la valeur propre ne peut donc satisfaire le seuil pour l’un ou l’autre vecteur archivé.

L’identité des matrices exclut un changement d’opérateur stocké entre ce rejeu et l’archive. Les résidus mesurés sont compatibles avec une extraction de paires sensible à la précision dans ce problème. L’origine précise de l’écart vectoriel entre l’assemblage flottant, la condensation, la transformation du problème généralisé et l’extraction elle-même reste ouverte. Les empreintes identifient les coefficients historiques et les produits décimaux mesurent leur action. Une comparaison à des coefficients de référence construits en précision supérieure et une nouvelle extraction constitueraient d’autres expériences.

## Formes, fréquences et sous-espaces

La référence analytique gelée est le premier mode de flexion Euler–Bernoulli, `β₁ = 1,875104068711961`, `f₁ = 8,2252176524 Hz`. Le MAC porte sur `UZ` à tous les nœuds, encastrement compris. Les fréquences recalculées depuis les valeurs propres coïncident avec les tableaux persistés sur les cinq maillages. Le pic d’écart entre les fréquences des deux ensembles de paires du 16×4 est `7,3321e−8 Hz`.

| Maillage | Premier mode [Hz] | Écart Euler–Bernoulli | MAC UZ | Résidu par les normes archivées, mode 1 |
|---|---:|---:|---:|---:|
| 4×1 | 8,394341096 | 2,05616 % | 0,999879826 | `4,3075575e−8` |
| 8×2 | 8,363500702 | 1,68121 % | 0,999959150 | `2,9755676e−8` |
| 12×3 | 8,346664247 | 1,47652 % | 0,999974004 | `3,3098600e−8` |
| 16×4 | 8,339361538 | 1,38773 % | 0,999979256 | `2,6316885e−8` |
| 24×6 | 8,333016906 | 1,31059 % | 0,999983407 | `3,8753547e−8` |

Au 16×4, les quatre valeurs propres sont positives et strictement ordonnées, avec un écart adjacent relatif minimal de `1,477`. Le Gram masse recalculé pour la production donne `1,0152e−15` de défaut relatif hors diagonale et `2,22e−16` de défaut maximal de normalisation. L’appariement de masse associe `1↔1`, `2↔2`, `3↔3`, `4↔4`. Les MAC diagonaux s’arrondissent à un et le hors-diagonale maximal est `1,81e−21`. Les distances en norme de masse entre paires unitaires appariées après mise en phase vont de `1,72e−11` à `6,04e−11`. Les quatre angles principaux sous métrique de masse, calculés par projection transverse et SVD pour garder la résolution près de zéro, valent `5,62e−11`, `1,23e−11`, `2,28e−12` et `1,55e−12 rad`. La forme du premier vecteur de comparaison donne un MAC UZ de `0,999979256` face à Euler–Bernoulli. Les deux ensembles de paires utilisent les mêmes opérateurs MITC4.

Sur la séquence complète, l’incrément relatif maximal de première fréquence est `0,36875 %` et chaque MAC dépasse `0,999`. Le sous-critère gelé de `2 %` sur la fréquence échoue au 4×1, ce qui explique le résultat `frequency_and_mode_gate=false` de la campagne étendue. La comparaison analytique gelée porte sur le premier mode. Les formes supérieures ont comme contrôle le couple de comparaison dense archivé. Le dossier [revue modale MITC4](../../../docs/verification/revue_mitc4_modale.md) documente aussi Navier et Code_Aster DKQ sur la plaque simplement appuyée. Les traces J5A/J5B dans `[LOCAL_PATH_WITHHELD_001]` et `[LOCAL_PATH_WITHHELD_002]` se rapportent à cette autre géométrie et à cette autre famille de modes.

## Reproduction

Depuis `[LOCAL_PATH_WITHHELD_003]`, l’option `--archive-only` vérifie les archives, le rapport de normes déjà sérialisées, les fréquences, les formes et le Gram enregistré. Le NPZ primaire ne contient ni opérateurs ni actions `Kφ` et `Mφ`. La commande de reconstruction fait un contrôle de provenance du module importé, reconstitue le cas unique 16×4 et compare les quatre empreintes avant d’appliquer les matrices aux paires archivées. Le résultat JSON est écrit sur la sortie standard. Exécution vérifiée avec Python `3.13.1`, NumPy `2.2.6` et SciPy `1.15.2` sous Windows.

```powershell
python -B research/shell_modal_030/mitc4/replay_wp13_08.py --archive-only
python -B research/shell_modal_030/mitc4/replay_wp13_08.py
```

Le contrôle complémentaire a reçu l’export hors dépôt `[LOCAL_PATH_WITHHELD_004]`, SHA-256 `705667db49e6c6d7bc1fdf71415564152b116ddd37236eb21a07e6db2bd969d1`. Cet export de diagnostic contient les opérateurs vérifiés, les indices globaux, les nœuds et les deux ensembles de paires. Le script peut produire un nouvel export avec `--export-operators` vers un chemin libre.
