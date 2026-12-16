# Pièces et rejeu public

- `MODEL.json`, `GEOMETRY.json`, `ANALYTICAL_REFERENCE.csv`, `CRITERIA.json` et `EXECUTION_MANIFEST.json` conservent le modèle, les contrôles du témoin, l'oracle et le gel prospectif.
- `PREFLIGHT.json` conserve les deux refus de la route géométrique à quatre incréments et les empreintes des modules de l'installation. `REFUSED_GEOMETRIC_MODEL.json` est le JSON rejeté au prévol.
- `native/result.json` provient de l'écriture publique du résultat. `native/accepted*.npz` contient le checkpoint canonique et les quatre checkpoints des états acceptés. `native/policy.json` contient le verdict de politique. `native/runtime.json` identifie les conversions denses natives et les imports. `native/public-call.json` enregistre l'unique invocation. `native/readback.json` conserve la lecture des opérateurs à déplacements fixés.
- `receipts/` contient les reçus de l'essai synthétique du superviseur, du seul calcul public et de la relecture. Le compteur de sondage de l'adaptateur a indiqué trois processus au pic lors des deux dernières opérations malgré la limite déclarée de deux. Les reçus conservent l'observation telle quelle. Aucune sortie ni processus actif ne subsiste à la fin.
- `GLOBAL_RESULTS.csv`, `NODAL_COMPARISON.csv`, `FIELD_COMPARISON.csv`, `ENERGY_BALANCE.csv`, `NEWTON_HISTORY.csv`, `INDEPENDENT.json` et `VERDICTS.json` conservent les résultats et la contre-vérification. La ligne analytique continue des figures est une évaluation de l'équation scalaire. Les marqueurs représentent uniquement les quatre états calculés.
- `SHA256SUMS` couvre tous les membres du ZIP public sauf l'index lui-même. Les pièces utilisent leurs octets bruts, y compris les exports natifs. L'archive Owner contient également la wheel, le ZIP de sources gelées, les commandes originales et les journaux, les accords et l'environnement de l'exécution.

Installer NumPy 2.2.6 sous Python 3.13 pour le rejeu. Avec le ZIP dans le dossier courant et depuis un checkout de la PR, lancer cette commande.

```powershell
py -3.13 -B research/l04_b/replay.py research/l04_b/L04-B-public.zip
```

Le rejeu vérifie l'inventaire avant d'extraire les membres dans un dossier temporaire, exécute les deux lecteurs en processus distincts, puis compare les sept fichiers de résultats octet pour octet. La référence de reproductibilité numérique est l'environnement Windows avec les versions consignées dans le prévol. `package.py public` régénère le ZIP avec le même ordre de membres et les mêmes métadonnées. Le superviseur et le producteur natif sont conservés comme preuve du chemin exécuté. Le rejeu public n'appelle que les deux lecteurs hors solveur.
