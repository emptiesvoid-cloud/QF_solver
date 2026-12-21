# L02-B4a · Pourquoi le MITC4 gauchi perd le moment

**Décision pour 0.3.0.** Proposer un développement contrôlé B4b. Le changement de point d’application manque dans la cinématique native. Sur les douze géométries examinées, un bras rigide signé et son dual rétablissent les invariances élémentaires visées. La précision mécanique de ce prolongement aux déplacements déformants reste ouverte. **Le produit demeure inchangé et les quatre refus B4 restent des refus.**

[Dérivation](DERIVATION.md) · [Protocole gelé](PROTOCOL.md) · [Méthodes et limites](METHODS.md) · [Opérateurs](data/operators.json) · [Mouvements](data/rigid.csv) · [Empreintes historiques](SHA256.json). L’archive intégrale B4a n’est pas redistribuée.

## 1. Du défaut extérieur à l’élément

Avec la [wheel B2a](inputs.json) de la [campagne B4](https://github.com/emptiesvoid-cloud/QF_solver/pull/193), les **480 matrices transformées**, les **1 920 blocs locaux** et les **480 repères** correspondent à l’octet près aux captures des deux maillages sous FY et FZ. Ces comptes incluent les répétitions sous les deux charges, soit 240 éléments géométriques. Les énergies par bloc et les rapports d’action de la lecture historique reproduisent les valeurs archivées. Aucun appel de résolution ni réassemblage global.

Posons ΔM = Σₑᵢ (xᵢ − x′ₑᵢ) × fₑᵢ avec les forces de Kₑuₑ natif. Le défaut extérieur est le moment des charges et des réactions autour du centre de l’encastrement. Le reste vaut la norme de **M extérieur + M du résidu libre − ΔM**, divisée par PL = 1,3558179483314003 N·m. La colonne extérieure omet le résidu, inclus dans les deux colonnes de fermeture.

| Refus B4 | ‖M ext‖ / PL | My et Mz extérieurs en N·m | ΔMy et ΔMz en N·m | Reste / PL | Seconde lecture |
|---|---:|---:|---:|---:|---:|
| M1 FY | 0,296607116 | +0,0704402152 · +0,3959279981 | +0,0704402153 · +0,3959279981 | 7,172e-12 | 7,172e-12 |
| M1 FZ | 0,808226214 | −0,8229079651 · −0,7236137042 | −0,8229079649 · −0,7236137042 | 5,357e-11 | 5,357e-11 |
| M2 FY | 0,220446896 | +0,1025456523 · +0,2807439151 | +0,1025456522 · +0,2807439153 | 3,735e-11 | 3,736e-11 |
| M2 FZ | 0,525299110 | −0,4955770454 · −0,5115138520 | −0,4955770453 · −0,5115138517 | 6,828e-11 | 6,828e-11 |

La [lecture principale](data/history.json) et la [lecture scalaire](data/independent.json) incluent X, tous les couples, les réactions et le résidu. Leurs prédictions et torseurs d’entrée diffèrent d’au plus 1,87e-14 PL. La fermeture est inférieure à 10⁻⁸ PL dans les quatre cas. Le défaut initial dépasse cette limite dans chaque cas. **H1 est confirmée pour ces quatre bilans.** Les bras changent d’un élément à l’autre au même nœud. La hauteur seule ne donne ni le signe ni la direction du défaut.

Les données proviennent de `exception.result`, avec `REFUSED`, `equilibrium:global_moment_balance` et précision `NOT_VERIFIED`. Les anciens déplacements n’ont jamais été introduits dans le candidat. Les quatre retours MITC3 et les écarts M2 de 45,224 % et 58,508 % restent ceux de B4, hors investigation.

## 2. Six zéros, quatre directions physiques communes

Le témoin M1 est l’élément 0, nœuds 0–3–4–1. Ses hauteurs alternent entre ±228,395 µm, soit 1,635 % de h = 13,97 mm. L’angle entre les normales des triangles de la diagonale AC vaut 5,565°. Les aires du plan et de la surface bilinéaire à quatre points valent respectivement 177,439 et 177,509 mm². Le premier M2, nœuds 0–5–6–1, atteint ±57,060 µm et 2,781°. Les [géométries](data/geometry.json) conservent les deux découpes, les repères et les jacobiennes.

Sur M1, N désigne la matrice native et C la congruence avec transport. Les valeurs suivantes utilisent les [vecteurs gelés](witnesses.json) autour du barycentre. Chaque rapport est normalisé avec la plus grande arête et la norme spectrale de la matrice homogénéisée. La distance est la fraction de norme hors du noyau numérique natif.

| Mouvement | N sur x | N sur x′ | C sur x | Distance de r(x) au noyau N | ½rᵀNr en J |
|---|---:|---:|---:|---:|---:|
| TX | 5,58e-17 | 5,58e-17 | 5,57e-17 | 4,02e-12 | −3,54e-11 |
| TY | 6,30e-17 | 6,30e-17 | 6,30e-17 | 4,41e-12 | +4,16e-11 |
| TZ | 2,35e-17 | 2,35e-17 | 2,33e-17 | 7,02e-12 | +2,09e-12 |
| RX | 5,2423e-3 | 2,12e-17 | 2,45e-17 | 1,4612e-2 | 79,4044 |
| RY | 5,7934e-3 | 2,11e-17 | 1,85e-17 | 1,4871e-2 | 86,2451 |
| RZ | 2,4569e-4 | 4,13e-17 | 3,22e-17 | 6,5859e-4 | 0,195174 |
| Normale RN | 4,27e-17 | 3,57e-17 | 3,96e-17 | 5,56e-12 | +1,15e-11 |

![Rapports d’action sur M1. Les translations et la rotation normale s’annulent dans les deux cas.](modes.svg)

Les rotations unitaires sont des vecteurs de base infinitésimaux. Les énergies ci-dessus sont des formes quadratiques pour ces amplitudes. **H2 est confirmée.** Le noyau natif contient les mouvements du plan. Son intersection avec les champs rigides physiques comprend les trois translations et la rotation autour de la normale. Chacun des trois axes globaux a ici une composante tangentielle. La [preuve](DERIVATION.md) explique aussi pourquoi le centre masque le défaut.

Le maximum historique sur tous les éléments vaut 5,793438e-3 sur M1 et 2,900696e-3 sur M2. Le premier M2 pris isolément donne 2,895867e-3. La borne historique aux positions projetées est 1,068e-16. La direction du test est importante. Une fois transportée, C appliquée au mouvement **déjà projeté** RY de M1 donne 5,793239e-3. C attend des DDL physiques.

## 3. Ce que le transport change

Pour d = x′ − x, la translation projetée est u′ = u + θ × d. La rotation de base suit ce transport. Le retour des forces conserve f, exprimée en axes globaux, et ajoute d × f au couple. Ces deux changements viennent de la même égalité de travail virtuel. **H3 est vérifiée localement** avec T = AH et C = Tᵀ Kplan T. A contient uniquement les huit blocs orthogonaux natifs.

| Bloc M1 | Rang C | Action physique max N | Action physique max C | ‖C − N‖ / ‖N‖ du bloc | U de la sonde 1 avec C en µJ |
|---|---:|---:|---:|---:|---:|
| Membrane | 5 | 5,7934e-3 | 6,97e-17 | 1,6483e-2 | 30,78198 |
| Flexion | 5 | 8,23e-17 | 8,23e-17 | 0 | 0,81667 |
| Cisaillement MITC | 4 | 9,56e-17 | 7,60e-17 | 1,28e-16 | 3,66478 |
| Perçage | 4 | 2,4791e-3 | 1,16e-16 | 1,3657e-2 | 0,000428 |
| Total | 18 | 5,7934e-3 | 8,17e-17 | 1,6483e-2 | 35,26386 |

Les rapports des blocs ont chacun leur dénominateur. Leur somme n’est pas le rapport total. Pour la sonde 4, rotations seules, l’énergie de membrane de M1 passe de zéro à 1,058e-8 J. C’est une conséquence concrète de la nouvelle liaison. Sa justesse pour une coque déformée reste à établir.

**Contre-épreuves sur M1.** Inverser le signe du transport porte RY à 1,1585e-2. Laisser seulement le perçage sans transport donne 1,3833e-7 sur RX, au-dessus de 10⁻¹⁰. Omettre le couple de retour pour l’effort arbitraire induit 2,1912e-3 PL d’écart et 3,3696e-3 de défaut de travail normalisé. Avec le dual complet, le même torseur non nul est conservé aux trois origines à 1,03e-16 PL près. Sur les sondes déformantes M1, le maximum de moment physique passe de 3,2329e-2 PL à 4,12e-15 PL.

**H4 est partiellement confirmée.** Le bloc de perçage doit suivre le transport. Le coefficient de stabilisation n’est pas évalué en précision. Sur les mouvements rigides M1, le maximum de déformation membranaire native au centre est 6,64e-17, contre 2,076e-2 à Gauss. Le perçage atteint 1,038e-2 à Gauss. Avec transport, ces maxima à Gauss tombent à 2,32e-16 et 1,94e-16. Pour les sondes déformantes, conserver la lecture native au centre change jusqu’à 1,693e-7 de déformation et 349,30 N/m de résultante membranaire par rapport à la lecture cohérente. La lecture élémentaire et l’audit des DDL devront suivre le même transport. Le regroupement nodal B2a intervient en aval et ne cause pas le défaut. Aucun champ non coplanaire absent n’est remplacé.

## 4. Invariances, conditionnement et arrondis

[Maxima contrôlés](readback.json) sur les douze témoins et trois origines. Les deux matrices totales gardent six zéros et un rang de 18. Pour C, la distance maximale des champs physiques au noyau est 2,02e-11. La valeur propre relative la plus négative est −5,07e-16, dans la bande des zéros. Sur M1, les valeurs propres positives extrêmes de C homogénéisée vont de 4,1044e3 à 2,1248e9 N/m. Son conditionnement positif est 517 675 contre 517 531 pour N. Celui de H homogénéisé vaut 1,01648. Le contrôle plan distinct est plus mal conditionné, à 857 773 pour les deux. Ces nombres ne bornent aucun système assemblé.

| Contrôle sur C, tous blocs et total | Maximum | Limite prospective |
|---|---:|---:|
| Action des mouvements physiques | 2,41e-16 | 1e-10 |
| Variation d’action par changement d’origine | 8,91e-16 | 1e-10 |
| Asymétrie relative | 8,61e-17 | 1e-10 |
| Écart de travail croisé, sondes élastiques | 1,13e-16 | 1e-10 |
| Résultante des sondes / P | 2,57e-14 | 1e-8 |
| Moment des sondes / PL | 9,57e-15 | 1e-8 |
| Écart de partition d’énergie du total | 6,67e-16 | 1e-8 |

Pour l’effort arbitraire, écart de force nul, de moment ≤ 1,84e-16 PL et de travail normalisé ≤ 1,20e-16. La seconde implémentation retrouve toutes les colonnes à 3,91e-16 près en norme homogénéisée. Le changement de repère donne au pire 1,80e-15 sur les blocs. Les seules composantes cartésiennes des modes changent avec les axes.

| Gauchissement relatif α | Action max N sur x | Action max C sur x | Distance relative de C au plan M1 |
|---:|---:|---:|---:|
| 1 | 5,7934e-3 | 8,17e-17 | 1,6483e-2 |
| 0,5 | 2,8979e-3 | 9,44e-17 | 8,2080e-3 |
| 0,1 | 5,7966e-4 | 8,73e-17 | 1,6362e-3 |
| 0,01 | 5,7966e-5 | 1,10e-16 | 1,6350e-4 |
| 0,001 | 5,7966e-6 | 1,05e-16 | 1,6349e-5 |
| 10⁻⁶ | 5,7966e-9 | 8,85e-17 | 1,6349e-8 |
| 0 | 1,11e-16 | 1,11e-16 | 1,88e-16 |

Sur ce chemin de hauteurs alternées, le plan natif demeure pratiquement fixe. [La limite coplanaire](data/invariance.json) est préservée à l’arrondi près pour M1 projeté et exactement pour le quadrilatère de contrôle dans XY.

### Réserve numérique conservée

Sur **4 des 252** lignes rigides physiques de C, RN comprise, la résultante brute dépasse 10⁻⁸ P. Maximum 1,1550e-8 P, soit environ 5,14e-8 N. Il s’agit de rotations unitaires d’origine décalée, à rapport d’action ≤ 8,17e-17. Aucun moment brut de C ne dépasse 10⁻⁸ PL. Le [protocole](PROTOCOL.md) distingue d’emblée l’action relative sur les modes unitaires du bilan en P et PL sur les sondes déformantes.

La [relecture rationnelle complémentaire](roundoff.json), choisie après observation, donne au plus 7,04e-9 P pour la matrice C stockée, 1,003e-8 P en repartant de T et Kplan stockées et 9,28e-26 P avec la forme bilinéaire à Gauss. Les annulations dépendent donc du stade d’arrondi. Les quatre mesures initiales subsistent. Aucune amélioration de seuil ni robustesse universelle en double précision n’est déduite de ce diagnostic.

## 5. Mandat proposé pour B4b, non lancé

**H5 reste la limite de décision.** La congruence garantit les invariances visées pour cette facette. Le bras rigide attaché au nœud est une hypothèse supplémentaire dès que le champ se déforme. La preuve locale ne tranche ni la consistance, ni le verrouillage, ni la stabilité, ni la convergence.

1. Développer sur un périmètre expérimental distinct un seul passage cinématique et son adjoint. Inventorier rigidité, contributions, efforts internes, charges définies au plan ou au sommet, déformations, récupération et audit. Distinguer les forces appliquées aux points physiques des charges réellement définies sur la surface projetée. Réserver masse, dynamique, stratifiés et grandes rotations à des mandats explicites.
2. Figer les essais de non-régression coplanaires et inclinés avant développement. Vérifier patchs de membrane, flexion plane à courbure constante et cisaillement de plaque mince sur plusieurs épaisseurs. Comparer les énergies de membrane, flexion, cisaillement et perçage, avec des oracles indépendants.
3. Croiser distorsion, signe et amplitude du gauchissement, orientation, position de l’origine et déplacements rigides. Contrôler noyau, modes parasites, conditionnement, force, moment et travail. Reprendre les quatre cas d’arrondi et étudier la sensibilité à la stabilisation sans assouplir les gardes.
4. Si les essais élémentaires le justifient et après autorisation distincte, vérifier sur assemblages les patchs, la stabilité, la convergence, le verrouillage et les champs. Envisager ensuite une nouvelle comparaison FY/FZ de la poutre pré-vrillée avec raffinements et références gelées. Toute solution devrait être nouvelle et passer les contrôles publics existants.

Aucun développement B4b, changement produit, fusion ou acte de qualification dans cette livraison.


La [notice sur les archives de rejeu](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md) précise les limites de diffusion et de vérification des pièces natives. Les résultats décrits ici conservent leur statut historique.


**Portée des documents publics.** Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.
