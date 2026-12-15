# B5c · Protocole prospectif et décisions

[Oracle signé](DERIVATION.md) · [Dimensions et conventions](GEOMETRY.md) · [Géométries exactes](GEOMETRY.json) · [Champs globaux](FIELDS.json)

## Périmètre et ordre

Le prévol de provenance authentifie les archives, le commit de construction, les fichiers de la wheel et les entrées géométriques. Les résultats publiés de B5, B5a et B5b sont connus. Avant lecture des routines mécaniques historiques, sceller le présent protocole, la dérivation, les trois niveaux, les deux contrôles, tous les DDL, le superviseur, les deux implémentations de référence et le manifeste d'exécution. Enregistrer les prédictions fermées et la contre-lecture vectorielle avant l'évaluation native. Lier ensuite la lecture de la wheel et le traitement des écarts aux empreintes déjà scellées. Les heures locales sont fournies par la machine.

Seule la wheel B2a de SHA-256 `ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39` est recevable. Aucun import de la branche courante ni de B4b. Pas de charge, assemblage global, recherche de modes, factorisation, résolution, appel public, modification des gardes ou du coefficient. Uniquement des opérations élémentaires 24 × 24 et des intégrales sur les états prescrits. Temps scientifique supervisé cumulé limité à 1 800 s, commit par Job Object à 2 Gio, un fil BLAS et aucun descendant résiduel. Rejeu du même jeu d'entrées inclus dans le compte des exécutions locales. Les CI hébergées sont suivies séparément.

## Prescriptions prospectives

Les seize états sont fixés en coordonnées globales. Sur le cylindre, q = s/R, φ = 10⁻³ rad, f = sin(πs/L) et f′ = (π/L)cos(πs/L). Les deux zéros de bord sont exacts. La demi-onde évite l'aliasage sur les deux rectangles de contrôle. Les seuls champs dépendant de z sont les translations affines des mouvements rigides, représentées exactement avec une seule maille en largeur.

| Groupe | Prescriptions |
|---|---|
| G1, G2 | U nul et θ = φ N ou φ f N |
| T1, T2 | U nul et θ = φ t ou φ f t |
| TR_X, TR_Y, TR_Z | Translation Bφ le long d'un axe global, rotations nulles |
| RR_X, RR_Y, RR_Z | Ω de norme φ suivant l'axe global indiqué, U = Ω × X autour de l'origine, θ = Ω |
| SUPER_G2, SUPER_T2 | Ajouter à G2 ou T2 le mouvement rigide de rotation φ (1,−2,3)/√14 autour de l'origine |
| HALF_G1, DOUBLE_G1, HALF_T2, DOUBLE_T2 | Facteurs 1/2 et 2 appliqués à la rotation déformante |

La convention des témoins à deux plans et leur identification à PLUS pour G2 sont fixées dans GEOMETRY.md. Les rotations sont partagées aux nœuds. Les directeurs physiques du pli sont distincts. Aucun lissage interélémentaire. Les normes d'erreur des directeurs comparent des vecteurs XYZ. Les composantes tangentielles sont exprimées après transport dans les bases (t,G) correspondantes. Les résultats côte à côte incluent les dérivées par longueur de corde et en longueur développée. Le cisaillement et la torsion sont rapportés par mètre physique dans chaque représentation.

## Intégration et contre-lecture

R0 est calculé par la forme fermée puis indépendamment par les produits vectoriels avec la dérivée de N et la forme symétrique complète. R1 est lu avant attache dans la base historique. R2 vient des matrices élémentaires de la wheel. R3 est l'interpolation hors produit du vecteur nodal de variation de directeur, avec sa dérivée. Aucune énergie de remplacement n'est construite. La contre-lecture reconstruit les opérateurs utiles par polynômes sur rectangle et quadrature de Simpson, sans importer QF ni le premier oracle.

Pour les statistiques de champ, huit points de Gauss le long de chaque corde à mi-largeur. Les états déformants sont constants en largeur. Contrôle séparé des quatre attaches et des quatre points de Gauss du produit. Les deux traces unilatérales au milieu de chaque génératrice intérieure sont comparées sans mise en moyenne. La RMS est la racine de la moyenne des carrés, pondérée par la mesure physique. Les moyennes signées, les intégrales et les RMS sont publiées séparément. Les formules exactes de R0 et des moments d'ordre deux des champs affines priment pour les énergies. Les contractions matricielles, les intégrales fermées et les polarisations sont vérifiées pour toutes les paires de champs. Conserver les termes croisés par face, les sommes signées et la somme des modules des travaux locaux. Un travail local non nul peut s'annuler par symétrie du domaine.

