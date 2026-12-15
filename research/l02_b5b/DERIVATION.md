# B5b · Oracle scalaire avant lecture de la wheel

[Protocole](PROTOCOL.md) · [Géométrie](GEOMETRY.md) · [Champs prescrits](PRESCRIBED_FIELDS.json)

## Orientation et coordonnées

La base directe centrale est $(t,G,n)=(X,Z,-Y)$. On suit la corde de l'amont vers l'aval. Pour le grand arc de Raasch l'angle orienté est négatif. On retient **h signé** et $\delta_-=-h$, $\delta_+=h$. Le dièdre mesuré par les normales a pour amplitude $2|h|$. Dans chaque facette,

$$
t_f=t\cos\delta-n\sin\delta,\qquad n_f=t\sin\delta+n\cos\delta,\qquad t_f\times G=n_f.
$$

On note $X_c=x/\ell=(1+\xi)/2$ la coordonnée de corde depuis le bord gauche, $\eta=2z/B$ la coordonnée centrée en largeur. La fonction de la génératrice commune vaut $\lambda_-=X_c$ à gauche et $\lambda_+=1-X_c$ à droite. Ainsi $\partial_x\lambda_- =1/\ell$ et $\partial_x\lambda_+=-1/\ell$. Toutes deux valent 1 à l'arête intérieure.

## Loi locale et attache

Dans la base $(t_f,G,n_f)$, les translations sont $(u,v,w)$ et les rotations $(p,q,r)$. Les composantes mixtes sont les déformations d'ingénieur.

$$
\epsilon=(u_{,x},v_{,y},u_{,y}+v_{,x}),\quad
\chi=(q_{,x},-p_{,y},q_{,y}-p_{,x}),\quad
\gamma^0=(w_{,x}+q,w_{,y}-p).
$$

$$
\omega=(v_{,x}-u_{,y})/2,\qquad d=r-\omega .
$$

Ici y mesure la largeur suivant G. Avec les valeurs covariantes des milieux A(0,−1), C(0,1), D(−1,0) et B(1,0), MITC interpole la première composante entre A et C en η et la deuxième entre D et B en ξ. Pour les deux rectangles, les facteurs ℓ/2 et B/2 de la transformation covariante s'annulent avec ceux du retour physique. Il reste exactement

$$
\gamma_x=\tfrac12[(1-\eta)\gamma_x^0(A)+(1+\eta)\gamma_x^0(C)],\qquad
\gamma_y=\tfrac12[(1-\xi)\gamma_y^0(D)+(1+\xi)\gamma_y^0(B)].
$$

Au milieu de la génératrice commune, $a=n\cdot U_{,G}-\theta_t$ et $b=t\cdot U_{,G}+\theta_n$. Ainsi $\gamma_y^f=a\cos\delta+b\sin\delta$ et le saut sortant moins entrant est $2b\sin h$. Pour FILTER, le milieu est essentiel. Aux coins, la formule appliquée aux valeurs ponctuelles décrit le brut, tandis que le lié prolonge la lecture du milieu.

## Expressions fermées sur les deux rectangles

Après retrait d'un éventuel mouvement rigide, les champs sont paramétrés par C, D et F. Les coefficients non nuls sont C = 1 pour PLUS et SUPER, −1 pour MINUS, 2 pour DOUBLE, C = D = 1 pour COMP et F = 1 pour FILTER. Toutes les autres entrées valent zéro. Posons $s_f=\sin\delta$, $c=\cos h$, $s=\sin h$. On a $U=-D\phi zt$ et $\theta=\phi(C\lambda n+F\eta t)$. La variation suivant la corde est celle de Q4, sans présumer une rotation uniforme dans chaque rectangle.

$$
u=-D\phi zc,\quad v=0,\quad w=-D\phi z s_f,\qquad
p=\phi(-C\lambda s_f+F\eta c),\quad q=0,\quad
r=\phi(C\lambda c+F\eta s_f).
$$

Ajouter aux trois composantes de rotation la projection de Ω pour les mouvements rigides. Leur spin vaut $\Omega\cdot n_f$. Il disparaît de d. La rotation de la trace ne doit pas être confondue avec ce spin.

$$
\epsilon=(0,0,-D\phi c),\qquad
\chi=(0,-2F\phi c/B,-C\phi s/\ell).
$$

$$
\gamma^0=(0,\phi[(C\lambda-D)s_f-F\eta c]),\qquad
\gamma=(0,\phi(C\lambda-D)s_f).
$$

$$
\omega=\Omega\cdot n_f+D\phi c/2,\qquad d=\phi[(C\lambda-D/2)c+F\eta s_f].
$$

