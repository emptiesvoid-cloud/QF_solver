# L02-B3e · Le défaut périphérique MITC3 résiste aux traces analytiques

**Verdict.** Sur cette plaque sinusoïdale de 2 mm, imposer aux sommets du contour les rotations exactes jusque-là libres laisse presque intacte la concentration d’erreur AC. Dans les 25 premiers millimètres, l’intégrale quadratique **augmente de 0,6452 % sur AC40 et de 0,1618 % sur AC80**. Les largeurs w50, w80 et w90 restent dans les mêmes intervalles. Une action directe importante des rotations et une réponse opposée des autres DDL expliquent la faiblesse de la variation nette. L’expérience écarte une suppression du défaut par ce contrôle des rotations. Elle laisse ouverte sa cause mécanique unique.

Sur DAM, les traces aggravent surtout l’erreur au bord. La projection en damier reste dominante. Les quatre appels natifs renvoient `PASS` sous politique `WARNING`. Les quatre échouent à l’objectif de cisaillement de 10 %. Les deux nouveaux états fins échouent également au résidu indépendant de 10⁻⁸. Aucune correction globale, modification de formulation ou promotion de qualification.

[Rapport HTML autonome](REVUE.html) · [Protocole prospectif](PROTOCOL.md) · [Équivalence continue](CONTINUUM_EQUIVALENCE.md) · [Résultats bruts](GLOBAL_RESULTS.csv) · [Preuves et relecture](EVIDENCE.md)

![Comparaison des huit états physiques](figures/comparaison.png)

## Ce que l’on a changé

Le problème continu est le même pour les deux familles. La pression −sin(πx) sin(πy/0,8) en N/m² produit la flèche centrale −30,487367 µm. Sur les quatre bords, le moment normal conjugué à la rotation libre est nul. Prescrire sa valeur cinématique analytique conserve donc la solution et le travail continus. Les moments de torsion et les réactions transverses subsistent. Voir la [dérivation](MANUFACTURED_SOLUTION.md).

On conserve l’intégralité de chaque modèle MIXTE. Le seul ajout consiste en 140 ou 284 différences de rotation affines par rapport au coin déjà bloqué du même côté. La [réduction native](BOUNDARY_CONDITIONS.md) impose exactement les valeurs non nulles aux nœuds. Les écarts maximaux à mi-segment entre la trace linéaire et la fonction continue sont d’environ 115 nrad au niveau 40 et 29 nrad au niveau 80. La comparaison porte sur la prescription **nodale**. Les coordonnées, connectivités, repères, appuis initiaux, matériaux, charges et matrices K globales coïncident avec les archives. La réduction, son offset et son second membre changent.

## Huit états d’équilibre calculés par la route publique

Les quatre MIXTE proviennent des archives. Les quatre TRACE sont les seuls nouveaux appels. Chaque erreur L² est normalisée par la référence du domaine de la ligne. Les largeurs encadrent la distance physique qui contient la fraction indiquée de l’erreur quadratique. L’anneau a une largeur de 25 mm à la grille 40 et 12,5 mm à la grille 80.

