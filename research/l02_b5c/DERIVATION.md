# B5c · Prédictions analytiques avant lecture des opérateurs

[Configuration](GEOMETRY.md) · [Critères](PROTOCOL.md) · [Rotations et déplacements globaux](FIELDS.json)

## R0 · Directeur de la surface continue

Les coordonnées s et z sont des longueurs physiques. Les vecteurs de base au feuillet moyen sont unitaires, $a_s=t$, $a_z=G$, $N=t\times G$, $t'=-N/R$, $N'=t/R$. La cinématique linéaire du point à distance ζ s'écrit $U+\zeta\,\delta d$ avec $\delta d=\theta\times N$. La partie constante puis le coefficient de ζ de la variation de demi-métrique donnent respectivement

$$
\epsilon_{\alpha\beta}=\mathrm{sym}(a_\alpha\cdot U_{,\beta}),\qquad
\delta b_{\alpha\beta}=\mathrm{sym}(U_{,\alpha}\cdot N_{,\beta}+a_\alpha\cdot\delta d_{,\beta}).
$$

Ici sym est la demi-somme des deux permutations. La variation de cisaillement d'ingénieur est $\gamma_\alpha=U_{,\alpha}\cdot N+a_\alpha\cdot\delta d$. Les vecteurs de membrane et de courbure comportent les composantes 11, 22 et **deux fois** 12. Il s'agit d'une cinématique à directeur non micropolaire et de la même pondération isotrope de surface que sur les faces. On ne prétend pas intégrer la loi tridimensionnelle d'une couche cylindrique épaisse.

Écrire $\theta=gN+\beta t+\Omega$ et $U=V+\Omega\times X$. Les amplitudes g ou β valent φ ou φ f, éventuellement multipliées par un facteur d'échelle. Les champs varient le long de la bande avec $f(s)=\sin(\pi s/L)$, $f'=(\pi/L)\cos(\pi s/L)$. La dérivation porte sur le produit complet.

