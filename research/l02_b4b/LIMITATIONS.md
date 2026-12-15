# Périmètre et état des vérifications

**BLOCKED** pour la décision d’intégration. Le produit de la branche est expérimental. La qualification demeure inchangée. Les critères mécaniques et les associations par empreinte sont préservés.

1. Le périmètre intégré couvre la rigidité, l’audit et les résultats réels en statique linéaire isotrope MITC4. L’élément direct suppose cette statique par défaut. Hors de ce contexte, l’appelant doit conserver le contexte de son analyse. Aucune validation nouvelle de la masse, de la dynamique, des stratifiés, des grandes rotations ou des contacts.
2. Les modes rigides, le travail et le torseur sont vérifiés sur 14 géométries locales. Le noyau et le conditionnement positifs locaux n’excluent pas un mode d’assemblage, un verrouillage ou une mauvaise convergence sur une coque gauchie.
3. Les maxima bruts sur rotations unitaires décentrées restent documentés. Les quatre lignes de B4a sont archivées séparément des quatre lignes B4b. La factorisation rationnelle est un diagnostic d’arrondi postérieur aux mesures.
4. Le comportement sur les plaques et le toit renseigne la limite de bras nul. La consistance en membrane, flexion et cisaillement sur un ensemble de quadrilatères gauchis, l’effet des distorsions tridimensionnelles et le rôle de la stabilisation à l’échelle du modèle restent ouverts.
5. Les valeurs de conditionnement global enregistrées sont des indicateurs en coordonnées natives. Le rapport diagonal ne vaut pas nombre de condition. Le produit de la norme infinie de la matrice réduite par le rapport des normes du déplacement et du second membre estime une borne inférieure à la précision du résidu près. Aucune matrice inverse, densification, estimation itérative ni résolution auxiliaire.
6. Q12 distribué reste **NOT_VERIFIED_NATIVE_POST**. Les champs au centre et aux faces et les moyennes compatibles B2a sont les objets accessibles. Une moyenne indéfinie demeure absente.
7. Le conflit NR1/NR2 empêche la clôture de la non-régression et les deux mesures M2. La précision à 1 %, le bilan, la part de perçage, la réponse membranaire, le couplage, le conditionnement, la déformée et la distribution des réactions de la poutre après transport restent inconnus. M1 et M3 ne font l’objet d’aucun appel.
8. Processus et implémentations de contre-lecture sont distincts. Aucune indépendance de modèle ni d’auteur supplémentaire n’est revendiquée. La revue L01 de CI concerne son propre périmètre.

La seule décision requise de l’Owner pour poursuivre ce mandat concerne l’acceptabilité des conversions internes déjà documentées par B1. Une interdiction absolue implique de maintenir la phase C fermée. Une extension mécanique ou une modification des diagnostics nécessiterait un mandat distinct.
