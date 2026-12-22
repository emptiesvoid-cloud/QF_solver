# Coques MITC3 et MITC4 dans QF Solver 0.3.0

Texte proposé pour la future release, sous réserve de décision documentaire de l’Owner.

## Choisir une famille

| Situation | Appui disponible | Conséquence pour l’utilisation |
|---|---|---|
| Plaque isotrope plane et régulière proche des témoins, flèche, moments et cisaillement requis | MITC4 a atteint les cinq objectifs à 2, 20 et 200 mm sur le rectangle sinusoïdal 40×32 vérifié. | Privilégier MITC4 pour ce type d’observables et contrôler les différences d’appui, de charge, de matériau et de maille par rapport aux témoins. |
| Modèle triangulaire avec membrane affine ou intérêt principal pour la flèche et les moments | MITC3 vérifie les patchs membranaires B1 et les tests de flèche, travail et moments des plaques régulières N3 étudiées. | Examiner les moments et déplacements dans leur périmètre. Une étude de sensibilité à la triangulation et une référence indépendante sont indispensables si Q commande le dimensionnement. |
| Plaque plane à quadrilatères distordus | MITC4 a satisfait les cinq critères sur le modèle exact E1 à 20 mm, 40×32 et bords inchangés. | Reprendre la géométrie scellée pour revendiquer cette preuve. Comparer les autres perturbations à une référence indépendante. |
| Coque courbe facettisée | MITC4 Scordelis–Lo 40×40 satisfait les deux UZ signés enregistrés. MITC4 20×20 et MITC3 aux deux niveaux échouent à ce critère. | Comparer les forces nodales, les appuis, les positions de lecture et les axes aux références. Pour un autre toit, vérifier les observables requises sur son propre modèle. |
| Quadrilatères gauchis | La route historique a refusé les quatre cas MITC4 de la poutre pré-vrillée au contrôle de moment. | Traiter un refus comme une absence de résultat public utilisable. Employer une formulation et une référence validées pour la géométrie physique. |
| Torsion et couplages de coque courbe | MITC4 échoue sur Raasch. Sur une bande cylindrique imposée, un terme de torsion discret persiste sous raffinement pour des rotations normales. | Une comparaison indépendante des déplacements et des efforts est indispensable. Vérifier la robustesse au maillage, la géométrie de référence, le type de charge répartie et la précision des champs près des raccords. |

## Lire les résultats

Le statut générique est `EXPERIMENTAL_ROUTE`. Les décisions `QUALIFIED_BOUNDED` concernent les modèles et les observables nommés par leurs empreintes. L’adoption Scordelis–Lo est limitée à deux déplacements verticaux signés. Les réactions, rotations, efforts de section et la convergence du toit restent hors de cette adoption.

Un retour d’API, des bilans satisfaits ou un JSON relu correctement établissent des contrôles différents de la précision mécanique. À 2 et 20 mm, le cisaillement MITC3 dépasse 10 % dans les deux cas B1 étudiés, malgré l’accord en flèche et en moments. Une comparaison aux seuls centres peut sous-estimer l’erreur distribuée. Pour les plaques de 200 mm, la référence est Reissner–Mindlin. Une comparaison tridimensionnelle est nécessaire si le comportement dans l’épaisseur est déterminant.

### Post-traitement

- Lire les résultats élémentaires aux centres et aux faces contrôlés avec leurs repères parents et leur convention de signe. Les reconstructions Q8/Q12 des études sont des évaluations hors ligne. Les champs natifs distribués conservent `NOT_VERIFIED_NATIVE_POST`.
- En nodal, vérifier la compatibilité des contributions et identifier le plan tangent commun avant de comparer les composantes. Entre facettes non coplanaires ou sections incompatibles, les moyennes restent indéfinies. Utiliser les contributions élémentaires avec leurs axes.
- En JSON/CSV, vérifier le statut, le nombre de contributions et les repères. Dans le VTU relu en B2a, utiliser les masques de présence des scalaires de face. Un champ absent ne vaut pas zéro. Les tenseurs et vecteurs nodaux de coque sont absents de cette sortie VTU.
- Pour les stratifiés, l’harmonique complexe, la dynamique, les non-linéarités ou les champs d’efforts locaux à enjeu, consulter la route et les décisions propres au cas. Les témoins isotropes statiques de L02 ne définissent pas ces capacités.

Les limites et leurs seuils sont détaillés dans le rapport scientifique. [Rapport de clôture](SHELL_FINAL_REPORT.md) · [Matrice MITC3](MITC3_QUALIFICATION_MATRIX.csv) · [Matrice MITC4](MITC4_QUALIFICATION_MATRIX.csv)
