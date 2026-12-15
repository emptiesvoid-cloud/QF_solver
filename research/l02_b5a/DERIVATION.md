# Opérateurs, travaux et transfert discret

[Rapport](REPORT.md) · [Repères](GEOMETRY_FRAMES.md) · [Protocole prospectif](PROTOCOL.md) · [Dérivée de compliance](COMPLIANCE_SENSITIVITY.md)

## Quatre formes élémentaires historiques

L'élément à quatre nœuds porte trois translations et trois rotations par nœud. Les 24 composantes externes sont transformées par huit copies du trièdre orthonormé de facette. Pas de DDL interne condensé dans ce calcul statique. Dans les axes de la corde x, de la génératrice y et de la normale, noter les composantes locales $(u,v,w,p,q,r)$. Les translations sont en m, les rotations en rad. La cinématique et la loi de la wheel sont lues dans [element.py](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/elements/shell/mitc4/element.py) et [material.py](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/elements/shell/mitc4/material.py).

Les fonctions Q4 sont $(1+\xi_i\xi)(1+\eta_i\eta)/4$. Les dérivées sont physiques. La troisième composante de déformation est de type ingénieur.

$$
\epsilon=(u_{,x},v_{,y},u_{,y}+v_{,x}), \qquad
\chi=(q_{,x},-p_{,y},q_{,y}-p_{,x}).
$$

Le cisaillement cinématique brut est $(w_{,x}+q,w_{,y}-p)$. La formulation MITC évalue les composantes covariantes aux milieux des côtés. Sur ces rectangles, la composante x est interpolée en η entre les valeurs du milieu des côtés du bas et du haut. La composante y est interpolée en ξ entre les milieux gauche et droit. Le passage par la Jacobienne redonne les composantes physiques de facette. Les deux opérations s'écrivent ici

$$
\gamma_x=\sum_{\sigma=\pm1}\tfrac{1+\sigma\eta}{2}(w_{,x}+q)_{(0,\sigma)},\qquad
\gamma_y=\sum_{\sigma=\pm1}\tfrac{1+\sigma\xi}{2}(w_{,y}-p)_{(\sigma,0)}.
$$

L'indicateur de perçage est signé. Le spin du gradient dans le plan est $\omega=(v_{,x}-u_{,y})/2$. L'indicateur $d=r-\omega$ oppose le DDL normal interpolé à ce spin. Le terme croisé dans son carré est $-2r\omega$. Les entrées de [KINEMATIC_DIAGNOSTICS.csv](KINEMATIC_DIAGNOSTICS.csv) conservent les deux carrés et leur produit.

Avec épaisseur e = 0,0508 m, $E=3300\,\mathrm{lbf/in^2}$, ν = 0,35, $G_m=E/[2(1+\nu)]$ et loi de contrainte plane $D_p$ dont la diagonale vaut $(E/(1-\nu^2),E/(1-\nu^2),G_m)$ et le terme 12 vaut $\nu E/(1-\nu^2)$, les quatre métriques sont

$$
D_m=eD_p,\quad D_b=e^3D_p/12,\quad D_s=(5/6)G_m e I_2,\quad k_d=10^{-4}Ee=115{,}5837112627\ {\rm N/m}.
$$

Les unités sont N/m en membrane, cisaillement et perçage, N·m en flexion. Les courbures sont en m⁻¹. La loi homogène centrée n'ajoute pas de bloc constitutif membrane–flexion. La géométrie et les variables partagées peuvent néanmoins coupler les réponses. Les quatre formes sont intégrées aux quatre points $(\pm1/\sqrt3,\pm1/\sqrt3)$, de poids un, avec leur déterminant de Jacobienne. Le coefficient de perçage est déjà inclus dans le bloc natif.

$$
K_{j,e}=T_e^T\sum_g B_{jg}^TD_j B_{jg}\det J_g\,T_e,\quad
g_{j,e}=K_{j,e}u_e,\quad E_{j,e}=\tfrac12u_e^Tg_{j,e}.
$$

