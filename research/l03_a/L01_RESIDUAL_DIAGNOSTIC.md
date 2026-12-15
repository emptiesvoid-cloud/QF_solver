# Pourquoi le témoin Newmark conserve son WARNING

**ARCHIVED_STATE_EQUILIBRIUM_ERROR_DOMINANT.** Au pas 1 000, le déséquilibre exact des nombres stockés représente 99,24 % du résidu affiché. La seule évaluation finale en binary64 en représente 0,76 %. Même sans cette dernière erreur, le rapport audité dépasse encore 10⁻⁸. Les nombres sont compatibles avec une accumulation d'arrondis au cours du pas. Ils ne démontrent ni une faute de l'intégrateur ni une erreur de continuum.

## Quelles observations sont comparées

La [PR #183](https://github.com/emptiesvoid-cloud/QF_solver/pull/183) décrit les deux premières séries Windows. Le [relevé public des avertissements](../../docs/l01/evidence/warnings-primary-inventory.json) est leur relecture. Le remplacement de la raideur par une raideur analytique arrondie autrement change deux unités de dernier rang des grandes forces. Cette opération changerait les opérandes de l'expérience.

La [PR #184](https://github.com/emptiesvoid-cloud/QF_solver/pull/184) et le [run 49284142140](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49284142140) fournissent les 32 états étudiés. Le ZIP de clôture vaut `67a2c86465d261aa3c3a564fd36b19f431e6a46f0f840b3b15db325c7a5b967e`. CRC et noms uniques vérifiés, 1 586 entrées, 26 artefacts internes vérifiés par SHA-256, quatre sorties temporaires cachées conservées. La note CLOSEOUT sur disque a été complétée après la fusion. Les deux empreintes figurent séparément dans les preuves. L'arbre synthétique historique `923ddf7c0eb9158bb1dbbf99715319697796493f` et le commit d'intégration `7414c468825078ca72c53fbd93d98589c7af1df2` partagent l'arbre `ebe19c6a0802b9865b3dc417a39b2829f3581943`. Le [run intégré 49313114293](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49313114293) est une confirmation distincte. Les opérandes chiffrés proviennent du premier run.

Les 128 reçus de cas se décomposent en 112 cas avec WARNING et 16 refus attendus. Les 112 incluent 16 paires, d'où 128 sorties avec WARNING. Les confirmations logicielles de parcours et les verdicts mécaniques n'ont pas la même signification. Les phases interrompues ne fournissent aucun troisième état final. Aucune nouvelle exécution L01.

Le [témoin TET4](../../tests/l01/tet4_newmark.json) est porté à 1 000 pas par le test de reprise. Le modèle continu de chaque archive a été comparé à cette entrée. Les 16 checkpoints tombent entre les pas 2 et 13. Pour les deux voies de distribution et les huit couples OS/Python, les segments repris de 987 à 998 pas correspondent exactement au suffixe continu (u,v,a, temps, résidu, énergie). Les empreintes des fichiers bruts, des checkpoints et des jeux dédupliqués figurent dans inputs/l01-index.json. Les séries se réduisent à un historique numérique, les métadonnées des maxima linéaires diffèrent entre parcours. Cette concordance vérifie la reprise sur ces données, indépendamment de la petitesse du résidu.

## Mesure et unités

Le nœud d'indice 1 en (1,0,0) m porte le seul DDL libre UX, indice global 3 sur 12. Les onze autres composantes sont bloquées à zéro. L'état initial impose u=10⁻⁴ m, v=0. L'inertie libre m=130 kg est déterminée par les bornes diagonales égales de M dans l'audit. La colonne de K vient des entrées d'assemblage et le coefficient libre est recoupé avec la matrice locale archivée. On lit k=47 115 384 615,38461 N/m, C vide, f nul. On ne dispose pas de la totalité des coefficients de M en CSR. Les onze réactions finales sérialisées ont été vérifiées séparément avec la colonne de raideur et la masse hors diagonale analytique ρV/20=65 kg en UX. Leur norme est 6 473 607,964 N. Elles n'entrent jamais dans la norme libre.

[dynamic.py](../../src/solveur/core/analyses/dynamic.py) évalue de gauche à droite Ma + Cv + Ku − f, sans resymétrisation dans ce calcul. Les historiques d'accélération, de vitesse et de déplacement proviennent de la sonde vertex_ux et sont recoupés avec les vecteurs finaux. La norme L² euclidienne est calculée après division par le maximum absolu et remise à l'échelle. Ici elle se réduit à la valeur absolue.

* La garde à chaque pas divise cette norme libre par la plus grande des quatre normes libres des contributions, avec le cas nul défini séparément. La limite native est 10⁻⁷. Au dernier pas ce rapport vaut 3,760 × 10⁻¹⁵.
* L'audit terminal divise la norme libre par max(‖f libre‖₂, 1), soit numériquement 1 N ici. Le [contrôle](../../src/solveur/core/audit_checks.py) donne PASS jusqu'à 10⁻⁸, WARNING jusqu'à 10⁻⁶ puis FAIL. Le contrôle historique vise le dernier état, sans prendre le maximum de l'historique.

Au temps 0,020 s le triplet stocké vaut (7,360398674726337 × 10⁻⁵ m, 1,2887204206355252 m/s, −26 676,001114022867 m/s²). Les produits arrondis sont −3 467 880,144822973 N et +3 467 880,144822986 N. Leur différence est assez petite pour être sensible aux chiffres de ces produits.

| Calcul sur les mêmes coefficients | Résidu signé (N) |
|---|---:|
| Opérations natives et audit relu | +1,30385160446167 × 10⁻⁸ |
| Somme compensée des produits déjà arrondis | +1,30385160446167 × 10⁻⁸ |
| Produits corrigés par FMA puis somme compensée | +1,2939050756518307 × 10⁻⁸ |
| Decimal à 85 chiffres, entrées converties exactement | +1,29390507565183070278 × 10⁻⁸ |
| Fraction exacte | 7821176270429591 / 604462909807314587353088 |
| Évaluation native moins fraction exacte | +9,946528809839219 × 10⁻¹¹ |

La dernière soustraction des deux produits déjà arrondis est exacte ici. La compensation des sommes seule n'en corrige donc pas les multiplications. L'erreur rétrograde scalaire |r|/(|ma|+|ku|) en rationnels est 1,8655562 × 10⁻¹⁵. Cette échelle indépendante quantifie la taille relative des perturbations de termes nécessaires à l'équilibre. Elle ne modifie pas le critère d'audit. Le dépassement historique du seuil est de **30,385 %**, celui des opérandes représentés de **29,391 %**.

## D'où vient le résidu de l'état stocké

Posons T=Δt=2 × 10⁻⁵ s, B=1/4, γ=1/2, indice p pour l'état précédent. La matrice effective stockée L vaut 1 347 115 384 615,3843 N/m. Le second membre b est reconstruit en rejouant uniquement les opérations de formation documentées, à partir du triplet précédent. Il n'est pas archivé séparément. À ce pas b=99 153 062,91626535 N.

Soit g=uₚ/(BT²)+vₚ/(BT)+aₚ et â=(u−uₚ)/(BT²)−vₚ/(BT)−aₚ, calculés en rationnels sur les entrées représentées. L'identité suivante est vérifiée exactement.

```
ma+ku = (Lu−b) + (k+m/(BT²)−L)u + (b−mg) + m(a−â)
```

| Contribution | Valeur signée au pas 1 000 (N) |
|---|---:|
| Équation effective des valeurs représentées | −7,8880807094 × 10⁻⁹ |
| Formation du coefficient effectif | +9,0536892445 × 10⁻⁹ |
| Formation du second membre | +9,8728773410 × 10⁻⁹ |
| Récupération de l'accélération | +1,9005648803 × 10⁻⁹ |

L'évaluation binary64 de Lu−b donne −1,4901161194 × 10⁻⁸ N. L'erreur rétrograde effective |Lu−b|/(|Lu|+|b|) sur les nombres représentés vaut 3,978 × 10⁻¹⁷. Les quatre contributions sont signées et se compensent. La seule résolution linéaire ne porte pas la totalité du dépassement.

Les 999 transitions vérifiables retrouvent exactement la récurrence binary64 de récupération, y compris au raccord des reprises. Le triplet complet au pas zéro n'est pas sérialisé. Aucun solve de masse de remplacement. Les défauts maximaux en rationnels des identités u−uₚ−Tvₚ−T²(a+aₚ)/4 et v−vₚ−T(a+aₚ)/2 sont 8,46 × 10⁻²¹ m et 1,64 × 10⁻¹⁶ m/s. Ces tests de cohérence ne mesurent pas la dispersion temporelle de Newmark. Le maximum du résidu physique natif est 4,84288 × 10⁻⁸ N au pas 934, contre 4,78082 × 10⁻⁸ N sur l'état représenté. Sur les 1 000 pas, 389 et 382 dépasseraient respectivement 10⁻⁸ N si l'on regardait cette valeur à chaque pas. Ce décompte descriptif ne crée aucun nouveau verdict produit.

Données fournies dans [L01_RESIDUAL_COMPARISON.csv](L01_RESIDUAL_COMPARISON.csv), [L01_HISTORY.csv](L01_HISTORY.csv) et [L01_STATISTICS.csv](L01_STATISTICS.csv). La comparaison porte sur les entrées binaires archivées. L'origine exacte des arrondis antérieurs, la précision du modèle physique et une convergence générale restent hors de cette identification.
