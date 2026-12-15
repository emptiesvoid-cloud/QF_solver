# L03-B1 · Protocole gelé

Le témoin est le blob Git `cefe3e5a590e871434deb9ff6610b6bc3dc71503`, fourni octet pour octet. La baseline de produit est `cd30baa31fab2b03cc5b22014ca873d4825efb22` (arbre `a94c06d7dadbf216556263033e35cc2a90b261d5`, arbre src `b60d0c3b331f5e320a0bf038f2606135c1926e44`). L'observation distante a précédé le fetch du 15 décembre 2026 à 18 h 39 UTC. Le gel couvre l'oracle, le modèle, le protocole et les critères ci-dessous.

## Décision de la porte A

Examiner les preuves #183 et #184, le run initial 49284142140 et les preuves L01 depuis la base vérifiée dans L03-A. Sélection prospective de la voie Windows/Python 3.13, wheel directe de la base 97dc84e, avec sa voie issue du sdist et le run initial comme lectures croisées. Vérifier la correspondance des sources et des fichiers utiles de la wheel directe avec une wheel de la baseline gelée. Vérifier les manifestes, les sommes des sorties, les imports, le modèle et la présence de toutes les composantes. Les opérandes peuvent être reconstitués par assemblage de l'unique élément et extraction des indices archivés si le chemin source, les statistiques d'audit et les rapports exacts des résidus corroborent cette lecture. Un transfert complet implique zéro appel public local. La branche mécanique conditionnelle requiert un prévol supplémentaire si le transfert échoue.

## Contrôles et limites

| Mesure | Règle prospective |
|---|---|
| Modèle et réduction | Bloc binaire identique au blob, 12 DDL, libres [3,4,5] dans l'ordre UX, UY, UZ du nœud 1, appuis exactement nuls dans les trois modes |
| Assemblage | Symétrie relative, erreur spectrale relative des matrices et erreur relative sur volume et masse physique ≤ 1e-8. M locale et réduite et K réduite positives. K libre a exactement six valeurs absolues ≤ 1e-10 fois sa valeur propre maximale et six valeurs positives au-delà, et satisfait les six tests de mouvement rigide à 1e-8 |
| Spectre | Trois valeurs strictement positives, fréquences croissantes au sens large. Erreurs relatives des valeurs propres et fréquences ≤ 1e-8. Mesurer aussi la pulsation, la séparation du doublet et l'écart au mode simple |
| Paires propres | Résidu indépendant norme de la différence divisée par la somme des normes. Dénominateur strictement positif et rapport ≤ 1e-8 pour les opérandes analytique et archivé. Reproduire aussi le rapport natif flottant et la fraction exacte native, avec seuil produit 1e-7 |
| Normalisation | Copie de chaque colonne divisée par sa norme de masse. Après contrôle, norme spectrale de G_M − I ≤ 1e-8 et rapport spectral de G_K − diag(λ oracle) à diag(λ oracle) ≤ 1e-8. Publier aussi les matrices brutes |
| Sous-espaces | 1 − MAC_M ≤ 1e-8 pour X. Projecteur Euclidien sur M^(1/2) span(Y,Z), écart spectral ≤ 1e-8. Résidus spectraux de projection ≤ 1e-8 pour X et YZ. Valeurs singulières, angles principaux, normes de Frobenius et projecteurs complets conservés |
| Invariance | Inversion d'un signe, permutation, rotation synthétique de 37° et inversion du mode simple. Écarts entre projecteurs ≤ 1e-8 et diagnostics de sous-espace contrôlés sur les cas transformés |
| Relecture indépendante | Formulation tensorielle par composantes, contractions en boucles, calculs en rationnels sur les entrées représentées, pulsations et fréquences à 80 chiffres décimaux. Même modèle discret pour les deux implémentations |

Les contrôles locaux n'utilisent que les tableaux 12 × 12 et 3 × 3, avec la matrice cinématique 6 × 12. Le transport des lectures utilise le Job Object Windows, une limite de commit de 2 Gio, au plus 1 800 s cumulées et un fil par bibliothèque BLAS. L'historique L01 conserve son budget et ses reçus d'origine. En transfert, aucune nouvelle analyse publique et zéro relance. Le mandat couvre ce seul élément. En L03-B2, les données seront disponibles sous forme de matrices, modes et projecteurs reproductibles.

Les trois contrôles de gouvernance de la PR se déroulent selon les workflows inchangés. Leur campagne CI est enregistrée séparément de L03-B1 comme en L03-A. La baseline scientifique reste distincte de toute tête d'intégration ultérieure.
