# Méthodes de reproduction et de correction

Le [protocole](PROTOCOL.md) fixe le calcul, les deux systèmes, l’arrêt, le budget et les comparaisons avant la première factorisation. Les [identités des matrices](MATRIX_PROVENANCE.md) décrivent les sources et les conventions.

## Phase A et audit

Reprendre les opérateurs en lecture de B1 et B3a, la quadrature et les partitions de B3c. Lancer `history.py` par `post_driver.py`. Les cinq jeux de déplacements, moments, cisaillements, énergies, résidus et décompositions sont comparés aux résultats stockés. Les tableaux de distance, anneaux et termes signés sont comparés octet pour octet. Les métriques numériques comparées et les actions dyadiques globales sont identiques. La comparaison des opérateurs à déplacement fixé retrouve les écarts B3c aux points natifs et de rigidité. Le scellé `history/review.json` est antérieur à toute correction. L’audit initial distingue l’action CSR globale, l’action CSR réduite et leurs versions dyadiques. Aucun bloc de rigidité mécanique n’est calculé ou assemblé dans cette phase.

Sur le système libre, avec r = b − Au, les erreurs rétrogrades publiées sont η∞ = ‖r‖∞/(‖A‖∞‖u‖∞ + ‖b‖∞) et η_c = max |r_i|/(|A||u| + |b|)_i. Un quotient avec ses deux termes nuls est pris nul. L’action exacte utilise les opérandes binary64 sans arrondir les produits ni les sommes avant la conversion du petit résidu. La seconde méthode emploie, pour chaque produit, sa partie haute et la partie basse obtenue par `math.fma`, sommées par `math.fsum`. Les valeurs finales coïncident bit à bit avec la sortie dyadique. Les maxima du résidu initial restent sur UZ à l’intérieur. La [table par DDL](RESIDUAL_ZONES.csv) distingue le pourtour et l’intérieur. Les coordonnées de chaque coefficient du résidu sont disponibles dans `audits/{état}/residuals.npz` en associant indices de nœud et géométrie native.

## Résolution bornée

Avec A la matrice réduite stockée, poser B = DAD et résoudre B y = D r, puis Δu = D y. Les facteurs creux sont réutilisés pour les trois substitutions par cas. Les corrections sont cumulées en gardant leurs termes binary64 séparés. Cela préserve le résidu du déplacement représenté par la somme. Le fichier `solution.npz` garde le déplacement initial, les trois termes, le déplacement arrondi, la correction cumulée et les résidus avant/après, avec DDL libres et prescrits. Les champs usuels de l’état corrigé sont rapportés sur le vecteur arrondi pour bénéficier des lecteurs B1 et B3c inchangés. Pour la décomposition fine, la correction est propagée directement comme un champ affine puis ajoutée à Q₀. Le résidu corrigé B1 du tableau principal est sur la somme des termes. Les valeurs d’un seul vecteur binary64 sont rapportées séparément.

## Propagation et recoupements

L’opérateur d’arêtes reconstruit γ suivant v=(RY,−RX) et la rotation intérieure stationnaire. La résultante est Q = Sγ. Les coefficients sont linéaires en w et rotations pour coordonnées et matériau fixés. Pour tester la linéarité, comparer l’évaluation de la différence et la différence des évaluations. La seconde méthode utilise, indépendamment, la géométrie covariante des triangles du lecteur B1, les liaisons MITC et le bloc de rotations internes de taille deux. Calculer ΔQ directement dans cette voie à chacun des sept points B3c et comparer ses coefficients et sa norme à la première. Les écarts dus aux arrondis sont distingués de l’effet mécanique. Le second processus compare également la totalité des métriques L² corrigées par une reconstruction indépendante, l’intégration des énergies, les largeurs, les phases et l’identité quadratique sur les triangles natifs.

d désigne la distance minimale aux bords. Les domaines, les bandes en mètres et les nombres de couches sont ceux de B3c. Le cœur est le rectangle [0,25 ; 0,75] × [0,20 ; 0,60] m. L’intégration est découpée aux diagonales natives et aux bandes de distance. Q12 applique la transformation de Duffy sur les morceaux, avec leurs aires positives. Les références et échelles B1 utilisent la norme d’erreur sur Q, les moments avec pondération tensorielle, le travail de la charge et la flèche. Dans l’identité de polarisation, E₀ et E_ref sont en N². L’interférence est 2⟨e₀, ΔQ⟩ et la perturbation propre est ‖ΔQ‖². Les quantiles de largeur w50 à w90 sont des intervalles de classes, pas des points optimisés.

L’indépendance porte sur deux processus, deux évaluations du résidu (entiers et FMA), deux constructions locales du champ (arêtes et matrices covariantes), et sur la comparaison d’une intégration géométriquement découpée à l’intégration sur les triangles. La pile numérique utilise le même NumPy et SciPy. La factorisation partage les composants SciPy et SuperLU possibles de la route native. Il n’y a pas de validation par un second modèle IA. Le modèle attesté est `gpt-6.2-sol`.

## Exécution

| Mesure sous supervision | AC80 | DAM80 |
|---|---:|---:|
| Chargement du système (s) | 0,064 | 0,075 |
| Factorisation (s) | 0,163 | 0,148 |
| Substitutions | 3 | 3 |
| Reconstruction et comparaison (s) | 8,366 | 8,389 |
| Pic commit Job, correction (octets) | 894 558 208 | 794 673 152 |
| Pic RSS échantillonné (octets) | 452 857 856 | 381 534 208 |
| Descendants actifs en sortie | 0 | 0 |

Les temps individuels des substitutions sont dans [RESIDUAL_HISTORY.csv](RESIDUAL_HISTORY.csv). Les commandes et reçus Windows authentifient les démarrages, fins, limites et scripts. La partie numérique a consommé environ quinze minutes murales, préparation et conditionnement de l’archive vérifiée compris, sur les 3 600 s autorisées. Les CI GitHub relèvent de l’intégration, distincte du budget scientifique.
