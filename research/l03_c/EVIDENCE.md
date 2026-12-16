# Rejeu et archives L03-C

Le paquet `L03-C-public.zip` contient les modèles gelés, les références analytiques, les observations natives, les historiques comparés, les figures, le rapport autonome et les scripts. Les fichiers natifs du pas de 20 µs correspondent aux octets authentifiés du résultat L01. Les trois autres résultats sont ceux de la seule invocation par pas raffiné. Le manifeste a été gelé avant l’appel. Les reçus des archives historiques conservent leurs propres paramètres de supervision.

Pour rejouer les références et les comparaisons, extraire le paquet et exécuter `python -I -B replay.py` depuis le dossier extrait. Le script contrôle le manifeste, reconstruit les deux oracles et reproduit les huit sorties numériques publiées. Il lit les quatre historiques publics et n’importe aucune fonction du solveur. Les dépendances de visualisation sont Matplotlib 3.10.3, NumPy 2.2.6 et Markdown 3.8.2, pour régénérer les figures et le HTML via `render.py`.

L’archive Owner locale préserve les ZIP GitHub bruts, la wheel identifiée, les journaux et reçus supervisés intégraux. Son identité est dans `OWNER_ARCHIVE.json`. Les ZIP public et Owner ont chacun un manifeste interne. Le manifeste `SHA256SUMS` du dossier publié couvre aussi le ZIP public. L01 redonne les résultats étiquetés `ARCHIVED_L01`. Les calculs nouveaux sont étiquetés `NEW_NATIVE`.

Les WARNING Newmark sont conservés dans les sorties natives ainsi que dans les tableaux dérivés. Les rapports L03-A, B1 et B2 restent des jeux de preuves séparés.
