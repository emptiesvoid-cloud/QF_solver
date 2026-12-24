# L02-B4b · Transport cinématique MITC4 sur quadrilatère gauchi

**Décision BLOCKED.** Le transport restaure les invariances sur les quatorze géométries locales. Les quatre non-régressions exécutées réussissent. La phase B requiert aussi deux appels incompatibles avec l’interdiction de densification en l’état. Le verrou B reste fermé. Aucun résultat de la poutre pré-vrillée n’a été produit par la nouvelle wheel.

[Critères gelés](PROTOCOL.md) · [Dérivation](DERIVATION.md) · [Routes](IMPLEMENTATION.md) · [Méthodes](METHODS.md) · [Preuves](EVIDENCE.md) · [Limites](LIMITATIONS.md)

## Décisions

| Domaine | Verdict | Portée |
|---|---|---|
| Correction algébrique | PASS | Congruence et colonnes relues indépendamment |
| Mouvements rigides physiques | PASS | 14 géométries, 3 origines, axes et rotations combinées |
| Travail virtuel | PASS | Variations croisées et actions arbitraires |
| Forces et moments élémentaires | PASS | Sondes déformantes et transfert du torseur. Réserve numérique ci-dessous |
| Stabilité élémentaire | PASS | Rang, noyau et inertie sur les seuls témoins |
| Limite coplanaire | PASS | Aucun seuil géométrique ajouté |
| Récupération native | PARTIAL | Centres, faces et convention B2a contrôlés. Q12 distribué natif non vérifié |
| Non-régression globale | NOT_EXECUTED | Matrice complète non exécutée, 4 PASS sur 6 requis |
| B4b FY — API | NOT_EXECUTED | Gate B incomplet |
| B4b FZ — API | NOT_EXECUTED | Gate B incomplet |
| Bilans B4b | NOT_EXECUTED | Aucune solution nouvelle sur M2 |
| Précision B4b à 1 % | NOT_EXECUTED | Aucun écart après transport disponible |
| Généralisation aux coques gauchies | NOT_DEMONSTRATED | Aucun argument de convergence |
| Qualification produit | UNCHANGED | Aucune adoption ou promotion |

## A · Ce que le transport rétablit

Le contrôle A1 sur la wheel B2a reproduit à l’octet les 12 rigidités et les 48 blocs transformés des témoins B4a. Sur le premier élément M1, la matrice native a bien le rang 18. Sa restriction aux trois rotations rigides physiques a deux directions d’action significatives. Le maximum centré est de 5,79344 × 10⁻³. Une sonde déformante donne un moment de 0,0323293 PL. Le témoin plan distordu donne 4,33 × 10⁻¹⁷ en action et 1,06 × 10⁻¹⁴ PL en moment.

| Rotation M1 au barycentre | Action B2a | Action B4b | Énergie B2a (J) | Énergie B4b (J) |
|---|---:|---:|---:|---:|
| RX | 5,2423 × 10⁻³ | 2,34 × 10⁻¹⁷ | 79,4044 | −1,19 × 10⁻¹² |
| RY | 5,7934 × 10⁻³ | 2,17 × 10⁻¹⁷ | 86,2451 | −6,96 × 10⁻¹³ |
| RZ | 2,4569 × 10⁻⁴ | 2,89 × 10⁻¹⁷ | 0,195174 | 1,65 × 10⁻¹¹ |

Les petites valeurs signées figurent telles quelles dans [ELEMENTARY_TESTS.csv](ELEMENTARY_TESTS.csv). Les trois rotations cartésiennes ont des composantes dans le plan des deux directions perdues. La rotation autour de la normale constitue le contrôle négatif.

![Actions sur M1](figures/02-rigid.png)
![Énergies parasites sur M1](figures/03-energy.png)

Les quatorze rigidités transportées conservent six modes nuls et dix-huit modes positifs au seuil spectral de 10⁻¹⁰. Aucun mode négatif significatif. L’action maximale du total est de 1,30 × 10⁻¹⁶, celle des blocs de 1,60 × 10⁻¹⁶ et celle des rotations combinées de 1,21 × 10⁻¹⁶. La distance maximale au noyau vaut 2,48 × 10⁻¹¹. Le changement d’origine induit un écart d’action homogénéisé de 8,37 × 10⁻¹⁶ au plus. Les conditionnements positifs mis à l’échelle passent de l’intervalle [516 822, 857 773] à [516 860, 857 773] en valeurs arrondies. La symétrie relative du total reste sous 8,19 × 10⁻¹⁷.

