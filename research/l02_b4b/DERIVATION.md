# Passage des sommets physiques au plan de calcul

[Rapport](REPORT.md) · [Code et périmètre](IMPLEMENTATION.md) · [Critères](PROTOCOL.md)

## Plan et bras signés

On utilise les mètres, les rotations infinitésimales de main droite et les six composantes par nœud dans l’ordre UX, UY, UZ, RX, RY, RZ. Soient $c$ la moyenne des sommets et $R$ le repère propre dont les **lignes** sont les axes locaux. Le dernier est $n$, normale unitaire au produit des diagonales AC × BD. Le produit conserve sa construction des axes tangents, ses deux coordonnées planes et tous ses points d’intégration.

$$
z_i=n^T(x_i-c),\qquad x'_i=x_i-z_i n,\qquad d_i=x'_i-x_i.
$$

Cette définition est celle de [B4a](https://github.com/emptiesvoid-cloud/QF_solver/blob/824a450b40c9bfb6e297783ea2be4abb373fd016/research/l02_b4a/DERIVATION.md). Puisque $n$ est orthogonal à AC et BD, $z_A=z_C$ et $z_B=z_D$. Leur somme vaut zéro. On peut donc calculer

$$
z_A=\tfrac14 n^T[(x_A-x_B)+(x_C-x_D)],\qquad
(z_A,z_B,z_C,z_D)=z_A(1,-1,1,-1).
$$

Cette expression soustrait d’abord deux paires de points. Elle préserve exactement les arêtes opposées égales des parallélogrammes et évite de soustraire deux positions reconstruites loin de l’origine. Elle ne contient ni tolérance de planéité ni coefficient ajusté. La contre-lecture reconstruit les quatre bras séparément par projection sur la normale. Le témoin incliné reconstruit à partir du plan M1 contient un résidu d’arrondi explicite.

![M1, projection et bras](figures/01-projection.png)

## Cinématique

Pour le champ rigide $u_i=b+\omega\times(x_i-o)$ avec $\theta_i=\omega$, le champ au point de calcul vaut

$$
u'_i=u_i+\theta_i\times d_i=b+\omega\times(x'_i-o),\qquad \theta'_i=\theta_i.
$$

En posant $[d]_\times v=d\times v$, il en résulte

$$
H_i=\begin{pmatrix}I&-[d_i]_\times\\0&I\end{pmatrix},\quad
H=\operatorname{diag}_i H_i,\quad A=I_8\otimes R,\qquad T=AH.
$$

Le terme supérieur droit a la dimension d’une longueur. La matrice $A$ change les composantes d’un vecteur. $H$ transporte le point où sa translation est évaluée. Changer $o$ en $o+a$ ajoute la même translation $-\omega\times a$ à tous les nœuds. Le banc couvre trois origines et trois changements de repère de M1.

## Travail et moment

Avec $g'_i=(f'_i,m'_i)$ en composantes locales au point projeté, poser $\bar f_i=R^Tf'_i$ et $\bar m_i=R^Tm'_i$. La puissance virtuelle nodale se décompose exactement en

$$
\delta u_i\cdot\bar f_i+\delta\theta_i\cdot(\bar m_i+d_i\times\bar f_i).
$$

Ainsi $g=T^Tg'$ et $m_i=\bar m_i+d_i\times\bar f_i$. L’inverse de $H$ change le signe de son bloc supérieur droit. Sa transposée place le bloc dual en bas à gauche. Confondre ces opérations supprimerait le couple requis. Pour tout point $o$,

$$
(x_i-o)\times f_i+m_i=(x'_i-o)\times\bar f_i+\bar m_i.
$$

La somme donne le même torseur dans les deux représentations et $M_b=M_a-(b-a)\times F$. Avec les seuls axes, le terme manquant donne le défaut historique $\sum_i(x_i-x'_i)\times\bar f_i$. C’est le terme mesuré sur les anciens refus. Un chargement externe déjà appliqué aux nœuds physiques reste conjugué aux DDL physiques. Le calcul des réactions et les contrôles du solveur ne reçoivent aucun terme ajouté.

## Rigidité, noyau et champs

$$
K=T^TK_pT,\qquad U=\tfrac12u^TKu=\tfrac12(Tu)^TK_p(Tu),\qquad e_\alpha=B_\alpha Tu.
$$

$H$ est triangulaire de déterminant un et $A$ est orthogonale. L’inertie et le rang de la forme symétrique sont conservés par congruence. Les valeurs propres et le conditionnement peuvent varier. Le noyau est $T^{-1}\ker K_p$. La rotation complète des axes seule conserve aussi six zéros, mais associe les rotations rigides aux positions projetées. La restriction aux trois rotations physiques de M1 a deux directions d’action non nulle sur B2a. La rotation autour de la normale n’a pas de bras transverse.

Dans cette implémentation, $d$ est normal. La variation de translation $\theta\times d$ est donc tangentielle. À DDL physiques fixés, la courbure dépend des rotations et le cisaillement MITC dépend de la translation normale et des rotations tangentes. Ces deux opérateurs sont invariants. Les dérivées des déplacements tangents interviennent dans la membrane et la rotation de perçage relative. Les deux blocs doivent donc inclure le transport. Le coefficient de perçage, les lois et les quadratures sont inchangés. Les champs récupérés utilisent le même $Tu$ au centre. Les contraintes de face sont $\sigma(z)=C(\epsilon+z\kappa)$ pour $z=\pm t/2$.

Si $d=0$, alors $H=I$, $T=A$ et $K=K_{\rm historique}$. L’exactitude rigide ne prouve pas l’exactitude des champs déformants. Dans ce dernier cas le bras rigide est une hypothèse d’interpolation, susceptible de modifier la réponse membranaire, le perçage et, après résolution, toutes les autres composantes.
