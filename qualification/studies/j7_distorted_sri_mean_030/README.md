# J7 distordu sous traction répartie · HEX8-SRI à divergence moyenne

**Objectif de 2 % exclu pour ce témoin.** La wheel 0.3.0 donne une flèche pondérée de **−0,0956563380614 m**. La référence continue garantit un module compris entre **488,946295052500 et 493,821700198168 m**. L’erreur relative appartient à **[99,980436228062 % ; 99,980629377360 %]**. Les quatre contrôles d’équilibre passent. La formulation reste expérimentale et ce dossier ne modifie aucune qualification.

[Contrat figé](witness.json) · [Modèle chargé](mesh.json) · [État à deux mots](state.json) · [Mesures et empreintes](evidence.json) · [Rejeu autonome](verify.py)

## Formulation effectivement exécutée

La [validation JSON](../../../src/solveur/io/schema_entities.py) utilise le [registre des éléments](../../../src/solveur/elements/registry.py). La commande de portée CLI commence par charger le même modèle. Les contrôles ci-dessous conservent les nœuds, connectivités, charges et appuis et changent uniquement le nom de famille.

| Type demandé | Lecture API | CLI `qualification-scope` |
|---|---|---|
| `HEX R8`, `HEXR8`, `HEX8R`, `HEX8-SRI`, `HEX8_SRI` | `InputValidationError`, type inconnu | sortie 2 |
| `HEX8` | [intégration complète à huit points](../../../src/solveur/elements/solid/hex8.py) | sortie 1, hors périmètre qualifié |
| `HEX8_EAS_EXPERIMENTAL` | [six amplitudes locales condensées](../../../src/solveur/elements/solid/hex8_eas_experimental.py) | sortie 1, hors périmètre qualifié |

Le [témoin distordu du produit](../../../research/j7_distorted_port/REGISTRE.md) est accessible par l’[API expérimentale](../../../src/qf_solver/experimental/j7_distorted.py) `qf_solver.experimental.j7_distorted.solve_distorted_j7(coordinates, cells, formulation="mean")`. Seul ce chemin a été résolu. Le JSON `HEX8` sert de support aux entrées. Le transmettre directement à la commande de résolution ordinaire sélectionnerait une autre rigidité.

L’[opérateur](../../../src/solveur/experimental/j7_distorted/operator.py) calcule la partie déviatorique sur huit points de Gauss, puis le terme volumique de rang un $K_v=(\kappa/V)hh^T$, où $h=\sum_g \det J_g\,B_{\mathrm{div},g}^T$. La capture au passage du solveur enregistre le bras `mean`, les huit triplets de Gauss et les empreintes des deux mots des blocs, de la rigidité assemblée et du système réduit. La variante centrale, l’élément EAS et les formulations à un point pour toute la rigidité sont hors de ce résultat.

## Transfert du certificat

Le domaine en mètres est $0\le x\le20$, $0\le y,w\le1$, $z=Hw+kx(y-1/2)$ avec $H=1/25$ et $k=3/10000$. Les 16 briques Q1 représentent la carte bilinéaire nominale. L’écart maximal des coordonnées stockées à la carte vaut moins de $3,5\times10^{-18}$ m. Le matériau est isotrope, $E=10^6$ Pa, $\nu=99/200$. Les 27 translations des neuf nœuds de la face $x=0$ sont fixées à zéro. Il reste 108 déplacements libres. Aucune charge de volume.

Sur $x=20$, $dS=H\,dy\,dw$ et $\rho=16|y-1/2||w-1/2|/H$. La traction vaut $-(1\,\mathrm N)\rho e_z$. La sortie est $D=\int \rho u_z\,dS$, négative pour cette charge. Sur chaque axe de la face, les trois intégrales des fonctions chapeau contre $4|t-1/2|$ valent chacune $1/3$. Le produit tensoriel donne exactement **1/9** pour chaque poids de charge et de lecture. Une moyenne surfacique uniforme donnerait d’autres poids.

| Nœuds de bout, base zéro | Indices $u_z$, base zéro | Poids unitaire | Effort unitaire |
|---|---|---:|---:|
| 4, 9, 14 | 14, 29, 44 | 1/9 | −1/9 N |
| 19, 24, 29 | 59, 74, 89 | 1/9 | −1/9 N |
| 34, 39, 44 | 104, 119, 134 | 1/9 | −1/9 N |

La résultante nominale est $(0,0,-1)$ N et le moment à l’origine $(-0,5\,;20\,;0)$ N·m. La somme des neuf valeurs binary64 correspond à $-1+2^{-54}$ N. Le rejeu utilise les valeurs stockées pour l’équilibre et les poids rationnels pour la flèche. Le contrôle à l’entrée du solveur compare nœuds, éléments, force et masque d’appuis au modèle relu. Le matériau de cette API spécialisée est fixé dans son code.

Le certificat externe `J7-DX-TRACTION-REPARTIE-FLECHE-V1` encadre le problème **continu**. Ses intégrales ont été rejouées et les 50 empreintes de son manifeste contrôlées. Le [contrat](witness.json) conserve les deux fractions et les empreintes de provenance. Seules les bornes continues sont transférées. La flèche et le verdict propres au champ enrichi à six profils ne sont pas utilisés. La projection des charges sur cette trace ne fournit aucune référence pour neuf charges ponctuelles dans le continuum.

## Contrôles sur la sortie relue