| Observable | AC40 MIXTE | AC40 TRACE | AC80 MIXTE | AC80 TRACE | DAM40 MIXTE | DAM40 TRACE | DAM80 MIXTE | DAM80 TRACE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Résidu libre B1 | 1,0422e-9 | 9,9925e-10 | 3,1911e-8 | 2,6081e-8 | 9,5613e-10 | 5,5533e-10 | 2,6266e-8 | 1,4800e-8 |
| Flèche centrale, µm | -30,4173 | -30,4450 | -30,4700 | -30,4768 | -30,4062 | -30,4463 | -30,4674 | -30,4771 |
| Erreur centrale, % | 0,2299 | 0,1391 | 0,0570 | 0,0348 | 0,2663 | 0,1348 | 0,0655 | 0,0336 |
| Flèche L², % | 0,3751 | 0,2775 | 0,0934 | 0,0695 | 0,4078 | 0,2695 | 0,1010 | 0,0674 |
| Moments L², % | 2,9788 | 2,9766 | 1,4729 | 1,4726 | 3,5311 | 3,5450 | 1,7109 | 1,7113 |
| Travail surfacique, % | 0,3615 | 0,2617 | 0,0899 | 0,0655 | 0,3974 | 0,2532 | 0,0984 | 0,0633 |
| Travail total, % | 0,3615 | 0,1616 | 0,0899 | 0,0412 | 0,3974 | 0,1058 | 0,0984 | 0,0280 |
| Cisaillement L², % | 31,1756 | 31,2759 | 17,5046 | 17,5188 | 74,8049 | 82,4666 | 66,9692 | 69,6023 |
| Intérieur à 25 mm, % | 8,8465 | 8,8747 | 3,1517 | 3,1544 | 75,2007 | 74,7648 | 67,3179 | 67,3233 |
| Intérieur à 50 mm, % | 8,5911 | 8,6149 | 3,2427 | 3,2449 | 75,6728 | 75,7247 | 67,7337 | 67,7691 |
| Cœur, % | 13,6434 | 13,6586 | 5,2438 | 5,2451 | 75,0564 | 75,1376 | 67,0305 | 67,0478 |
| Énergie de cisaillement, pJ | 96,9084 | 96,9646 | 90,8458 | 90,8502 | 137,2106 | 147,8336 | 127,5811 | 130,7503 |
| Énergie de flexion, µJ | 3,037619 | 3,043712 | 3,045905 | 3,047391 | 3,036483 | 3,045363 | 3,045609 | 3,047753 |
| Premier anneau, % local | 88,5309 | 88,8160 | 71,5430 | 71,6014 | 71,6914 | 126,9029 | 64,1964 | 104,1419 |
| Part du premier anneau, % | 92,8752 | 92,8757 | 96,2412 | 96,2425 | 10,5782 | 27,2725 | 5,2942 | 12,8984 |
| Bande de 25 mm, % local | 88,5309 | 88,8160 | 50,8351 | 50,8762 | 71,6914 | 126,9029 | 64,2266 | 85,0992 |
| Part du damier, % | 6,66e-10 | 9,33e-9 | 1,18e-11 | 8,27e-11 | 99,6578 | 92,8887 | 99,9073 | 97,1454 |
| w50 en mm | 8,59375–9,375 | 8,59375–9,375 | 3,90625–4,6875 | 3,90625–4,6875 | 112,5–125 | 92,96875–93,75 | 112,5–125 | 100–112,5 |
| w80 en mm | 16,40625–17,1875 | 16,40625–17,1875 | 7,8125–8,59375 | 7,8125–8,59375 | 200–212,5 | 187,5–200 | 200–212,5 | 200–212,5 |
| w90 en mm | 21,875–22,65625 | 21,875–22,65625 | 9,375–10,15625 | 9,375–10,15625 | 250–262,5 | 237,5–250 | 250–262,5 | 250–262,5 |

Les huit cas restent sous 1 % de flèche centrale et L², 2 % de travail et 5 % de moments. Le gain de flèche TRACE ne s’accompagne d’aucun gain global de cisaillement. L’intérieur AC est plus précis que le seuil prospectif global mais il n’en définit pas le domaine de décision.

## Quel est l’effet propre de TRACE ?

| Cas | Gain sur la norme globale | Gain sur E de bande | ‖ΔQ‖ / ‖Q*‖ | Distance L¹ des cartes | Cosinus spatial |
|---|---:|---:|---:|---:|---:|
| AC40 | −0,3218 % | −0,6452 % | 0,2701 % | 0,002354 | 0,999950 |
| AC80 | −0,0810 % | −0,1618 % | 0,0542 % | 0,000612 | 0,999993 |
| DAM40 | −10,2422 % | −213,3352 % | 22,1267 % | 0,333886 | 0,980008 |
| DAM80 | −3,9318 % | −75,5583 % | 11,7193 % | 0,152084 | 0,992317 |

Les gains négatifs indiquent une aggravation. Sur AC80 la variation globale est de **+0,01417 point**. L’erreur quadratique de bande passe de 2,353599 × 10⁻⁴ à 2,357407 × 10⁻⁴ N². Le terme croisé y apporte +3,7885 × 10⁻⁷ N² et le carré propre de ΔQ seulement 1,9236 × 10⁻⁹ N². Attribuer toute la variation à ce dernier terme surestimerait sa contribution d’environ deux ordres de grandeur. Les [180 décompositions](ERROR_DECOMPOSITION.csv) couvrent les trois différences, les deux niveaux, les deux triangulations et quinze domaines.

