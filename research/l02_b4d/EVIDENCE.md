> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# L02-B4d · Chaîne de preuve et reproduction

## Sources et gel

Le worktree isolé part de 82933d3906d670647dacb82406e70c2cf8af81a6. La branche est work/0.3.0-l02-b4d-mitc4-spectrum-helicoid. Les SHA Git, SHA-256, tailles et inventaires sont dans [execution.json](execution.json) et [PROVENANCE.json](PROVENANCE.json). Aucun paquet QF installé ou reconstruit. Les opérateurs globaux proviennent exclusivement des états archivés. Les modules des wheels sont authentifiés octet par octet comme pièces historiques, hors de l’arbre produit.

| Objet | Révision scientifique ou produit |
|---|---|
| B4 · #193 | 9b42c0659ed2922c2ce07d22b9ddc0316b67cffd |
| B4a · #197 | 824a450b40c9bfb6e297783ea2be4abb373fd016 |
| B4b · #200 | eb74dff1184d3f1d2af7645fa0c63a6c048891d8 |
| B4c · #204 | da8c6f3c17c66b952264eb68e7045517016e3b2f |
| K₀ · wheel B2a | 0bf5612c2a99108897b9654d5383bd568d784457 |
| K₁ · wheel B4b | a334b82235fde9315cbe4e9a9be98cfd1b4004b7 |

Les deux wheels ont pour SHA-256 ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39 et c7a7c688ff05f939e3b6b05aa977e1b3552660ba1447eca0401dd39c11430176. Les ZIP public B4c et complet Owner correspondent à 5a0cfc20eeed2b219138405e9c1b7709d4472a23f192968d584c06f57dcffa35 et b63a7bd9d9e81821b0949ef023b685740a65a31340cd6c1572def330159eda3f. Les douze pièces prioritaires B4c sont inventoriées sous read. Les objets B4, B4a, B4b et B4c ont été comparés aux versions Git exactes.

Le protocole e14534411cd04c16323969df4d61948b2ded3f84 précède les mesures. Le gel 125edd57636a080dc7b654ffe1796b49bba8b1f7 couvre [115 entrées et sources](freeze.json). Le [plan de localisation](LOCALIZATION_PLAN.md) est postérieur au passage A1. Les diagnostics supplémentaires sur les différences principales ne modifient pas cette décision. Le contrôle complémentaire de Gram a été exécuté avec la [copie conservée](incidents/proof-as-run.py.txt). Dans proof.py, seul le nom de la variable locale des indices a été clarifié.

## Compteurs et incidents

Python 3.13.1, NumPy 2.2.6, SciPy 1.15.2, OpenBLAS 0.3.29 et 0.3.28 à un fil. Installation dédiée depuis [les versions gelées](requirements-windows.txt). [supervise.py](supervise.py) appelle l’adaptateur Windows vérifié sous verrou. Chaque reçu porte l’empreinte de sa commande, les journaux, le temps facturé, le cumul, le commit de pointe du Job Object et le décompte final des processus. Les [reçus avant empaquetage](RECEIPTS.json) et le [complément de clôture](DELIVERY.json) forment un seul registre. Les contrôles CI standard sont séparés.

La première extraction inputs s’est arrêtée sur une hypothèse incorrecte du lecteur concernant la présence de SHA256.json dans B4a. Le lecteur initial (source historique non distribuée ici), son erreur et le temps sont conservés. Le lecteur corrigé vérifie l’égalité binaire avec le ZIP Git, le SHA-256 complet et les CRC des 53 membres de B4a. Les cinq autres ZIP ont un manifeste interne vérifié. Le reçu inputs-zip clôt cet incident avant toute mesure ou factorisation.

| Opération par opérateur | Nombre |
|---|---:|
| Factorisation creuse SuperLU sans décalage | 1 |
| Applications inverses à des vecteurs de recherche | 115 |
| Passages triangulaires | 230 |
| Actions ordinaires de reproduction, globales comprises | 4 |
| Contrôle spectral direct | 12 |
| Analyses, dont 12 sommations compensées | 150 |
| Contre-lecture indépendante | 98 |
| Localisation complémentaire | 70 |
| Relecture indépendante du ZIP | 98 |
| Total des produits ordinaires | 432 / 2 000 |

Les marqueurs LU0.lock.json et LU1.lock.json sont créés de façon exclusive avant les appels. Les fichiers spectrum/inverse*.jsonl contiennent les débuts, fins et empreintes des vecteurs. Les appels ordinaires sont décrits dans les journaux actions* et compensated* par étape. Une action sur plusieurs colonnes compte pour autant de produits. Les contractions élémentaires sur 24 DDL, vérifications entières locales et problèmes projetés sont séparés. Aucune matrice globale ou réduite n’est convertie en dense. Aucune charge n’est fournie aux facteurs. Aucune relance spectrale.

