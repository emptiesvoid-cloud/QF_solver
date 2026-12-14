# L02-A1 ter — diagnostic algébrique des systèmes capturés

Les trois corrections à résidu et accumulation en multiprécision réduisent le défaut du système stocké jusqu'à 5,43×10⁻²³ pour B et 1,59×10⁻²⁷ pour D. Après arrondi composante par composante en binary64, les ratios natifs restent supérieurs au seuil de 10⁻⁷. La limitation du chemin statique reste donc ouverte. L'assemblage, l'API FEM et les historiques A1 n'ont pas été réexécutés.

La référence résout les nombres binary64 exacts, importés par leur rapport entier, avec LU mpmath et pivotement partiel sans hypothèse de positivité. Le résidu est recalculé par contraction CSR séparée. Les critères prospectifs sont satisfaits :

| Système | Résidu 80 chiffres | Résidu 120 chiffres | Accord relatif des solutions |
|---|---:|---:|---:|
| B | 1,0694e−71 | 7,8465e−112 | 1,1254e−74 |
| D | 8,3104e−73 | 6,4115e−113 | 1,3848e−75 |

Ces références sont contrôlées numériquement, sans borne rigoureuse certifiée. Les tableaux suivants sont des diagnostics des équations stockées. Les erreurs sont relatives à la solution 120 chiffres en norme 2. Le critère RAW utilise le résidu CSR natif et la limite 10⁻⁷. Le garde statique complet n'a pas été évalué.

| Cas et représentation | Corrections | Résidu multiprécision | Résidu exact après arrondi binary64 | Résidu natif après arrondi | Décision RAW | Erreur relative de déplacement |
|---|---:|---:|---:|---:|---|---:|
| B0 binary64 | 0 | 3,2962e−6 | 3,2962e−6 | 5,1264e−6 | REJECT_RAW | 1,8410e−6 |
| B3 binary64 historique | 3 | 4,7229e−6 | 4,7229e−6 | 5,1014e−6 | REJECT_RAW | 6,6548e−7 |
| B correction accumulée | 1 | 1,4916e−11 | 5,7616e−7 | 4,4257e−6 | REJECT_RAW | 3,4370e−12 |
| B correction accumulée | 2 | 4,9788e−17 | 8,4278e−7 | 4,6264e−6 | REJECT_RAW | 6,2779e−18 |
| B correction accumulée | 3 | 5,4339e−23 | 8,1600e−7 | 4,5822e−6 | REJECT_RAW | 1,1449e−23 |
| B référence 120 | — | 7,8465e−112 | 8,1600e−7 | 4,5822e−6 | REJECT_RAW | 0 |
| D0 binary64 | 0 | 2,9573e−7 | 2,9573e−7 | 6,1775e−7 | REJECT_RAW | 1,1543e−7 |
| D3 binary64 historique | 3 | 3,7848e−7 | 3,7848e−7 | 6,2851e−7 | REJECT_RAW | 1,0179e−7 |
| D correction accumulée | 1 | 1,3256e−13 | 6,1153e−8 | 4,3682e−7 | REJECT_RAW | 1,4917e−14 |
| D correction accumulée | 2 | 6,7536e−21 | 5,1368e−8 | 3,7525e−7 | REJECT_RAW | 1,8457e−21 |
| D correction accumulée | 3 | 1,5872e−27 | 5,1368e−8 | 3,7525e−7 | REJECT_RAW | 2,2752e−28 |
| D référence 120 | — | 6,4115e−113 | 5,1368e−8 | 3,7525e−7 | REJECT_RAW | 0 |

Les colonnes d'erreur des corrections concernent la représentation multiprécision. Après arrondi de la troisième correction, l'erreur relative vaut 4,73e−17 pour B et 3,96e−17 pour D. Les écarts de déplacement pondéré J7 des candidats historiques par rapport à la référence valent B0 +2,6890e−6 m, B3 +8,1294e−7 m, D0 −1,0660e−8 m et D3 +8,2961e−9 m. Ils décrivent uniquement les systèmes archivés.

La stratégie utilise une factorisation SuperLU binary64 par système, COLAMD, pivotage 1 et equilibration activée, réutilisée trois fois. Le résidu est évalué et l'accumulation effectuée à 80 chiffres. L'implémentation historique utilise spsolve pour chaque correction et son résidu binary64. Le total est quatre résolutions et factorisations de référence, deux factorisations de correction et six résolutions de correction. Les évaluations comptées séparément sont 28 contractions CSR multiprécision, dont 6 pour les seconds membres de correction, 14 évaluations dyadiques et 14 évaluations CSR natives. Les références arrondies en binary64 échouent au RAW, ce qui ne démontre pas l'impossibilité d'un autre vecteur binary64.

| Étape | Durée | Pic commit Job | Pic RSS échantillonné |
|---|---:|---:|---:|
| B 80 | 109,21 s | 108,4 Mio | 128,7 Mio |
| B 120 | 109,14 s | 112,1 Mio | 132,4 Mio |
| B corrections | 2,07 s | 96,9 Mio | 72,4 Mio |
| D 80 | 2,45 s | 53,6 Mio | 74,0 Mio |
| D 120 | 2,42 s | 53,9 Mio | 73,8 Mio |
| D corrections | 0,98 s | 83,1 Mio | 69,3 Mio |

Les six processus se sont exécutés séquentiellement, un fil BLAS, avec plafond de commit de 4 Gio, 256 processus et 600 s par étape. Aucun processus ne subsistait après chaque étape. Le budget total de 3 600 s a été respecté. Les hash et reçus sont dans [l'archive](evidence.zip), SHA-256 `1786bc3e083d74ba74af8580d33325136bd58988ea188c1f2757ee66df325e63`.

Limite de provenance : après le calcul, les deux scripts ont été reformatés avant leur archivage. Les empreintes du manifeste correspondent aux scripts exécutés, mais leurs octets d'origine ne sont plus disponibles. Les scripts publiés expriment les mêmes calculs mais ne permettent pas de vérifier ces empreintes d'exécution. Les preuves binaires d'entrée, les sorties et les reçus restent vérifiables. La contre-vérification Luna High n'a pas été effectuée : son identité d'exécution n'était pas vérifiée dans ce contexte.

La voie multiprécision mérite une spécification distincte couvrant représentation des déplacements, réaction et post-traitement. Un garde statique à évaluation précise doit être spécifié et validé séparément, sans emprunter direct_frequency. Aucun critère n'est modifié ici. Pour L02-A2, définir des maillages communs, des précisions et algorithmes comparables, une étude de convergence et un contrôle cinématique à charge réduite.