![Cartes par macrocellule avec échelles communes](figures/cartes.png)

### AC · le contour persiste

Dans la famille TRACE, 92,88 % de E se situe au premier anneau sur AC40 et 96,24 % sur AC80. Pour w80, les intervalles en unités de maille sont [0,65625, 0,6875] puis [0,625, 0,6875]. Sur les côtés hors coins à 25 mm, l’erreur locale passe de 88,51 % à 88,80 % au niveau 40 et de 50,83 % à 50,87 % au niveau 80. Dans les quatre coins réunis elle baisse de 153,97 % à 129,10 % puis de 67,56 % à 66,19 %. La faiblesse du dénominateur analytique près des coins impose d’examiner aussi les [intégrales locales](REGIONAL_METRICS.csv). Une petite variation globale peut ainsi masquer des différences locales. La largeur reste compatible avec une fraction de maille à ces deux niveaux.

### DAM · motif intérieur et aggravation périphérique

La bande de 25 mm reçoit 27,27 % de E sur DAM40 TRACE et 17,22 % sur DAM80 TRACE, contre environ 10,6 % dans les deux MIXTE. Dans l’intérieur, la variation est de −0,436 point puis +0,0054 point. Le damier représente encore 92,89 % puis 97,15 % de E. Ses amplitudes signées (x, y) passent de (0,4654, 1,0452) à (0,5174, 1,0966) au niveau 40 puis de (0,4170, 0,9364) à (0,4358, 0,9537) au niveau 80. L’agrégation des moyennes des carrés adjacents ne conserve sur DAM80 TRACE que 0,433 % de leur énergie selon x et 0,653 % selon y. Cette compensation explique pourquoi une moyenne spatiale serait trompeuse.

![Profils de distance physique sur le premier décimètre](figures/profils.png)

## Pourquoi la petite variation AC ne signifie pas que les rotations sont inactives

Sur la différence native Δu, on sépare les colonnes de l’opérateur condensé correspondant aux rotations ajoutées et toutes les autres. Chaque partie est recalculée par linéarité. Seule leur somme donne la variation entre deux solutions. Il n’y a aucune résolution intermédiaire.

| Cas | ‖Contribution des rotations prescrites‖, N | ‖Réponse restante‖, N | Cosinus | ‖ΔQ‖, N |
|---|---:|---:|---:|---:|
| AC40 | 0,058636 | 0,058606 | −0,9999917 | 0,0002402 |
| AC80 | 0,032528 | 0,032523 | −0,9999989 | 0,0000482 |
| DAM40 | 0,079448 | 0,072937 | −0,970251 | 0,019677 |
| DAM80 | 0,043208 | 0,040171 | −0,971369 | 0,010422 |

Sur AC80, la norme restante est **0,0741 % de la somme des deux normes**. Sur DAM80 elle est de 12,50 %. Les rapports décrivent les déplacements observés et le découpage physique retenu. Ils ne séparent pas causalement des variables couplées. Les [actions et travaux incrémentaux](INCREMENT_WORK.csv) et les [contributions locales](CHANNELS.csv) sont disponibles. La forme ΔuᵀKΔu et le travail incrémental des réactions se ferment exactement en arithmétique dyadique en incluant les deux résidus libres.

Les écarts maximaux entre rotations libres originales et valeurs analytiques valent 185,4 et 45,3 nrad sur AC, 320,7 et 77,1 nrad sur DAM. Les nouveaux couples nodaux atteignent respectivement 1,310 et 0,161 µN m, 30,91 et 6,22 µN m. Malgré des valeurs imposées lisses, les réactions DAM oscillent le long du contour. Leur alternance est une observation discrète, sans démonstration d’un défaut de la gestion des appuis.

![Rotations complémentaires et couples conjugués](figures/traces.png)

## Un défaut important apparaît avant tout équilibre discret

