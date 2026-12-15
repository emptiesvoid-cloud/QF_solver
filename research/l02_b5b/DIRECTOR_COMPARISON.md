# Deux interprétations de la même rotation nodale

[Rapport](REPORT.md) · [Oracle signé](DERIVATION.md) · [Variations vectorielles en axes globaux](DIRECTORS.csv)

## Oracle cinématique continu

Soit N(s) la normale continue d'une surface extrudée suivant G, de normale centrale n. Sur le grand arc lisse historique, c'est la normale analytique de section de B5a. Pour le diagnostic à dimensions fixes, aucune interpolation de rayon supplémentaire n'est requise. L'identité s'applique à **tout** directeur unitaire continu raccordé à n. On peut prendre une amplitude scalaire continue, affine par morceaux, nulle aux deux sections externes et égale à φ au centre.

$$
\theta(s)=\alpha(s)N(s),\qquad \delta N=\theta\times N=0 .
$$

Le champ de variation du directeur est identiquement nul. Sur chaque intervalle dérivable, le terme $\alpha N'\times N$ est compensé par $\alpha N\times N'$. Les deux traces de la variation restent nulles au centre. Les six rotations nodales et translations de PLUS sont respectées. Le champ lisse est un comparateur cinématique, sans nouveau rectangle, énergie de remplacement ni équation d'équilibre.

## F1 · Pli physique

Les deux faces ont réellement des normales différentes. Imposer un même vecteur φ n aux deux nœuds de jonction produit pour chaque directeur

$$
\delta n_f=\phi n\times(t\sin\delta+n\cos\delta)=\phi\sin\delta\,G.
$$

| Variation en axes globaux, composante G × 10⁶ | FLAT | FOLD-N1 | FOLD-N2 |
|---|---:|---:|---:|
| Entrante | 0 | +40,894747 | +20,451651 |
| Directeur commun | 0 | 0 | 0 |
| Sortante | 0 | −40,894747 | −20,451651 |

Les composantes X et Y sont nulles sur PLUS. Les variations suivant G sont exprimées dans **le même axe global**. Leur différence a donc un sens vectoriel, indépendant d'un changement d'étiquette des composantes locales. La même rotation infinitésimale applique un mouvement commun aux deux directeurs de bord. Au premier ordre, elle préserve leur produit scalaire, puisque les deux termes de sa dérivée s'annulent. Les deux arêtes extérieures ne tournent pas et les positions sont prescrites. Il ne s'agit pas d'une rotation rigide de l'ensemble. Le cisaillement et la flexion produits peuvent être mécaniquement cohérents pour un tel pli.

![Directeurs et axe partagé](figures/08-directors.png)

## F2 · Surface lisse approchée par facettes

Les trois descriptions partagent les mêmes valeurs nodales de PLUS. Une rotation parallèle au directeur continu ne modifie pas ce directeur. Les deux directeurs constants, eux, changent dès la projection. Une perte de neutralité cinématique est donc établie relativement à cette représentation lisse. Elle précède le calcul des attaches MITC. Pour une rotation plus générale, seule la partie parallèle à N bénéficie de l'identité de neutralité.

La différence des composantes de cisaillement prises séparément dans deux axes locaux ne suffirait pas à ce diagnostic. Ici, on compare les projections sur la même génératrice, la translation prescrite, les directeurs explicites et le gradient dans chaque face. Sur COMP la variation des directeurs est inchangée par rapport à PLUS, mais la translation compense la déformation de cisaillement sur l'arête. La variation de directeur seule ne détermine donc pas tout le champ de cisaillement.

Pour une corde physique fixe, la variation suivant G et la courbure de torsion diminuent avec le sinus du demi-angle. À rayon fixé et angle tendant vers zéro, la première peut diminuer tandis que la seconde conserve un coefficient fini. L'énergie dépend également de l'aire et de l'amplitude imposée. L'interprétation F2 n'est ni une erreur de programmation démontrée ni une mesure de la précision de la flèche d'un crochet chargé.
