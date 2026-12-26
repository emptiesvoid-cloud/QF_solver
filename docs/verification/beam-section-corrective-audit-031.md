# Audit correctif BEAM2 et sections de la candidate 0.3.1

Base auditée `72b87c2d4cecebfa8386ac5167546b5ebdef0877`, tête distante de
`working_0.3.1` au moment de la vérification. Branche locale
`fix/qf-031-beam-section-corrective-audit`. Les valeurs ci-dessous proviennent
de diagnostics de développement sous Windows, NumPy 2.2.6 et SciPy 1.15.2.

## Console rectangulaire

La construction historique normalisait la différence entre les deux nœuds
pour former `e1`. Elle choisissait Y comme référence, puis le remplaçait par Z
si `abs(e1.y) > 0.9`. Elle projetait cette référence sur le plan normal à
`e1`, normalisait la projection pour former `e2` et prenait
`e3 = e1 × e2`. Pour l’axe `(sqrt(0.19), 0.9, 0)`, les soustractions de
coordonnées et leur normalisation plaçaient des éléments du même axe de part
et d’autre du seuil. Avec Y, la force globale UZ sollicite `Iy`. Avec Z,
elle sollicite `Iz`, cent fois plus petit.

La console mesure 1 m et reçoit 1 N en UZ à son extrémité libre. Les six DDL
de l’autre extrémité sont encastrés. Les paramètres sont
`E = 210 GPa`, `nu = 0.3`, `rho = 7800 kg/m³`, `b = 0.01 m`, `h = 0.10 m`,
`A = b h`, `Iy = b h³ / 12`, `Iz = h b³ / 12` et
`J = h b³ (1/3 - 0.21 (b/h) (1 - (b/h)^4/12))`.

Le tableau local intègre la souplesse de Timoshenko par travail virtuel à
partir des repères réellement renvoyés par `Beam2Element.local_frame`. Sur
chaque intervalle `[a,b]`, la part de flexion est
`((1-a)^3 - (1-b)^3) / 3` multipliée par
`Fy²/(E Iz) + Fz²/(E Iy)`, avec `Fy` et `Fz` les composantes locales de la
force unitaire. La part de cisaillement vaut
`(b-a) (Fy²/(kappa_y G A) + Fz²/(kappa_z G A))`. Pour une orientation uniforme,
la référence est `1/(3 E I) + 1/((5/6) G A)`.

| Éléments | Audit fourni, automatique en µm | Base locale, automatique en µm | Correctif, automatique | Correctif, Y explicite en µm | Correctif, Z explicite en µm |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1 | 1,920 | 1,919619 | Refus explicite | 1,919619 | 190,491048 |
| 4 | 22,545 | 1,919619 | Refus explicite | 1,919619 | 190,491048 |
| 5 | 1,920 | 1,919619 | Refus explicite | 1,919619 | 190,491048 |
| 8 | 35,804 | 2,287923 | Refus explicite | 1,919619 | 190,491048 |
| 16 | 44,965 | 19,782342 | Refus explicite | 1,919619 | 190,491048 |

Le maillage local utilise les abscisses `linspace(0, 1, n+1)` multipliées
par le vecteur d’axe. Les repères mixtes à 8 et 16 éléments reproduisent le
mécanisme de l’audit. Les valeurs dépendent des choix binaires effectivement
faits sur chaque élément. La colonne Y explicite de la base locale donne
également 1,919619 µm pour les cinq maillages. Le contrôle `check_mesh` de la
candidate refuse les cinq modèles sans référence avant assemblage.

## Référence colinéaire et paramètres élastiques

| Cas | Base locale | Correctif |
| --- | --- | --- |
| Axe `10 [1,2,3] / sqrt(14)`, référence `[1,2,3]` | Refus | Refus |
| Même axe, référence `[10000,20000,30000]` | Acceptée, `det(R) = 0,357142857` | Refus |
| `nu = 0.8` | Python accepte, JSON refuse | Refus Python et JSON |
| `nu = -1` | `ZeroDivisionError` en Python, refus JSON | Erreur de validation Python et JSON |
| `E = 210 GPa`, `nu = 0.3`, `G = 55 GPa` | Python et JSON retiennent `55 GPa` | Refus Python et JSON |

Avec un axe représenté directement par `[1,2,3]`, cette installation refuse
déjà les deux références à la base. Le témoin de 10 m garde la même direction
et reproduit l'acceptation dépendante de l’échelle. Le déterminant 0,03968 et
l’erreur de déplacement de 491,9 % sont les valeurs de l’audit fourni.
Le correctif normalise le vecteur de référence et rejette
`sin(angle) <= 1e-12`. Les tests couvrent les parallèles, antiparallèles,
presque parallèles et les références valides de facteur `1e-300` à `1e300`.
Ils contrôlent `R Rᵀ = I` et `det(R) = +1` directement.