Les lois et les poids positifs impliquent la positivité au sens large. Vérification numérique locale par congruence avec l'inverse de la plus grande arête sur les rotations, afin d'exprimer les coordonnées généralisées en longueurs. Comparaison à la plus grande valeur propre de chaque bloc symétrisé. Les modes nuls individuels sont attendus. La vérification ne prouve pas l'inversibilité d'un système réduit.

## Travail virtuel

Sur chaque section, $\delta\theta=\phi(s)t(s)$, $\delta u=\phi(s)(z-B/2)n(s)$. L'amplitude nominale est 1 rad. On échantillonne les valeurs aux nœuds physiques puis le même Q4 sur chaque corde. Le profil T1 monte de 0 à 1 le long de L. Les trois chapeaux T2, T3 et T4 ont des sommets aux stations N1 (3,4,5), (8,16,24) et (0,2,4). Entre les sommets, interpolation linéaire en s. À l'extérieur des supports, valeur nulle. Les bases analytiques font partie de la définition. Z est le champ nul et R la rotation rigide +Y autour du centre de la section 0.

![Profils gelés](figures/02-virtual.png)

$$
W_j=\sum_e\delta u_e^Tg_{j,e}
=\sum_{e,g}(B_{jg}T_e\delta u_e)^TD_j(B_{jg}T_eu_e)\det J_g.
$$

Le signe est conservé. Pas de facteur 1/2 dans le travail. Pour T1 à T4, la charge est orthogonale au déplacement virtuel et le travail d'appui est nul. Pour R on comptabilise explicitement le travail des réactions. L'identité complète est $\sum W_j=\delta u^T f+\delta u^T R+\delta u^T(Ku-f-R)$. Le tableau utilise l'action reconstituée par blocs pour le dernier terme. Une force généralisée se déduit en divisant par l'amplitude conjuguée, un moment par radian dans le cas d'une rotation. Les valeurs en J de ces essais ne constituent ni une part d'énergie stockée ni une sensibilité du déplacement A.

Pour une corde faisant un demi-angle signé h par rapport à ses extrémités, le terme virtuel de perçage est particulièrement contraint. En notant $\phi_0,\phi_1$ les valeurs aux deux génératrices,

$$
\delta d(\xi)=\frac{\sin h}{4}\big[(1-\xi)\phi_0-(1+\xi)\phi_1\big].
$$

En effet, la translation virtuelle suivant la corde varie en largeur avec une pente opposée à la rotation normale virtuelle, et la translation suivant G est nulle. La moyenne sur la corde est proportionnelle à $\sin h(\phi_0-\phi_1)$. Un profil lent sonde donc faiblement la moyenne de d. L'identité est vérifiée sur les quatre profils dans [identities-N1.json](identities-N1.json) et [identities-N2.json](identities-N2.json). Elle explique pourquoi une grande énergie de perçage peut coexister avec un faible travail direct de ce bloc.

## Décomposition sur empreintes communes

La base de facette est déroulée par la rotation qui amène sa tangente vers celle de la station choisie et conserve G. Les coordonnées matérielles suivent cette rotation. Une même base développée sert aux composantes de déformation et à leurs duales dans chaque empreinte. Les vecteurs de rotation globaux sont d'abord exprimés dans le trièdre analytique à la station du point. Cette opération sert à la comparaison, sans produire de tenseur nodal commun à deux facettes.

Pour une empreinte, $w_g=\det J_g$ et $\bar x=\sum w_g x_g/\sum w_g$. La loi D est constante dans les axes déroulés. L'orthogonalité est prise pour $\langle x,y\rangle_D=\sum w_g x_g^TDy_g$. La rotation emploie la métrique identité, en rad²·m², sans demi-facteur ni interprétation énergétique. Les moyennes marginales $m_s,m_z$ intègrent l'autre coordonnée. On conserve les termes

$$
x=\bar x+(m_s-\bar x)+(m_z-\bar x)+(x-m_s-m_z+\bar x).
$$