Dans C3, $b=\phi$ pour PLUS, $p_-=\phi s$, $p_+=-\phi s$, $r_\pm=\phi c$ à la génératrice. Le cisaillement vaut $-\phi s$ puis $+\phi s$, et la dérivée de p vaut $+\phi s/\ell$ sur **les deux côtés**. La courbure de torsion est donc $-\phi s/\ell$. Le saut de cisaillement est négatif sur les deux plis signés de B5. Pour COMP, $a=b=0$ au raccord. Le champ lié est alors proportionnel à $\lambda-1$. Il est nul au raccord et non nul sur les bords extérieurs pliés. L'extension crée une déformation membranaire de cisaillement et un spin. L'indicateur d reste égal à $\phi c/2$ au raccord malgré b nul.

## Énergies et formes bilinéaires

Avec $A=\ell B$ pour **une** facette, $G_m=E/[2(1+\nu)]$ et épaisseur e, les coefficients de membrane et de torsion sont $D_{m33}=G_m e$, $D_{b33}=G_m e^3/12$. Pour FILTER, $D_{b22}=Ee^3/[12(1-\nu^2)]$. Le cisaillement est pondéré par $D_s=5G_m e/6$ et le perçage par $k_d=10^{-4}Ee$. Le facteur historique est déjà inclus. Les matrices isotropes comprennent les termes de Poisson. Les champs ci-dessus ne sollicitent jamais simultanément deux courbures normales.

Sur les rectangles, les moyennes de $\lambda,\lambda^2,\eta,\eta^2,\lambda\eta$ sont respectivement $1/2,1/3,0,1/3,0$. Le facteur 1/2 de l'énergie compense le nombre de facettes. Poser $P=A\phi^2$. Les quatre énergies totales des deux facettes en joules sont

$$
E_m=P D_{m33}D^2c^2,\qquad
E_b=P\left(D_{b33} C^2s^2/\ell^2+4D_{b22}F^2c^2/B^2\right),
$$

$$
E_s=P D_s s^2(C^2/3-CD+D^2),\qquad
E_d=P k_d\left[c^2(C^2/3-CD/2+D^2/4)+F^2s^2/3\right].
$$

Pour PLUS, la flexion est pure torsion. Les facteurs demandés pour cisaillement, torsion et perçage sont **1/3, 1, 1/3**. Pour COMP, le cisaillement intégré et la torsion gardent la valeur de PLUS. Le coût de perçage est divisé par quatre. Pour FILTER seul, l'attache retire tout le cisaillement brut dans ces géométries. Son énergie cinématique brute hypothétique serait $P D_s c^2/3$. Elle n'entre pas dans la rigidité historique.

Pour deux vecteurs de coefficients, remplacer les carrés par les produits des coefficients des deux champs et CD par $(C_vD_u+D_vC_u)/2$, puis multiplier les quatre expressions par deux pour obtenir $W_j(v,u)$. Ainsi $W_j(-u,u)=-2E_j(u)$ et le travail d'un mouvement rigide est nul. Dans l'énergie d'une somme, le terme croisé est ce travail signé, sans facteur supplémentaire. Il s'agit d'une identité bilinéaire, sans création d'un état d'équilibre.

## Deux limites distinctes

Dans les trois témoins, ℓ est fixe. Le terme en $\sin h/\ell$ s'annule à angle nul. Dans la représentation d'un arc circulaire, les bases analytiques des deux génératrices ont des directions situées à ±h autour de la corde. La différence de projection de p donne

$$
p_{,x}=\cos h\,\frac{\theta_{t,1}-\theta_{t,0}}{\ell}
+\frac{2\sin h}{\ell}\frac{\theta_{n,1}+\theta_{n,0}}{2}.
$$

Pour un rayon positif R et une corde de longueur positive, $\ell=2R|\sin h|$. Avec le demi-angle **non orienté** H = |h|, $2\sin H/\ell=1/R$. Avec la convention signée B5, $2\sin h/\ell=-1/R$ sur le grand arc. C3 n'impose qu'une extrémité de chaque corde, d'où la moitié de ce coefficient pour une amplitude φ. La persistance du coefficient cinématique à courbure fixée ne prouve pas une énergie intégrée constante, une erreur locale ou une loi de convergence de flèche. Cette limite est uniquement analytique.

## Directeur lisse

Pour tout directeur unitaire continu N et un champ scalaire α, $(\alpha N)\times N=0$ point par point. La dérivée du vecteur nul est nulle. Il faut dériver le produit entier lorsque N varie. Le champ lisse qui prolonge PLUS peut être pris sous la forme $\phi\lambda N$ sur les deux intervalles, avec N égal à n au centre et perturbation nulle aux extrémités. Pour les directeurs de facette constants, $(\phi n)\times n_f=\phi\sin\delta\,G$ à l'arête. Ces deux prolongements partagent les mêmes valeurs nodales de rotation. Ils ne décrivent pas la même cinématique de directeur entre nœuds. Ce contrôle n'attribue aucune énergie de coque tridimensionnelle à la surface lisse.