Avec un couple de 1 N·m sur la console de 1 m, la référence `T L/(G J)`
donne `3,964016684e-4 rad` avec `G = E/2,6` et `5,821283243e-4 rad` avec
`G = 55 GPa`. Cette différence analytique de 46,85 % illustre le choix du
module de cisaillement. L’entrée combinée est acceptée si l’écart entre les
deux modules, rapporté au plus grand, est au plus `1e-6`. Le `G` explicite
est conservé pour une entrée cohérente ou un modèle qui fournit `G` seul.

## Compatibilité et contrôles de la PR #227

- Hors de la bande fermée `abs(abs(e1.y) - 0.9) <= 1e-8`, les références Y et
  Z historiques sont conservées. Dans la bande, renseigner la direction
  physique dans `reference_vector` si `Iy != Iz` ou `kappa_y != kappa_z`.
  Les sections avec les deux paires égales utilisent Y dans la bande.
- La bande porte sur l’axe calculé à partir des coordonnées représentées.
  Une subdivision à grande translation d’origine peut dégrader la précision
  de cet axe. Un repère explicite fixe aussi les directions des charges et
  sorties locales des sections symétriques. Orienter les connectivités de
  façon cohérente le long d’une poutre.
- La masse locale en torsion reste fondée sur `rho (Iy + Iz)` et la rigidité
  sur `G J`. Le test compare la fréquence du stencil uniforme pour 1, 4 et
  16 intervalles à `sqrt(G J / (rho (Iy + Iz))) / (4 L)`. La documentation
  distingue toujours `rho J` de l’inertie polaire des sections non circulaires.
- La réponse de cisaillement et son export sont contrôlés sur les deux axes
  avec un champ analytique de console et deux facteurs de cisaillement
  distincts. La référence est `gamma = V/(kappa G A)`, complétée par les
  efforts signés aux deux extrémités.
- Le témoin historique `tests/test_external_audit_031.py::test_hex8_geometry`
  passe. La vérification compare les opérateurs et la géométrie mise en
  cache à leurs calculs de référence.

## Rejeu et consolidation

Les témoins de repère et de section sont dans
`tests/unit/test_beam2_corrective_audit.py`. Le tableau peut être reconstitué
en évaluant `local_frame` pour chaque intervalle avec ou sans référence et en
intégrant la formule de travail virtuel ci-dessus. Lancer les tests par nodeid,
par exemple `python -B -m pytest -q -p no:cacheprovider
tests/unit/test_beam2_corrective_audit.py::test_beam2_parallel_rejection_is_angular_and_scale_independent`.

Les tests historiques de rigidité, masse, schéma et repère de
`tests/unit/test_beam2_element.py`, les contrôles de schéma/section et le
témoin HEX8 ont été rejoués. Les résolutions directes de la console et les
rejeux historiques avec solveur attendent une autorisation Owner d’exécution
FEM de niveau 3. Le tableau local repose sur les repères et les références
analytiques. Le verdict `QF_031_BEAM_FRAME_AND_SECTION_CORRECTIONS_READY`
reste à établir après les rejeux.

Pour consolider, vérifier la tête de `working_0.3.1` et l’ascendance du commit
audité, puis appliquer le commit de la branche dédiée par `git cherry-pick`
sur la branche d’intégration. Figer les sources du rejeu avant de résoudre
les témoins autorisés. Les nodeids prioritaires sont les suivants.

- `tests/integration/test_beam2_corrective_cantilever.py::test_beam2_rectangular_cantilever_preserves_explicit_orientation_under_subdivision`
- `tests/integration/test_beam2_corrective_cantilever.py::test_beam2_automatic_orientation_outside_switch_is_subdivision_invariant`
- `tests/test_external_audit_031.py::test_beam_torsion`
- `tests/test_external_audit_031.py::test_beam_shear`
- `tests/test_external_audit_031.py::test_beam_export`
- `tests/integration/test_beam2_workflow.py::test_beam2_json_library_workflow`

Le manifeste d’exécution doit identifier la source de chaque rejeu, chaque
nodeid, les bornes numériques et la limite temporelle. Pour la console, la
borne proposée est de 16 éléments et 102 DDL totaux, avec 30 s par nodeid.

## Fichiers modifiés

- `src/solveur/elements/beam/beam2.py`
- `src/solveur/io/schema_analysis.py`
- `src/solveur/materials/beam.py`
- `src/solveur/materials/factory.py`
- `tests/unit/test_beam2_corrective_audit.py`
- `tests/integration/test_beam2_corrective_cantilever.py`
- `docs/elements/beam2.md`
- `docs/elements/beam2/interpolation_matrices.md`
- `docs/verification/beam-section-corrective-audit-031.md`
