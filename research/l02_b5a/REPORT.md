# L02-B5a · Transfert de torsion du MITC4 sur le crochet de Raasch

**Origine dominante partiellement identifiée.** Les deux états B5 montrent comment une rotation autour de la normale de section intervient dans le cisaillement lié et dans la courbure de torsion des facettes. Quand l'angle des facettes est divisé par deux, l'écart de rotation mesuré sur les génératrices communes hors raccord passe de **13,50 à 25,93 mrad RMS**. Le saut de cisaillement associé persiste. Par ailleurs, **93,33 %** de la hausse de densité d'énergie de perçage provient des moyennes sur les empreintes N1. L'origine causale de l'excès de flèche reste ouverte.

Deux lectures d'états archivés, zéro nouvel appel public, zéro résolution ou factorisation globale. Les échecs de précision B5 sont conservés. **MITC4 reste EXPERIMENTAL_ROUTE.**

Voir [PR #202](https://github.com/emptiesvoid-cloud/QF_solver/pull/202) pour l’analyse de rotation de section, de cisaillement lié et de courbure de torsion, et [PR #199](https://github.com/emptiesvoid-cloud/QF_solver/pull/199) pour les états B5. L’origine de l’excès reste partiellement identifiée. Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique. Documents conservés. [Méthodes](METHODS.md) · [Preuves](EVIDENCE.md).

## Décision

| Domaine | Verdict | Portée |
|---|---|---|
| Reproduction des états B5 | PASS | Deux états, huit fichiers rejoués identiques, lecture indépendante reproduite |
| Fermeture des quatre énergies | PASS | Par bloc et par représentation. Voir la réserve numérique ci-dessous |
| Comparaison croisée brute matrice / déformations | FAIL | Membrane N2 seule à 6,4434×10⁻⁸ pour 10⁻⁸ |
| Repères de section | PASS | 900 facettes, 110 sections et 222 nœuds communs |
| Fermeture du travail virtuel | PASS | Quatre torsions, un contrôle rigide avec réactions, un champ nul |
| Décomposition du perçage | PASS | Normes et travaux polarisés, 180 empreintes communes |
| Décomposition du cisaillement | PASS | Interpolation MITC, fluctuations, termes croisés et sauts de rive |
| Transfert des moments | PASS | 106 coupes bilatérales dont 35 communes, contrôle des trois axes |
| Sensibilité analytique de compliance | ESTABLISHED | Locale et conditionnelle à l'inversibilité réduite |
| Origine dominante du défaut B5 | PARTIAL | Mécanisme de couplage mesuré, causalité de la flèche non isolée |
| Précision des champs physiques | NOT_VERIFIED | Ni oracle local de Mxy ou Q, ni qualification du cisaillement parasite |
| Qualification MITC4 | UNCHANGED | Aucune adoption, modification de garde ou de formulation |

## Lecture de départ

Les [preuves B5](https://github.com/emptiesvoid-cloud/QF_solver/tree/bee544960da6120c5d5ff09725b0224d2820f641/research/l02_b5) fixent l'encastrement, une traction uniformément répartie de 0,05 lbf/in suivant +Z sur 20 in, et le déplacement signé du coin A. La référence 3D extrapolée de [Krysl et Chen, §6.6](https://doi.org/10.1007/s11831-022-09798-5) vaut 5,022 in, soit 127,5588 mm. La comparaison [Abaqus](https://docs.software.vt.edu/abaqusv2025/English/SIMACAEBMKRefMap/simabmk-c-raasch.htm) de 5,020 in concerne la lecture médiane. Aucune de ces valeurs n'est une solution analytique exacte.

| Observable historique | N1 | N2 |
|---|---:|---:|
| Quadrilatères / DDL libres | 180 / 1 296 | 720 / 4 752 |
| API / politique | PASS / WARNING | PASS / WARNING |
| UZ(A) en mm | +149,189634 | +179,704727 |
| Écart relatif à la référence | 16,9575 % | 40,8799 % |
| Résidu libre normalisé | 5,601×10⁻¹⁰ | 3,980×10⁻⁹ |
| Énergie totale en J | 0,331812834 | 0,399681183 |
| Membrane en mJ | 2,942885 | 2,990575 |
| Flexion en mJ | 263,758617 | 270,828470 |
| Cisaillement en mJ | 47,410524 | 56,818763 |
| Perçage en mJ | 17,700808 | 69,043374 |
| Pic de norme de Q au centre en N/m | 123,726 | 222,335 |

La variation de flèche normalisée par la référence vaut **23,9224 %**. Le critère de précision N2 et celui de raffinement à 2 % restent tous deux en échec. Les quatre bilans B5 passent à 10⁻⁸. Les 75,65 % de hausse d'énergie imputables arithmétiquement au perçage décrivent une variation des deux états. Ils n'estiment aucune fraction causale de l'erreur.

**Réserve numérique.** Les huit contractions matricielles reproduisent les valeurs archivées à l'identique. La quadrature par déformations retrouve les huit intégrales indépendantes à 2,50×10⁻¹⁴ près en relatif. La membrane N2 conserve un écart croisé de 1,927×10⁻¹⁰ J, supérieur au seuil relatif sur ce seul bloc. La contraction décimale de la matrice locale déjà arrondie explique l'essentiel de cet écart. La somme des valeurs absolues des termes atteint 3,76×10⁹ fois la forme nette. [Détail de l'arrondi](METHODS.md) · [Huit comparaisons brutes](ENERGY_CLOSURE.csv).

## Ce qui change au passage d'une facette à l'autre

La comparaison de deux projections locales du même vecteur de rotation donne un saut apparent qui disparaît au retour dans le trièdre analytique. En revanche, la déformation de cisaillement MITC liée à un segment de génératrice utilise sa pente de translation et la rotation de son milieu. En notant δ l'angle de la corde par rapport à la section, elle vaut exactement

$$
\gamma_y^f=a\cos\delta+b\sin\delta,\qquad
a=n\cdot U_{,G}-\theta_t,\quad b=t\cdot U_{,G}+\theta_n.
$$

Sur un arc régulier le saut est donc 2b sin h, h étant le demi-angle signé d'une facette. Le terme b est un écart cinématique normal incluant la pente de trace. Le perçage d utilise le spin complet de la facette. Ces deux variables sont liées et distinctes. La rotation normale intervient aussi dans la courbure de torsion avec un facteur 2 sin h / ℓ, égal à la courbure signée de l'arc. [Identités et conventions](DERIVATION.md) · [Valeurs par coupe](EDGE_TRANSFER.csv).

| RMS sur la largeur puis les stations communes | N1 | N2 |
|---|---:|---:|
| Écart a hors raccord, mrad | 0,06494 | 0,04579 |
| Écart b hors raccord, mrad | 13,49695 | 25,92528 |
| Saut de γy hors raccord, ×10⁻³ | 1,20225 | 1,27463 |
| Écart b au raccord, mrad | 25,00098 | 59,10226 |
| Saut de γy au raccord, ×10⁻³ | 2,25757 | 2,66161 |

Les 34 coupes régulières permettent de tester l'identité à angles opposés. La 35ᵉ, au raccord, utilise les deux angles propres. Le résidu maximal de la décomposition de γy vaut 2,48×10⁻¹⁶ et celui de la courbure de torsion 8,10×10⁻¹⁵ m⁻¹. Cette analyse algébrique complémentaire explique une voie de transfert. L'étiquette « parasite » exigerait un champ physique indépendant.

![Rotation commune et écart à la trace](figures/03-rotations.png)

## Le raccord conserve le moment et redistribue les efforts

On lit la face aval du tronçon amont, au centre de la génératrice. La force attendue est 4,448221615 N suivant G. Le tableau donne les contributions tangentielles en N·m. La dernière colonne de chaque niveau additionne bras et couple.

| Bloc | Bras N1 | Couple N1 | Total N1 | Bras N2 | Couple N2 | Total N2 |
|---|---:|---:|---:|---:|---:|---:|
| Membrane | −0,49805 | 0 | −0,49805 | −0,20894 | 0 | −0,20894 |
| Flexion | 0 | −3,73614 | −3,73614 | 0 | −3,48864 | −3,48864 |
| Cisaillement | −8,36848 | +2,90784 | −5,46063 | −7,41282 | +1,41425 | −5,99857 |
| Perçage | +0,00347 | −0,00693 | −0,00347 | +0,00214 | −0,00428 | −0,00214 |
| **Somme** | **−8,863062** | **−0,835236** | **−9,698298** | **−7,619623** | **−2,078675** | **−9,698298** |

La part des couples passe de **8,61 à 21,43 %**. Le couple de cisaillement positif compense moins le couple de flexion négatif sur N2. Sur l'axe normal de section, les couples de perçage des deux côtés du raccord totalisent +0,074825 puis +0,093430 N·m. Les projections de flexion et de cisaillement les compensent. Sur les 106 coupes, l'écart maximal à la cible vaut 1,025×10⁻⁹ et le défaut d'action/réaction 5,58×10⁻¹⁰, normalisés par P et PL. [Tous les axes et les deux faces](SECTION_TORSORS.csv).

![Efforts par coupe](figures/08-cuts.png)

## Moyennes, fluctuations et zones physiques

Les cartes ont les mêmes supports de 36 × 5 empreintes et une échelle commune par grandeur. On intègre sur les cordes avec les poids natifs. Les valeurs en mJ de la table sont des intégrales sur des zones homologues. Les comparaisons de densité emploient leurs aires facettisées respectives.

| Énergie en mJ | Moyenne N1 | Fluctuation N1 | Moyenne N2 | Fluctuation N2 |
|---|---:|---:|---:|---:|
| Membrane | 2,78448 | 0,15840 | 2,85268 | 0,13790 |
| Flexion | 262,86782 | 0,89080 | 267,39717 | 3,43130 |
| Cisaillement | 4,86552 | 42,54500 | 3,64457 | 53,17419 |
| Perçage | 17,00140 | 0,69941 | 64,91881 | 4,12457 |

- **Grand arc.** Il porte 63,5092 mJ de perçage sur N2, dont 59,7663 mJ dans les moyennes. Sa densité passe de 10,717 à 40,874 mJ/m². La densité de cisaillement y varie peu, de 24,362 à 24,560 mJ/m².
- **Raccord.** Les 93,096 mm en amont et les 95,590 mm en aval portent respectivement 3,448 et 5,465 mJ de perçage N2. En aval, 3,5865 mJ relèvent des fluctuations, surtout longitudinales. Cette singularité régionale coexiste avec la prépondérance globale des moyennes.
- **Pic de Q.** Les éléments d'indice 19 puis 70, base zéro, sont dans la dernière bande du petit arc aux bords opposés. On compare donc les deux rives ensemble dans la fenêtre commune. Sa densité de cisaillement passe de 107,57 à 193,27 mJ/m². Le maximum de centre ne donne pas une borne ponctuelle du champ continu.
- **Largeur.** Les deux bords libres de 101,6 mm chacun atteignent 39,59 mJ/m² de cisaillement N2, contre 27,94 au centre. Les fluctuations du cisaillement N2 se répartissent en 45,509 mJ le long de s, 7,579 mJ suivant G et 0,086 mJ d'interaction. Les intervalles se recouvrent, ils ne sont pas additionnés entre eux.

![Moyennes et fluctuations](figures/07-projection.png)

[Cartes de perçage](figures/04-drilling.png) · [Cartes de cisaillement](figures/05-shear.png) · [Zones homologues](figures/09-regions.png) · [Décomposition des rotations](ROTATION_DECOMPOSITION.csv)

**Termes croisés.** Pour la composante liée γy, les deux carrés énergétiques A et H issus de a et b passent de 27,837 et 65,304 mJ à 18,750 et 62,266 mJ. Le terme croisé évolue de −53,721 à −35,200 mJ. Avec γx, qui passe de 7,991 à 11,003 mJ, on retrouve l'énergie de cisaillement. L'augmentation du total survient en présence d'une compensation moins forte. Pour la courbure de torsion, les deux carrés de 553,934 et 254,881 mJ sur N2 se combinent avec −564,934 mJ pour donner 243,881 mJ. Ce dernier terme est une partie de la flexion. [Bilans par arc](REGION_TRANSFER.csv).

## Travaux et hypothèses gelées

![Travaux signés](figures/06-work.png)

La torsion localisée T2 donne en J les travaux de membrane, flexion, cisaillement et perçage (−0,37520, +0,50276, −0,12364, −0,00392) sur N1 puis (−0,35935, +1,06852, −0,70725, −0,00192) sur N2. La membrane fournit un travail significatif malgré sa faible énergie propre. Les quatre profils T ont un travail extérieur nul. Le contrôle rigide R, non admissible, fournit −11,06817 J de charge compensés par les réactions. Le contrôle Z est exactement nul. L'écart maximal au bilan complet vaut 2,372×10⁻¹⁰ PL. [Travaux signés](VIRTUAL_WORK.csv) · [Projections signées](WORK_DECOMPOSITION.csv).

| Hypothèse | Verdict | Mesure discriminante |
|---|---|---|
| H1 · Fluctuations du perçage | PARTIALLY_SUPPORTED | Densité fluctuante de 0,401 à 2,367 mJ/m², mais 6,67 % de la hausse seulement. Somme des amplitudes des travaux fluctuants de 1,709 à 1,135 mJ |
| H2 · Transfert moyen | CONFIRMED_IN_SCOPE | 93,33 % de la hausse dans les moyennes, rapport des variations fluctuation/moyenne de 7,15 %, variation RMS relative de la rotation tangentielle ajustée de 21,05 % |
| H3 · Cisaillement dominant | NOT_SUPPORTED_IN_SCOPE | 49,274 % sous le seuil de 50 %. Recouvrement spatial 0,0887 pour 0,50 requis |
| H4 · Changements de normales | PARTIALLY_SUPPORTED | Corrélations du pli avec les variations de perçage et cisaillement de −0,0748 et +0,8094. Corrélation du changement de saut apparent avec le perçage de +0,1325 |
| H5 · Effets combinés | CONFIRMED_IN_SCOPE | Flexion 47,826 % et cisaillement 49,274 % des amplitudes de variation des travaux. Part des couples au raccord en hausse de 12,82 points |

L'indice par bande additionne les valeurs absolues des variations des travaux signés des quatre profils. Les parts restantes sont 2,758 % pour la membrane et 0,141 % pour le perçage. La faible projection directe de d est compatible avec la dépendance en sinus du demi-angle du champ virtuel. **H2 et H5 confirment les signatures prédéfinies seulement.** La sensibilité locale de la compliance vaut −0,035402 puis −0,138087 J par unité du multiplicateur du bloc historique. Elle ne donne pas la dérivée de UZ(A). [Démonstration](COMPLIANCE_SENSITIVITY.md).

## Suite proposée

**B5b, sous décision Owner.** Isoler sur deux rectangles à angle contrôlé l'effet d'une rotation autour de la normale de leur génératrice commune. Un témoin plat, deux angles à dimensions fixes et une lecture analytique des termes liés permettraient de séparer la projection géométrique, l'attache MITC et le coût de perçage. [Plan minimal et limites](LIMITATIONS.md). B5b n'a pas été lancé. Aucune proposition de recalibrage ou de promotion.


**Portée des documents publics.** Consulter [`l02_b5a-projection.tar.xz`](../../docs/evidence/g03_public_archives/l02_b5a-projection.tar.xz). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`PROTOCOL.md`](PROTOCOL.md)
- [`HYPOTHESES.json`](HYPOTHESES.json)
- [`GEOMETRY_FRAMES.md`](GEOMETRY_FRAMES.md)
- [`SHA256SUMS`](SHA256SUMS)
