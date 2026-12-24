# Intégration et audit des routes MITC4

[Sources au gel produit](https://github.com/emptiesvoid-cloud/QF_solver/tree/a334b82235fde9315cbe4e9a9be98cfd1b4004b7/src/solveur) · [Dérivation](DERIVATION.md) · [Essai unitaire](../../tests/unit/test_mitc4_transport.py)

## Décision de périmètre

La statique linéaire isotrope avec interpolation MITC emploie le transport. Un appel élémentaire direct sans type d’analyse correspond à cette statique. Le registre transmet explicitement le type du modèle lors de la construction pour assemblage et audit. Les branches non statiques et stratifiées conservent les transformations historiques. Elles ne bénéficient d’aucune nouvelle garantie sur un quadrilatère gauchi. Le calcul de la masse reste inchangé. Le code ne choisit jamais une route en fonction d’une flèche, d’un maillage, d’une référence ou d’une empreinte.

La fabrication de la transformation est unique dans [MITC4Element.calculation_map](../../src/solveur/elements/shell/mitc4/element.py). La méthode renvoie le repère, les coordonnées planes et la transformation complète. La méthode historique transform_dofs reste utilisable comme rotation pure. Les énergies résultent de la congruence de chaque bloc. Le retour des actions est implicite dans la transposée de cette même transformation.

## Inventaire

Chemins relatifs à [src/solveur](../../src/solveur). A désigne la rotation seule et T le produit AH. La colonne contrôle distingue les routes effectivement mesurées des inspections statiques.

| Route | Avant | Après | Grandeur et risque | Contrôle associé |
|---|---|---|---|---|
| elements/shell/mitc4/element.py, stiffness | A | T en statique isotrope MITC | K, couple manquant au nœud | A1 puis 14 géométries, colonnes et sondes |
| Même fichier, stiffness_components | A pour chaque bloc | T pour chaque bloc | Énergies, risque de perçage non transporté | BLOCKS.csv, partition, 4 sondes |
| Même fichier, projection et strain_matrices_local | Plan natif et B locaux | Inchangés, application à Tu | Éviter d’altérer les points d’attache du cisaillement | 13 points par témoin, comparaison des blocs |
| elements/shell/mitc4/adapter.py et elements/registry.py | Fabrique sans analyse | for_analysis transmet le contexte au seul adaptateur MITC4 | Éviter une modification dynamique implicite | Essai unitaire statique, modal, harmonique, transitoire et exclusions |
| core/assembly/assembler.py, deux chemins par lots, avec et sans cache | Fabrique simple | Fabrique contextualisée | Dispersion des 24 DDL physiques, aucune seconde application | Capture avant dispersion et comparaison des CSR sur NR3–6. Chemin de paire inspecté |
| core/audit.py, audit élémentaire | Fabrique simple | Même fabrique contextualisée | Rigidité locale différente de celle assemblée | Lecture du chemin et résultats des audits publics. Aucun changement de contrôle |
| post/stress.py, element_results et _mitc4_result | A u | T u via calculation_map | Déformations, N, M, Q et contraintes aux faces | A8 et 5 440 centres de NR3–6 |
| post/audit.py, _calculation_displacement | A u | Même T u | DDL publiés incohérents | A8 sur mouvements et sondes, unité et repère |
| post/shell_results.py et post/shell_nodal_frames.py | Champs centraux et repère commun B2a | Même convention après récupération | Moyenne de bases incompatibles ou champs créés à tort | Reconstruction tensorielle indépendante, E1 et toit |
| loads/integration.py, forces, pressions et tractions de bord | Points physiques, direction locale ramenée par Rᵀ si nécessaire | Identique | Double couple et mauvais bras externe | Comparaison du vecteur natif, oracles des charges NR3–6. Traction de bord gauchie inspectée seulement |
| core/constraints.py, réactions et bilans | DDL physiques, Ku−f | Identique | Retouche des réactions ou masquage d’un refus | Identité des réactions, torseur et résidu en lecture séparée |
| Masse, assemblage des paires et core/analyses/dynamic_reduction.py | A pour masse et dynamique, normale pour réduction | Identique | Inertie excentrée ou masse de perçage ajoutée sans dérivation | Masse à l’octet sur 14 faces, rigidités hors périmètre sur une face. Aucune réponse dynamique calculée |
| post/harmonic_shell.py et traitements modaux | Rotation seule | Rotation seule | Incohérence avec K dynamique | Inspection et test local de sélection |
| materials/laminate.py, couplage et plis | A et orientation matériau native | Inchangés | Couplage ou contraintes de pli non instruits | LaminateShellMaterial explicitement exclu, contrôle de carte sur un pli |
| Q4FullShearElement et géométrie de validation | A ou repère seul | Inchangés | Extension au comparateur ou aux critères de qualité | Carte locale et inspection |
| core/assembly/nonlinear.py et autres analyses | Aucune extension MITC4 non linéaire | Inchangées | Le bras infinitésimal ne dérive aucune tangente géométrique | Inspection, exclusion par contexte, aucun calcul non linéaire |
| elements/shell/mitc4/model.py et verification/mitc4_mechanical.py | Élément direct en statique | Défaut statique de la classe | Appel direct hors registre | Test de la classe, aucun lancement des suites de qualification |
| large/generic_distributed.py | Routes spécialisées hors MITC4 concerné | Inchangées | Extension distribuée non instruite | Inspection seule. Q12 natif reste NOT_VERIFIED_NATIVE_POST |

## Intégrité

Les modifications de la production portent sur sept fichiers. Les mécanismes de validation, les politiques du solveur, les seuils, les qualifications, les lois de matériau, la formulation MITC3 et les solides sont intacts. Le branchement supplémentaire de [development_autonomous.py](../../scripts/development_autonomous.py) est limité à la sous-commande locale l02-b4b. Les commandes L01 et les anciens enregistrements restent distincts. Les échecs de préparation figurent dans les reçus.
