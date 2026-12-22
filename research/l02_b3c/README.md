# L02-B3c · Dossier de revue

> Les fichiers de résultats cités restent dans l’arbre Git complet de la même révision et sont omis des exports allégés. La lecture d’un export allégé ne permet pas de vérifier ces données ou de rejouer les contrôles correspondants.

**[Lire le rapport](REPORT.md)** · [Méthodes](METHODS.md) · [Contrat](contract.json) · [Protocole prospectif](PROTOCOL.md) · [Phase A](PHASE_A.md) · [Prévol](PREFLIGHT.md) · [Reçus](EXECUTION.md)

Deux appels publics contrôlés, aucune relance. La largeur dominante de la zone AC diminue. Les deux états fins restent au-dessus de 10 % pour Q et échouent au résidu libre B1. Il s’agit d’une investigation de développement sans incidence sur les qualifications.

## Relecture locale sans résolution

La [projection publique partielle](../../docs/evidence/g03_public_archives/l02_b3c-projection.tar.xz) conserve les seuls membres retenus après revue. Les journaux, commandes et reçus retirés empêchent de reconstituer l’archive historique. Les anciens SHA-256 et manifestes ne valident pas cette projection. Le rejeu complet exige les originaux authentifiés. L’empreinte historique `1ccf6f0a0d43ba1a49808be044d7f014404a8807ef5cad30c41bc37ed07a0c7f` identifie l’archive initiale. Les [résultats](REPORT.md) et les tableaux ci-dessous restent consultables.

La procédure de relecture historique dépend de l’archive complète et de ses reçus. Elle n’est pas autonome dans cet arbre.

Le premier lecteur vérifie l’empreinte externe, les 552 membres, les deux chaînes de scellés, les commandes, les reçus et les tentatives. Le second recalcule les cinq états, leurs résidus, leurs décompositions, les intégrales coupées et le croisement DAM40/AC40. Il utilise les blocs de rigidité élémentaires conservés pour la réinsertion creuse et vérifie les tableaux de points du produit. Aucun appel de résolution ni régénération de matrices élémentaires par le produit. Le [reçu de relecture](receipts/readback.json) donne l’écart maximal ainsi que les égalités des valeurs et des CSV. La génération historique des figures et tableaux dépendait des données extraites et d’un seul fil BLAS.

La procédure de relecture historique dépend de l’archive complète et de ses reçus. Elle n’est pas autonome dans cet arbre.

Les deux nœuds publics sont épuisés. Les scripts de lancement documentent les appels historiques. Ils ne font pas partie de cette procédure de relecture.

## Guide de lecture

| Besoin | Emplacement |
|---|---|
| Choix prospectifs, seuils et modèles exacts | [manifest.json](manifest.json), [sources.json](sources.json), [AC80](models/AC80/model.json), [DAM80](models/DAM80/model.json) |
| Indicateurs et critères séparés | États (`results/states.csv`, arbre complet), décisions (`results/decisions.json`, arbre complet), tests H1 à H5 (`results/comparison.json`, arbre complet) |
| Erreurs physiques et distances en h | Domaines (`results/regions.csv`, arbre complet), tranches (`results/distance.csv`, arbre complet), anneaux (`results/native_rings.csv`, arbre complet), coins (`results/corner.csv`, arbre complet) |
| Raffinement et dispersion locale | Rapports fin / initial (`results/fine_over_coarse.csv`, arbre complet), carrés communs (`results/tile_changes.csv`, arbre complet), maxima (`results/maxima.csv`, arbre complet) |
| Rotations et modes | Décompositions (`results/decomposition.csv`, arbre complet), rotations (`results/rotation_zones.csv`, arbre complet), termes signés (`results/term_zones.csv`, arbre complet) |
| Efforts internes et réactions | Résidus (`results/residual_zones.csv`, arbre complet), croisement (`results/cross.json`, arbre complet), `support.csv` et `actions.npz` dans chaque état de l’archive |
| Champs et opérateurs | `campaign/phaseA/{DAM40,AC40,COL40}` et `campaign/phaseB/{AC80,DAM80}` dans l’archive |
| Champs primaires et matrices | `history/campaign/MITC3-T2-N3`, `prior/campaign/{AC,COL}` et `campaign/{AC80,DAM80}` dans l’archive |
| Appels et ressources | [Chronologie](receipts/jobs.json), reçus AC80 et DAM80 conservés en privé, [clôture](receipts/closed.json) |

`regions.csv` distingue A en couches et B en mètres. Dans les noms abrégés, A1, A2 et A4 comptent les couches, B1, B2, B4, B8 et B16 indiquent les multiples de 12,5 mm. B2 est la bande principale de 25 mm. Les fractions des CSV sont sans facteur 100. Dans `campaign/results/along.csv`, la coordonnée physique croît en X pour bas et haut, en Y pour gauche et droite. Les huit partitions se recouvrent. On ne doit pas les sommer.

L’archive historique contenait les sources exactes, les sorties des contrôles échoués puis corrigés, les journaux et les états détaillés. `native.jsonl` contient les 10 240 résultats de triangles suivis des 5 265 résultats nodaux, vérifiés après relecture. `native-fields.npz` contient leurs tableaux utiles. `primary.npz` conserve les vecteurs non modifiés. `operator.npz` contient les 7 points mécaniques par triangle. `integration.npz` conserve les intégrales Q8 et Q12. `fields.npz` contient les termes B3a et les rotations. Les fichiers `metrics.json` publiés sous results (`results/`, arbre complet) reflètent le post-traitement B1. Sa décision de précision automatique est limitée au niveau historique. Pour le niveau fin, `analyse.py` applique explicitement les cinq mêmes seuils dans `review.json`.

## Intégrité et confidentialité

Dans l’archive historique, l’inventaire embarqué `SHA256.json` distingue l’empreinte d’origine et celle des octets diffusés. Les références des reçus pointent vers les empreintes d’origine. 67 fichiers reçoivent des alias de chemins ou de machine. Les opérandes scientifiques, les résultats numériques, les sources et les modèles sont préservés. Le paquet Owner conserve les originaux locaux et les reçus postérieurs à l’archivage. La tête publiée et les conclusions GitHub Actions sont attachées à la description de la PR et au dossier Owner afin de rattacher les contrôles au commit effectivement testé.