Le code produit provient de `144bd73fd0cb09740735e99466d0ac6e2e63b309`. Les 548 fichiers Python installés ont été comparés aux sources de ce commit. La wheel a été installée hors checkout. Son SHA-256 est `218ec44deb863463929640073ca6f0c23c540c327f13e845a763f9e5052715b4`.

Le préflight est allé jusqu’à l’entrée de la résolution. Un double à déplacement imposé a contrôlé la sauvegarde, la relecture dans un autre processus et le refus d’un mot bas effacé. Les limites par étape surveillée étaient 180 s, 1 024 Mio de RSS observée, six processus et un fil BLAS. L’unique résolution et la première relecture ont pris 4,21 s. Trois corrections ont ramené la norme interne de $2,9954\times10^{-7}$ à $6,2920\times10^{-24}$ N. Le lecteur public a reconstruit les observables à partir des deux mots sauvegardés.

| Contrôle J7 | Numérateur | Dénominateur | Ratio | Limite |
|---|---:|---:|---:|---:|
| Identité d’énergie | 1,1690e−25 J | 1 J | 1,1690e−25 | 1e−10 |
| Résidu libre | 4,8877e−24 N | 1 N | 4,8877e−24 | 1e−10 |
| Bilan de force | 8,0083e−25 N | 1 N | 8,0083e−25 | 1e−10 |
| Bilan de moment | 4,8126e−24 N·m | 6,666666666666666 N·m | 7,2189e−25 | 1e−10 |

Le travail $u^TF$ et $u^TKu$ valent chacun 0,0956563380614 J à la précision affichée. L’identité d’énergie compare leurs moitiés. Les réactions donnent $(0,0,1)$ N et $(0,5\,;-20\,;0)$ N·m à l’origine, aux arrondis près. Les 27 composantes dans [l’état](state.json) suivent l’ordre des nœuds 0, 5, …, 40 et des axes x, y, z.

Le déterminant nominal vaut 1/160 m³. Les axes x et y sont affines et la dérivée d’épaisseur est bilinéaire. Ses quatre valeurs aux coins encadrent donc le déterminant partout dans chaque cellule. Elles sont toutes positives. Le rang des 16 blocs libres et celui de leurs facteurs de déformation sont chacun de 18 sur 24, au seuil SVD $\max(m,n)\epsilon_{64}\sigma_{\max}$. Les six mouvements rigides ont une action relative maximale de 6,95e−17 ou moins. Sur leur complément, la rigidité minimale est de 0,71125 N/m. La matrice réduite a le rang 108 et une valeur propre minimale de 0,55589 N/m. Aucun mode parasite n’est détecté sur ce maillage. Le rang ne contrôle pas l’excès de raideur.

À déplacement relu fixé, la réintégration à 70 chiffres donne 0,09562967534 J sur le canal $xz$, soit 99,9721 % de $u^TKu$. La part fluctuante $\sum_e\int_e\mu(\gamma_{xz}-\bar\gamma_{xz,e})^2$ vaut 0,09413467534 J, soit 98,4092 % du total. La moyenne est pondérée par le volume dans chaque brique. Cette concentration est compatible avec un verrouillage en cisaillement. Ce seul calcul ne permet pas d’attribuer toute la fluctuation à un cisaillement parasite.

## Décision de précision et contre-épreuve

Avec $d=-D$ et $s\in[L,U]$ le module continu, on teste $|d-s|/s\le 1/50$, égalité admise. Une garantie sur tout l’intervalle exige $0,98U\le d\le1,02L$, soit environ [483,945266 ; 498,725221] m. Même la condition nécessaire $d\ge0,98L$ échoue. La distance à l’intervalle continu dépasse 488,850638714438 m. Le calcul du verdict emploie les fractions exactes des deux mots et des deux bornes.

Une contre-épreuve cinématique permet de vérifier l’exclusion avec les seules données publiques. Pour une courbure de 1 m⁻¹, le champ $v=(x(z-H/2),0,-x^2/2)$ en unités SI s’annule à l’encastrement. Sa seule déformation non nulle est $\varepsilon_{xx}=z-H/2$. Avec la loi complète et $b=20$ m,

$$
\ell(v)=200\ \mathrm J,\qquad
a(v,v)=\frac{E(1-\nu)}{(1+\nu)(1-2\nu)}
H\left(\frac{bH^2}{12}+\frac{k^2b^3}{36}\right)=\frac{250480}{69}\ \mathrm J .
$$

Le maximum de $2t\ell(v)-t^2a(v,v)$ vaut $34500/3131$ J. Sous 1 N, cela impose $s\ge11,01884$ m et suffit à établir une erreur supérieure à 99,13 %. L’intervalle plus précis du début de cette fiche utilise le certificat externe.

## Rejeu sans résolution

Depuis la racine du dépôt, avec Python 3.10 ou plus récent et sa bibliothèque standard uniquement.

~~~console
python -I -B qualification/studies/j7_distorted_sri_mean_030/verify.py
~~~

Le script lit les 135 déplacements et 27 réactions en paires de mots binary64 hexadécimaux. Il contrôle les empreintes des entrées, réintègre l’action sur les coordonnées stockées à 70 chiffres décimaux et recalcule la flèche et le verdict. Les derniers chiffres des résidus peuvent changer avec l’arithmétique. Il vérifie aussi les deux frontières de chaque plage de décision et contrôle les valeurs de stabilité et de routage enregistrées. Il ne relance ni la wheel ni le calcul des bornes continues. Les fichiers d’exécution complets sont conservés séparément et identifiés par leurs empreintes.
