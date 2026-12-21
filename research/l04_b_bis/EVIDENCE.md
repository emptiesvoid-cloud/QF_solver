> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# Provenance et rejeu

Le produit de référence historique est `5300c848c3908b248cdc355327105fc070441b3e`. La baseline produit vérifiée avant le gel est `77a92c88f8a85e94fdbf8f13ea2013d9db99a36a`. La branche a suivi `59c0a5b6d60609903d568a1419a49a7b7b963ce6` après la consolidation #207. Cette avance ne contient que `research/l02_b3f/`. L’arbre source produit est `b60d0c3b331f5e320a0bf038f2606135c1926e44` aux trois étapes. La candidate a pour arbre source `7599f5dee4e0985f3bed4b4b4502ee508d0e4cf5`.

La wheel a été construite dans une extraction de `git archive` de `f9cc5ad84019eba552a9e91580a28075636bc5f0` avant la synchronisation documentaire. L’arbre complet de cette extraction est `ac21be4bb75587472540436efa0e8e8d701cf134`. Son ZIP a le SHA-256 `d2509b41c17bc70ed14e437862bea032e5940f78211b26a50fa2d853d2f96fc9`. Les entrées de packaging et l’arbre source sont identiques après la synchronisation. `pip check` réussit. La wheel candidate a le SHA-256 `d1407d6cd4de5bcb8a2e6886fb7e68b0d7730be59e15b4f70cbae07afbcb8c4c`.

## Rejouer depuis le ZIP public

Le ZIP contient l’archive publique historique exacte, la wheel candidate, les instantanés terminaux produits par les sérialiseurs publics, les enregistrements des deux environnements et les scripts. Le ZIP Owner a été vérifié localement et ses empreintes publiques figurent dans `evidence/HISTORICAL_AUTHENTICATION.json`. Le modèle, les checkpoints et le résultat public d’origine sont dans le ZIP imbriqué. Vérifier le manifeste puis extraire dans un répertoire neuf, hors checkout.

```powershell
py -3.13 -B package.py verify L04-B-bis-public.zip
```

Sous Windows, préparer un venv CPython 3.13 (mesure publiée avec 3.13.1), en y installant NumPy 2.2.6, SciPy 1.15.2, matplotlib 3.10.3, threadpoolctl 3.6.0 et la wheel candidate contenue dans le ZIP. Depuis le répertoire extrait, exécuter les commandes suivantes. Le superviseur enregistre le budget Windows avec les adaptateurs gelés du dépôt. Les versions et empreintes des modules sont vérifiées dans le rejeu.

```powershell
$python = '[LOCAL_PATH_WITHHELD_001]'
$scripts = '[LOCAL_PATH_WITHHELD_002]'
$base = (Get-Location).Path
$wheel = "$base/wheel/qf_solver-0.3.0-py3-none-any.whl"
py -3.13 -B supervise_replay.py $scripts $python "$base/job-after" "$base/replay.py" after "$base/inputs/L04-B-public.zip" $wheel "$base/after.json" --terminal-exports "$base/after-terminal"
py -3.13 -B compare.py ./evidence/BEFORE.json ./after.json .
```

Le rejeu `before` prend la wheel historique de SHA-256 `53ac837c1ed90eef324f54e6bc376dd410216b0ce64838c4ff66ac77cf31934d`, incluse dans le ZIP Owner, et les mêmes entrées publiques. La vérification candidate peut aussi utiliser la capture historique authentifiée fournie. `package.py repack` reconstruit le ZIP byte pour byte à partir des membres vérifiés. `generate` recrée l’archive à partir du dossier de recherche et du répertoire des artefacts mesurés. Pour le rapport autonome, `render.py` utilise Python-Markdown 3.10.2. Les données numériques ne dépendent pas du rendu HTML.

Les premiers reçus `before-01` à `before-04` correspondent à la mise au point du lecteur et de ses témoins. Ils consignent respectivement un libellé de type historique, la méthode du DTO d’entrée synthétique, la garde matériau corotation et la limite de lecture d’une cellule CSV. La règle d’acceptation, les quatre checkpoints et les sources de la wheel de référence sont restés les mêmes. Le lecteur `before-05` termine avec succès et produit la capture utilisée. Les deux rejeux réussis de la candidate donnent le même SHA-256 de capture.

## Gouvernance

Le ruleset GOV-030-C exige trois contrôles de GitHub Actions, application 15368. Les trois sont au succès sur la baseline synchronisée `59c0a5b6d60609903d568a1419a49a7b7b963ce6`. Les reçus des deux baselines et de #215, ainsi que l’enveloppe distincte proposée pour l’ouverture de la candidate, sont conservés dans `evidence/governance/`. Les 16 tests locaux du vérificateur de gouvernance réussissent. Les résultats des contrôles de la baseline ne valent que pour cette identité. [Logiciel](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49653285538/job/152932441751) · [Distribution](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49653285755/job/152934341083) · [L01](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49653285519/job/152944374753)

[PR scientifique #215](https://github.com/emptiesvoid-cloud/QF_solver/pull/215) · [Consolidation #207](https://github.com/emptiesvoid-cloud/QF_solver/pull/207) · [Rapport](REPORT.md)
