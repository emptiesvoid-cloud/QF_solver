# L02-B5c · Neutralité des rotations normales sur une bande cylindrique MITC4

[HTML autonome illustré](REPORT.html) · [Dérivation](DERIVATION.md) · [Protocole prospectif](PROTOCOL.md) · [Géométrie](GEOMETRY.md) · [Reproduction et sources](EVIDENCE.md) · [Décisions par hypothèse](HYPOTHESES.json)

**Verdict — `PERSISTENT_DISCRETE_DIRECTOR_COUPLING`**

Une rotation parallèle à la normale du cylindre ne modifie pas le directeur continu. Pour les deux profils normaux étudiés, l'écart de directeur sur les facettes tend vers zéro avec la corde. **La dérivée prise à l'intérieur de chaque facette conserve une composante de torsion.** L'énergie de cisaillement parasite disparaît. L'énergie de torsion discrète tend vers **2,619750 µJ pour G1** et **1,309875 µJ pour G2**, en plus du coût de stabilisation. Les deux limites découlent d'intégrales fermées sur le domaine fixé. Les trois niveaux permettent de vérifier les formules à taille finie.

La conclusion concerne la neutralité cinématique attendue d'un directeur continu non micropolaire. La réponse du pli réel reste cohérente avec ses deux directeurs physiques. La part de l'erreur de flèche de Raasch imputable à ce mécanisme demeure inconnue.

## Expérience et axes

Le [prévol](PROVENANCE.json) a retrouvé les 33 stations du grand arc historique ainsi que la largeur de la face 20 de B5-N1. La bande de rayon 1,1684 m et de largeur 101,6 mm couvre 37,5°, soit 0,764716 m de longueur développée. L'épaisseur est 50,8 mm, E vaut 22,752699 MPa et ν vaut 0,35. Les cinq géométries utilisent la wheel B2a et ses coefficients historiques. Aucune charge extérieure.

Les trois bandes emboîtées ont respectivement 8, 16 et 32 rectangles en longueur et une seule maille en largeur. La corde varie avec le pas. Le cylindre est parcouru dans le sens trigonométrique, avec t × G = N dirigé vers l'extérieur. Les témoins FLAT et FOLD reprennent les six positions de B5b et son orientation. Leurs mesures sont séparées de la série à rayon constant.

![Normales et corde](figures/01-geometry.png)

Pour φ = 1 mrad, G1 impose θ = φ N et G2 impose θ = φ sin(πs/L) N. T1 et T2 utilisent la même amplitude suivant t. Les quatre profils ont U nul. Six mouvements rigides, deux superpositions et quatre changements d'amplitude complètent les [seize champs prescrits](FIELDS.json) sur chaque géométrie.

| Lecture | Opération | Rôle |
|---|---|---|
| R0 | Variation et dérivée du directeur analytique, en coordonnées physiques s et z | Référence cinématique et intégrales de surface |
| R1 | Projection de la même rotation globale dans les bases de corde et dérivées des fonctions de forme | Mesure avant attache |
| R2 | Opérateurs liés, courbures et quatre rigidités élémentaires de la wheel B2a | Réponse discrète historique |
| R3 | Interpolation vectorielle des variations nodales du directeur, hors produit | Localisation de la perte de neutralité |

## 1. La neutralité se perd dans la projection sur les normales de facette

Dans R0, δd = θ × N. Avec θ = g N, la dérivée de θ donne −g G/R et celle de N donne +g G/R. Leur somme est nulle, même lorsque g varie. Les déformations de membrane, de cisaillement et de flexion sont donc nulles pour G1 et G2. R3 retrouve cette annulation. L'écart arithmétique résiduel est conservé dans les [mesures vectorielles](DIRECTOR_COMPARISON.csv).

Sur une corde de demi-angle h, la normale de facette est constante. Pour G1, les projections tangentielles en début et en fin de facette sont −φ sin h et +φ sin h. Les traces de cisaillement valent respectivement +φ sin h et −φ sin h. À la jonction, le saut sortant moins entrant est positif. La variation de directeur suivant G et le cisaillement brut sont ici égaux car U est nul. Leurs moyennes sur la bande s'annulent par symétrie. Les valeurs RMS restent mesurables.

| Profil | Niveau | Écart RMS de directeur × 10⁶ | Saut maximal × 10⁶ | γ RMS × 10⁶ | χ moyenne × 10³ m⁻¹ | χ RMS × 10³ m⁻¹ |
|---|---|---:|---:|---:|---:|---:|
| G1 | N1 | 23,61059 | 81,78949 | 23,61059 | −0,855871 | 0,855871 |
| G1 | N2 | 11,80777 | 40,90330 | 11,80777 | −0,855871 | 0,855871 |
| G1 | N3 | 5,90419 | 20,45272 | 5,90419 | −0,855871 | 0,855871 |
| G2 | N1 | 17,31898 | 81,78949 | 17,31898 | −0,537844 | 0,593564 |
| G2 | N2 | 8,42919 | 40,90330 | 8,42919 | −0,543113 | 0,602278 |
| G2 | N3 | 4,18493 | 20,45272 | 4,18493 | −0,544427 | 0,604463 |

