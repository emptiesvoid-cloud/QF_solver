# Inventaire des preuves

[Rapport](REPORT.md) · [Protocole prospectif](PROTOCOL.md) · [Méthodes](METHODS.md) · [Manifeste](SHA256SUMS.txt) · [Archive publique](L02-B4b-public.zip)

## Provenance

- [Identités Git](identities.json), [empreintes des entrées](execution.json), [fichiers du gel](freeze.json), [inventaire produit](inventory.json), [reçus vérifiés](receipts.json). Le commit de construction est a334b82235fde9315cbe4e9a9be98cfd1b4004b7. La wheel candidate a pour SHA-256 `c7a7c688ff05f939e3b6b05aa977e1b3552660ba1447eca0401dd39c11430176`.
- Les modèles proviennent de [B1 #189](https://github.com/emptiesvoid-cloud/QF_solver/pull/189), [Q2 #196](https://github.com/emptiesvoid-cloud/QF_solver/pull/196), [B2b #191](https://github.com/emptiesvoid-cloud/QF_solver/pull/191) et [B4 #193](https://github.com/emptiesvoid-cloud/QF_solver/pull/193). La contre-épreuve historique utilise la wheel de [B2a #190](https://github.com/emptiesvoid-cloud/QF_solver/pull/190). Les données et lecteurs de [B4a #197](https://github.com/emptiesvoid-cloud/QF_solver/tree/824a450b40c9bfb6e297783ea2be4abb373fd016/research/l02_b4a) sont lus à la tête scientifique indiquée.
- [Décisions locales](gateA.json), [verrou des non-régressions](gateB.json), [résultats par cellule](GLOBAL_RESULTS.csv), [comparaison détaillée](REGRESSION_MATRIX.json), [table d’écarts](REGRESSION_MATRIX.csv), [blocs](BLOCKS.csv), [énergies](ENERGY_BREAKDOWN.csv), [mouvements](ELEMENTARY_TESTS.csv), [témoins](witnesses.json), [covariance et limite](invariance.json).

## Lecture des archives

Chaque ZIP contient SHA256.json avec chemins, tailles et empreintes des autres membres. L’ordre, la date et les permissions sont fixés par [archive.py](archive.py). Les horodatages et journaux natifs restent des données mesurées. SHA256SUMS.txt est externe aux deux ZIP. Les reçus du conditionnement, la vérification hors solveur et les empreintes finales figurent dans le dossier publié. Les résultats des CI automatiques et le SHA synthétique testé sont consignés sur la PR brouillon, en dehors de la tête qu’ils attestent.

| Dossier dans le ZIP | Contenu |
|---|---|
| repo/research/l02_b4b | Scripts, protocoles, figures, rapports, tableaux et manifestes antérieurs au conditionnement |
| repo/research/l02_b1, B4a | Lecteurs figés, oracles et historique du défaut de moment |
| historical, elementary-fixture | Matrices 24×24, sondes, spectres, actions, bras, coordonnées, géométrie, champs, résultats intermédiaires et échecs attendus |
| counter, package-supplement | Décision A indépendante, quatre cas sensibles à l’arrondi, contrôles locaux complémentaires des patchs et anciens reçus |
| build-data | Sources de construction, wheel, inventaire et environnement |
| prepare | Huit entrées, empreintes et données historiques nécessaires à la relecture, bandes B4 et contrats |
| states | États publics nouveaux seulement, vecteurs, rigidités élémentaires, CSR, captures, politique et JUnit |
| package-check | Extraits sans perte des champs nécessaires à la contre-lecture, avec empreintes des exports natifs entiers |
| verify-*, review-* | Lectures distinctes, partitions de l’énergie et erreurs aux références |
| jobs | Commandes, journaux standard et d’erreur intégraux, y compris les deux incidents et les reçus de fin de processus |

Les familles N et C désignent l’opérateur historique et celui de la branche. Dans les NPZ, les deux familles de positions suivent l’ordre physique, projetée. Les torseurs contiennent trois forces puis trois moments. Les blocs de déformation suivent membrane, courbure, cisaillement, perçage. Les dénominateurs de la comparaison historique sont les normes infinies des références. Une valeur relative absente sur une échelle nulle n’est jamais convertie en succès par ajout d’un plancher.

Le ZIP complet local se trouve dans `E:/qf_l02_b4b_20261215/delivery/L02-B4b-full.zip`. Il conserve en outre les sources historiques compressées, la wheel antérieure, les exports natifs intégraux, les données extraites et l’arbre d’entrée de la construction interrompue. Il exclut les caches d’installation, l’environnement virtuel et les métadonnées privées du worktree. L’archive publique contient les cinq rubriques natives nécessaires à la seconde lecture sous forme de JSON compact. Les empreintes des exports entiers sont conservées séparément.