## Normalisations avant observation

Le seuil de chaque identité de reproduction est 10⁻⁸. Les identités scalaires non nulles des lois de raffinement, les énergies propres non nulles et les travaux intégrés non nuls prévus sont contrôlés relativement à leur prédiction. Pour un champ non nul, écart maximal sur la face ou le profil divisé par la norme maximale de la référence de même unité. Les zéros analytiques sont identifiés par la famille, l'axe ou la symétrie, sans tester la petitesse de la mesure. Pour les contrôles d'annulation et les composantes d'un champ, employer les échelles fixes suivantes.

| Type | Échelle physique absolue |
|---|---|
| Axes, coordonnées, déterminant | 1, R et ℓB/4 respectivement |
| Variation de directeur, projections, membrane, cisaillement, spin, perçage | φ |
| Courbure et dérivée de directeur | φ/R |
| Énergie ou travail de bloc sur la mesure A | A φ² multiplié par Gₘe, D_b33/R², Dₛ ou k_d suivant le bloc |
| Action locale | Multiplier les forces par R, comparer les couples et forces ainsi homogénéisées à l'échelle énergétique de la face divisée par φ |
| Matrice | Congruence par diag(R,R,R,1,1,1) à chaque nœud, norme maximale du total |

Les identités de différence nulle, les formes polarisées par face et les annulations globales normal–tangent sont contrôlées par échelle de bloc. Le contrôle des travaux non nuls intégrés utilise la valeur exacte indépendante. Les lois de passage à l'angle moitié sont comparées aux **rapports exacts**. Les ratios et ordres observés ne sont publiés que pour les indicateurs à signal analytique non nul. Les autres sont indéfinis. Les écarts de discrétisation entre R0 et R2 restent des mesures, sans test de petitesse à 10⁻⁸. Aucun changement de seuil après lecture. Tout échec de reproduction est rapporté.

## Règles de décision

| Hypothèse | Signature pour CONFIRMED_IN_SCOPE |
|---|---|
| H1 | Les deux lectures du continu donnent des variations, dérivées et déformations nulles pour G1 et G2 aux trois niveaux |
| H2 | Pour G1 et G2, le vecteur de facette diffère de R0, sa RMS est positive et conforme à la projection. R3 est nul |
| H3 | Aux deux raffinements, les deux RMS de cisaillement normal et leurs énergies décroissent selon les formules de la dérivation |
| H4 | Torsion G1 signée −φ/R, RMS de G2 et énergies conformes aux lois à trois niveaux. Les limites analytiques de torsion sont strictement positives pour les deux champs |
| H5 | Pour les profils de la bande, le brut et le lié coïncident et le défaut normal apparaît dès R1. Aucune affirmation universelle au-delà de ces profils |
| H6 | T1 et T2 ont une variation physique non nulle et T2 une torsion non nulle en RMS. Les limites énergétiques physiques de ces profils vérifient R0 |
| H7 | G2 sur les deux témoins retrouve le saut, la torsion et les énergies de PLUS dans B5b. Le pli concorde avec le directeur physique unilatéral |
| H8 | Attribution causale hors périmètre. Au maximum PARTIALLY_SUPPORTED si les lois de saut et de torsion concordent avec les observations B5a et B5b, sinon INCONCLUSIVE |

Une contradiction mesurée sur une signature vérifiable conduit à NOT_SUPPORTED_IN_SCOPE, une partie seulement démontrée à PARTIALLY_SUPPORTED et une lecture indisponible à INCONCLUSIVE. Une identité de provenance invalide bloque la lecture native. Une erreur de reproduction inexpliquée suspend la décision mécanique. Le verdict principal est PERSISTENT_DISCRETE_DIRECTOR_COUPLING si H1 à H4 sont confirmées et les deux profils normaux gardent une énergie physique discrète strictement positive à la limite. VANISHING_COUPLING_WITH_REFINEMENT requiert l'extinction des deux contributions physiques pour les deux profils. FIELD_DEPENDENT_MIXED_BEHAVIOR est réservé à une persistance différente entre G1 et G2. Sinon retenir INCONCLUSIVE, ou BLOCKED si le prévol est irrecevable. Le coût de stabilisation est exclu de ce choix.
