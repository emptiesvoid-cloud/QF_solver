# Flexion pure HEX20 régulière

Le modèle [`regular-l2.json`](regular-l2.json) reproduit le cas gelé de statique linéaire en SI. Son SHA-256 est `97b589bd793697c5d6513cf390bb250459f66b0d4fa3f5fc8491ba436ba3eb78`. La [qualification formelle](../../qualification/hex20_regular_l2/scope.json) couvre ce seul modèle, avec la méthode directe SciPy et les entrées gelées.

## Modèle et référence

La barre mesure 1,20 m suivant X, 0,24 m suivant Y et 0,20 m suivant Z. La section est centrée en Y et Z. Le matériau est isotrope linéaire, avec E = 70 GPa, ν = 0,30 et une courbure manufacturée κ = 10⁻⁴ m⁻¹. Le niveau L2 comporte 8 × 4 × 4 éléments HEX20, 785 nœuds, 68 degrés de liberté imposés et 2 287 libres.

- À X = 0, imposer UX = 0 sur les 65 nœuds de face, UY = UZ = 0 en (0, 0, 0) et UZ = 0 au point X = Z = 0 et Y = 0,12 m. Ces appuis laissent la section se déformer selon la solution 3D.
- À X = 1,20 m, appliquer les 56 forces nodales UX non nulles du fichier. Elles intègrent la traction axiale linéaire `t_x = −E κ y` sur les traces QUAD8 des HEX20. Leur résultante est nulle et leur moment `M_z` autour de l’origine vaut +1 612,8 N·m.
- Les faces latérales sont libres. Le champ manufacturé est `u_x = −κxy`, `u_y = κ[x² + ν(y² − z²)]/2` et `u_z = νκyz`. Il donne une seule composante de contrainte non nulle, `σ_xx = −Eκy`, dont l’amplitude atteint 0,84 MPa à la surface. Les valeurs aux points de Gauss échantillonnent l’intérieur.

Au nœud 752, situé en (1,20 m, 0, 0), UY vaut +72 µm. Avec `I = bh³/12`, l’énergie de déformation vaut `E κ² I L/2 = 0,096768 J`. La résultante des réactions est nulle et leur moment `M_z` vaut −1 612,8 N·m.

## Commandes

Depuis la racine du dépôt, après installation de la révision utilisée avec `python -m pip install -e .` :

```sh
python examples/hex20_regular_l2/check.py
qf-solver check-mesh --input examples/hex20_regular_l2/regular-l2.json
```

Le contrôle sans résolution vérifie les octets du modèle et le reconstruit avec la [référence manufacturée](reference.py). Le maillage doit donner `MESH STATUS: PASS`.

Pour exécuter un calcul utilisateur sur ce modèle et contrôler sa sortie complète :

```sh
qf-solver solve --input examples/hex20_regular_l2/regular-l2.json --output results/hex20-regular-l2.json --audit-md results/hex20-regular-l2.md
python examples/hex20_regular_l2/check.py --result results/hex20-regular-l2.json
```

Le JSON fournit les déplacements, les champs aux points de Gauss et les réactions dans `audit.equilibrium`. Le comparateur lit ce JSON et contrôle les 12 critères gelés. L’exemple utilise le profil d’ingénierie du modèle. La preuve formelle provient de la capture scellée et du [registre de promotion](../../qualification/hex20_regular_l2/owner_promotion.json).

## Comparaison archivée des maillages réguliers

| Niveau | Maillage | Flèche UY (µm) | Énergie (J) | Erreur L² relative de contrainte | Erreur L² relative des réactions nodales | Moment d’appui Mz (N·m) | Verdict public archivé |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| L1 | 4 × 2 × 2 | 72,000000 | 0,096768 | 4,3422e−14 | 1,1138e−15 | −1 612,8 | WARNING |
| L2 | 8 × 4 × 4 | 72,000000 | 0,096768 | 9,0330e−14 | 6,3563e−16 | −1 612,8 | PASS |
| L3 | 12 × 6 × 6 | 72,000000 | 0,096768 | 1,0990e−13 | 7,9394e−16 | −1 612,8 | WARNING |

![Écarts relatifs sur la flèche, l’énergie, les contraintes et les réactions](data/regular-comparison.png)

Les trois évaluations satisfont 12/12 critères. L1 utilise le rejeu corrigé du déplacement historique. L2 utilise la capture formelle v2 scellée. L3 utilise la confirmation d’ingénierie sur assemblage neuf. L1 et L3 sont hors du périmètre qualifié. Les écarts proches de la précision numérique décrivent la reproduction d’un champ polynomial sur maillage régulier. Ils ne permettent pas d’estimer un ordre de convergence.

| Niveau | Évaluation source et SHA-256 du manifeste de capture |
| --- | --- |
| L1 | [Évaluation du rejeu L1](data/regular-l1-assessment.json) · `73effb58cff31d1cbd67541a2950dc10a87757e35e8bd4cb8b4f25ae9528254a` |
| L2 | [Évaluation de la capture L2](data/regular-l2-assessment.json) · `c30cff5d85786d837245dab548f1b81846e5894dfa37c6146d983d99ce5a8060` |
| L3 | [Évaluation de la confirmation L3](data/regular-l3-assessment.json) · `dc679529d3d869cfd11e292f36d9410840b4dcf6f6f5437fb65bbfc5edee57a4` |

La [synthèse du port](../../research/hex20_nodal_bending_port/REGISTRE.md) relie les autres captures et les verdicts historiques. Le [CSV comparatif](data/regular-comparison.csv) conserve les chiffres non arrondis. `python examples/hex20_regular_l2/plot.py` régénère le CSV et la figure depuis les trois évaluations, sans solveur.

## Critères et diagnostics mécaniques

- Erreur relative de flèche et d’énergie ≤ 2e−8, normalisée par l’observable analytique. Erreurs L² de contrainte et de réactions nodales ≤ 2e−8, normalisées par la norme de la référence correspondante. Pour les contraintes, la norme de Frobenius est intégrée aux 27 points de Gauss (3 × 3 × 3) avec poids et Jacobien.
- Déplacements des DDL imposés exactement nuls. Résultante d’appui et écart de réactions avec la récupération indépendante ≤ 1e−8 après division par l’intégrale de la valeur absolue de la traction, soit 20 160 N. Écart de moment d’appui ≤ 1e−8 après division par 1 612,8 N·m.
- Résidus libres relatif public et relatif indépendant ≤ 1e−8. Pour ce modèle, ils utilisent la norme L² des forces sur DDL libres avec un plancher de 1 N. Écart maximal de coordonnées de Gauss ≤ 2e−14 m et écart relatif maximal de poids ≤ 1e−11.
- Le maximum d’erreur nodale en déplacement (m), les maxima des six erreurs de contrainte (Pa) et le résidu libre réintégré sur 8 × 8 × 8 points sont des diagnostics. Pour L2, ils donnent respectivement 4,07e−20 m, un maximum de 2,81e−7 Pa et un résidu relatif de 6,98e−13.

[Critères gelés](../../qualification/hex20_regular_l2/criteria.json) · [Lecture des rejets CLI et API](rejections.md)
