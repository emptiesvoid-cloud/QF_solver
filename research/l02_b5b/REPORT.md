# L02-B5b · Rotation normale et torsion sur deux facettes MITC4

[Rapport HTML autonome à télécharger](REPORT.html) · [Données et reproduction](EVIDENCE.md) · [Protocole](PROTOCOL.md) · [Dérivation](DERIVATION.md) · [Géométrie](GEOMETRY.md) · [Directeurs](DIRECTOR_COMPARISON.md) · [Limites](LIMITATIONS.md)

**Le couplage apparaît dès la projection géométrique.** Une rotation de 1 mrad autour de la normale centrale est un perçage pur sur le témoin plat. Quand les faces forment un pli, cette même rotation possède deux composantes tangentielles opposées. Avec les rives extérieures immobiles, leur gradient produit une courbure de torsion de même signe des deux côtés. Le saut de cisaillement existe déjà dans le champ brut. L'interpolation MITC le reproduit pour cette perturbation.

Les trois cas concordent avec l'oracle des facettes historiques B2a. Aucune incohérence d'implémentation n'a été décelée dans les identités testées. La rotation prescrite reste neutre pour un directeur lisse commun et fait varier les deux directeurs discrets. **Cette différence cinématique est établie. La part de l'erreur de flèche de Raasch qui lui serait imputable reste inconnue.**

## Expérience à dimensions fixes

Deux rectangles partagent six DDL à chacun des deux nœuds de leur génératrice intérieure. Les 36 DDL du couple de faces sont prescrits. Les constantes viennent de la face 20 de B5-N1, avec ℓ = 95,562845 mm, B = 101,6 mm et épaisseur 50,8 mm. Les suffixes N1 et N2 désignent l'origine de l'angle. Seul l'angle change. Les trois géométries sont intrinsèquement planes par face, de jacobiennes positives. Il n'y a ni chargement ni équation globale à résoudre.

[Les six familles](PRESCRIBED_FIELDS.json) représentent treize états par géométrie. Le témoin PLUS impose φ n aux seuls nœuds communs, avec φ = 10⁻³ rad, n = −Y, t = X et G = Z. Les six mouvements rigides, le champ nul, l'opposition, la superposition au mouvement rigide, le doublement d'amplitude, la trace compensée et un contrôle positif de l'attache complètent cette mesure.

![Champs prescrits](figures/03-fields.png)

## Mesures de PLUS

Saut = sortante moins entrante. La torsion est la courbure d'ingénieur. Le cisaillement est sans dimension. Les énergies incluent les **deux** rectangles.

| Observable | FLAT | FOLD-N1 | FOLD-N2 |
|---|---:|---:|---:|
| Demi-angle signé h | 0° | −2,343750° | −1,171875° |
| Dièdre de déviation | 0° | 4,687500° | 2,343750° |
| p entrant puis sortant en µrad | 0 et 0 | −40,894747 et +40,894747 | −20,451651 et +20,451651 |
| r local au centre en µrad | 1 000 | 999,163460 | 999,790843 |
| γᵧ entrant puis sortant × 10⁶ | 0 et 0 | +40,894747 et −40,894747 | +20,451651 et −20,451651 |
| Saut lié × 10⁶ | 0 | −81,789494 | −40,903302 |
| χₓᵧ en m⁻¹ sur chaque face | 0 | +0,000427936 | +0,000214013 |
| Membrane en µJ | 0 | 0 | 0 |
| Flexion, entièrement en torsion, en µJ | 0 | 0,163689 | 0,040939 |
| Cisaillement en µJ | 0 | 1,930849 | 0,482914 |
| Perçage en µJ | 0,374075 | 0,373449 | 0,373918 |

[Valeurs brutes](ANGLE_SCALING.csv) · [Rapports et prédictions](RATIOS.csv) · [Traces](TRACE.csv) · [Énergies](ENERGY_BREAKDOWN.csv)

![Projection de la rotation centrale](figures/04-projection.png)

### Où naît le saut

