# L02-B4c · Stabilité numérique non certifiée

**NOT_CERTIFIED.** Ni rang numérique global ni borne strictement positive fiable du bas du spectre des matrices archivées. Aucun quotient négatif parmi les essais. L’absence de direction négative échantillonnée n’exclut pas un défaut ailleurs.

## Échelle et assemblage

Les DDL comparés sont q = (u, Lθ) répétés par nœud. La matrice homogène est S = Dᵀ K D, D = diag(I, I/L), en N/m. Les résultats changeraient avec cette métrique. La géométrie, les charges et les appuis sont inchangés.

| Mesure | K₀ | K₁ |
|---|---:|---:|
| Ordres complet / réduit | 1 470 / 1 440 | 1 470 / 1 440 |
| Coefficients non nuls complet / réduit | 67 382 / 66 180 | 67 391 / 66 204 |
| Dissymétrie relative complète / réduite | 3,77 × 10⁻¹⁷ / 0 | 3,77 × 10⁻¹⁷ / 0 |
| Lignes nulles / composantes connexes, chaque graphe | 0 / 1 | 0 / 1 |
| Plus grande / plus petite diagonale réduite | 4,1044 × 10⁷ | 4,1029 × 10⁷ |
| Norme infinie réduite, N/m | 9,18406 × 10⁹ | 9,18437 × 10⁹ |
| Borne inférieure observée de κ∞ si inversible | 6,458 × 10⁸ | 1,286 × 10⁹ |

Pour chaque essai q, κ∞ ≥ ‖S‖∞ ‖q‖∞ / ‖Sq‖∞. Les maxima sont des bornes inférieures par échantillonnage, sans ordre démontré entre les deux conditionnements. Les diagonales et la connectivité ne suffisent pas à établir la positivité.

## Essais et limites de Ritz

Les 22 sondes sont les quatre déplacements, leurs deux différences et les seize champs synthétiques prévus au [protocole](PROTOCOL.md). Les quotients de Rayleigh des champs archivés, en N/m, se comparent à champ fixé.

| Champ | K₀ | K₁ |
|---|---:|---:|
| FY u₀ | 100,983 | 60,677 |
| FY u₁ | 93,072 | 41,926 |
| FZ u₀ | 67,103 | 34,019 |
| FZ u₁ | 72,904 | 31,705 |

Le banc itère quatre directions à partir des deux champs du système, d’une torsion et d’un champ de perçage. Le résidu préconditionné par la diagonale est orthogonalisé deux fois. Les problèmes de Ritz ont au plus 12 coordonnées. Les produits sont mémorisés et combinés. Le compteur par matrice réduite atteint 22 + 4 + 219 × 4 = 906 pour 220 lectures, sans inverse, factorisation globale ni densification. Les contrôles indépendants procèdent par actions locales sur les vecteurs enregistrés, sans réitération.

| Opérateur | Quotients finaux, N/m | Résidus relatifs correspondants | Directions convergées |
|---|---|---|---:|
| K₀ | 7,1461 · 7,2735 · 20,4926 · 20,9899 | 9,26 · 26,46 · 83,99 · 114,76 | 0 |
| K₁ | 7,1387 · 7,2905 · 20,5312 · 22,3068 | 3,11 · 73,19 · 99,13 · 174,89 | 0 |

Les deux premières directions sont sous 8 × 10⁻¹⁰ de ‖S‖∞, devant le seuil descriptif de 10⁻⁸. Leurs fractions de perçage atteignent 89,84 % et 90,38 % pour K₀, 89,87 % et 90,31 % pour K₁. La flexion et le cisaillement fournissent chacun environ 5 %. Les deux autres directions sont mixtes, avec 43 à 45 % de perçage. Les cosinus principaux entre les deux premiers sous-espaces d’essai sont 0,999965 et 0,999665. La norme de la projection euclidienne dans ces deux directions rapportée à la norme du champ vaut 6,07 % et 6,02 % sous FY et FZ pour K₀, 8,43 % et 7,90 % pour K₁. Ce rapport n’est pas une part de compliance.

Le critère ‖Sq − λq‖₂/(|λ| ‖q‖₂) ≤ 10⁻⁶ échoue partout. Le signal est commun aux deux opérateurs. Il ne prouve ni l’apparition d’un mode nouveau, ni un mode parasite, ni une instabilité. La figure 8 a été écartée pour cette raison. Voir [historique](RITZ_HISTORY.csv), [sondes](RAYLEIGH.csv) et [mesures](spectral.json).

## Noyau idéal et matrice numérique

L’argument suivant suppose les opérateurs exacts, des facettes planes projetées régulières non dégénérées, des lois et poids strictement positifs, et les quatre points d’intégration natifs. Les 384 classements élémentaires donnent chacun 18 directions positives et six nulles au seuil homogénéisé. Le raisonnement idéal explique la propagation des contraintes.

1. Une énergie nulle impose une déformation plane nulle aux quatre points pour (u,v) et pour le champ (q,−p) des rotations de flexion. Après multiplication par det J, les dérivées des champs bilinéaires ont des numérateurs affines en coordonnées naturelles, le terme mixte se compensant. L’annulation est donc identique. Chacun de ces deux champs est un mouvement infinitésimal rigide du plan.
2. Le cisaillement lié nul aux quatre points impose ses quatre valeurs d’arête nulles. L’intégrale le long du contour de (q,−p)·dx est alors nulle, car les incréments de w se compensent et le milieu intègre exactement la trace affine de ce champ. L’aire non nulle impose un rotationnel constant nul. Ainsi (q,−p) est constant et w est affine dans le plan.
3. Le perçage nul impose r égal au spin constant aux quatre points et par interpolation partout. On retrouve les six modes de la facette plane. Le retour par T₁ donne les rigides physiques, le retour par T₀ ceux de la projection.
4. Dans les deux cas, la rotation globale est constante sur une facette d’énergie nulle. Un nœud commun impose la même rotation à ses voisins. L’encastrement l’annule sur la composante connexe. Les translations alors constantes se propagent et s’annulent à leur tour.

Cette exclusion d’un mécanisme exact sous les hypothèses idéales ne fournit aucune marge de coercivité pour l’assemblage flottant ni aucune estimation d’erreur sur une déformée. La réduction archivée demeure non certifiée.
