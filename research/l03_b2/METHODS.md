# Audit des routes du produit 0.3.0

## API et périmètre

La façade publique `qf_solver.load_model` → `qf_solver.solve_model` → `qf_solver.save_result` route `harmonic_response/direct_frequency` et son alias `harmonic_direct` vers `HarmonicResponseSolver`. Elle route `harmonic_response/modal_superposition` vers `ReducedHarmonicResponseSolver`. Les deux utilisent `frequency_grid`, dont la liste explicite `frequencies_hz` et la conversion ω=2πf. La route directe assemble le système physique K, M et C, puis résout le système complexe libre par SciPy à chaque fréquence. La route réduite prépare les opérateurs, extrait la base dans l'appel si nécessaire, résout l'impédance projetée et reconstruit les déplacements. La façade appelle la politique de vérification normale.

| Famille | Directe | Réduite publique |
|---|---|---|
| TET4, TET10, HEX8 standard, HEX20 | Route déclarée et implémentée | Expérimentale, matériaux élastiques isotropes |
| BEAM2 | Expérimentale | Expérimentale, matériau de poutre isotrope |
| MITC3, MITC4 | Expérimentales et périmètres particuliers | Refusées par la préparation modale |
| WEDGE6 | Descripteur expérimental harmonique et inventaire produit classant le direct harmonique candidat | Refusé par la préparation modale |
| HEX8-L1 expérimental | Pas de périmètre harmonique actif | Refusé |

Le descripteur est une déclaration, distincte des gardes de la route. La préparation réduite borne l’ensemble à TET4, TET10, HEX8, HEX20 et BEAM2 et exclut MPC, RBE et contact. L’audit recoupe le routeur, `compatibility/preflight.py`, les descripteurs et `prepared_dynamic_system.py`. Le prévol installé du TET4 accepte les deux méthodes, et renvoie le statut `EXPERIMENTAL_ROUTE` pour la méthode réduite. Les résultats d’inventaire par famille sont archivés dans `PREFLIGHT.json`.

## Charges, phases et amortissement

La route directe assemble des amplitudes réelles de modèle, qu’elle traite comme des phasors complexes à partie imaginaire nulle. Un signe négatif signifie une phase opposée à l’axe positif. La route réduite adapte ici ces mêmes charges par les canaux hérités et projette Φᵀf. Son objet interne accepte aussi des canaux complexes et des mappings par fréquence. La façade `solve_model` utilisée accepte le modèle et une identité source déclarée. L’identité de la wheel est prouvée séparément. La route réduite utilise des colonnes à normalisation massique et projette M et K. Par défaut, la route réduite reconstruit le champ complet si aucun sous-ensemble de sondes n’est demandé.

Les deux routes emploient +iωC, cohérent avec Re(û exp(iωt)). La phase de sortie réduite est l’argument absolu du déplacement sur chaque axe, renvoyé en degrés dans `frequency_response[].displacements`. La comparaison retire l’argument de la charge pour identifier les inversions individuelles. Une phase de déplacement nul reste indéfinie dans l’analyse scientifique.

Le direct classe l’amortissement physique Rayleigh par ses deux coefficients ou ses cibles lorsqu’elles sont admises par `dynamic_controls.py`. Le réduit accepte la projection de Rayleigh ou des ratios modaux prescrits qui suivent la règle des groupes dégénérés. Le mouvement de base uniforme est une option séparée de la route réduite. Les coefficients utilisés ici sont explicitement nuls. Aucun jeu de résultats amortis n’est demandé.

## Sorties et gardes

Le direct renvoie les déplacements complexes nodaux, des résidus et un audit. Sa récupération harmonique dédiée concerne les coques. Le réduit renvoie les déplacements réels et imaginaires, les amplitudes, phases et coordonnées généralisées, l’identité et les résidus. Ses champs de réaction indiquent l’indisponibilité des réactions retenues. La récupération distincte de contraintes réduites exige les objets `PreparedDynamicSystem` et `ModalBasis` compatibles remis à la fonction dédiée. L’étude lit seulement les sorties publiques de l’appel réalisé pour statuer sur la disponibilité des efforts et réactions.

Le seuil natif réduit pour l’erreur rétrograde est 10⁻⁸, dans l’espace réduit et, en base complète avec Rayleigh physique, sur le bloc libre. La garde de conditionnement de l’impédance mise à l’échelle avertit à 10⁻⁸ et refuse à 10⁻¹². Le code calcule le résidu réduit avec ‖Z_r‖_F‖q‖₂+‖g‖₂ et le résidu libre par la somme des normes des contributions séparées. Le direct utilise notamment le rapport entre le résidu libre et la norme du chargement. Les seuils de la présente étude sont enregistrés séparément.

## Traçabilité de l’étude

Pendant l’unique invocation publique, un profil Python observe les conversions creuses et leurs dimensions, l’objet de préparation, la base et la projection réellement calculée. Les lectures du CSR conservent uniquement pointeurs, indices et coefficients. Les méthodes natives gardent leur code, paramètres de garde et ordre d’exécution. La deuxième implémentation hors processus solveur applique les formules scalaires de Lamé et des contractions indépendantes avec la base modale archivée B1. Elle traitera le même modèle discret que l’oracle décimal.
