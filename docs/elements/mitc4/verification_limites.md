---
doc_id: DOC-ELEM-MITC4-05
revision: 0.2
status: draft technique
applicable_version: 0.2.0
reviewer: ""
approver: ""
---

# MITC4 - Verification, locking et limites

## Pyramide de verification

- partition de l'unite, Jacobien et invariance au mouvement rigide;
- patch membrane, flexion et cisaillement;
- comparaison MITC contre Q4 a cisaillement complet;
- etude d'epaisseur pour detecter le shear locking;
- benchmarks Cook, Scordelis-Lo et cylindre pince;
- controle des signes aux faces superieure et inferieure;
- invariance sous rotation globale et coherence des reperes voisins.

## Indicateur de locking

Une plaque de plus en plus mince doit tendre vers la theorie de
Kirchhoff-Love sans que sa fleche numerique s'effondre artificiellement. La
campagne compare le rapport

$$
R(h/t)=\frac{w_{FE}}{w_{ref}}
$$

pour MITC4 et pour l'element temoin a cisaillement complet. Une amelioration
sur un seul rapport $h/t$ ne suffit pas; la tendance complete est publiee.

La campagne controlee `VNV-MITC4-SHEAR-LOCKING-001` croise cinq maillages,
quatre rapports $t/L$ et quatre niveaux de distorsion. La reference est la
fleche de Timoshenko

$$
w_{ref}=\frac{PL^3}{3EI}+\frac{PL}{\kappa GA},
\qquad I=\frac{bt^3}{12},\quad A=bt.
$$

Le premier terme mesure la flexion et le second la deformation de
cisaillement physique. Sur la matrice complete de 160 calculs, l'erreur MITC4
maximale du maillage fin est de 2,08 %, le ratio limite mince vaut 0,979 et le
Q4 temoin tombe a environ $3,2\,10^{-5}$. Cette comparaison distingue une vraie
deformation de cisaillement d'un verrouillage numerique.

## Benchmarks mailles

- [Membrane de Cook](../../demonstrations/benchmarks/cook.md): distorsion et membrane;
- [Scordelis-Lo](../../demonstrations/benchmarks/scordelis.md): coque courbe sous charge repartie;
- [Cylindre pince](../../demonstrations/benchmarks/pinched.md): flexion severe et action membrane.

## Domaine de maturité

Dans la campagne V&V historique décrite ici, le MITC4 statique était
`candidate`. Le modal et Newmark étaient `development` dans l’attente
d’une corrélation Abaqus et d’une revue Owner. La campagne portait sur
des facettes planes en petits déplacements. Grandes rotations, contact,
flambement non linéaire, composites multicouches et offset de coque
restaient hors de sa qualification.

Sur la branche 0.3.0, le témoin statique lot 07 est `QUALIFIED_BOUNDED`
pour le seul JSON gelé de la plaque plane isotrope de 20 mm, au maillage
40×32, avec la charge sinusoïdale et les appuis prescrits, en
`linear_static/direct` avec SciPy. Les portées et réserves du lot figurent
dans l’[index des capacités](../../capabilities/index.md#capability-matrix).

Le perimetre complet et les criteres sont decrits dans le
[plan de validation MITC4](../../verification/mitc4_validation.md).

Tests: `tests/verification/test_mitc4_verification.py`,
`tests/verification/test_meshed_benchmarks.py`. References:
[REF-MITC4-DVORKIN](../../reference/references.md#ref-mitc4-dvorkin),
[REF-MITC-BATHE](../../reference/references.md#ref-mitc-bathe).


## Facettes gauchies

Le MITC4 historique projette les quatre nœuds sur un plan local. Une facette
gauchie peut produire une énergie sous mouvement rigide et un défaut de
transport des moments. La candidate 0.3.1 émet un avertissement lorsque
l'écart au plan dépasse l'arrondi géométrique. Les résultats gauchis
demeurent expérimentaux et nécessitent une vérification indépendante des
mouvements rigides et des moments. La [PR 200](https://github.com/emptiesvoid-cloud/QF_solver/pull/200)
contient des études de transport distinctes, sans activation dans cette
candidate.