![Écart de directeur le long de la bande](figures/02-director.png)

Chaque segment de cette figure a une pente régulière −φ/R par mètre de corde. Les traces aux limites des segments se décalent en sens opposé. Sur G1, la somme des variations à l'intérieur des M segments vaut −2Mφ sin h et celle des M−1 sauts intérieurs +2(M−1)φ sin h. Le défaut entre extrémités tend donc vers zéro. Le calcul historique de courbure utilise la pente dans chaque rectangle et ne contient pas ces sauts. La norme de cette dérivée par morceaux reste finie malgré la décroissance de la variation de directeur. Les traces sont comparées suivant l'axe global commun G. Aucune moyenne tensorielle entre facettes non coplanaires n'intervient.

## 2. La torsion persiste, le cisaillement décroît

Pour G1, ℓ = 2R sin h, donc χ = −2φ sin h / ℓ = **−φ/R** à tout niveau. Pour G2, le facteur vaut la moyenne des deux amplitudes nodales sur la corde. La torsion discrète tend localement vers −φ sin(πs/L)/R. Dans R0, la torsion de ces deux champs est identiquement nulle.

![Torsion signée et limites analytiques](figures/03-twist.png)

Le cisaillement suivant G est affine le long de la corde et indépendant de z. La composante suivant la corde est nulle. Dans ces conditions les attaches MITC restituent le champ brut. L'écart absolu maximal observé sur les deux composantes, les cinq géométries et tous les profils est **6,506 × 10⁻¹⁹**. L'apparition du terme est antérieure à l'attache. Cette propriété ne s'étend pas à toute interpolation. Le témoin FILTER de B5b reste un exemple de modification du cisaillement par MITC.

![Cisaillement brut et lié](figures/04-shear.png)

Pour G1, la RMS φ sin h / √3 est proportionnelle à ℓ. Les rapports d'énergie de cisaillement sous raffinement sont 0,250157 puis 0,250039. Pour G2, ils sont 0,236929 puis 0,246507. Ces valeurs tiennent compte de la variation d'aire. Les [ratios](RATIOS.csv) distinguent les ordres par division du pas angulaire et par longueur réelle de corde.

## 3. Énergies à domaine physique fixé

Intégrales en µJ sur toute la bande. Pour ces champs, la membrane et les courbures normales sont nulles. La torsion est incluse dans le bloc de flexion et ne se rajoute pas une deuxième fois au total. Le perçage correspond à la pénalisation historique de d, séparée des déformations physiques de R0.

| Profil | Niveau | Torsion | Cisaillement | Stabilisation de perçage |
|---|---|---:|---:|---:|
| G1 | N1 | 2,619019 | 7,723394 | 4,481387 |
| G1 | N2 | 2,619567 | 1,932061 | 4,487956 |
| G1 | N3 | 2,619704 | 0,483091 | 4,489599 |
| G1 | Limite discrète | **2,619750** | **0** | **4,490147** |
| G2 | N1 | 1,259669 | 4,155651 | 2,183840 |
| G2 | N2 | 1,297200 | 0,984592 | 2,229605 |
| G2 | N3 | 1,306699 | 0,242709 | 2,241196 |
| G2 | Limite discrète | **1,309875** | **0** | **2,245073** |
| G1 et G2 | R0 | **0** | **0** | Sans objet |

L'aire développée A₀ vaut 0,077695146795 m². L'aire facettisée Aₕ vaut A₀ sin h / h. Pour G1, la densité de torsion par unité d'aire facettisée vaut 33,718322 µJ/m² aux trois niveaux. Rapportée à A₀, elle évolue de 33,708919 à 33,717735 µJ/m². Cette petite hausse vient du rapport des aires. L'extinction du seul cisaillement ne restaure donc pas la neutralité énergétique.

![Énergies et coût de stabilisation](figures/05-energy.png)

Aucun coefficient de perçage n'a varié. À DDL fixés, le terme de torsion est déjà présent dans l'opérateur de flexion. La campagne ne prédit pas comment se redistribueraient les rotations libres d'une structure chargée.

## 4. Les témoins tangentiels produisent une réponse physique

Pour T1, le directeur continu varie de −φ G. Il n'y a pas de torsion et la RMS de cisaillement vaut 10⁻³. Pour T2, la variation est −φ f G et χ = −φ f′. La torsion change de signe à mi-longueur. Sa moyenne signée nulle masque une RMS non nulle.

| Indicateur | N1 | N2 | N3 | R0 |
|---|---:|---:|---:|---:|
| T1 · Écart RMS de directeur × 10⁶ | 0,83654 | 0,20916 | 0,05229 | 0 |
| T1 · Cisaillement en mJ | 13,83144 | 13,85172 | 13,85679 | 13,85848 |
| T2 · Écart RMS de directeur × 10⁶ | 10,45449 | 2,62163 | 0,65591 | 0 |
| T2 · Torsion RMS × 10³ m⁻¹ | 2,88468 | 2,89985 | 2,90366 | 2,90492 |
| T2 · Torsion en µJ | 29,75214 | 30,07220 | 30,15266 | 30,17952 |
| T2 · Cisaillement en mJ | 6,74025 | 6,88150 | 6,91727 | 6,92924 |