Le poids se factorise sur chaque grille rectangulaire commune. Les trois derniers termes sont orthogonaux entre eux et à la moyenne, à l'arrondi près. Leur somme est la fluctuation. On applique le même découpage au champ virtuel et au champ réel avant polarisation. Une moyenne du produit ne remplace pas le produit des moyennes. Les termes croisés de décompositions non orthogonales ci-dessous restent explicites.

## Comment la rotation normale entre dans le cisaillement et la torsion

Ces identités explicatives ont été étudiées après lecture des indicateurs H1–H5. Aucun critère ne leur est ajouté. Sur un segment de génératrice, prendre la pente de translation $U_{,G}$ et la rotation à mi-segment. Dans la base analytique de cette section, définir

$$
a=n\cdot U_{,G}-\theta_t,\qquad b=t\cdot U_{,G}+\theta_n .
$$

Le second terme compare rotation normale et rotation de la trace. Il diffère du perçage d'une facette. Dans la base d'une facette, le terme analogue serait $d+\epsilon_{xy}^{\rm ing}/2$. Avec $\delta=\psi_f-\psi_s$, on a $n_f=n\cos\delta+t\sin\delta$ et $t_f=t\cos\delta-n\sin\delta$. Le terme de cisaillement transverse lié au milieu de l'arête est donc exactement

$$
\gamma_y^{f}=a\cos\delta+b\sin\delta.
$$

Sur un arc régulier, les facettes entrante et sortante ont des angles opposés. Leur écart sortant moins entrant vaut $2b\sin h$. Au raccord, employer les deux angles distincts, soit $a(\cos\delta_+-\cos\delta_-)+b(\sin\delta_+-\sin\delta_-)$. La différence porte sur la composante suivant G après déroulement, alors que la normale de cisaillement change de direction. Cette identité ne suppose aucune valeur exacte de contrainte. Les termes A et H du [tableau des bandes](STRIP_TRANSFER.csv) sont les interpolations MITC des deux termes de cette expression.

Pour la torsion, soit ℓ la longueur de corde. Les rotations des deux rives sont exprimées dans leurs bases analytiques respectives, à même ordonnée de largeur. La variation de la rotation autour de la corde vérifie

$$
p_{,x}=\cos h\,\frac{\theta_{t,1}-\theta_{t,0}}{\ell}
       +\frac{2\sin h}{\ell}\frac{\theta_{n,1}+\theta_{n,0}}{2}.
$$

Or $2\sin h/\ell$ vaut la courbure signée de l'arc. Dans $\chi_{xy}=q_{,y}-p_{,x}$, l'influence géométrique de la rotation normale peut donc persister quand l'angle diminue. Le premier groupe de courbure inclut $q_{,y}$ et le gradient tangentiel. Le second est le terme normal avec son signe négatif. Les colonnes twist du [bilan par région](REGION_TRANSFER.csv) donnent les deux carrés et leur terme croisé, pour cette seule composante de flexion.

## Torseurs et équilibre des rotations

Pour chacune des deux faces d'une coupe, sommer les actions au bord des éléments incidents du côté considéré. Avec origine c, $F=\sum g_u$, $M_{\rm bras}=\sum(x-c)\times g_u$ et $M_{\rm direct}=\sum g_\theta$. Exprimer chaque vecteur dans (t,G,n). Sur le tronçon amont, la cible est $(PG,(c(L)-c)\times PG)$, inversée côté aval. La somme des blocs est soumise à l'équilibre. Les contributions individuelles échangent des actions.

Sur une bande, les seuls couples autour de sa normale locale proviennent du perçage. La somme algébrique des deux bords vaut $k_d\int d\,dA$ par partition de l'unité. À une section intérieure, noter $D_f$ le couple de perçage suivant la normale de chaque facette incidente et $T_f$ le couple de flexion plus cisaillement suivant sa corde. Leur équilibre projeté sur la normale de section s'écrit $\sum_f(D_f\cos\delta_f-T_f\sin\delta_f)=0$ à l'incertitude d'équilibre près. Cette compensation est vérifiée séparément dans [EDGE_TRANSFER.csv](EDGE_TRANSFER.csv). Un couple de perçage peut intervenir dans cette équation tout en ne portant qu'une faible part de la torsion tangentielle totale.
