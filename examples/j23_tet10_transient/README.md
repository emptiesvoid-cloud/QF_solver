# J23 TET10 · flexion transitoire sur le maillage J13

| Calcul Code_Aster | Couverture | Comparaison QF / Code_Aster | J23/Abaqus |
| --- | --- | --- | --- |
| **PASS** | **PASS** | **DESCRIPTIVE** | **NOT_RUN** |

La tentative 002 compare la réponse linéaire de deux solveurs sur le même maillage J13. Elle utilise la réponse QF archivée et le transitoire Code_Aster 18.1.0, terminé avec le code 0. Le [contrat historique J23](../../research/j23/transient_flexure_reference/contract.json) prévoit une comparaison descriptive. Les seuils prospectifs restent associés à leur campagne. Cet exemple porte sur la réponse discrète de J13.

## Modèle J13

La console suivant X mesure 2 × 0,1 × 0,1 m. La maille 8 × 4 × 4 compte 768 TET10 droits et 1 377 nœuds. Les 81 nœuds de X = 0 sont bloqués en translation, avec 3 888 DDL physiques libres. Le matériau isotrope a E = 210 GPa, ν = 0,30 et ρ = 7 800 kg/m³, pour une masse assemblée de 156 kg. L'état initial est au repos et l'amortissement est nul. La charge en bout est une impulsion triangulaire selon +Z, nulle à 0 et 20 ms, de crête 100 N à 10 ms. Son moment de pointe à l’origine du maillage est (5, −200, 0) N·m.

| Solveur | Élément | Intégration de la raideur | Intégration de la masse consistante |
| --- | --- | --- | --- |
| QF Solver | TET10 droit | Hammer4 | Duffy d’ordre 5 |
| Code_Aster 18.1.0 | TETRA10, modèle 3D | FPG5 | FPG15 |

Les deux solveurs utilisent Newmark à accélération moyenne (β = 1/4, γ = 1/2), 800 pas fixes de 0,1 ms jusqu’à 80 ms. Sur ces tétraèdres droits et avec un matériau constant, les intégrandes de raideur et de masse ont respectivement les degrés 2 et 4. Les règles intègrent les mêmes formes polynomiales sur des points différents. Les détails de transfert et de préflight sont consignés dans la [fiche Code_Aster](../../docs/verification/j23-code-aster-preflight.md).

## Sondes UZ

Les sondes globales signées sont en (1, 0,05, 0,05) m à mi-portée (QF 112, Code_Aster N113) et en (2, 0,05, 0,05) m au bout (QF 116, Code_Aster N117). Les 800 temps positifs sont appariés directement, sans interpolation ni réalignement. Les courbes de réponse se superposent à l’échelle de la figure. Les panneaux inférieurs montrent les écarts signés.

![Histoires UZ des deux sondes et écarts signés Code_Aster moins QF](data/sondes-uz.png)

Les maxima absolus d’écart sont 2,520e−13 m à mi-portée et 7,497e−13 m au bout. Les [800 paires UZ](data/sondes-uz.csv) conservent les temps natifs et les valeurs en mètres.

## Torseurs d’appui

Les vecteurs expriment l’action de l’appui sur le solide dans les axes globaux X/Y/Z. Aux DDL bloqués, `R = K u + M a − f`. La résultante est `Σ Rᵢ` (N) et le moment réduit à l’origine (0, 0, 0) est `Σ xᵢ,ref × Rᵢ` (N·m). Le rejeu exige un triplet fini par nœud d’appui à chaque temps positif et compare chaque huitième incrément, de 0,8 à 80 ms. Il vérifie l’égalité intégrale du doublon QF à 80 ms avant de le compter une seule fois. La tolérance d’appariement est de 1e−12 s.

Les [100 torseurs comparés](data/torseurs.csv) donnent QF, Code_Aster et Δ = Code_Aster − QF. Le RMS et le maximum de la norme euclidienne de Δ sont 3,961e−7 et 8,073e−7 N pour la force, puis 5,829e−7 et 1,180e−6 N·m pour le moment. Leurs dénominateurs vectoriels sont les crêtes des normes QF, 207,870728 N et 272,794027 N·m.

### Six maxima par composante

La dernière colonne rapporte le maximum d’écart absolu à la crête absolue QF de la même composante. Les valeurs signées et le RMS de Δ à pleine précision figurent dans le [tableau CSV](data/maxima.csv).

| Composante | Unité | Max. absolu de Δ | Temps (ms) | QF signé | Code_Aster signé | Crête absolue QF | Max. relatif |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fx | N | 1,13047e−8 | 69,6 | 0,052197619626 | 0,052197630930 | 0,116804642 | 9,67825e−8 |
| Fy | N | 9,42691e−8 | 80,0 | 0,711843746578 | 0,711843652309 | 1,39822173 | 6,74207e−8 |
| Fz | N | 8,03647e−7 | 78,4 | −51,699197281219 | −51,699198084865 | 207,867742 | 3,86614e−9 |
| Mx | N·m | 3,80703e−8 | 78,4 | −2,619850699842 | −2,619850737912 | 10,4642041 | 3,63815e−9 |
| My | N·m | 1,17418e−6 | 80,0 | 12,517054136574 | 12,517055310758 | 272,602145 | 4,30732e−9 |
| Mz | N·m | 1,12038e−7 | 80,0 | 0,308229671825 | 0,308229559787 | 0,407121907 | 2,75195e−7 |

## Rejouer depuis le dépôt

Le rejeu historique compare les réponses archivées sur deux sondes et 100 torseurs d’appui. Les [temps et déplacements](data/sondes-uz.csv), les [torseurs](data/torseurs.csv) et les [maxima](data/maxima.csv) sont les résultats publics de cette tentative. Les différences sont descriptives pour ce maillage et ce chargement. Le contrat J23 ne qualifie pas une autre route.

L’archive de la tentative 002 et les entrées externes ne sont pas redistribuées ici. Le script historique de rejeu dépend de cette archive et ne peut pas régénérer les résultats depuis ce seul dépôt. Le [manifeste](data/provenance.json) conserve les identités de provenance. La [matrice multi-modèles](../../docs/verification/campagne-multi-modeles-0.3.0.md#comparaison-transitoire-j23-avec-code_aster) décrit la portée en 0.3.0. La documentation publique de [code_aster](https://code-aster.org/en) présente le solveur externe.


La [notice sur les archives de rejeu](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md) précise les limites de diffusion et de vérification des pièces natives. Les résultats décrits ici conservent leur statut historique.
