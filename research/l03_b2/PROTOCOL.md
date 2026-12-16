# L03-B2 · Protocole prospectif

## Témoin et portée

La baseline produit est `6aef7a4064f8898ac47af9afa8ebb260a65f9050`. La référence de structure et la base modale viennent du commit scientifique B1 `602fc2e121ae290f62cc74f4eb636affd4cc13e2`. Le TET4, la densité, les appuis et la masse consistante sont repris à l’identique. Les seules additions au modèle sont trois charges nodales de (1, 2, −3) N sur UX, UY et UZ du nœud 1, et la configuration harmonique. Aucun amortissement. Les pôles de l’oracle et les quatre valeurs d’entrée sont conservés dans le gel.

La route `harmonic_response/modal_superposition` est choisie pour l’unique invocation publique, car le balayage renvoie le champ complexe complet et les coordonnées généralisées. La réponse directe est calculée analytiquement. Le code de la route `direct_frequency` est audité hors résolution. L’extraction de la base complète (trois modes) a lieu à l’intérieur de l’appel réduit sur les matrices 3 × 3. La route publique conserve la politique expérimentale native et ses gardes.

## Mesures et seuils

- Erreur complexe par DDL libre définie par |u−u₀|/|u₀|. Erreur d’amplitude selon la même échelle avec les modules. Limite 10⁻⁸. Pour u₀ nul, écart absolu maximal de 10⁻¹⁴ m.
- Phase en radians, écart circulaire minimal dans [0,π]. Limite 10⁻⁸ rad pour |u₀| supérieur à 10⁻¹⁴ m. Contrôle du signe réel pour chacun des douze résultats libres et des basculements H1→H2 en Y et Z, H3→H4 en X.
- Résidu r = (K−ω²M+iωC)u−f sur les DDL libres. Normalisation physique ‖r‖₂/‖f‖₂, avec ‖f‖₂ = √14 N. Erreur rétrograde normwise ‖r‖₂/(‖Z‖₂‖u‖₂+‖f‖₂), Z = K−ω²M+iωC. Les deux limites valent 10⁻⁸. Les gardes du produit et leurs autres dénominateurs sont relevés à part.
- Les charges modales et les coordonnées de la base native sont comparées par contractions à 10⁻⁸. L’appel est observé sans modification du produit. Le profilage permet de relever la base, les opérandes CSR et le retour de la projection interne. Les champs publics et les observations internes sont identifiés séparément dans les pièces.
- L’oracle indépendant et la reconstruction complète de B1 doivent concorder à 10⁻¹⁰. Inversions de signes, permutation, rotations de 37° et 113° avec critères 10⁻¹⁰ sur les déplacements, les charges et coordonnées transformées et le résidu normalisé. Les deux orientations du contre-exemple à une seule direction transverse doivent produire une réponse physique distincte. Ce test hors solveur porte sur la complétude du sous-espace.
- Réactions et efforts uniquement si le résultat les expose avec leur convention. La référence d’appui est le résidu global sur les DDL bloqués, avec ses termes inertiels. Qualification, analyses amorties et convergence sont hors mesure.

## Exécution

Un Job Object Windows plafonne le commit à 2 Gio avec budget cumulé 3 600 s et un fil BLAS. L’unique appel public est réservé par un fichier à création exclusive. Le profil relève les occurrences, dimensions et appels parents des conversions natives, ainsi que l’extraction modale interne. Le banc lit les coefficients creux en CSR et ne matérialise aucun opérateur natif. Les appels observés au-delà de 12 × 12 sont refusés avant conversion. Les analyses de l’oracle, de la seconde implémentation et du rejeu n’importent aucun solveur.

Les workflows GOV-030-C de la PR s’exécutent selon la politique du dépôt. Leurs reçus sont distincts du mandat local. Les mouvements de cible sont traités à l’intégration sans déplacer la baseline de la mesure.
