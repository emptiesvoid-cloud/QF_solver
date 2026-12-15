# Repère de récupération nodale MITC3 et MITC4

Les champs nodaux représentent la moyenne arithmétique des valeurs au centre du quadrilatère ou au barycentre du triangle. Chaque élément incident fournit une contribution au nœud. Les résultats élémentaires, leurs points de calcul, les faces et les axes matériels des plis conservent leurs conventions locales.

## Conditions et base

Il faut une seule famille MITC et une référence de matériau et de section commune au nœud. Pour un stratifié avec direction de référence, cette direction globale fixe l’orientation du même empilement sur le plan. Sans direction de référence, les premiers axes locaux doivent aussi être alignés. Cette règle conservatrice écarte les empilements dont l’orientation élémentaire varie.

Les repères parents doivent être finis, directs et orthonormaux. La tolérance de géométrie est `10⁻¹⁰`. Elle s’applique au défaut maximal de la matrice de Gram, à la distance euclidienne entre chaque normale et la normale de référence, et à la distance au plan divisée par la plus grande distance entre le nœud et un sommet de l’élément. Le plan passe par le nœud. Une normale dont le produit scalaire avec la normale de référence est négatif donne le statut `opposed_normals`. Les autres désaccords géométriques donnent `non_coplanar`, y compris un quadrilatère gauchi inspecté à un nœud avec une contribution unique.

La normale de référence est le minimum lexicographique des normales parentes, renormalisé. Le premier axe tangent est la projection normalisée de l’axe cartésien le moins aligné avec la normale. Les axes à une distance de `10⁻¹⁰` du meilleur alignement absolu sont départagés dans l’ordre X, Y, Z. Le deuxième axe est le produit vectoriel de la normale par le premier axe. Les axes sont stockés en lignes dans `shell_recovery.axes`. Cette règle dépend de la géométrie et du tri des composantes, indépendamment de la numérotation des éléments. Elle donne exactement X, Y, Z sur une plaque XY de normale +Z.

## Champs publics

| Champ | Coordonnées | Unité SI et convention |
|---|---|---|
| `membrane_strain` | `[ε₁₁, ε₂₂, γ₁₂]` | Sans dimension. `γ₁₂ = 2 ε₁₂` |
| `curvature` | `[κ₁₁, κ₂₂, 2κ₁₂]` | m⁻¹. La torsion d’ingénieur découle notamment de `∂RY/∂x₂ − ∂RX/∂x₁` dans les opérateurs de flexion |
| `shear_strain` | `[γ₁₃, γ₂₃]` | Sans dimension. Vecteur tangent avec normale cohérente |
| `shell_top_von_mises`, `shell_bottom_von_mises` | Une valeur par face | Pa. Moyenne des scalaires de chaque face |

Le demi-cisaillement reconstruit les deux tenseurs symétriques avant rotation. La formule appliquée à chaque contribution est `A L Aᵀ`, avec `A = T[:2] F[:2]ᵀ` et les axes locaux en lignes dans F. Le vecteur tangent est multiplié par A. Les poids restent égaux. Les contraintes et les résultantes N/M/Q disponibles aux centres gardent leurs sorties élémentaires. Dans N/M et les contraintes, la composante xy élémentaire est tensorielle. Les contraintes de pli déjà exprimées dans leurs axes matériels restent dans ces axes. Le von Mises moyen conserve son sens historique et diffère en général du von Mises d’une contrainte moyenne.

Dans JSON, `shell_recovery` expose le statut, le repère, les axes, les conventions, le nombre de contributions et la méthode. CSV aplatit ces clés sous le préfixe `shell_recovery_`. La matrice des axes est une cellule JSON. Les noms et les dimensions des trois champs existants restent identiques quand la moyenne est définie. Leur signification change vers les axes affichés du repère tangent commun.

| Statut | Situation |
|---|---|
| `defined` | Contributions compatibles, axes et champs disponibles |
| `incompatible_families` | MITC3 et MITC4 au même nœud |
| `incompatible_sections` | Références de matériau ou de section distinctes, même si leurs paramètres coïncident |
| `missing_or_invalid_frame` | Repère absent, mal formé, indirect ou hors tolérance |
| `opposed_normals` | Normales de signe incompatible |
| `non_coplanar` | Pli, jonction non coplanaire ou quadrilatère gauchi hors tolérance |
| `incompatible_material_axes` | Stratifié à axes locaux divergents, sans direction globale commune |
| `mixed_shell_and_non_shell` | Contributions nodales de coque et d’une autre famille |

Pour ces sept statuts d’indisponibilité, JSON omet les trois champs et les deux moyennes par face. CSV laisse leurs cellules vides lorsque la colonne existe. Les indices des éléments concernés pointent vers les contributions locales préservées. Les résultats nodaux non coque continuent d’être calculés avec leurs seules contributions.

VTU expose les scalaires historiques de von Mises et, sur une grille qui contient des coques, les masques `HasShellTopNodalVonMises`, `HasShellBottomNodalVonMises`, `HasShellTopVonMises` et `HasShellBottomVonMises`. Une valeur de masque nulle indique une donnée absente, même si le champ numérique contient le remplissage zéro. VTU ne contient pas ces trois tenseurs ou vecteurs nodaux. Les champs distribués natifs aux points Q12 restent `NOT_VERIFIED_NATIVE_POST`. La récupération complexe du module `harmonic_shell.py` conserve son contrat d’alignement.