Le plus grand écart à la congruence de référence et aux matrices B4a disponibles est de 7,15 × 10⁻¹⁶. Pour les sondes déformantes, tous blocs compris, les maxima sont de 1,13 × 10⁻¹⁶ en travail, 1,44 × 10⁻¹⁶ sur le transfert dual, 3,86 × 10⁻¹⁴ en force / P et 1,35 × 10⁻¹⁴ en moment / PL. Pour les efforts arbitraires non équilibrés, l’écart de force est nul et celui de moment vaut au plus 2,05 × 10⁻¹⁶ PL. La seconde implémentation scalaire retrouve les identités avec un écart maximal de 3,34 × 10⁻¹⁵.

**Réserve maintenue.** B4a recensait quatre dépassements de 10⁻⁸ en résultante brute F/P sur 252 mouvements physiques unitaires. Les [quatre lignes originales](roundoff-B4a.json) restent séparées. La [nouvelle lecture](roundoff.json) en donne quatre sur 294, avec un maximum de 1,1315 × 10⁻⁸. Les modes concernés changent en partie avec l’arrondi de la projection. Une réévaluation rationnelle à partir des facteurs de Gauss donne au plus 1,27 × 10⁻²⁵ pour ces quatre sommes. Les valeurs brutes ne sont ni remplacées ni ramenées à zéro. Le critère prospectif sur ces mouvements est le rapport d’action. Le contrôle F/P à 10⁻⁸ des sondes déformantes reste intégralement appliqué.

## A · Décomposition et récupération

Les rangs membrane, flexion, cisaillement et perçage sur M1 sont respectivement 5, 5, 4 et 4 avant et après. Sur M1, à DDL fixés, la variation spectrale relative atteint 1,6483 % en membrane et 1,3657 % en perçage. Sur les quatorze témoins, le changement de flexion est nul et celui de cisaillement reste inférieur à 2,34 × 10⁻¹⁷. La fermeture maximale des quatre énergies sur sondes est de 4,45 × 10⁻¹⁶ en relatif. La première sonde M1 passe de 35,1751 à 35,2639 µJ. Ces comparaisons portent sur le même déplacement prescrit.

Les deux plans XY, régulier et distordu, conservent les cinq matrices à l’octet. Sur le plan incliné reconstruit par B4a, la géométrie arrondie laisse un écart de 1,89 × 10⁻¹⁸ sur la rigidité totale. La série du [retour au plan](invariance.json) décroît de 1,6483 × 10⁻² à 1,89 × 10⁻¹⁸. L’écart de covariance maximal est de 2,23 × 10⁻¹⁵. Le miroir de M1 satisfait les mêmes critères. Les DDL déclarés par l’audit, les déformations, contraintes de face et résultantes suivent le même transport. Leur écart maximal selon les échelles gelées vaut 2,69 × 10⁻¹⁶.

## B · Comparaison aux archives

| Cellule | API B4b | Politique | Résidu libre | Force | Moment | Énergie |
|---|---|---|---:|---:|---:|---:|
| NR1 et NR2 | Non exécutée | — | — | — | — | — |
| NR3 · 2 mm | Retournée | PASS | 1,20 × 10⁻⁹ | 1,76 × 10⁻¹⁰ | 9,12 × 10⁻¹¹ | 5,81 × 10⁻¹² |
| NR4 · 200 mm | Retournée | WARNING | 7,18 × 10⁻¹³ | 2,57 × 10⁻¹⁵ | 1,37 × 10⁻¹⁵ | 3,91 × 10⁻¹⁵ |
| NR5 · E1 | Retournée | WARNING | 2,71 × 10⁻¹⁰ | 4,16 × 10⁻¹⁴ | 6,69 × 10⁻¹⁴ | 6,31 × 10⁻¹³ |
| NR6 · Toit | Retournée | WARNING | 2,99 × 10⁻⁹ | 1,03 × 10⁻¹¹ | 3,43 × 10⁻¹² | 1,03 × 10⁻¹¹ |