## Index de lecture

| Objet | Données |
|---|---|
| Assemblage, états, identité B4c et preuve entière | [archive.json](archive.json), [proof.json](proof.json), [méthode](SPECTRAL_METHOD.md) |
| Deux exécutions spectrales et résidus | [K₀](run0.json), [K₁](run1.json), [SPECTRAL_RESULTS](SPECTRAL_RESULTS.csv), [review.json](review.json) |
| Charges et sous-espaces | [LOAD_PARTICIPATION](LOAD_PARTICIPATION.csv), [GROUPS](GROUPS.csv), [PROJECTED_COMPLIANCE](PROJECTED_COMPLIANCE.csv), [DELTA](DELTA.csv), [ANGLES](ANGLES.csv), [METRICS](METRICS.csv) |
| Ventilation des directions | [LOCALIZATION](LOCALIZATION.csv), [MODAL_REGIONS](MODAL_REGIONS.csv), [PRINCIPAL_DIRECTIONS](PRINCIPAL_DIRECTIONS.csv) |
| Travaux dans les restrictions | [SUBSPACE_SPLIT](SUBSPACE_SPLIT.csv), [SIGNED_SPLIT](SIGNED_SPLIT.csv), [SPLIT_REGIONS](SPLIT_REGIONS.csv), [SUBSPACE_BLOCKS](SUBSPACE_BLOCKS.csv) |
| Deux couples principaux | [DOUBLET](DOUBLET.csv), [DOUBLET_STATIONS](DOUBLET_STATIONS.csv), [DOUBLET_FACETS](DOUBLET_FACETS.csv) |
| Verdicts | [gate.json](gate.json), [HYPOTHESES](HYPOTHESES.json), [limites](LIMITATIONS.md) |

Les CSV utilisent le point décimal, les unités SI et des fractions de 0 à 1 pour les parts non signées. Les colonnes de rigidité sont en N/m. Dans LOCALIZATION et MODAL_REGIONS, les blocs donnent les demi-formes pour un vecteur unité. Les colonnes de DOUBLET_FACETS sont des contributions à la forme entière. Dans SUBSPACE_BLOCKS les contributions signées sont en J. Les indicateurs de déplacement de bord ne sont pas des réponses chargées. Le facteur metric multiplie L. pair désigne les deux premiers vecteurs de chaque opérateur, all les douze. Les niveaux de comparaison B restent sans observation, avec motif GATE_A1.

## Archives

Le ZIP historique, non redistribué dans cette version ([limites de la projection](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md)), contenait les données requises, les vecteurs, les matrices creuses, les reçus de mesure, les scripts, les six figures, le HTML et SHA256.json. Les dossiers study, spectral et b4c conservent les entrées historiques B4c. Les dossiers spectrum et analysis décrivent B4d. Le ZIP local L02-B4d-full.zip ajoute les six archives sources et les deux wheels historiques. Les deux livraisons sont dans [LOCAL_PATH_WITHHELD_001] Les manifestes de clôture sont extérieurs aux ZIP pour éviter une empreinte circulaire. Le fichier [SHA256SUMS](SHA256SUMS) couvre tous les fichiers publiés sauf lui-même.

Pour vérifier les résultats sans relancer le spectre, contrôler d’abord l’empreinte externe du ZIP. Dans un environnement Windows isolé avec les versions fixées, utiliser le lecteur suivant sous la même supervision depuis le dossier scientifique, avec un répertoire neuf.

```powershell
python -I -B replay.py L02-B4d-public.zip [LOCAL_PATH_WITHHELD_002]
```

[replay.py](replay.py) contrôle tous les membres et le gel des entrées publiques avant d’appeler [review.py](review.py) dans un processus distinct. La relecture réassemble directement depuis les Ke archivées et utilise les matrices avant homogénéisation, une sommation compensée et les petites décompositions symétriques projetées. Elle ne réimporte pas le lecteur principal, ne charge pas QF et ne factorise aucune matrice globale. La deuxième preuve [proof.py](proof.py) établit indépendamment les inégalités locales par reste de Gram à diagonale dominante positive. Indépendance de code et de processus avec les mêmes données et le même auteur.

Le budget de factorisation est épuisé. Les paires et directions enregistrées suffisent à la vérification. La PR documente les trois contrôles GOV-030-C, l’identité de la fusion synthétique et les éventuels mouvements de cible sans modifier la tête contrôlée.
