# Phase A · Bilan scellé avant les deux appels

Le fichier `phaseA.json` de SHA-256 `158d9a81a5ba539cebc6b629c85d91fb8e6c0b6f0e39d58f2a01c42c73a8ed01` inventorie le dossier `campaign/phaseA`. Zéro résolution, zéro factorisation globale. Les valeurs d’origine sont en lecture seule. La série 04 est complète. Les séries hors résolution 01 à 03 conservent dans l’ordre un défaut de préparation de l’inventaire, un rectangle d’aire nulle à l’extrémité d’une tranche de coin, puis une erreur d’import isolé du diagnostic croisé. Création préalable de l’inventaire, omission du fragment vide et déclaration du chemin du module ont résolu ces incidents. Aucun seuil modifié.

Les erreurs de cisaillement, les phases, les rotations et les tableaux B3b comparés par `analyse.py` sont reproduits avec écart maximal nul. Le contrôle distinct par les autres voies de calcul atteint au plus 2,12 × 10⁻¹³ en écart. La fermeture quadratique atteint 3,20 × 10⁻¹⁵, celle des partitions physiques 1,03 × 10⁻¹². La réintégration des charges et les contrôles des modèles réussissent. La réplique creuse issue des blocs élémentaires donne un écart relatif maximal de 2,87 × 10⁻¹⁶.

| État | Q relatif | part du premier anneau | résidu libre B1 | bord libre dyadique | intérieur libre dyadique | fraction absolue conservée en UZ libre |
|---|---:|---:|---:|---:|---:|---:|
| DAM40 | 74,8049 % | 10,5782 % | 9,5613e−10 | 4,3169e−13 | 9,4268e−10 | 5,671 % |
| AC40 | 31,1756 % | 92,8752 % | 1,0422e−9 | 1,9708e−12 | 1,0006e−9 | 5,228 % |
| COL40 | 107,3915 % | 10,4903 % | 1,6619e−9 | 1,7883e−12 | 1,6536e−9 | 4,306 % |

Les 569 DDL libres du bord et les 7 254 libres intérieurs ont le même dénominateur B1 par état. Les 295 DDL bloqués portent les réactions, avec résultante verticale +0,324227788 N. Les produits et sommes de Ku−f sont accumulés exactement sur les opérandes binary64. La dernière colonne compare les sommes des valeurs absolues des efforts internes UZ après et avant assemblage, avant soustraction du chargement. Les composantes restent consultables séparément dans `residual_zones.csv` et `support.csv`. Un bon équilibre ne suffit pas à contrôler Q.

Sur AC, w50 est dans [8,594 · 9,375] mm et w80 dans [16,406 · 17,188] mm. Les deux triangles d’un carré contribuent par leur moyenne pour 42,844 %, leur écart pour 56,067 % et leur variance interne pour 1,089 %. Les projections prescrites donnent 99,6578 % en damier sur DAM, 98,8484 % en colonnes sur COL, une part damier inférieure à 10⁻¹¹ sur AC. Pour AC, les rapports RMS bande 25 mm / intérieur de p, r et δ valent 0,582, 1,002 et 1,500. La stationnarité normalisée maximale reste inférieure à 1,2 × 10⁻¹⁶. Les coefficients, projections et compensations signées sont consignés par zone dans `rotation_zones.csv` et `term_zones.csv`. La phase A seule ne teste aucune loi de raffinement.

## Croisement à déplacement imposé

En passant de DAM à AC, ‖ΔK‖F / ‖K_DAM‖F vaut 0,33118 et 143 213 entrées diffèrent. Sur les DDL libres, ‖Δf‖∞ vaut 2,0784e−4, ‖ΔK u_DAM‖∞ vaut 1,0681e−3 et ‖ΔK u_AC‖∞ vaut 1,2703e−3. L’identité Δr = K_AC Δu + ΔK u_DAM − Δf est vérifiée exactement avant conversion des sorties. Les maxima ne sont pas additifs. Rapportés à ‖f_libre‖∞ de la connectivité testée, les résidus de AC(u_DAM) et DAM(u_AC) valent 1,70634 et 1,53810. Ces actions ne sont pas des équilibres. Leurs composantes bloquées ne sont pas des réactions d’appui en équilibre. Ces données ne séparent pas causalement les effets de ΔK et Δf sur Δu.
