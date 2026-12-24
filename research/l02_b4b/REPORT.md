# L02-B4b · Transport cinématique MITC4 sur quadrilatère gauchi

**KEEP_EXPERIMENTAL_CANDIDATE · Ne pas intégrer en l’état.** Les six non-régressions sont satisfaites et les deux états M2 sont retournés par l’API avec politique WARNING. Les défauts de moment tombent sous 4 × 10⁻¹⁰ PL. Les déplacements dépassent très largement les bandes de référence. **FY et FZ échouent à 1 %**, avec respectivement 105,183 % et 126,612 % d’erreur. Le perçage représente plus de la moitié de l’énergie des deux états. Le transport seul ne démontre donc pas une formulation précise sur cette poutre.

Le [verdict initial BLOCKED](blocked/REPORT.md) à [4d5a800d2](https://github.com/emptiesvoid-cloud/QF_solver/tree/4d5a800d2c6d62bf853e37b5c271667f94ada175/research/l02_b4b) est conservé. La [décision Owner du 15 décembre 2026](OWNER-2026-12-15.md) a permis les seuls diagnostics denses des patchs B1. Reprise dans la même PR et le même environnement, avec la wheel du commit `a334b8223` vérifiée avant tout appel. Aucun changement de formulation, de seuil ou de politique pendant la reprise.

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
| NR1 | PASS | Patch régulier, 25 nœuds définis |
| NR2 | PASS | Patch distordu, 25 nœuds définis par B2a |
| Non-régressions globales | PASS | Six doubles lectures concordantes |
| B4b FY — API | PASS | État retourné, politique WARNING |
| B4b FZ — API | PASS | État retourné, politique WARNING |
| B4b FY — Moment | PASS | 1,705 × 10⁻¹⁰ PL au critère de campagne, audit WARNING |
| B4b FZ — Moment | PASS | 3,976 × 10⁻¹⁰ PL au critère de campagne, audit WARNING |
| B4b FY — Précision | FAIL | 91,659146 µm, erreur 105,183 % |
| B4b FZ — Précision | FAIL | 312,381411 µm, erreur 126,612 % |
| Généralisation aux coques gauchies | NOT_DEMONSTRATED | Aucun argument de convergence |
| Qualification produit | UNCHANGED | Aucune adoption ou promotion |

## A · Ce que le transport rétablit

![Projection et bras nodaux](figures/01-projection.png)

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
| NR1 · Régulier | Retournée | WARNING | 8,02 × 10⁻¹⁵ | 6,15 × 10⁻¹⁶ | 2,04 × 10⁻¹⁶ | 1,75 × 10⁻¹⁶ |
| NR2 · Distordu | Retournée | WARNING | 3,02 × 10⁻¹⁵ | 3,15 × 10⁻¹⁶ | 2,42 × 10⁻¹⁶ | 0 |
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

Sur les six modèles, les matrices CSR globales et réduites, les charges, déplacements, réactions, actions internes, résidus, énergies et champs élémentaires centraux et de face comparés sont identiques à l’octet aux données historiques. La [matrice de comparaison](REGRESSION_MATRIX.json) donne les écarts bruts et relatifs, le temps et la mémoire. La carte produit vaut exactement A sur les 5 472 facettes, y compris les bandes extrudées du toit. La reconstruction géométrique par aller-retour peut laisser jusqu’à 3,55 × 10⁻¹⁵ m d’arrondi. Les six comparaisons contrôlent la limite plane. Seule la phase C sollicite un bras effectif non nul dans une résolution.

Les données nodales E1 de Q2 proviennent de la wheel B1. La moyenne brute de composantes locales et la moyenne dans un repère tangent commun B2a sont des grandeurs différentes. Sur E1, la différence brute maximale vaut 8,2302 × 10⁻⁸ m⁻¹ pour les courbures et 2,7762 × 10⁻¹¹ pour les déformations de cisaillement, soit 10,9721 % et 8,0628 % des échelles historiques. Ces deux comparaisons brutes dépassent 10⁻⁸ et sont conservées sous nodal_diff. Conformément au gel, la vérification à définition commune est la reconstruction indépendante des tenseurs et vecteurs B2a. Elle donne un écart relatif maximal de 4,51 × 10⁻¹⁶. Les intégrales Q12 sont reconstruites hors produit.

![Comparaison aux seuils](figures/04-regression.png)
![Déformée et réactions du toit](figures/07-roof.png)

### Reprise des patchs et ouverture de B

Les six premières cellules du [tableau des résultats](GLOBAL_RESULTS.csv) ont chacune une décision de non-régression favorable. Les quatre dossiers NR3 à NR6 sont inchangés. NR1 et NR2 ont été exécutés ensuite, une seule fois chacun.

| Patch | Erreur déplacement | Erreur N | Erreur énergie | U (J) | Rang libre | λ min natif |
|---|---:|---:|---:|---:|---:|---:|
| NR1 | 4,01 × 10⁻¹⁵ | 3,06 × 10⁻¹⁵ | 1,05 × 10⁻¹⁵ | 0,000620 | 72/72 | 402,3283 |
| NR2 | 2,87 × 10⁻¹⁵ | 2,29 × 10⁻¹⁵ | 1,22 × 10⁻¹⁵ | 0,000620 | 72/72 | 399,2981 |

Le seuil des trois erreurs vaut 10⁻⁸. Les deux travaux finaux valent 0,001240 J. Les matrices libres satisfont la factorisation de Cholesky et n’ont aucun mode nul au seuil natif. Le rang global vaut 144/150 dans les deux cas. Les valeurs propres ci-dessus documentent le diagnostic natif en DDL mixtes. La classification élémentaire de A utilise les DDL homogénéisés.

Les 17 familles comparables par patch sont identiques à l’octet, y compris les déformations centrales, les résultantes et les contraintes de face. La déformation membranaire nodale de NR2 diffère de l’ancien export de 2,19500245 × 10⁻⁷ en norme infinie, soit **21,2141 %** de son échelle. La moyenne directe des composantes locales reproduit l’ancien export avec un écart nul. La moyenne transformée B2a donne le champ affine attendu à 3,60 × 10⁻¹⁵ près en relatif. La seconde lecture retrouve cette moyenne à 4,24 × 10⁻¹⁶ près. Sur NR1, l’écart brut entre conventions est nul. Comme sur E1, la distinction des définitions précède les appels. Les écarts bruts restent publiés.

Le [relevé complet](DENSE_CALLS.csv) compte, **par patch**, deux conversions 72 × 72 pour le rang mécanique, une 72 × 72 pour la preuve SPD du sélecteur, puis deux conversions pour le spectre et une pour le rang de chacune des matrices 150 × 150 et 72 × 72. Soit neuf retours natifs par patch. Le banc n’en ajoute aucun. Le [verrou B](gateB.json) a été enregistré à six appels, avant FY, dans `047887af5`. Les anciens résultats du contrôle affine sans appel restent dans package-supplement.

## C · Poutre pré-vrillée M2

Deux appels séquentiels, sous FY puis FZ, sur les mêmes 192 facettes MITC4, 245 nœuds et 1 440 DDL libres. La traction de bord agit sur quatre arêtes, avec cinq forces nodales cohérentes. Le point de lecture est le nœud 242, au milieu du bord libre, composante positive selon la charge. L’API renvoie deux états, chacun avec cinq avertissements d’audit, politique WARNING et aucun blocage. Aucun retour de conversion dense globale ou réduite n’a été observé. La vérification de rang et le test SPD dense sont hors de la plage de taille native.

| Charge | Diagnostic B4 refusé (µm) | Bande S3–S4 (µm) | B4b (µm) | Variation (µm) | Erreur à la bande |
|---|---:|---:|---:|---:|---:|
| FY | 46,306046 | 44,624244 à 44,688252 | 91,659146 | +45,353100 | **105,183253 %** |
| FZ | 144,511392 | 137,837164 à 137,852658 | 312,381411 | +167,870019 | **126,612402 %** |

L’erreur est la distance à la bande divisée par son milieu, avec conversion des pouces en mètres. Par rapport aux déplacements joints aux exceptions, les variations sont +97,9421 % et +116,1639 %. Les quatre refus historiques B4, y compris M1, restent des refus. Aucune réaction n’a été retouchée. Aucun déplacement rejeté n’a été appliqué à la rigidité candidate. L’échec de précision FY est distinct de la condition d’arrêt en B. Les deux lecteurs ont constaté cet échec avant le dernier appel FZ.

![Déplacements signés et bandes de référence](figures/06-tips.png)

### Bilans et politique

| Charge | Résidu libre B4b | Force / P | Ancien moment / PL | Moment B4b / PL | Écart travail–2U | Écart de partition |
|---|---:|---:|---:|---:|---:|---:|
| FY | 1,351 × 10⁻⁹ | 6,705 × 10⁻¹⁰ | 0,2204468965 | 1,705 × 10⁻¹⁰ | 1,968 × 10⁻¹⁰ | 6,996 × 10⁻¹¹ |
| FZ | 3,736 × 10⁻⁹ | 1,508 × 10⁻⁹ | 0,5252991096 | 3,976 × 10⁻¹⁰ | 1,965 × 10⁻¹⁰ | 2,676 × 10⁻¹¹ |

Toutes les valeurs B4b sont inférieures à la limite scientifique 10⁻⁸. Les diagnostics internes conservent leurs propres normalisations et statuts. Le résidu libre relatif natif atteint 3,359 × 10⁻⁹ et 8,184 × 10⁻⁹. Le moment natif est **WARNING** entre 10⁻¹⁰ et 10⁻⁸. Les quatre autres avertissements concernent la force et trois contrôles de fermeture des contraintes. Les statuts et limites exacts figurent dans [readback.json](readback.json). La différence entre réaction et résidu sur les appuis est nulle. Le changement d’origine du torseur est vérifié sur trois origines à 4,07 × 10⁻¹⁶ PL près.

![Moment extérieur avant et après transport](figures/05-moments.png)

### Énergie et bras de levier

| État | Membrane (µJ) | Flexion (µJ) | Cisaillement (µJ) | Perçage (µJ) | U (µJ) | Part du perçage |
|---|---:|---:|---:|---:|---:|---:|
| FY | 24,8645 | 73,9443 | 0,5095 | 104,5040 | 203,8222 | 51,2721 % |
| FZ | 6,0360 | 311,7570 | 8,8803 | 368,0983 | 694,7716 | 52,9812 % |

Les travaux finaux sont 407,6445 et 1 389,5433 µJ. Les 768 bras élément-nœud de chaque état mesurent entre 57,0602 et 57,1341 µm. Les corrections de translation atteignent 42,007 et 67,782 nm. Le changement du bloc translation–rotation, rapporté à la norme spectrale de la rigidité élémentaire homogénéisée, atteint 0,8179 %. La somme des couples d × f a une norme de 0,0511334 PL sous FY et 0,0291077 PL sous FZ. Elle compense le défaut obtenu en appliquant les actions projetées aux points physiques avec la seule rotation des axes. La fermeture de cette identité est meilleure que 2,77 × 10⁻¹⁶ PL sur ces **nouveaux** états. Ces valeurs ne sont pas les anciens défauts B4.

À chaque nouveau déplacement fixé, l’emploi de A seul donnerait 273,4909 et 908,7705 µJ de membrane. Avec T, cette contribution baisse de 90,9085 % et 99,3358 %. La flexion et le cisaillement sont identiques à l’octet sur les 192 facettes. Le perçage varie directement de −0,01631 et −0,05183 µJ seulement. Ce calcul à champ fixé ne représente aucune seconde solution. Sous FZ, le premier quart de la portée concentre 62,68 % du perçage, contre 12,41 % sous FY. La part importante de stabilisation motive un examen de la cinématique déformante. Elle ne démontre pas à elle seule une cause unique ni la pertinence de modifier le coefficient.

![Parts énergétiques et cumul spatial du perçage](figures/09-energy.png)

### Déformée, réactions et conditionnement

Au nœud 242, les paires (UY, UZ) en µm sont (91,6591, −112,1930) et (−112,1961, 312,3814). Le déplacement maximal en norme se situe au nœud 244, à 145,106 et 332,471 µm. Les deux travaux croisés sur les tractions de bord satisfont la réciprocité à 2,58 × 10⁻¹⁰ près après normalisation. Au pied, les efforts X s’opposent sous FY, avec des pics de 33,35 N. Sous FZ, la force Z au nœud central est −35,16 N et les deux nœuds extérieurs portent chacun +25,97 N. Les cinq appuis fournissent ensemble −4,4482216 N selon la charge. Leur moment autour de l’origine vaut −1,35581795 N·m en Z sous FY et +1,35581795 N·m en Y sous FZ. Voir [ligne moyenne](CENTERLINE.csv) et [réactions et couples](REACTIONS.csv).

Les deux rigidités globales creuses sont identiques entre FY et FZ. Après homogénéisation par L, l’étendue diagonale vaut 4,103 × 10⁷. Les états chargés donnent des bornes inférieures de 1,705 × 10⁶ et 3,721 × 10⁶ pour le conditionnement en norme infinie. La positivité des diagonales, les énergies positives observées et la réciprocité ne prouvent ni le rang global ni l’absence d’un mode parasite. Le diagnostic natif indique une positivité non prouvée. La récupération au centre et aux faces est cohérente. Les 245 moyennes nodales incompatibles restent absentes dans chaque cas.

![Déplacements sur la ligne moyenne et réactions au pied](figures/08-beam.png)

## Bilan et décision proposée

Huit appels publics sur huit, sans rejeu, dont quatre à la reprise. Deux contrôles techniques hors solveur ont précédé les quatre nouveaux appels, le premier interrompu par une erreur de lecture conservée. Les 49 travaux avant archivage totalisent 317,940 s, dont 69,463 s dans les huit processus d’invocation. Le pic est de 1 294 934 016 octets sur 4 Gio. Le [reçu final](delivery.json) ajoute le conditionnement et la relecture du ZIP dans le même compteur. Toutes les fins de Job Object ont zéro descendant actif. Aucune autre résolution n’est ouverte.

**Maintenir la PR en brouillon.** Les invariances et la non-régression à bras nul sont établies sur le périmètre observé. Les deux échecs de précision sur les seules résolutions à bras non nul s’opposent à une recommandation d’intégration. Ni convergence ni généralisation aux coques gauchies. Qualification inchangée, Q12 natif **NOT_VERIFIED_NATIVE_POST**.

Le prochain mandat minimal proposé serait une analyse hors solveur, sur les 192 facettes et les deux états déjà archivés, des déformations membranaires, des rotations de perçage et de leur compatibilité aux arêtes communes. Une décomposition des champs rigides et déformants par voisinage permettrait de localiser l’origine de la forte souplesse avant toute hypothèse supplémentaire. Aucun recalage, changement de formulation, nouveau calcul global ou jalon supplémentaire n’est engagé. Décision réservée à l’Owner.