| Erreur en % | Centre | Flèche L² | Travail | Moments L² | Cisaillement L² |
|---|---:|---:|---:|---:|---:|
| Limite | 1 | 1 | 2 | 5 | 10 |
| NR3 | 0,055054 | 0,191430 | 0,186627 | 2,116073 | 2,627386 |
| NR4 | 0,028652 | 0,165831 | 0,160260 | 2,116049 | 2,627372 |
| NR5 | 0,144449 | 0,221986 | 0,215223 | 2,344926 | 4,172471 |

Sur NR6, les nœuds 820 et 860 donnent −302,608736 mm chacun. Les deux valeurs sont hors de la bande signée [−302,04, −302,00] mm. Leur distance relative de 0,188311 % satisfait le seuil B2b de 1 %. L’énergie de perçage représente 22,3094 J sur 4 840,2484 J, soit 0,460914 %. La lecture B2a retrouve 82 nœuds définis et 1 599 nœuds non coplanaires sans moyenne. Sur les trois plaques, les 1 353 nœuds par plaque sont définis.

Les quatre CSR globales et réduites, les charges, déplacements, réactions, actions internes, résidus, énergies et champs élémentaires centraux et de face comparés sont identiques à l’octet aux données historiques. La [matrice de comparaison](REGRESSION_MATRIX.json) donne les écarts bruts et relatifs, le temps et la mémoire. Les quatre modèles ont un bras calculé nul sur leurs 5 440 facettes, y compris les bandes extrudées du toit. Ils contrôlent donc le cas limite. Ils n’évaluent pas l’effet d’un bras non nul dans une résolution.

Les données nodales E1 de Q2 proviennent de la wheel B1. La moyenne brute de composantes locales et la moyenne dans un repère tangent commun B2a sont des grandeurs différentes. Sur E1, la différence brute maximale vaut 8,2302 × 10⁻⁸ m⁻¹ pour les courbures et 2,7762 × 10⁻¹¹ pour les déformations de cisaillement, soit 10,9721 % et 8,0628 % des échelles historiques. Ces deux comparaisons brutes dépassent 10⁻⁸ et sont conservées sous nodal_diff. Conformément au gel, la vérification à définition commune est la reconstruction indépendante des tenseurs et vecteurs B2a. Elle donne un écart relatif maximal de 4,51 × 10⁻¹⁶. Les intégrales Q12 sont reconstruites hors produit.

![Comparaison aux seuils](figures/04-regression.png)
![Déformée et réactions du toit](figures/07-roof.png)

## B · Pourquoi deux lignes restent ouvertes

NR1 et NR2 comportent 150 DDL dont 72 libres. La validation de rang, le diagnostic SPD du solveur et les audits globaux et réduits utilisent des conversions denses natives obligatoires à ces tailles. Le [contrat B1](../l02_b1/contract.json) les identifie explicitement. Les reproduire demanderait une autorisation limitée à ces diagnostics. Modifier les tailles, les options ou les gardes invaliderait l’essai. Les deux appels n’ont pas été consommés.

Une lecture complémentaire des anciens états et un champ affine imposé localement sur les 32 faces des deux modèles confirment l’identité binaire des rigidités planes et un écart de déformation normalisé maximal de 1,59 × 10⁻¹⁵. Ces contrôles ne tiennent pas lieu d’appels publics.

## C · Aucune mesure après transport sur la poutre

La table 10 reproduite au contrat B4 impose le déplacement positif selon la charge au milieu du bord libre, nœud 242. Les bandes S3–S4 converties des pouces en µm sont [44,624244, 44,688252] pour FY et [137,837164, 137,852658] pour FZ. Les anciens diagnostics joints aux refus M2 donnent respectivement 46,306046 et 144,511392 µm. Les défauts historiques sont de 0,2204468965 PL et 0,5252991096 PL. Les quatre refus B4, y compris M1, restent des refus. Aucune réaction historique n’a été modifiée. Les déplacements de ces refus n’ont pas été introduits dans la rigidité candidate.

![Défauts des refus B4, données après transport absentes](figures/05-moments.png)
![Déplacements diagnostiques et intervalles historiques](figures/06-tips.png)

Le [verrou B](gateB.json) exige six succès relus. L’effet sur la précision, les réactions et le couplage global de la poutre reste donc inconnu. Le prochain pas minimal consiste à statuer sur les seuls diagnostics internes des patchs puis, si cela est autorisé, à consommer ces deux appels une fois sur la wheel gelée. Seule leur réussite ouvrirait les deux cellules M2 du mandat en cours. Aucun jalon supplémentaire ni aucune fusion ne sont proposés à ce stade.
