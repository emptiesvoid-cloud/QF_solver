> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# L02-B4c · Dossier de preuve

## Chaîne de conservation

[execution.json](execution.json) donne la base, les SHA Git, les SHA-256 des quatre archives, des deux wheels et des adaptateurs Windows. [PROVENANCE.json](PROVENANCE.json) enregistre les contrôles d’identité. [freeze.json](freeze.json) couvre les lecteurs et données gelés. Les deux gels antérieurs et leurs scripts sont dans [incidents](incidents/). La chronologie et les deux échecs sont décrits dans [METHODS.md](METHODS.md).

Les fichiers [RECEIPTS.json](RECEIPTS.json) et [DELIVERY.json](DELIVERY.json) forment un seul registre cumulatif. Le premier s’arrête avant l’empaquetage. Le second ajoute les commandes, reçus et journaux de clôture, le cumul final, le pic de commit et les SHA-256 des deux ZIP. Cette séparation évite une référence circulaire. Le [manifeste](SHA256SUMS) couvre tous les fichiers publiés sauf lui-même. Les identités Git finales et les trois contrôles automatiques GOV-030-C sont consignés sur la PR pour éviter de remplacer la tête contrôlée. La CI standard est extérieure au compteur manuel.

## Lecture des fichiers

| Question | Fichiers principaux |
|---|---|
| Les états et opérateurs sont-ils reproduits ? | [STATES](STATES.csv), [LOCAL_RANK](LOCAL_RANK.csv), [OPERATOR_COMPARISON](OPERATOR_COMPARISON.csv), [résultats](results.json) |
| Quels blocs changent ? | [CROSS_ENERGY_MATRIX](CROSS_ENERGY_MATRIX.csv), [COMPLIANCE_ATTRIBUTION](COMPLIANCE_ATTRIBUTION.csv), [CROSS_RIGID](CROSS_RIGID.csv) |
| Quelle continuité ? | [EDGE_GEOMETRY](EDGE_GEOMETRY.csv), [EDGE_COMPATIBILITY](EDGE_COMPATIBILITY.csv), [CHORD_STRAIN](CHORD_STRAIN.csv) |
| Quels transferts et voisinages ? | [SECTION_TRANSFER](SECTION_TRANSFER.csv), [SECTION_ROTATIONS](SECTION_ROTATIONS.csv), [RIGID_ACTION](RIGID_ACTION.csv), [RIGID_DEFORMING_DECOMPOSITION](RIGID_DEFORMING_DECOMPOSITION.csv), [ROUNDING](ROUNDING.csv) |
| Quel travail de perçage ? | [DRILLING_DISTRIBUTION](DRILLING_DISTRIBUTION.csv), [DRILLING_REGIONS](DRILLING_REGIONS.csv), [MEAN_FLUCTUATION](MEAN_FLUCTUATION.csv), [VIRTUAL_WORK](VIRTUAL_WORK.csv), [STATIONS](STATIONS.csv) |
| Quelle confiance ? | [RAYLEIGH](RAYLEIGH.csv), [RITZ_HISTORY](RITZ_HISTORY.csv), [spectre](spectral.json), [diagnostics complémentaires](explanations.json), [seconde lecture](review.json), [hypothèses](HYPOTHESES.json) |

Les CSV utilisent le point décimal et les unités SI sauf indication. Les indices u et K sont indépendants, 0 pour B4, 1 pour B4b. Les champs vides marquent une comparaison sans objet ou sans donnée archivée. Le tableau des différences d’opérateur est en N/m après homogénéisation. Les contributions de compliance, travaux et énergies sont en J. Les moments sont en N·m et les efforts membranaires en N/m. Les angles cinématiques sont en radians, les colonnes deg en degrés. Les rangs sont locaux uniquement.

## Archives et reproduction

Le ZIP historique, non redistribué dans cette version ([limites de la projection](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md)), contenait les entrées M2, les modules élémentaires extraits comme pièces historiques, les données calculées, les reçus de mesure, les scripts, les figures, le rapport autonome et son propre SHA256.json. Les NPZ de study contiennent notamment les cartes géométriques, les actions de perçage et les valeurs par charge. Les vecteurs d’essai sont dans spectral/trials.npz. Le ZIP local Owner L02-B4c-full.zip ajoute les quatre archives sources, les deux wheels historiques et les répertoires partiels des incidents. Les deux livraisons sont dans [LOCAL_PATH_WITHHELD_001] Aucune wheel reconstruite ou publiée.

Le contrôle indépendant peut se faire hors connexion depuis un environnement isolé disposant des versions de [requirements-windows.txt](requirements-windows.txt). Vérifier d’abord le ZIP contre DELIVERY.json ou SHA256SUMS de la tête publiée. Depuis le répertoire scientifique, la commande suivante décrit la relecture dans un répertoire neuf sous la même supervision Windows.

```powershell
python -I -B replay.py L02-B4c-public.zip [LOCAL_PATH_WITHHELD_002]
```

[replay.py](replay.py) vérifie chaque membre et le gel, extrait les pièces utiles puis appelle le lecteur indépendant en processus isolé avec un fil BLAS. Aucune importation des modules produit, résolution, recherche spectrale supplémentaire ou installation de wheel. La campagne utilise la même fonction via [supervise.py](supervise.py) et son étape replay. Le résultat attendu est passed égal à true dans rechecked/review.json. L’identité binaire de cette relecture sur le poste d’origine est consignée dans DELIVERY.json.

Pour examiner le chemin principal hors produit, conserver l’arborescence extraite et utiliser les lecteurs study.py, spectral.py, independent.py, report.py et figures.py avec deux arguments, racine des entrées et répertoire de sortie neuf du lecteur. Les étapes suivantes lisent les sorties sous les noms study, spectral et independent. Le budget spectral de cette campagne est clos. Les vecteurs archivés permettent la vérification sans relance. La reconstruction des ZIP par [package.py](package.py) fixe ordre et dates des membres et exige la livraison privée pour le ZIP Owner. Les sorties de clôture sont exclues de leur propre archive.