On donne aux seuls DDL de coin les valeurs analytiques et on recalcule les deux rotations internes par stationnarité. L’interpolant I a un défaut de cisaillement relatif de **226,6868 % à 40 et 191,0154 % à 80** sur AC comme sur DAM. L’erreur de flèche L² de I est pourtant de 0,16045 % puis 0,04013 %. L’erreur de moments vaut 5,1654 % puis 2,3120 %. Le premier anneau n’accumule alors qu’environ 11,45 % puis 5,71 % de E. Le défaut de I est donc déjà grand dans le domaine, avec une distribution différente du défaut AC à l’équilibre.

Le [calcul trigonométrique indépendant](MODE_IDENTITY.csv) explique l’égalité des normes de la partie moyenne par carré. Le terme sans signe de diagonale représente 83,92 % puis 82,18 % de E. Le terme avec signe représente 15,94 % puis 17,78 %. Leurs produits croisés globaux s’annulent par symétrie du mode échantillonné. Les moyennes portent à elles seules 99,85 % et 99,96 % de E. Les petites contributions restantes sont mesurées directement. Deux normes globales proches sont ici compatibles avec des cartes distinctes.

| Cas | ‖eI‖ / ‖Q*‖ | ‖Adaptation MIXTE‖ / ‖Q*‖ | Cosinus avec eI | ‖Adaptation TRACE‖ / ‖Q*‖ | Cosinus avec eI |
|---|---:|---:|---:|---:|---:|
| AC40 | 2,26687 | 2,26283 | −0,99053 | 2,26261 | −0,99047 |
| AC80 | 1,91015 | 1,90741 | −0,99580 | 1,90734 | −0,99572 |
| DAM40 | 2,26687 | 2,08422 | −0,94431 | 2,09251 | −0,93152 |
| DAM80 | 1,91015 | 1,73738 | −0,93693 | 1,73998 | −0,93148 |

L’adaptation d’équilibre compense fortement le défaut initial. Sur AC80, elle laisse principalement un écart entre les triangles d’un carré, 53,51 % de E sous TRACE, et 0,75 % de variance interne aux triangles. Sur DAM80 TRACE, les moyennes par carré portent 98,64 % de E. La structure résiduelle dépend de l’orientation et de la réponse discrète. Le constat sur I concerne l’ensemble interpolation, opérateur MITC et condensation. Il n’identifie aucune faute dans l’un d’eux pris isolément.

![Compensation du défaut interpolé et compensation de la variation induite par TRACE](figures/compensations.png)

## Cohérence élémentaire et assemblage

Le résidu de cohérence est loin de zéro. Sur UZ libre, son maximum vaut 1,297 × 10⁻³ puis 2,705 × 10⁻⁴ N sur AC et 1,608 × 10⁻³ puis 3,356 × 10⁻⁴ N sur DAM. Les couples sur les rotations complémentaires de I, libres dans MIXTE, atteignent 103,6 puis 21,5 µN m sur AC et 150,7 puis 31,7 µN m sur DAM. Dans TRACE, ces lignes sont prescrites. Les [résidus de cohérence](CONSISTENCY_RESIDUALS.csv) séparent l’action physique intégrée, le défaut et les lignes libres. Le test faible continu ferme à 2,82 × 10⁻¹⁴ du maximum de charge.

Les 18 colonnes des matrices élémentaires sont reconstruites indépendamment par travail virtuel. Écart maximal relatif élémentaire de 2,16 × 10⁻¹⁵, puis 1,15 × 10⁻¹⁵ après assemblage creux. Les actions diffèrent d’au plus 1,36 × 10⁻¹⁵ sur l’échelle |K| |u|. Sur la plus petite échelle des charges nodales, l’écart peut atteindre 7,49 × 10⁻⁹. Cette distinction compte pour les résidus. [H6 est satisfaite sur les matrices examinées](ASSEMBLY_CHECKS.csv).

La rotation interne diffère de la moyenne des sommets par δ. Sa contribution à la déformation de cisaillement moyenne en variables v est δ/2. Le RMS de δ sur AC80 passe de 47,73 nrad sur I à 15,48 nrad sur MIXTE et 15,48 nrad sur TRACE. Sur DAM80, il passe à 21,45 puis 21,72 nrad. L’élimination transmet la variation des pentes et rotations. Les contrôles de stationnarité et la concordance avec la projection de la wheel ne montrent pas d’erreur d’élimination. Voir les [termes signés](SIGNED_TERMS.csv) et les [rotations et la condensation](ROTATIONS_AND_CONDENSATION.csv).

