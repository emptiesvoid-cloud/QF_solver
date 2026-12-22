# Lire un rejet public HEX20

## Rejet du calcul après résolution

La CLI `qf-solver solve` écrit le JSON de résultat avant d’appliquer la politique d’acceptation. Le code de sortie 4 signale un rejet par cette politique. Avec l’API publique, `qf_solver.solve_model(model)` lève `qf_solver.QualificationGateError`. `exc.summary` contient le verdict public et `exc.result.to_dict()` donne le même résultat exploitable que le JSON CLI.

Dans ce résultat, lire `audit.checks` et filtrer les statuts `FAIL` et `WARNING`. Chaque ligne contient `name`, `status`, `value`, `limit` et `message`. Les grandeurs dimensionnées sont dans `audit.equilibrium`. Les deux portes, convergence du solveur et acceptation publique, ont des statuts distincts.

| Ligne de l’audit | Mesure SI et normalisation | Seuil PASS / limite WARNING |
| --- | --- | --- |
| `equilibrium:global_force_balance` | `‖force_imbalance‖₂` en N, divisé par le maximum des normes des résultantes externe et d’appui et de 1 N. | 1e−10 / 1e−8 |
| `equilibrium:global_moment_balance` | `‖moment_imbalance_about_origin‖₂` en N·m, divisé par le maximum des normes des moments externe et d’appui et de 1 N·m. | 1e−10 / 1e−8 |
| `equilibrium:free_relative_residual` | `free_residual_norm` en N, divisé par le maximum de la norme L² du second membre externe réduit et de 1 N. Sur la flexion nodale exposée ici, `external_load_norm` donne cette norme, puisque toutes les charges sont sur DDL libres. | 1e−8 / 1e−6 |

Au-delà de la deuxième borne, la ligne vaut FAIL. Le profil de qualification rejette aussi les WARNING applicables. Une réaction quasi nulle en résultante rend le plancher de 1 N actif dans ces cas de flexion, même si les forces nodales ou le moment d’appui sont élevés. Le seuil du bilan public diffère donc du contrôle mécanique avec 20 160 N comme échelle.

Dans la [campagne initiale archivée](data/historical-audit.json), le solveur a donné PASS sur les six cas, avec un rejet public du bilan de force pour `regular-l2` (1,74015937e−8), `regular-l3` (1,58152701e−8) et `distorted-l2` (1,45405878e−8). L1 régulier et L1/L3 distordus avaient WARNING. Les confirmations ultérieures restent liées à leurs propres captures et verdicts. Sur le [témoin QUAD8 distinct](../../research/hex20_nodal_bending_port/REGISTRE.md), les lignes de force et de moment sont également disponibles après un rejet.

Un rejet du solveur linéaire a le code CLI 3. L’erreur `NumericalConvergenceError` porte une entrée `diagnostics` que la CLI sérialise sur stderr. Pour une solution finie, le résidu L² `‖Ax − b‖₂` est rapporté à `max(‖b‖₂, ‖Ax‖₂)`. Pour les DDL de translation HEX20, le résidu absolu est en N. La CLI et l’API exposent la mesure relative et la tolérance sous `relative_residual` et `residual_failure_tolerance`, ainsi que `relative_residual_upper_bound` lorsqu’une borne d’arrondi déclenche le rejet.

## Rejet de géométrie

```sh
qf-solver check-mesh --input examples/hex20_regular_l2/regular-l2.json --json-report results/hex20-mesh.json
```

Le rapport CLI et `qf_solver.check_mesh(model).to_dict()` donnent `status`, `errors`, `warnings` et `details.element_quality`. Une géométrie invalide donne FAIL et le code 2. Un avertissement de géométrie est admissible en ingénierie. `check-mesh` le rejette avec le code 4 sous `--verification-profile qualification`.

- La déviation maximale du nœud milieu, rapportée à la longueur de son arête, avertit au-dessus de 0,05. Le rapport du minimum au maximum de det(J) échantillonné avertit au-dessous de 0,05. Ces deux mesures sont sans dimension.
- Le contrôle fatal exige un `det(J)` fini et strictement positif à chacun des 27 points de Gauss. J dérive les coordonnées physiques en fonction des coordonnées de référence. Le déterminant s’exprime en m³ pour un modèle SI. Si le déterminant minimum est positif mais sous-normal, le message donne le minimum brut observé et la borne inclusive `2.22507385850720138e-308`, égale à la plus petite valeur normale en float64.
- Le contrôle fatal exige également `det(J / ‖J‖₂) > 1e−14` et une valeur finie à chaque point. La norme matricielle ‖J‖₂ est la plus grande valeur singulière de J. Le message public inclut le minimum brut et le minimum normalisé sans dimension, avec leurs bornes. Par exemple, un HEX20 unitaire aplati à 10⁻¹⁵ m peut avoir det(J) ≈ 1,25e−16 m³ et échouer avec un minimum normalisé de 10⁻¹⁵. Ce critère diffère du rapport de variation entre points de Gauss. Pour un débordement ou une valeur indéfinie, le message précise la mesure concernée, le nombre de points non finis et la première valeur non finie. Le rapport JSON représente les métriques de qualité non finies par `null` et conserve le diagnostic dans `errors`.

[Audit d’équilibre](../../src/solveur/core/audit_checks.py) · [Validation de la géométrie HEX20](../../src/solveur/elements/solid/hex20.py)
