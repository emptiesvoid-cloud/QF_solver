# Provenance des matrices et opérateurs

La cible observée de `origin/0.3.0` était `69841812d1f9c9f76eec5a017dff1a72c1cbe530`. La branche de travail `work/0.3.0-l02-b3d-mitc3-algebraic-uncertainty` part de cette tête. La preuve scientifique B3c de référence est `52f665e989e235a2cc8b7aea87e94f151e7fa853`, indépendamment de la fusion de sa PR. [Sources B3c](https://github.com/emptiesvoid-cloud/QF_solver/tree/52f665e989e235a2cc8b7aea87e94f151e7fa853/research/l02_b3c)

| Objet | SHA-256 ou contrôle |
|---|---|
| Archive Owner B3c | `9eaecc1ddef3ea5bba2d618bfde9993f544d6efda5e699d9996b1f0707b28255`, égale au fichier compagnon. 925 entrées et tous les membres du manifeste vérifiés. |
| Archive publique imbriquée B3c | `1ccf6f0a0d43ba1a49808be044d7f014404a8807ef5cad30c41bc37ed07a0c7f`. 552 fichiers vérifiés. Les 110 fichiers publics B3c concordent aussi avec les objets Git de sa tête scientifique. |
| Manifeste B3d employé pour les deux factorisations | `9350ba33af8bf96b0157505ecde4c5fdc3e050f0a7bc90d2c334244f4c9b6bfd`. Tête de gel corrigée `d50e9ada0`. [Liste des empreintes](EXECUTION_MANIFEST.json) |
| Superviseur Windows | `b87e9acfdc96fe808cc0ed80214e64dc73db318afa1d3a064bfe688f4a3ec1f1`, identique au superviseur utilisé dans B3c. L’adaptateur et les limites sont enregistrés dans le journal et l’horloge de campagne. |

Les documents, séries d’état, tranches, anneaux et termes demandés proviennent de `public/research/l02_b3c` du ZIP Owner. Leurs empreintes et compteurs sont dans `intake.json`. Le lecteur a contrôlé le manifeste interne de B3c, les identités Git et les archives associées avant le banc de correction. La copie de la pile numérique dans un environnement isolé préserve les versions Python 3.13.1, NumPy 2.2.6 et SciPy 1.15.2, sans installer QF. Le fichier d’entrée `intake.json` détaille les 4 049 fichiers d’environnement copiés et vérifiés à l’octet.

| État | Racine des opérandes dans l’archive publique B3c | Résultats de l’opérateur |
|---|---|---|
| AC40 | `prior/campaign/AC` | `campaign/phaseA/AC40` |
| AC80 | `campaign/AC80` | `campaign/phaseB/AC80` |
| DAM40 | `history/campaign/MITC3-T2-N3` | `campaign/phaseA/DAM40` |
| DAM80 | `campaign/DAM80` | `campaign/phaseB/DAM80` |
| COL40 | `prior/campaign/COL` | `campaign/phaseA/COL40` |

Dans chaque racine, `K.npz` est la rigidité native globale, `reduced.npz` la rigidité réduite et `transform.npz` l’injection des DDL libres dans l’espace complet. `primary.npz` contient coords, connectivité, ordre nodal, DDL, f, u, second membre réduit, décalage d’appuis, efforts internes et réactions. `native-fields.npz` contient les points natifs et les repères tournés. L’audit a comparé bit à bit les matrices, le vecteur source et les champs aux originaux du ZIP Owner sur les deux états fins. Le manifeste B3c et son inventaire lient également les trois états historiques.

Pour chaque état fin, K est 31 590 × 31 590, A est 31 007 × 31 007, avec 583 DDL prescrits à zéro. La transformation est un sélecteur CSR unitaire. Les charges réduites reproduisent les `rhs` d’origine, y compris le terme K_fc u_c nul ici. A = (K_ff + K_ffᵀ)/2 exactement. L’écart maximal en valeur absolue entre K_ff et A est 1,4901e−8 pour AC80 et 1,5461e−11 pour DAM80 sur les coefficients natifs. Cela distingue les deux résidus utilisés. K et A comptent respectivement 652 002 et 638 349 entrées stockées pour AC80, 613 031 et 599 393 pour DAM80.

`element_matrices.npz` conserve les blocs condensés 18 × 18 et leur affectation. `actions.npz` conserve les actions natives de ces blocs et leurs charges compatibles. Les 20 480 rotations internes condensées ne font pas partie du système réduit externe. Leurs opérateurs sont reconstruits par les relations B3a et les lignes covariantes B1 sur les mêmes repères. `operator.npz` conserve les sept points mécaniques par élément, Q, poids, rotations internes et Q aux centres natifs. `fields.npz` conserve les dérivations p, r et δ. Les références analytiques B1, quadratures Q12/Q8 et partitions B3c sont dans les sources scientifiques gelées à l’intérieur de l’archive. Les 18 DDL de coin suivent l’ordre UX, UY, UZ, RX, RY, RZ par nœud. Les champs sont rapportés dans les axes globaux et utilisent v=(RY,−RX).

La composition d’actions des blocs sur Δu est faite en précision dyadique. Elle ne construit aucune matrice globale. L’écart énergétique local-réduit sur Δu vaut 1,61e−10 en relatif pour AC80 et 8,70e−12 pour DAM80. Les deux valeurs sont cohérentes avec les faibles écarts archivés de K et des blocs et avec leurs arrondis. Ce contrôle ne remplace pas un audit de justesse de l’assemblage historique.
