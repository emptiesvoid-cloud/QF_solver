# L04-B-bis · Localisation native des points de Gauss

**Verdict scientifique proposé · `PASS_GAUSS_POINT_LOCALIZATION_FIX`.** La wheel candidate restitue les 24 positions terminales dans le maillage de référence, avec une erreur maximale de **8,01 × 10⁻¹⁷** rapportée au diamètre de l’élément. Le seuil gelé avant rejeu est **10⁻¹⁰**. L’écart historique reproduit indépendamment est de **33,5410196625 mm** en norme composante.

## Preuves historiques et quatre états

La tête de [#215](https://github.com/emptiesvoid-cloud/QF_solver/pull/215) est `4cef0cd1463fd3f9ca0507725b2807f8121756d1`. Les 45 pièces et l’index du ZIP public correspondent aux blobs de ce commit. Les 33 pièces indexées du ZIP Owner ont été authentifiées, dont les sources, la wheel, les commandes, les reçus et les journaux. Le rejeu des lecteurs L04-B a reproduit sept fichiers à l’octet près.

Les 24 entrées terminales proviennent de six TET10 et de quatre sites Hammer4 par élément. Les barycentriques sont, dans l’ordre des indices 0 à 3, `(a,b,b,b)`, `(b,a,b,b)`, `(b,b,a,b)`, `(b,b,b,a)`, avec a = (5 + 3√5)/20 ≈ 0,5854101966249685 et b = (5 − √5)/20 ≈ 0,1381966011250105. Le poids naturel vaut 1/24. L’oracle historique utilise la transformation affine par les quatre coins, puis la recoupe avec une interpolation P2 indépendante sur dix nœuds. Les anciennes coordonnées sont la moyenne des nœuds de chaque élément dans la configuration de référence.

| État | Sites comparés | Écart avant, en mm | Erreur normalisée candidate |
| ---: | ---: | ---: | ---: |
| 0,25 | 24 | 33,5410196625 | 8,01 × 10⁻¹⁷ |
| 0,50 | 24 | 33,5410196625 | 8,01 × 10⁻¹⁷ |
| 0,75 | 24 | 33,5410196625 | 8,01 × 10⁻¹⁷ |
| 1,00 | 24 | 33,5410196625 | 8,01 × 10⁻¹⁷ |

Les checkpoints donnent les déplacements imposés aux quatre rejeux. Pour chacun, les contraintes, déformations, F, J, états de matériau, poids et indices récupérés correspondent exactement au JSON de la relecture native archivée. Le terminal correspond aussi exactement aux résultats d’élément du JSON public historique après retrait du seul champ corrigé. Les relectures aux trois étapes intermédiaires sont de nouvelles restitutions, car l’export historique ne publiait les champs qu’au terminal. Les énergies figurent comme valeurs historiques dans la matrice. L04-B-bis les reprend sans réassembler les opérateurs ni recalculer les énergies globales.

La position actuelle est reconstruite séparément avec les déplacements nodaux. Au terminal, sa différence maximale avec la position de référence est de 2,5854102 mm. Le champ public `coordinates` demeure référentiel pour les tenseurs matériels comme pour les tenseurs spatiaux. Le CSV de preuve donne les deux oracles et les deux exports pour chacun des 96 sites-états. [Contrat de récupération](RECOVERY_CONTRACT.md) · [Comparaison des positions](GAUSS_POSITIONS_BEFORE_AFTER.csv)

## Régressions hors résolution

| Famille | Petites déformations | Total Lagrangien et J2 total Lagrangien | J2 corotation historique et corrigée |
| --- | --- | --- | --- |
| TET4 | Centroïde correct | Centre du site unique correct | Centre du site unique correct |
| TET10 | Positions déjà correctes | Centroïdes répétés corrigés | Centroïdes répétés corrigés |
| HEX8 | Positions déjà correctes | Centroïdes répétés corrigés | Centroïdes répétés corrigés |
| HEX20 | Positions déjà correctes | Centroïdes répétés corrigés | Centroïdes répétés corrigés |

La matrice couvre 20 combinaisons de route et de famille et vérifie 200 sites. Les résultats s’appliquent aux routes et éléments vérifiés. Les autres sorties centroïdales restent hors de la correction.

Cinq cas TET10 supplémentaires sondent un champ quadratique de déplacement imposé sur une géométrie droite, une géométrie non affine admissible, la permutation positive des coins (1, 2, 0, 3) avec réindexation des arêtes, une translation superposée et la règle cinq points. L’oracle analytique détermine F, J, Green–Lagrange, PK2 et Cauchy au site attendu. Le plus petit écart entre valeurs distinctes de PK2 xx pour Hammer4 est de 0,941 MPa, ce qui rend une permutation détectable. Le plus grand écart aux tenseurs analytiques normalisés est de 2,22 × 10⁻¹⁶. Une translation rigide pure complète les contrôles de corotation.

Les sorties JSON et le JSON imbriqué dans le CSV ont été relus et comparés champ par champ. La valeur de tous les champs autres que les positions d’intégration est identique après sérialisation des deux wheels. Les CSV nodaux et VTU sont identiques à l’octet près. Le VTU donne le maillage de référence, les déplacements et des agrégats, selon son contrat. [Matrice et environnement](REGRESSION_MATRIX.json)

## Supervision, wheel et portée du verdict

Le rejeu installé sous CPython 3.13.1 a vérifié 557 modules. Les 15 reçus historiques totalisent 46,09 s et culminent à 138 670 080 octets de commit de Job. Le contrôle terminal comparait `pythonw.exe` et `python.exe`. Le compte historique de trois processus est conservé. Voir [PR #218](https://github.com/emptiesvoid-cloud/QF_solver/pull/218) pour la correction de localisation bornée. Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.

Le mandat local a consommé zéro résolution globale, zéro appel public de résolution, zéro factorisation ou densification globale ou réduite et zéro relance C48 ou F36.

| Question | Verdict conservé ou proposé |
| --- | --- |
| Localisation native sur les routes vérifiées | `PASS_GAUSS_POINT_LOCALIZATION_FIX` proposé |
| Mécanique du cube affine L04-B | `PASS_NATIVE_NONLINEAR_AFFINE_BENCHMARK` conservé |
| Qualification générale du post-traitement non linéaire et transfert C48 | `NOT_DEMONSTRATED` |
| Précision entre trajectoires C48 | `FAIL` |
| Quadrature non affine L04-A | `PARTIAL` |

La clôture bornée proposée de L04 pour 0.3.0 porte sur la mécanique du témoin affine et la correction de la localisation vérifiée. Le dossier scientifique #215 garde son verdict historique `PARTIAL` sur la récupération telle qu’elle était publiée.


**Portée des documents publics.** Consulter [`EVIDENCE.md`](EVIDENCE.md). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`SUPERVISION_DIAGNOSTIC.md`](SUPERVISION_DIAGNOSTIC.md)
