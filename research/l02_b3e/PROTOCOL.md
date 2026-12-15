# L02-B3e · Protocole prospectif

Mandat de diagnostic à 2 mm. Le [contrat](contract.json) fixe les versions, les critères et les plafonds. Le gel précède toute invocation TRACE. La phase imposée et les références MIXTE sont observées avant ce gel. Il ne s'agit donc pas d'une prédiction aveugle de l'interpolant.

## Porte A

1. Vérifier les deux inventaires Owner, les objets Git, les archives publiques et la wheel. Rejouer les quatre MIXTE sans résolution, lire les deux références B3d multi-termes par FMA, sans correction.
2. Contrôler l'oracle, les conditions naturelles, les charges et leurs moments, puis le travail continu. Garder les modèles historiques, ajouter uniquement les différences de rotations affines de [TRACE](BOUNDARY_CONDITIONS.md). Vérifier l'expansion, les indices retenus et le second membre sur le CSR historique sans factorisation.
3. Décomposer les erreurs de l'interpolant à condensation native et de MIXTE. Contrôler les matrices par sondage de toutes les colonnes, l'action et le travail virtuel. Une divergence significative d'assemblage suspend l'attribution.
4. Enregistrer les empreintes des modèles, opérandes et sources et la collecte des quatre nœuds. Vérifier les gardes et l'observateur. Toute incompatibilité de la route ou de l'oracle bloque TRACE. Pas de modification a posteriori des modèles.

## Invocations

Dans l'ordre AC40, DAM40, AC80, DAM80, une réservation exclusive par état, un appel `solve_model(model, enforce_policy=True)` par réservation. Aucune relance. La route est statique linéaire directe, SciPy automatique, paramètres vides, wheel B1. Un seul Job actif, 4 Gio de commit, 256 processus, BLAS à un fil, 1 800 s par Job dans 7 200 s depuis l'ouverture. Garder refus et sorties partielles. Absence de vecteur exploitable implique mesure indisponible. Aucun calcul mécanique global auxiliaire.

## Mesures

Employer la [solution continue](MANUFACTURED_SOLUTION.md) et les normalisations B1. La norme de Q est euclidienne, celle des moments pondère deux fois xy. Les charges et les intégrales utilisent Duffy Q8/Q12, les énergies natives la règle à sept points. Pour M et T, calculer sur les vrais DDL indépendants le rapport infini de Ku−f à max(‖Ku‖∞, ‖f‖∞) restreint aux mêmes lignes, avec longueur de 1 m pour les couples. Les bilans de force et de moment sont divisés par |Fz| et |Fz| × 1 m. Même garde produit de 10⁻⁷. Exiger séparément 10⁻⁸ sur résidu, force, moment, identité de travail et reconstruction de l'énergie, et égalité exacte des valeurs prescrites. Exiger les deux travaux, surfacique et total, à 2 % de la référence. Déclarer séparément les cinq objectifs de précision. Aucun statut API ne remplace un bilan.

Sur chaque triangulation et niveau comparer I→MIXTE, I→TRACE puis MIXTE→TRACE, au même point. Pour un départ A et une arrivée B, e = Q(A)−Q*, d = Q(B)−Q(A). Intégrer ‖e‖², ‖d‖², 2⟨e,d⟩ et ‖e+d‖² sans lissage. Fermeture relative sur la dernière intégrale non nulle à 10⁻¹⁰. Contrôler d par Q(B−A) et la reproduction indépendante à 10⁻⁹ de l'échelle exacte. Comparer les termes p, r, δ, les rotations et la stationnarité. Conserver les partitions et les projections B3c. Premier et deuxième anneaux natifs, bande commune d < 25 mm, intérieurs à 25 et 50 mm, cœur [0,25 ; 0,75] × [0,20 ; 0,60] m. Quatre carrés de coin de 25 mm et côtés hors coins. Profils sur fragments découpés, largeurs encadrées aux mêmes seuils que B3c. Gain global = 1−‖eT‖/‖eM‖. Gain de bande = 1−E(T,bande)/E(M,bande) pour E intégrale quadratique.

## Signatures quantitatives

- **H1** exige pour chaque AC un gain de bande ≥ 75 %, des bilans mécaniques recevables et une hausse positive de E intérieur ≤ 10 % du bénéfice de bande. Les réserves de résidu MIXTE restent explicites même si TRACE réussit.
- **H2** exige pour chaque AC une variation absolue relative de E de bande ≤ 10 % et une distance L¹ ≤ 0,10 entre les cartes des parts quadratiques par carré (chacune de somme 1). Entre ces signatures, décrire sens, taille et incertitude de l'effet. Une forte aggravation exclut tant la réduction que l'indépendance.
- **H3** demande sur les deux DAM une projection damier ≥ 90 % et un cosinus spatial signé des erreurs moyennes par carré M/T ≥ 0,90, pondéré par les aires. Conserver aussi les phases constante et colonnes, les parts intra et entre triangles.
- **H4** retient comme important un défaut relatif Q de I ≥ 10 % sur les quatre géométries. Un défaut de représentation ne suffit pas à identifier un bogue.
- **H5** déclare détectable une adaptation de norme ≥ 10 % de ‖eI‖. Un terme croisé négatif traduit une opposition. La compensation nette exige aussi que la somme du terme croisé et du carré de l'adaptation soit négative. Étudier les inversions régionales.
- **H6** exige des écarts ≤ 10⁻¹⁰ rapportés aux maxima de K et |K| |u| pour matrices et actions, et ≤ 10⁻⁹ du maximum de charge pour le test de travail virtuel continu. Exiger l'identité des matrices et charges archivées et TRACE. Les résidus finaux sont jugés séparément.

Toute conclusion dépend de la qualité des contre-vérifications. En cas d'échec du résidu TRACE, maintenir la mesure et la réserve. Aucune extrapolation du raffinement algébrique de B3d à TRACE. Aucune qualification.