$$
\theta'=(g'-\beta/R)N+(\beta'+g/R)t,\quad
\delta d=-\beta G+\Omega\times N,\quad
\delta d'=\underbrace{-(\beta'+g/R)G}_{\theta'\times N}+
\underbrace{(g/R)G+\Omega\times t/R}_{\theta\times N'}.
$$

La dérivée axiale est nulle. L'annulation des deux termes en g/R est essentielle. Les termes de corps rigide s'annulent par antisymétrie du produit vectoriel, y compris les termes $U_{,\alpha}\cdot N_{,\beta}$ de la courbure. La variation du directeur d'une rotation rigide peut être non nulle.

| Champ sans mouvement rigide | δd | δd′ | γ suivant G | χₛz d'ingénieur |
|---|---|---|---:|---:|
| G1 ou G2 | 0 | 0 | 0 | 0 |
| T1 | −φ G | 0 | −φ | 0 |
| T2 | −φ f G | −φ f′ G | −φ f | −φ f′ |

Les autres composantes sont nulles. En base plane locale, $\theta=p t+q G+r N$ donne $\delta d=q t-pG$, soit $\gamma=(w_{,x}+q,w_{,y}-p)$ et $\chi=(q_{,x},-p_{,y},q_{,y}-p_{,x})$. Cela fixe le signe et le facteur mixte de B5b. Le perçage d'une coque à six DDL est un coût discret distinct. Aucun bloc de perçage physique n'est attribué à R0.

## R1 · Rotation projetée sur la corde

Poser $h=\Theta/(2M)>0$, $S=\sin h$, $C=\cos h$, $\Delta=L/M=2Rh$, $\ell=2RS$, $\rho=\ell/\Delta=S/h$. Les bases de corde sont celles de la surface en milieu de pas. Les vecteurs sont comparés en XYZ. Pour les composantes intrinsèques, la rotation autour de G d'angle $q(s)-q_{milieu}$ transporte $t_f,N_f$ sur $t,N$ et laisse G invariant. On distingue la dérivée physique par mètre de corde et son rappel en s, $\partial_s=\rho\,\partial_x$ pour le vecteur affine sur la corde.

Aux extrémités 0 et 1 de la face, après retrait analytique du mouvement rigide,

$$
p_0=-Sg_0+C\beta_0,\quad p_1=Sg_1+C\beta_1,\qquad
r_0=Cg_0+S\beta_0,\quad r_1=Cg_1-S\beta_1 .
$$

Le même tableau s'applique à FOLD en prenant le demi-pas signé de la prescription, négatif, et la longueur historique positive. FLAT a S = 0. Soit $I(a)=(1-\lambda)a_0+\lambda a_1$, $0\le\lambda\le1$. Le directeur discret varie comme $-I(p)G+\Omega\times N_f$, de dérivée régulière $-(p_1-p_0)G/\ell$ à l'intérieur de la face. La dérivée classique n'inclut pas les sauts. La trace en sortie moins celle en entrée de la section i vaut $2Sg_i$ pour γ suivant G. Le terme en β s'annule à cette jonction.

## R2 · Cisaillement lié, courbure et stabilisation

En coordonnées de facette $(u,v,w,p,q,r)$, le produit utilise la membrane $(u_{,x},v_{,y},u_{,y}+v_{,x})$ et la courbure plane ci-dessus. L'attache interpole la première composante covariante entre les milieux A et C en largeur et la seconde entre D et B le long de la corde. Sur un rectangle affine, les facteurs ℓ/2 et B/2 disparaissent au retour dans les axes physiques. La première composante brute est nulle et la seconde est affine en λ, indépendante de z. Le mouvement rigide est exactement représentable. Pour **tous les champs prescrits ici**, l'attache doit rendre le même cisaillement.

$$
\gamma_G^0=\gamma_G^{MITC}=-I(p),\qquad
\chi_{xG}=-(p_1-p_0)/\ell,\qquad
d=r-(v_{,x}-u_{,y})/2=I(r_0,r_1).
$$

La dernière égalité emploie les rotations privées de leur partie rigide, qui s'annule avec le spin. La membrane et les courbures normales sont nulles. Le bloc de perçage ne crée pas les termes de cisaillement ou de torsion à DDL fixés.

**Diagnostic R3 hors produit.** Interpoler directement les variations vectorielles nodales $\theta_i\times N_i$, sans renormalisation, puis dériver le segment en s. Sur le cylindre, G1 et G2 donnent identiquement zéro. Le directeur projeté R1/R2 emprunte un autre chemin, $I(\theta)\times N_f$. Pour les deux plans témoins, R3 prend le directeur physique de chaque face, avec deux traces au pli. Ce diagnostic ne définit aucune rigidité supplémentaire.

## Bilans quadratiques et croisés

Soient $G_m=E/[2(1+\nu)]$, $D_s=5G_m e/6$, $D_{b33}=G_m e^3/12$ et $k_d=10^{-4}Ee$. Le produit moyen de deux fonctions affines de valeurs d'extrémité a et b est

$$
J(a,b)=(2a_0b_0+a_0b_1+a_1b_0+2a_1b_1)/6 .
$$

Pour deux champs v et u, chaque rectangle d'aire $A_e=B\ell$ fournit les travaux $W_m=0$, $W_b=A_e D_{b33}\chi_v\chi_u$, $W_s=A_e D_s J(p_v,p_u)$ et $W_d=A_e k_d J(r_v,r_u)$. L'énergie propre vaut $W_j(u,u)/2$. Le terme croisé de l'énergie de la somme est $W_j(v,u)$ et se vérifie aussi par $[E_j(u+v)-E_j(u-v)]/2$. Cette polarisation algébrique ne définit aucun essai chargé. Sur le domaine entier, les profils d'amplitude 1 et sinus sont symétriques en s. Les produits normal–tangent changent de signe d'une face à sa face miroir. Leur intégrale est nulle, même quand les travaux locaux ne le sont pas. On conserve les sommes signées et les sommes des modules.

Pour R0, avec $A_0=BL$, les moyennes des produits de 1 et de f valent 1, 2/π et 1/2. Le seul produit non nul de leurs dérivées vaut $\langle f'^2\rangle=(\pi/L)^2/2$. Appliquer ces facteurs aux amplitudes β pour les travaux de cisaillement et de torsion, sans stabilisation.

## Loi prospective à rayon fixé

Pour G1, $p=\phi S(2\lambda-1)$, $p_{,x}=\phi/R$ et $\chi_{xG}=-\phi/R$. L'angle choisi rend positif le saut $2\phi S$. La variation du directeur et le cisaillement G ont une moyenne nulle, un pic $\phi S$ et une RMS $\phi S/\sqrt{3}$. Avec $A_h=A_0\rho$,

$$
E_s=A_h D_s\phi^2 S^2/6,\qquad E_b=A_h D_{b33}\phi^2/(2R^2),\qquad E_d=A_h k_d\phi^2 C^2/2 .
$$

La variation du directeur, le saut et la RMS décroissent comme h. L'énergie de cisaillement décroît comme h². L'énergie de torsion tend vers $A_0 D_{b33}\phi^2/(2R^2)>0$ et celle de stabilisation vers $A_0 k_d\phi^2/2$. La densité par aire facettisée se distingue de celle par aire développée. La dérivée par morceaux peut garder une norme finie malgré un champ de variation uniformément petit. Le saut suivant G compense l'accumulation des pentes dans une lecture distributionnelle. La courbure élémentaire utilisée dans l'énergie ne contient pas ce terme d'interface.

Pour G2, $\chi=-\phi(f_i+f_{i+1})/(2R)$. En posant $c_M=\cos(\pi/M)$, les moyennes discrètes valent $\langle\chi^2\rangle=\phi^2(1+c_M)/(4R^2)$, $\langle\gamma_G^2\rangle=\phi^2 S^2(2-c_M)/6$ et $\langle d^2\rangle=\phi^2 C^2(2+c_M)/6$. Les limites des énergies de torsion et de perçage sont la moitié de celles de G1. Pour T1, $\chi=0$, $\gamma_G=-\phi C$ et $\langle d^2\rangle=\phi^2 S^2/3$. Pour T2, $\chi=-\phi C(f_{i+1}-f_i)/\ell$, $\langle\chi^2\rangle=\phi^2 C^2(1-c_M)/\ell^2$, $\langle\gamma_G^2\rangle=\phi^2 C^2(2+c_M)/6$ et $\langle d^2\rangle=\phi^2 S^2(2-c_M)/6$. Ces deux témoins tangentiels retrouvent les limites de R0. Toutes ces limites concernent la suite de champs prescrits et cette mesure de courbure. Elles ne constituent pas une loi de convergence de flèche.
