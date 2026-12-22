# B5b · Protocole prospectif

## Question

À DDL prescrits, une rotation parallèle à la normale centrale est-elle neutre pour le cisaillement et la torsion de deux facettes MITC4 historiques ? Séparer la projection des axes, le gradient de rotation, l'interpolation MITC et le coût de perçage. Les amplitudes et résultats agrégés de B5 et de B5a sont connus avant le gel. Aucun déplacement de Raasch ne sert de condition d'essai.

## Périmètre et gel

Trois géométries, deux rectangles par géométrie, six nœuds, 36 composantes imposées. Ni charge, ni recherche d'équilibre, ni inversion ou factorisation du système assemblé. La seule distribution admise est la wheel B2a de SHA-256 `ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39`. Les sources de B4b sont exclues. Aucune variation de la loi, du coefficient, de la formulation ou des gardes. Les matrices locales et leur somme 36 × 36 servent uniquement aux produits directs et aux vérifications.

La première étape vérifie la provenance et prépare les entrées. Le premier scellement lie ce protocole, [les dérivations](DERIVATION.md), [les trois géométries](GEOMETRIES.json), [les champs](PRESCRIBED_FIELDS.json), la provenance et les sources de calcul. L'oracle scalaire est produit sans importer QF puis son résultat est scellé avant la première lecture des opérateurs. Les travaux hébergés sont séparés. Les Jobs locaux sont exclusifs, à un fil BLAS, 2 Gio de commit, avec reçus et contrôle d'extinction des descendants. Plafond scientifique cumulé de 1 800 s. Toute erreur d'identité ou de géométrie suspend la lecture native. Toute divergence reste publiée.

## Six familles, treize états par géométrie

Avec φ = 10⁻³ rad, les translations de référence ont l'ordre de ℓφ. L'ordre milliradian est compatible avec la cinématique infinitésimale et laisse une marge de précision en double. G est le vecteur +Z et z est centré à mi-largeur. Toutes les valeurs sont fixées en axes globaux.

| Famille | États | Prescription |
|---|---|---|
| C1 | ZERO | Toutes les composantes nulles |
| C2 | T_t, T_G, T_n, R_t, R_G, R_n | Trois translations ℓφ suivant les axes centraux. Trois rotations Ω de norme φ avec U = Ω × X autour du centre commun et θ = Ω partout |
| C3 | PLUS, MINUS, SUPER | ±φ n sur les deux nœuds intérieurs, rotations extérieures et translations nulles pour la perturbation. SUPER ajoute R_n à PLUS |
| C4 | DOUBLE | Deux fois PLUS |
| C5 | COMP | PLUS avec U = −φ z t aux six nœuds. Prolongement constant en direction longitudinale. Il impose a = b = 0 à la trace commune |
| C6 | FILTER | θ = φ (2z/B) t aux six nœuds, U nul. Contrôle positif de la capacité à détecter une modification par MITC |

C6 varie dans la largeur et est nul au milieu des génératrices. Il distingue le cas où l'attache modifie le champ brut du cas C3. C6 ne remplace aucun témoin. Les coefficients de chaque prescription suivent [la dérivation scalaire](DERIVATION.md). Toutes les paires ordonnées de ces états sont utilisées par bilinéarité. Les dérivées locales des opérateurs pour le calcul des actions n'ajoutent aucun état physique.

## Mesures et décisions arrêtées avant les mesures natives

Quatre points de Gauss, quatre milieux A, C, B, D, centre et quatre coins. Les deux traces de la génératrice commune sont lues en B de la facette entrante et D de la facette sortante. Saut = sortante moins entrante. Examiner aussi les deux extrémités. Les axes locaux sont déroulés en gardant G. La différence de deux variations de directeur est aussi conservée en axes globaux. Aucune moyenne nodale tensorielle.

L'objectif est 10⁻⁸ pour chaque confrontation. Pour un scalaire de référence non nul, diviser l'écart absolu par la valeur absolue de la référence. Pour un vecteur ou opérateur non nul, employer le quotient des normes infinies des composantes homogénéisées. Conserver les composantes brutes. Les zéros sont définis par les identités analytiques, sans seuil de basculement. Une identité d'annulation est évaluée comme zéro même lorsque deux intermédiaires indépendants arrondis ne s'annulent pas exactement.

| Grandeur théoriquement nulle | Échelle absolue fixée |
|---|---|
| Direction ou angle géométrique | 1 ou 1 rad. Prévol des longueurs à 10⁻¹³ m, aires et bases à 10⁻¹³ relatif ou absolu respectivement |
| Projection de rotation, spin, perçage, déformation, cisaillement, variation de directeur | φ |
| Courbure | φ/ℓ |
| Déplacement | ℓφ |
| Énergie et travail du bloc j | S_m = A D_m33 φ², S_b = A D_b33 φ²/ℓ², S_s = A D_s φ², S_d = A k_d φ² |
| Force ou couple du bloc j | S_j/(φℓ) ou S_j/φ. Pour le vecteur d'action, multiplier les forces par ℓ |
| Somme des blocs | Somme des échelles correspondantes |

Pour la symétrie et les différences de matrices, utiliser la congruence diagonale (ℓ,ℓ,ℓ,1,1,1) à chaque nœud et le maximum des valeurs absolues comme norme. Contrôler la somme contre la rigidité historique et contre une reconstruction indépendante. Les bilans par élément utilisent l'origine commune, les couples directs et les bras des forces. Les contrôles de linéarité, d'opposition et d'invariance au mouvement rigide visent les déformations, actions et énergies. Les rotations brutes d'un état superposé incluent son mouvement rigide. Aucun équilibre nul n'est exigé aux nœuds prescrits d'un état déformant.

## Hypothèses et règles

| Hypothèse | Signature pour CONFIRMED_IN_SCOPE |
|---|---|
| H1 | Les projections p, q, r de tous les profils concordent avec les rotations globales projetées et les signes des deux rives |
| H2 | Les deux valeurs liées et les sauts suivent la relation en a et b pour les profils prescrits, avec annulation au milieu commun de COMP |
| H3 | Les courbures vérifient les expressions signées et le rapport à corde fixe. La limite à rayon constant relève de la démonstration séparée |
| H4 | Sur FLAT, PLUS n'a que le perçage, strictement positif et conforme à son intégrale |
| H5 | Pour PLUS, MINUS, SUPER, DOUBLE et COMP, brut et lié coïncident et le terme plié existe avant attache. FILTER est effectivement modifié suivant l'oracle |
| H6 | Pour PLUS, le directeur lisse est invariant, les variations des deux directeurs de facette suivent les projections. La conclusion est cinématique |
| H7 | La causalité sur la flèche nécessiterait un contrôle d'équilibre indépendant exclu ici. Au maximum PARTIALLY_SUPPORTED si les signes ou lois de trace et les deux mesures RMS B5a sont compatibles |

Toute identité requise en échec entraîne NOT_SUPPORTED_IN_SCOPE pour la signature correspondante, avec ses écarts bruts. Une donnée inaccessible ou une lecture non validée entraîne INCONCLUSIVE. Une confirmation reste limitée aux témoins. Sans référence physique indépendante de Q ou Mxy, leur précision ne peut être promue.