Pour PLUS, la composante p de la rotation projetée sur la corde vaut −φ sin δ au raccord. Les bras de translation sont nuls. Le cisaillement brut γᵧ = −p varie linéairement de la rive fixe à la génératrice. Les attaches restituent exactement cette dépendance sur chaque rectangle. La différence signée au raccord vaut 2φ sin h. Les deux normales restent distinctes. La comparaison vectorielle des directeurs suivant G figure dans [l'analyse du directeur commun](DIRECTOR_COMPARISON.md).

**Contrôle positif FILTER.** Une rotation tangentielle proportionnelle à la coordonnée de largeur η crée le terme brut −φη cos h. Aux deux milieux des génératrices η = 0. Le cisaillement lié est donc nul malgré le champ brut non nul hors de cette ligne. La mesure distingue effectivement les deux opérateurs. L'égalité observée sur PLUS et COMP ne se généralise pas à tout champ.

![Cisaillement lié et contrôle de l'attache](figures/05-shear.png)

### Ce que sépare la compensation

Le profil COMP prolonge U = −φ z t aux six nœuds. Au milieu commun, a et b s'annulent, comme les deux traces de cisaillement. L'indicateur de perçage d conserve la valeur φ cos h / 2, soit 0,499582 mrad pour FOLD-N1. L'écart b n'est donc pas une mesure directe de d.

En dehors du raccord, la dépendance en λ devient λ − 1. Les carrés de ces deux fonctions ont la même intégrale. Le cisaillement intégré garde son coût, la torsion reste identique, le coût de perçage est divisé par quatre et le prolongement ajoute 4,149433 mJ de membrane sur FOLD-N1. [Les termes croisés](CROSS_TERMS.csv) expliquent ce résultat. En cisaillement, le coût propre du prolongement de +5,792546 µJ est compensé par un terme croisé de −5,792546 µJ. En perçage ces termes valent +0,280087 et −0,560173 µJ.

### Travail, actions et passage à l'angle moitié

Les [2 028 travaux bilinéaires signés](VIRTUAL_WORK.csv) couvrent toutes les paires ordonnées de champs et les quatre blocs. Pour PLUS et MINUS, chaque travail vaut −2E du bloc. Pour PLUS et COMP sur FOLD-N1, les valeurs en µJ sont 0 en membrane, +0,327377 en flexion, −1,930849 en cisaillement et +0,186724 en perçage. Avec la rotation rigide R_n, le module maximal par bloc sur ce même cas est inférieur à 1,59×10⁻²¹ J. Les [actions nodales](NODAL_ACTIONS.csv) peuvent être non nulles aux DDL prescrits. Les [résultantes élémentaires](RESULTANTS.csv) incluent les couples directs et les moments des forces.

![Courbure de torsion](figures/06-twist.png)

À corde fixe, le rapport FOLD-N2 sur FOLD-N1 vaut 0,50010460 pour le saut et la torsion, 0,25010461 pour leurs énergies et 1,00125621 pour l'énergie de perçage. Avec A l'aire d'une face, les facteurs de l'intégrale sur les deux faces sont 1/3 pour A Dₛ φ² sin²h, 1 pour A D_b33 φ² sin²h / ℓ² et 1/3 pour A k_d φ² cos²h. Le bloc de perçage pénalise d. Son coefficient historique est déjà inclus dans k_d. Son énergie quantifie un coût à déplacement fixé.

À rayon R fixé, la corde varie comme 2R sin |h|. Le coefficient 2 sin |h| / ℓ vaut exactement 1/R. Sa valeur signée sur le grand arc est −1/R. Pour PLUS, une seule extrémité de chaque corde est perturbée, ce qui donne la moitié du coefficient dans le gradient de p. Cette identité explique la persistance possible du couplage. Elle ne prédit pas la convergence du crochet.

![Énergies à dimensions fixes](figures/07-energy.png)

## Matrice de décision

PASS exprime l'accord à la prédiction de chaque témoin, y compris les annulations attendues. Les contrôles portent sur 1 014 lectures de points, les opérateurs, les actions et les travaux. Les 50 363 comparaisons respectent l'objectif prospectif de 10⁻⁸. Le plus grand écart normalisé est 4,203×10⁻¹⁵, en flexion sur SUPER de FOLD-N2. Les écarts absolus et leurs dénominateurs sont dans [ERRORS.csv](ERRORS.csv).

| Domaine | FLAT | FOLD-N1 | FOLD-N2 |
|---|---|---|---|
| Mouvements rigides | PASS | PASS | PASS |
| Projection des rotations | PASS | PASS | PASS |
| Cisaillement brut | PASS | PASS | PASS |
| Cisaillement MITC | PASS | PASS | PASS |
| Saut de cisaillement | PASS | PASS | PASS |
| Torsion | PASS | PASS | PASS |
| Perçage | PASS | PASS | PASS |
| Énergie membranaire | PASS | PASS | PASS |
| Énergie de flexion | PASS | PASS | PASS |
| Énergie de cisaillement | PASS | PASS | PASS |
| Énergie de perçage | PASS | PASS | PASS |
| Fermeture du travail virtuel | PASS | PASS | PASS |
| Accord à l'oracle | PASS | PASS | PASS |

[Décisions par hypothèse](HYPOTHESES.json) · [Maxima par domaine](CHECKS.json) · [Matrice exploitable](VERDICTS.csv)

**H1 à H6 — CONFIRMED_IN_SCOPE.** Les projections, la loi de saut avec compensation, la torsion, le perçage pur sur FLAT, l'apparition du terme avant MITC et la neutralité du directeur continu sont reproduits dans le périmètre défini. Dans un pli physique, la variation des directeurs peut être cohérente. Pour une surface lisse facettisée, l'invariance de ce directeur continu est perdue par la représentation discrète testée.

**H7 — PARTIALLY_SUPPORTED.** Sur les 34 coupes régulières communes hors raccord de B5a, la relation de trace est retrouvée à 2,61×10⁻¹⁸ près. La hausse de b entre maillages contribue à maintenir le saut malgré la diminution des angles. Ces données ne déterminent ni la cause dominante de la souplesse ni la précision physique du cisaillement. Le **FAIL brut de membrane N2 de B5a** reste inscrit, avec 6,4434×10⁻⁸ pour 10⁻⁸. Voir les [réserves et résultats historiques](LIMITATIONS.md).

## Décision proposée

Conserver MITC4 en **EXPERIMENTAL_ROUTE**. Dans un mandat distinct, comparer à DDL prescrits la variation et la dérivée d'un directeur analytique continu aux traces discrètes sur une bande cylindrique manufacturée. Séparer la rotation parallèle au directeur d'une rotation tangentielle physique et inclure un pli réel comme contrôle. L'objectif serait de localiser le défaut de neutralité tout en préservant les modes rigides et la réponse au pli. Aucun essai supplémentaire, changement de formulation, ajustement du perçage ou lancement de B5c.
