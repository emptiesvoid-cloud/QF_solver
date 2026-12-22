> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# L02-B4e · Piste de vérification

## Identités primaires

La branche de recherche part de 5899bb07e6aaca1cc465dd7605652f4b718ad7e0, tête distante 0.3.0 lue au démarrage. Aucun code candidat n'est intégré. Les archives sont des objets d'étude. [PROVENANCE.json](PROVENANCE.json) donne les arbres, parents, modules, octets et empreintes de 57 entrées. [execution.json](execution.json) donne les empreintes attendues et les limites.

| Étude | Pièce primaire | Usage |
|---|---|---|
| [B4 · #193](https://github.com/emptiesvoid-cloud/QF_solver/pull/193) | 9b42c0659ed2922c2ce07d22b9ddc0316b67cffd | Contrat, modèles, éléments, états diagnostiques refusés |
| [B4a · #197](https://github.com/emptiesvoid-cloud/QF_solver/pull/197) | 824a450b40c9bfb6e297783ea2be4abb373fd016 | Projections et ordre physique du transport |
| [B4b · #200](https://github.com/emptiesvoid-cloud/QF_solver/pull/200) | eb74dff1184d3f1d2af7645fa0c63a6c048891d8 | Opérateur candidat archivé, états WARNING |
| [B4c · #204](https://github.com/emptiesvoid-cloud/QF_solver/pull/204) | da8c6f3c17c66b952264eb68e7045517016e3b2f | Géométrie, blocs, travaux croisés |
| [B4d · #206](https://github.com/emptiesvoid-cloud/QF_solver/pull/206) | 8d73050d3d1d1c13cbcd5450af14b4fffed3b24b | Doublet, vecteurs, cartes et normes |

Le ZIP public B4d porte le SHA-256 2a9c6a968f01a6d61dd561ce1dc334eb55bed4d524c41bec65112d754d4dd176. Le ZIP Owner B4d porte 3b21bf78400e279aa55b75027c63c148b25827c68cda501b0e8241b32325839b. Les membres publics hors manifeste sont identiques aux copies complètes. On a vérifié les manifestes internes et les empreintes externes. Pour B4a, vérification Git, SHA-256, CRC et égalité des opérandes avec B4c et B4d. Les deux wheels historiques imbriquées sont authentifiées et lues comme ZIP, jamais installées ou appelées. Les modules element.py, material.py et constants.py sont identiques aux objets Git de construction et aux copies de B4d.

| Wheel | Commit | SHA-256 |
|---|---|---|
| B2a | 0bf5612c2a99108897b9654d5383bd568d784457 | ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39 |
| B4b | a334b82235fde9315cbe4e9a9be98cfd1b4004b7 | c7a7c688ff05f939e3b6b05aa977e1b3552660ba1447eca0401dd39c11430176 |

## Gel et ordre de lecture

1. Le gel prospectif f42886263217769ebb45bc5a65064a1016337254 contient le protocole, les conventions et la porte A. Les deux lecteurs et l'échantillon décimal sont figés à ae5e3c84a9021320fa0a25b87c9da9ee5edea3b4. Les deux réparations instrumentales sont conservées aux commits b2cf156927 et 66bf638c58. Aucune hypothèse ni tolérance n'a changé.
2. [gate.py](gate.py) inverse les normes archivées, contrôle les deux signes, les 24 colonnes de transport par élément, les actions assemblées et les contractions sur les deux cartes de charges. Les formes sont évaluées sur les matrices creuses archivées, sans chercher de direction. [gate.json](gate.json) consigne les écarts. [fields.npz](fields.npz) contient D2, BIS2, principal0, principal1, qD, qBIS, q0, q1 et conn. Les q ont 1 440 composantes, les champs physiques 245 × 6.
3. [measure.py](measure.py) évalue la variation de métrique en base orthonormée par fonctions cardinales. [CONTROLS.csv](CONTROLS.csv) couvre tous les tests et les trois ordres. Pour les deux lignes natives, min_det_g correspond au carré du déterminant de la carte parentale native et orientation au déterminant de R. Pour PHYS et l'hélicoïde ces champs désignent le déterminant métrique en s,y et le cosinus avec la normale analytique. Les mesures de la première colonne ne se comparent donc qu'entre références de même carte.
4. [independent.py](independent.py) repart des tableaux B4d bruts, de B4a et des translations physiques. Il calcule la quadrature par récurrence de Legendre et Newton, les splines par leurs dérivées secondes aux nœuds, le solide rigide par régression antisymétrique et les travaux par invariants covariants. Les calculs natifs repartent des sommets projetés et du produit vectoriel, sans B ni T du lecteur principal. [SECOND_READING.csv](SECOND_READING.csv) publie les différences. [precise.py](precise.py) emploie 50 chiffres, une élimination tridiagonale et une orthogonalisation explicite. Le rapport d'annulation maximal de la polarisation locale PHYS vaut 1 087 environ. Les résultats décimaux sont dans [PRECISION.csv](PRECISION.csv).
5. [summarize.py](summarize.py) réduit les valeurs suivant les règles gelées. [MEMBRANE_COMPARISON.csv](MEMBRANE_COMPARISON.csv) donne les rapports signés et leurs enveloppes. [POLARIZED_WORK.csv](POLARIZED_WORK.csv) conserve les cinq travaux entiers et par quart à tous les ordres. [FACET_MAPS.csv](FACET_MAPS.csv) contient 2 304 lignes, à Q12 ou à l'ordre produit, avec composantes moyennes locales et norme quadratique en m⁻¹ par unité d'amplitude. [RECONSTRUCTION_SENSITIVITY.csv](RECONSTRUCTION_SENSITIVITY.csv) conserve les lectures brutes. [SIGNED_COMPARISON.csv](SIGNED_COMPARISON.csv) distingue formes en N/m, travaux croisés B4c et différences d'énergie à déplacement fixé en joules. Les petites différences entre les ancres et les sommes directes des déformations sont chiffrées dans [B4D_MAP_CHECK.csv](B4D_MAP_CHECK.csv).

## Incidents conservés

| Étiquette | Constat et suite |
|---|---|
| inputs | La concaténation d'un chemin Windows et d'une chaîne a interrompu l'export. Le correctif remplace l'addition par la composition de chemin. inputs-checked a repris l'authentification complète. |
| measure | Le calcul auxiliaire de moyenne avait aplati l'axe des points de Gauss. Arrêt avant publication de toute mesure. measure-maps conserve cet axe, puis le dossier validé a reçu le nom measure. |
| precise | L'orthogonalisation décimale retirait z² au lieu de z² g₁₁, avec z = g₁₂/g₁₁. Le défaut normalisé maximal de cette lecture était 5,7641 × 10⁻⁴. Les résultats initiaux sont dans precise-initial. Le lecteur corrigé precise-metric conserve les mêmes cellules et tolérances, puis son dossier a reçu le nom precise. |
| figures | Seconde mise en page figures-labels pour écarter les étiquettes des traits. Les mesures sont inchangées. |

Les fichiers originaux se trouvent dans incidents. Les reçus conservent les temps de toutes les tentatives. Chaque commande porte le SHA-256 de son script et, lorsqu'il s'applique, du gel en vigueur. Les états du gel intermédiaires sont aussi accessibles dans l'historique Git. Le même agent a produit les trois implémentations. Indépendance de code et de processus uniquement.

## Relecture hors produit

Environnement de référence Windows, CPython 3.13, dépendances exactes dans requirements-windows.txt. Le ZIP public contient les 57 pièces utiles dans data, les sources et pièces de recherche dans repo/research/l02_b4e, les sorties et les journaux. Le ZIP Owner ajoute les cinq ZIP publics, l'archive Owner B4d avec sa chaîne d'objets imbriqués et les premières figures. Chaque ZIP contient un manifeste SHA256.json pour tous ses autres membres. Les horodatages ZIP et l'ordre des fichiers sont fixés.

Dans un répertoire vierge avec le code de la PR et le ZIP public, l'invocation de relecture suivante vérifie les empreintes avant d'exécuter uniquement les scripts locaux identiques aux pièces archivées. Utiliser un dossier de sortie neuf et l'enveloppe Windows ci-dessous pour la campagne.

```powershell
python -I -B research/l02_b4e/replay.py research/l02_b4e/L02-B4e-public.zip [LOCAL_PATH_WITHHELD_001]
```

La commande scientifique enregistrée est passée par supervise.py et le même adaptateur Job Object que B4d. Le superviseur accepte une racine isolée contenant repo, venv, data, les journaux et les sorties des portes précédentes. Pour l'étape replay, placer le ZIP dans package. Le lecteur ne charge aucune bibliothèque solveur. Il réexécute les cinq scripts de gate à summarize dans des processus neufs, exige un seul fil et compare les produits numériques à l'octet, à l'exception des métadonnées des bibliothèques liées de gate.json. La comparaison stricte peut révéler un changement de pile flottante sur un autre ordinateur.

[RECEIPTS.json](RECEIPTS.json) couvre les opérations jusqu'aux figures. [DELIVERY.json](DELIVERY.json) ajoute les reçus de fabrication et de relecture, les temps cumulés finaux et les deux empreintes ZIP. Pour éviter une dépendance circulaire, les ZIP ne contiennent ni leur propre empreinte ni les reçus de leur fermeture. [SHA256SUMS](SHA256SUMS) couvre tous les fichiers livrés dans Git sauf lui-même. Les identités GitHub des trois contrôles et de l'arbre de fusion testé sont conservées avec la PR après publication. Aucune CI manuelle.
