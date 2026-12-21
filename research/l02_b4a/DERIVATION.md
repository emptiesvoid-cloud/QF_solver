# Du sommet réel au point de calcul

[Rapport](REPORT.md) · [Critères antérieurs au calcul](PROTOCOL.md) · [Méthodes et limites de lecture](METHODS.md)

Le raisonnement concerne la petite déformation du quadrilatère isotrope de la wheel B2a. Il porte sur la rigidité statique. La rotation du repère est une rotation propre. Le transport entre deux points est une hypothèse cinématique de bras rigide. Elle est exacte pour les six champs rigides infinitésimaux. Son prolongement à un champ déformant reste une hypothèse de modélisation.

## 1. Ce que calcule la wheel

Dans la révision [0bf5612c2](https://github.com/emptiesvoid-cloud/QF_solver/tree/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/elements/shell/mitc4), [element.py, lignes 64–110](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/elements/shell/mitc4/element.py#L64-L110) prend la normale unitaire du produit des diagonales AC × BD, le premier axe le long de la projection de AB sur nos témoins et le deuxième égal à la normale croisée avec le premier axe. Ces trois vecteurs sont les **lignes** de R. Soit c la moyenne des sommets et n la normale. En vecteurs colonnes,

$$
(\xi_i^p,\eta_i^p,z_i)^T=R(x_i-c),\qquad
x'_i=c+R^T(\xi_i^p,\eta_i^p,0)^T,\qquad d_i=\delta r_i=x'_i-x_i=-z_i n.
$$

Les deux coordonnées planes ont la dimension d’une longueur. Les coordonnées naturelles du carré de référence sont adimensionnées. Le fichier des témoins conserve directement les deux composantes rendues par la projection native. Le calcul principal reconstruit x′ avec ces composantes. La seconde lecture utilise la hauteur normale.

L’ordre du [module de constantes](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/elements/shell/mitc4/constants.py) est (u, v, w, θx, θy, θz) par nœud. La transformation native est $A=I_8\otimes R$. Elle passe les huit triplets globaux en composantes locales. [La rigidité native](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/elements/shell/mitc4/element.py#L198-L245) vaut $K_N=A^T K_p A$. Il n’y a aucun terme qui déplace le point d’application. Le retour des efforts et des couples se lit dans cette congruence, même sans routine explicite de retour nodal.

### Vérification du sens des rotations

Sur le plan local, autour du centre, $u=-\omega_z y$, $v=\omega_z x$, $w=\omega_x y-\omega_y x$ et $\theta=\omega$. Les interpolations Q4 reproduisent ces champs puisqu’elles interpolent aussi les coordonnées planes. Les [opérateurs réellement présents](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/elements/shell/mitc4/element.py#L120-L233) donnent alors les identités suivantes.

| Contribution | Opérateur dans le plan | Annulation rigide |
|---|---|---|
| Membrane | $(u_{,x},v_{,y},u_{,y}+v_{,x})$ | Le gradient tangent est antisymétrique. |
| Flexion | $(\theta_{y,x},-\theta_{x,y},\theta_{y,y}-\theta_{x,x})$ | Les rotations sont constantes. |
| Cisaillement | $w_{,\alpha}+\theta_y x_{,\alpha}-\theta_x y_{,\alpha}$ aux milieux des côtés | Chaque composante covariante s’annule avant interpolation. |
| Perçage | $\theta_z-(v_{,x}-u_{,y})/2$ | Le spin du champ tangent vaut exactement θz. |

La composante ξ provient des milieux A et C avec poids linéaires en η, la composante η des milieux D et B avec poids linéaires en ξ. La multiplication par $J^{-1}$ les exprime dans le plan, avec $J=(\partial N/\partial(\xi,\eta))^T X_p$. Chaque bloc est intégré aux quatre points de Gauss, puis symétrisé. [Le matériau B4](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/elements/shell/mitc4/material.py) utilise le tenseur de contrainte plane pondéré par t et t³/12, le cisaillement (5/6)Gt et le perçage 10⁻⁴Et. Il n’y a pas de matrice constitutive de couplage membrane–flexion dans ce cas.

## 2. Deux espaces de mouvements rigides

Notons $r_x(a,\omega;o)$ le vecteur dont le bloc i vaut $(a+\omega\times(x_i-o),\omega)$. Sur les sommets réels, la différence avec $r_{x'}$ vaut $(\omega\times z_i n,0)$. Elle est tangentielle. Elle sollicite potentiellement la membrane et le perçage. Elle ne modifie directement ni w ni θ. Déplacer o de b ajoute partout la même translation $-\omega\times b$ et laisse donc l’action inchangée, à l’arrondi près. Le rapport d’action, lui, change avec la norme du vecteur.

Si le noyau plan est exactement de dimension six, les six champs projetés indépendants l’épuisent après changement de repère. Pour qu’un champ physique appartienne aussi à ce noyau, les rotations nodales imposent le même ω. La différence de translation doit être constante sur les quatre nœuds. Or la moyenne des hauteurs est nulle. Sur un élément gauchi il reste donc $\omega\times n=0$. **L’intersection a dimension quatre**, les trois translations et la rotation normale. Les deux autres directions de rotation échouent. Chacun des trois axes globaux peut avoir une composante tangentielle.

Il existe un piège de lecture au centre. Les deux diagonales sont orthogonales à n, donc $z_A=z_C$ et $z_B=z_D=-z_A$. L’interpolation bilinéaire des hauteurs est $z_A\xi\eta$. Pour ω constant, le gradient du déplacement omis y est nul au centre et généralement non nul aux points de Gauss. Un bon champ central n’exclut donc aucune des énergies parasites intégrées. Avec des rotations nodales variables, ce motif alterné n’est plus garanti.

## 3. Transport signé et dual

Définissons $[d]_\times v=d\times v$. La vitesse infinitésimale du point lié projeté vaut $u'_i=u_i+\theta_i\times d_i$. Avec les vecteurs en axes globaux,

$$
H_i=\begin{bmatrix}I&-[d_i]_\times\\0&I\end{bmatrix},\quad
H=\operatorname{diag}_i H_i,\quad T=AH,\quad q_p=Tq.
$$

Le bloc supérieur droit est en mètres. En axes locaux son action ajoute $(-z_i\theta_y,+z_i\theta_x,0)$ à la translation. La rotation reste inchangée entre les deux points. Pour le champ rigide, $H r_x=r_{x'}$ pour toute origine. Le signe inverse doublerait la translation indésirable par rapport au plan.

Soient $(\hat f_i,\hat m_i)$ des efforts dans les axes du plan et $f'_i=R^T\hat f_i$, $m'_i=R^T\hat m_i$. Le produit mixte donne

$$
\delta u'_i\cdot f'_i+\delta\theta_i\cdot m'_i
=\delta u_i\cdot f'_i+\delta\theta_i\cdot(m'_i+d_i\times f'_i).
$$

Ainsi $g=T^Tg_p$, soit $f_i=f'_i$ et $m_i=m'_i+d_i\times f'_i$. Le terme supplémentaire vaut $(z_i f'_y,-z_i f'_x,0)$ en composantes locales et s’exprime en N·m. La transposée s’impose pour le travail. H est inversible par changement du signe de d, mais non orthogonale. L’inverse n’est donc pas le retour des actions. Pour tout point o, individuellement,

$$
(x_i-o)\times f_i+m_i=(x'_i-o)\times f'_i+m'_i.
$$

Un transport complet préserve le torseur même s’il n’est pas nul. Pour une action élastique, l’équilibre sur le plan résulte de l’orthogonalité aux six mouvements rigides. Une translation virtuelle lit la force et une rotation virtuelle lit le moment, couples inclus. Le retour dual préserve les deux équilibres sur les points physiques. Aucune réaction n’est ajustée.

## 4. Congruence et portée physique

$$
K_C=T^T K_p T,\qquad
\frac12 q^T K_C q=\frac12(Tq)^T K_p(Tq),\qquad
\ker K_C=T^{-1}\ker K_p.
$$

Cette congruence inversible préserve le rang, la symétrie et les nombres de signes du spectre. Les valeurs propres et le conditionnement peuvent varier. Pour des hauteurs nulles H vaut I. Pour une rotation propre U et une translation b de la géométrie, $R_{\rm neuf}=RU^T$, $d_{\rm neuf}=Ud$, $J_U=I_8\otimes U$ et $T_{\rm neuf}J_U=T$. Il s’ensuit $J_U^T K_{\rm neuf}J_U=K$ pour le matériau isotrope et le choix d’axes régulier testé ici.

Appliquer la congruence à chaque contribution préserve son travail. En arithmétique exacte la flexion et le cisaillement sont inchangés car le transport est tangent et ne change pas les rotations. Membrane et perçage acquièrent des termes translation–rotation et rotation–rotation. Il faut relire les champs avec les mêmes DDL que dans l’énergie. La [récupération élémentaire](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/post/stress.py#L670-L738) utilise aujourd’hui A et le centre. Le [calcul d’audit local](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/post/audit.py#L74-L83) emploie aussi A. Le [regroupement nodal B2a](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/post/shell_nodal_frames.py#L64-L100) traite ensuite les compatibilités de repère. Il n’intervient pas dans la rigidité.

## 5. Identité historique indépendante du candidat

Pour les actions natives $g_e=K_{N,e}u_e$ sur les états joints aux exceptions, le couple nodal est identique dans les deux sommes. En conservant les quatre contributions de chaque élément avant toute somme par nœud,

$$
M_x(g)-M_{x'}(g)=\sum_{e,i}(x_i-x'_{ei})\times f_{ei}=\Delta M.
$$

Chaque élément a sa propre projection du même nœud. Utiliser une projection moyenne après assemblage changerait l’identité. Le résidu natif vaut interne moins appliqué. Sur les appuis il donne les réactions, sur les DDL libres il subsiste numériquement. Par conséquent $M_{\rm appliqué}+M_{\rm réactions}+M_{\rm libre}=M_x(g)$ à l’erreur d’accumulation près. La comparaison directe avec ΔM laisse aussi le petit moment projeté. Le signe du défaut est l’opposé de celui du couple de transport. Cette équation explique un défaut passé. Elle ne prédit pas la solution en déplacement d’un autre système.


**Portée des documents publics.** Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.