Les deux profils tangentiels ont les limites physiques prévues par R0 et un coût de perçage tendant vers zéro. Les termes correspondants sont explicités dans [la dérivation](DERIVATION.md).

![Rotation normale et rotation tangentielle](figures/06-tangential.png)

## 5. Pli physique et travaux croisés

G2 sur FLAT et FOLD reproduit exactement les DDL de PLUS de B5b. FLAT ne stocke que 0,374075 µJ en perçage. Sur le pli, les deux directeurs de bord varient suivant G de +40,894747 et −40,894747 millionièmes. Le saut orienté vaut −81,789494 × 10⁻⁶ et la torsion +0,000427936 m⁻¹. La torsion, le cisaillement et le perçage valent respectivement 0,163689, 1,930849 et 0,373449 µJ. La prescription d'une seule extrémité de chaque corde et le parcours horaire expliquent le facteur deux et le changement de signe par rapport au cylindre G1.

Pour ce pli, les deux normales sont physiquement distinctes. Les variations mesurées concordent avec l'oracle unilatéral. Les imposer à une surface lisse reviendrait à changer le modèle géométrique.

Les 5 120 travaux de bloc couvrent toutes les paires ordonnées. Ils sont comparés aux intégrales, à la polarisation et à leur transposée. Les termes croisés normal–tangent se compensent par symétrie sur la bande. Pour G1 et T2 sur N1, les sommes de modules locaux valent **15,99734 µJ** en flexion et **47,17558 µJ** en cisaillement, pour des sommes signées de −4,24 × 10⁻²¹ et −5,08 × 10⁻²⁰ J. L'annulation intégrée n'implique pas l'absence de travail croisé local.

[Travaux polarisés](POLARIZED_WORK.csv) · [Termes croisés par face](LOCAL_CROSS_WORK.csv) · [Statistiques](STATISTICS.csv) · [Traces](TRACE_JUMPS.csv) · [Énergies et densités](ENERGY_SCALING.csv)

## 6. Vérification et décision

Les **14 210 identités** sont satisfaites à 10⁻⁸. Le plus grand écart normalisé est 4,6674 × 10⁻¹⁰ pour le cisaillement de SUPER_G2 sur N3. L'écart brut de 1,133 × 10⁻¹⁶ J correspond à une référence de 2,4271 × 10⁻⁷ J. Les mesures de discrétisation entre R0 et R2 restent visibles dans les tableaux. Elles ne servent pas à juger la reproduction de l'opérateur historique.

| Hypothèse | Décision | Observation déterminante |
|---|---|---|
| H1 | CONFIRMED_IN_SCOPE | Annulation continue de G1 et G2 par dérivation totale |
| H2 | CONFIRMED_IN_SCOPE | Variation discrète non nulle sur les facettes, annulée par R3 |
| H3 | CONFIRMED_IN_SCOPE | Décroissance du cisaillement selon les deux lois gelées |
| H4 | CONFIRMED_IN_SCOPE | Deux limites non nulles de l'énergie de torsion |
| H5 | CONFIRMED_IN_SCOPE | Conservation du terme brut pour les profils étudiés |
| H6 | CONFIRMED_IN_SCOPE | Signaux tangentiels physiques distincts des profils normaux |
| H7 | CONFIRMED_IN_SCOPE | Reproduction du pli de B5b et cohérence des deux traces |
| H8 | PARTIALLY_SUPPORTED | Signature compatible avec B5a, causalité globale indéterminée |

### Limites pour Raasch et le produit

B5 conserve ses erreurs de déplacement de **16,9575 % et 40,8799 %**, sa variation inter-niveaux de **23,9224 %** et ses deux échecs à 2 %, malgré les bilans satisfaits et les états API acceptés avec WARNING. B5a attribue 93,33 % de la croissance de densité de perçage aux moyennes régionales. Le changement de transfert des couples au raccord et la persistance des sauts sont compatibles avec un couplage géométrique. Le champ imposé ici ne reproduit ni les translations ni les rotations d'équilibre du crochet. Une énergie positive sur un champ imposé ne détermine même pas le signe d'une erreur de flèche.

Le **FAIL brut de membrane N2 de B5a** est conservé à 6,4434 × 10⁻⁸ pour 10⁻⁸. La précision des champs physiques de Raasch reste `NOT_VERIFIED`, sa cause dominante `PARTIAL` et la récupération distribuée `NOT_VERIFIED_NATIVE_POST`. Les valeurs aux points de B5c proviennent de lectures élémentaires ou de reconstructions. La moyenne nodale non coplanaire reste incompatible.

Aucune incohérence d'implémentation avec les opérateurs plans historiques n'a été détectée. Une limite de leur représentation d'une surface lisse est établie sur les champs manufacturés. Aucune relation causale avec le candidat B4b n'est démontrée. Conserver MITC4 générique en **EXPERIMENTAL_ROUTE**. Aucune nouvelle formulation, aucune qualification et aucun développement B5d.
