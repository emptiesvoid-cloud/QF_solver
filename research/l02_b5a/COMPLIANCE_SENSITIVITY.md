# Sensibilité analytique de la compliance

[Rapport](REPORT.md) · [Énergies](ENERGY_CLOSURE.csv) · [Calcul indépendant](INDEPENDENT.json)

## Paramètre et hypothèses

On considère formellement $K(\alpha)=K_m+K_b+K_s+\alpha K_d$. La valeur historique est $\alpha=1$. Le bloc $K_d$ contient déjà $10^{-4}Ee$. Il s'agit de la dérivée par rapport à un multiplicateur sans dimension du bloc complet. La dérivée par rapport à la valeur brute de son coefficient dimensionné serait différente.

Les deux systèmes ont des appuis homogènes fixes. À maillage, charge morte et transformation de réduction constants, on suppose le système réduit symétrique et inversible au voisinage du point historique. L'inversibilité est une hypothèse. Aucune factorisation ni étude du spectre global n'a été effectuée. On omet les indices de restriction aux DDL libres, ce qui ne change pas les formes évaluées sur le déplacement prolongé par zéro.

## Démonstration

$$
K u=f,\qquad K u'=-K_d u,\qquad C=f^T u.
$$

La symétrie permet d'éliminer la dérivée inconnue sans nouvelle résolution.

$$
C'=f^T u'=u^T K u'=-u^T K_d u=-2 E_d\leq0 .
$$

Le signe découle de la positivité du bloc, contrôlée élément par élément. Le calcul à état archivé fixé évalue le membre de droite. Il donne la dérivée de la **compliance à l'équilibre**, où u varie implicitement. Si l'on figeait littéralement u pour dériver le scalaire $f^Tu$, sa dérivée serait nulle. La dérivée de l'énergie interne à déplacement imposé serait au contraire $+E_d$.

| Niveau | C en J | Énergie de perçage en J | C′(1) en J | C′(1)/C |
|---|---:|---:|---:|---:|
| N1 | 0,663625668453 | 0,017700808127 | −0,035401616254 | −0,053345761 |
| N2 | 0,799362365132 | 0,069043374087 | −0,138086748173 | −0,172746121 |

Le produit indépendant des actions de Simpson par les DDL archivés retrouve les deux dérivées à moins de 2,5×10⁻¹⁵ en relatif. Le dénominateur C est le travail des charges, sans réutiliser artificiellement le double de l'énergie interne pour la normalisation.

## Portée

La force distribuée rend C/P égal à la translation moyenne de rive pondérée par la charge cohérente. La lecture en A est ponctuelle. L'identité ne fournit pas sa sensibilité propre. À maillage donné, une hausse infinitésimale du multiplicateur diminuerait la compliance sous les hypothèses indiquées. La hausse de C d'un maillage à l'autre n'est pas cette dérivée. Ni l'effet d'une suppression du perçage, ni l'inversibilité à zéro, ni la cause de la souplesse excessive ne suivent de cette identité. Aucun coefficient n'a été modifié ou ajusté.
