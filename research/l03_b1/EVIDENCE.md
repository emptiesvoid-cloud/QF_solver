# Rejeu et conservation des preuves

## Jeux publiés

`L03-B1-public.zip` contient ce dossier scientifique, les données primaires sélectionnées, les reçus expurgés des chemins locaux hors étude et le manifeste interne. Les SHA-256 individuelles des artefacts complets L01 sont disponibles dans `PROVENANCE.json` avec leurs identifiants GitHub. Les reçus historiques sélectionnés conservent leurs octets d'origine et donc les chemins de machines éphémères de GitHub Actions.

Les originaux intégraux téléchargés, y compris les roues, les manifestes et les artefacts L01 sélectionnés, sont conservés avec les commandes et les journaux locaux intégraux dans `L03-B1-Owner.zip`. L'archive Owner est livrée localement à côté de la PR scientifique. Le fichier `OWNER_ARCHIVE.json` donne sa taille, son SHA-256 et la méthode de vérification. La duplication des autres résultats L01 reste dans l'archive Owner.

## Rejeu des données

Depuis ce dossier extrait, utiliser Python 3.13 avec NumPy 2.2.6 et threadpoolctl 3.6.0. Pour les figures et le HTML, utiliser également Matplotlib 3.10.3 et Markdown 3.8.2. Les données primaires de la sélection L01, le modèle et la référence sont livrés dans l'archive publique. Le rejeu des CSV et des JSON n'a pas besoin de QF Solver.

Sous PowerShell, exécuter les commandes suivantes.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
python -I -B compare.py --out ./replay
python -I -B replay_verify.py ./replay
```

Le contrôle d'intégrité vérifie le manifeste interne ou celui du dossier publié suivant le contexte, puis compare les sept CSV/JSON déterministes et le tableau des archives à l'octet près. `render.py` régénère les images PNG et le rapport autonome. La vérification complète du transfert par `intake.py` s'effectue dans le worktree et le venv de l'étude, avec les ZIP GitHub authentifiés remis à leur emplacement d'origine. Le code consigne séparément les inventaires des archives, la provenance de la wheel et les chemins d'import.

## Supervision

Les reçus L03-B1 publics regroupent les vérifications terminées et les reprises de lecture avant clôture. Les premiers échecs de vérification concernaient les fins de ligne du checkout Windows, l'ancien schéma du manifeste initial et la distinction entre le prévol de collecte et celui attaché à l'exécution archivée. Une comparaison lancée avant la fin de l'authentification a refusé la provenance absente. La lecture finale utilise les octets et les reçus du bon job. Ces incidents ne consomment aucun appel modal.

Les résultats sûrs à réutiliser sont les données numériques et leur identification dans `MODAL_BASIS.json`. Les reçus des témoins historiques attestent les contrôles effectivement exécutés avec leur propre budget. Les reçus L03-B1 portent sur la lecture sous 2 Gio. La CI automatique des contrôles de gouvernance de la PR reste un contrôle de consolidation séparé.
