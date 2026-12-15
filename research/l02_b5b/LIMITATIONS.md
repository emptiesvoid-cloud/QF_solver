# Champ de validité et réserves maintenues

[Rapport B5b](REPORT.md) · [B5 au commit de référence](https://github.com/emptiesvoid-cloud/QF_solver/blob/bee544960da6120c5d5ff09725b0224d2820f641/research/l02_b5/REPORT.md) · [B5a au commit de référence](https://github.com/emptiesvoid-cloud/QF_solver/blob/54d844d3654759026ace03508d5db586992af06e/research/l02_b5a/REPORT.md)

## Ce que les accords vérifient

Les identités s'appliquent aux rectangles affines, aux six familles imposées et à la loi isotrope de B5, en petites rotations et en petite déformation. Le contrôle porte sur l'algèbre de la formulation historique. La réponse de structure, le choix physique d'un directeur de coque et la part parasite du cisaillement nécessitent des preuves différentes. Un couple de rectangles très courts ne peut représenter à lui seul tous les modes du crochet. Une énergie ou un travail bilinéaire à DDL fixés ne donne pas une sensibilité de déplacement à l'équilibre.

Les axes des deux facettes sont contrôlés séparément. La direction G et les vecteurs en axes globaux permettent la confrontation. La moyenne tensorielle nodale entre facettes non coplanaires reste incompatible selon [B2a](https://github.com/emptiesvoid-cloud/QF_solver/pull/190). Les quantités relues aux points choisis sont des évaluations élémentaires ou des reconstructions. La récupération native distribuée Q12 reste **NOT_VERIFIED_NATIVE_POST**. La précision des champs physiques de Raasch, dont Mxy et Q, reste **NOT_VERIFIED**.

## Historique conservé

| Observation B5 ou B5a | N1 | N2 |
|---|---:|---:|
| UZ(A) en mm, référence numérique 3D +127,5588 | +149,189634 | +179,704727 |
| Erreur relative | +16,9575 % | +40,8799 % |
| Perçage en mJ | 17,700808 | 69,043374 |
| Moment tangent au raccord en N·m | −9,698298 | −9,698298 |
| Part des couples nodaux dans ce moment | 8,61 % | 21,43 % |
| RMS de b hors raccord en mrad | 13,49695 | 25,92528 |
| RMS du saut lié hors raccord | 1,20225×10⁻³ | 1,27463×10⁻³ |
| Dérivée locale de compliance en J par unité du multiplicateur du bloc historique | −0,035402 | −0,138087 |

Les deux états historiques ont été acceptés par l'API avec politique WARNING et bilans satisfaits. Le critère de précision N2 et la variation inter-niveaux de 23,9224 % restent en **FAIL** à 2 %. Les énergies de perçage comptent pour 75,65 % de l'augmentation d'énergie totale par simple différence. Dans la décomposition B5a, les moyennes régionales représentent 93,33 % de la croissance de densité énergétique de perçage. Ces deux parts ont des dénominateurs différents. Aucune ne mesure une cause de l'excès de déplacement.

**Réserve numérique B5a maintenue en FAIL.** En membrane N2, la lecture matricielle brute donne 0,0029905748234815227 J et l'intégration des déformations de Gauss 0,0029905746307876914 J. L'écart relatif croisé de 6,44336914×10⁻⁸ dépasse 10⁻⁸. Les petites différences entre intégrations de déformation ne suppriment pas cet échec. La ligne originale est conservée dans [la provenance](PROVENANCE.json) et [les verdicts](HYPOTHESES.json). Aucune tolérance historique n'est révisée.

La hausse de b à angle plus faible est compatible avec la persistance du saut de B5a. Les angles varient d'un arc à l'autre et b dépend de la solution. On ne peut appliquer un seul facteur trigonométrique aux RMS sur tout le crochet. Le raccord des deux rayons est exclu du rapprochement des stations régulières. La géométrie B5b garde la même corde et la même largeur. L'origine dominante de la souplesse reste **PARTIAL**.

## Gouvernance et limites du diagnostic

La portée des quinze objectifs N3 des plaques régulières [B1](https://github.com/emptiesvoid-cloud/QF_solver/pull/189), aux épaisseurs de 2, 20 et 200 mm, ne s'étend pas à la torsion sur coque courbe. Le correctif expérimental [B4b](https://github.com/emptiesvoid-cloud/QF_solver/pull/200) vise le transport en présence de gauchissement. Il n'est pas utilisé ici. Aucune cause commune n'est établie. La recommandation historique KEEP_EXPERIMENTAL_CANDIDATE demeure inchangée.

MITC4 générique reste **EXPERIMENTAL_ROUTE**. Aucune résolution, aucun appel de l'API publique, aucun réglage de stabilisation, aucune modification de produit ou de qualification. Le contrôle du directeur lisse est exclusivement cinématique. Aucune comparaison 3D de champs sur la bande n'a été exécutée.
