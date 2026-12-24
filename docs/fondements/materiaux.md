---
doc_id: DOC-FEM-003
revision: 0.1
status: draft technique
applicable_version: 0.2.0
reviewer: ""
approver: ""
---

# Materiaux

## Elasticite isotrope 3D

Avec $E$ et $\nu$:

$$
\lambda=\frac{E\nu}{(1+\nu)(1-2\nu)},\qquad
\mu=\frac{E}{2(1+\nu)}.
$$

La matrice $\mathbf D$ associe les trois composantes normales par $\lambda$ et
place $\mu$ sur les cisaillements d'ingenieur. Les controles imposent $E>0$ et
$-1<\nu<0.5$. Une densite strictement positive est necessaire en modal,
Newmark et harmonique.

## Coque isotrope

La loi en contraintes planes utilise:

$$
\mathbf D_p=\frac{E}{1-\nu^2}
\begin{bmatrix}1&\nu&0\\\nu&1&0\\0&0&(1-\nu)/2\end{bmatrix}.
$$

Les rigidites de membrane et de flexion sont respectivement proportionnelles
a $t$ et $t^3/12$. Le cisaillement transverse inclut le facteur de correction
de la formulation MITC4.

## Elasticite orthotrope 3D

La loi `orthotropic_3d` utilise neuf constantes independantes
`E1/E2/E3`, `nu12/nu13/nu23` et `G12/G13/G23`. La reciprocite construit une
souplesse symetrique dans les axes materiau; sa positivite est controlee avant
calcul. Les tenseurs de deformation et de contrainte sont tournes explicitement
entre le repere global et le repere materiau, avec cisaillements d'ingenieur
pour les deformations. La formulation, le JSON et les preuves TET4/TET10 sont
donnes dans la [page des solides orthotropes](../composites/solides_orthotropes.md).

## Plasticite J2

La loi experimentale utilise un retour radial de von Mises et un ecrouissage
isotrope. L'etat contient la deformation plastique et la variable cumulee.
La tangente algorithmique depend de la direction d'ecoulement. La campagne
`VNV-J2-MATERIAL-CYCLIC-001` la verifie par differences finies, controle les
invariants de plasticite et compare la traction monotone a la theorie
bilineaire ainsi qu'a quatre points exacts publies par Abaqus. Ce paragraphe
decrit une preuve materiau historique, pas l'ensemble des decisions ulterieures
sur les cas structurels J2. La loi reste une plasticite a petites deformations
avec ecrouissage isotrope lineaire; les preuves et restrictions propres a
chaque route restent distinctes. Les limites et etats exportes courants sont
precises dans les [conventions de resultats](../conventions_resultats.md).
Les certificats ponctuels ne valent pas qualification globale de la plasticite
aux grandes deformations.

## Lamelle orthotrope composite

Le socle experimental `OrthotropicLamina` implemente la loi reduite en
contraintes planes et sa rotation entre axes elementaires et materiau. Les
conventions, equations et demonstrations `0/90/+/-45 deg` sont detaillees dans
[la page composite](../composites/lamelle_orthotrope.md). Des routes MITC4
stratifiees selectionnees et leurs resultantes sont disponibles dans des
perimetres bornes; les indicateurs de rupture restent experimentaux et ne
constituent pas une qualification generale des stratifies.


## Élasticité non linéaire isotrope 3D

La loi `nonlinear_isotropic_3d` est une élasticité à petites déformations,
avec un terme cubique de coefficient `h`. Le vecteur de déformation utilise
les cisaillements d'ingénieur dans l'ordre `xx, yy, zz, xy, yz, xz`.
Les contraintes sont les composantes tensorielles correspondantes.
Avec `W=diag(1,1,1,1/2,1/2,1/2)` et `q=e^T W e`, on obtient

$$
\psi=\tfrac12 e^T C e+\tfrac h4 q^2,\qquad
\sigma=C e+hq W e,
\qquad D=C+h\left(qW+2(W e)(W e)^T\right).
$$

Ainsi `q=||\varepsilon||_F^2`. La contrainte et la tangente sont conjuguées
au travail des déformations d'ingénieur. Le terme non linéaire change pour
les états comportant du cisaillement. Le cas `h=0` retrouve la loi linéaire.
Cette modification ne concerne pas la loi de plasticité J2.