## Travail, précision et contrôles

| TRACE | Travail surfacique, µJ | Travail des réactions, nJ | Travail total, µJ | Énergie, µJ | Résidu natif relatif | Résidu B1 |
|---|---:|---:|---:|---:|---:|---:|
| AC40 | 6,081519 | 6,09823 | 6,087617 | 3,043809 | 9,3540 × 10⁻¹⁴ | 9,9925 × 10⁻¹⁰ |
| AC80 | 6,093477 | 1,48682 | 6,094964 | 3,047482 | 3,0244 × 10⁻¹³ | **2,6081 × 10⁻⁸** |
| DAM40 | 6,082036 | 8,98534 | 6,091021 | 3,045510 | 7,3691 × 10⁻¹⁴ | 5,5533 × 10⁻¹⁰ |
| DAM80 | 6,093612 | 2,15500 | 6,095767 | 3,047884 | 2,6683 × 10⁻¹³ | **1,4800 × 10⁻⁸** |

Les résidus natifs sont normalisés sur le système réduit affine. La norme de sa charge déplacée peut être élevée. B1 garde les seules lignes indépendantes de la charge physique et de Ku. Les deux indicateurs ne sont donc pas interchangeables. Le recalcul dyadique donne 2,5902 × 10⁻⁸ et 1,4941 × 10⁻⁸ sur les deux TRACE fins. Les bilans normalisés TRACE atteignent au plus 3,19 × 10⁻¹⁰ en force, 2,43 × 10⁻¹⁰ en moment et 3,18 × 10⁻¹¹ pour le travail total. Les valeurs prescrites sont retrouvées exactement. Énergies de membrane et de stabilisation nulles sur les huit états.

La [contre-vérification](READBACK.csv) sur repères locaux retrouve les quatre erreurs relatives Q à 2,68 × 10⁻¹³ près. Les 180 identités quadratiques ferment à 5,44 × 10⁻¹³ dans la première voie et 3,12 × 10⁻¹¹ dans la seconde. Les intervalles de largeur sont identiques. La comparaison des matrices condensées de sous-énergie et de l’intégration directe de Q a un écart relatif atteignant 7,90 × 10⁻⁶ sur la petite énergie de cisaillement. Les énergies du tableau sont intégrées sur les champs. Les [limites](LIMITATIONS.md) distinguent cette sensibilité du bilan global et de la précision mécanique.

## Décisions et suite

| Hypothèse | Verdict limité aux observations |
|---|---|
| H1 · forte réduction de la bande AC | Réfutée aux deux niveaux. Le signe est opposé à la réduction attendue. |
| H2 · faible variation nette AC | Étayée aux deux niveaux. Les normes et les cartes sont stables, avec forte compensation des contributions. |
| H3 · persistance DAM | Étayée. Le motif reste dominant et la plus forte dégradation est périphérique. |
| H4 · défaut déjà sur I | Étayée sur les quatre géométries, bien au-delà de 10 %. |
| H5 · influence de l’équilibre discret | Étayée. Les huit adaptations compensent globalement une part importante de eI. |
| H6 · cohérence d’assemblage | Étayée par les sondages, les actions et les égalités de K et f. |

Les conclusions sur les systèmes TRACE fins restent empiriques sous réserve du résidu. [B3d](https://github.com/emptiesvoid-cloud/QF_solver/pull/201) évalue empiriquement l’incertitude des deux systèmes MIXTE historiques uniquement. La faible variation observée ne justifie ni d’accuser les appuis ni de proposer un correctif MITC3.

**B3f proposé, non lancé.** Sur une macrocellule intérieure et une macrocellule du premier anneau de chaque orientation déjà archivée, appliquer localement le développement de Taylor du mode exact, terme par terme jusqu’au cubique. Comparer les fonctionnelles de cisaillement liées, le travail virtuel de bord et d’interface, puis la réponse de la bulle stationnaire. Opposer l’action du champ continu intégré et celle des valeurs nodales condensées, avec les mêmes conventions. Identifier le premier terme polynomial non reproduit et vérifier qu’il prédit le signe et l’amplitude des défauts de I aux deux pas avant d’étudier la compensation à l’équilibre. Zéro nouvelle résolution globale nécessaire pour ce test local.
