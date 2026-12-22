# Pourquoi le cisaillement MITC3 perd en précision sur les plaques minces

> Les fichiers de résultats cités restent dans l’arbre Git complet de la même révision et sont omis des exports allégés. La lecture d’un export allégé ne permet pas de vérifier ces données ou de rejouer les contrôles correspondants.

**QF Solver 0.3.0 · L02-B3a · 15 décembre 2026 · Diagnostic hors ligne pour revue Owner**

## Verdict

**Oui, on peut attribuer l’essentiel des deux échecs B1 à un mécanisme discret identifié, aux déplacements archivés.** Dans un carré mince, les deux triangles donnent presque la même erreur vectorielle. Dans le carré voisin, la diagonale change et l’erreur s’inverse. À N3, un motif alterné à deux composantes représente **99,6578 %** de l’erreur quadratique totale à 2 mm et **94,3361 %** à 20 mm. La moyenne sur les deux triangles conserve donc presque tout le défaut. La moyenne entre carrés voisins peut le masquer.

Le mécanisme se lit dans l’opérateur mécanique. La diagonale introduit dans le cisaillement moyen une différence mixte des rotations aux quatre coins. La condensation des deux rotations internes atténue différemment les directions parallèle et normale à la diagonale. Leurs effets se combinent avec le gradient de la flèche. Une identité locale reconstitue la moyenne des **5 040 paires** sans ajustement, avec un écart maximal en norme relative de 3,48 × 10⁻¹² par état. Les coefficients du motif mesurent ensuite la part de ce champ dans l’erreur.

**Limite de l’attribution.** On sait comment les valeurs de coin produisent l’erreur. B1 n’isole pas la façon dont l’équilibre global choisit ces valeurs sur une autre triangulation. Rien ici ne prouve un défaut de programmation, un verrouillage global, une erreur dans la formule publiée ou l’efficacité d’une modification du produit. Aucun changement de formulation n’est recommandé.

Figure « Moyenne signée de la composante Y, produit par la parité et cisaillement exact selon X » (`results/parite.png`, arbre complet)

*La première colonne montre la moyenne de l’erreur selon Y. La deuxième multiplie cette moyenne par le signe de la diagonale pour rendre visible le motif. La troisième montre la moyenne exacte selon X. Les neuf cartes ont la même échelle. Pour MITC4, le signe sert uniquement à repérer les mêmes carrés. La quasi-absence de couleur concerne sa moyenne et laisse subsister une erreur à l’intérieur des facettes.*

## 1. Résultats des 18 plaques

Les valeurs sont les erreurs relatives L² de Q en pourcentage. N1, N2 et N3 désignent respectivement 10 × 8, 20 × 16 et 40 × 32 carrés. Les seuils de précision B1 s’appliquent à N3 uniquement.

| Famille | t (mm) | N1 | N2 | N3 | B1 à N3, limite 10 % |
|---|---:|---:|---:|---:|---|
| MITC3 | 2 | 77,9182 | 76,9735 | **74,8049** | Échec |
| MITC3 | 20 | 62,0258 | 39,0154 | **15,8114** | Échec |
| MITC3 | 200 | 16,5747 | 8,3026 | 4,1525 | Atteint |
| MITC4 | 2 | 10,5058 | 5,2544 | 2,6274 | Atteint |
| MITC4 | 20 | 10,5058 | 5,2544 | 2,6274 | Atteint |
| MITC4 | 200 | 10,5049 | 5,2543 | 2,6274 | Atteint |

La table des états (`results/states.csv`, arbre complet) donne la précision complète, les erreurs absolues, les contrôles de w, rotations, M et les empreintes des déplacements. L’écart absolu maximal avec les erreurs relatives B1 vaut **3,52 × 10⁻¹⁴ pour Q** et 2,58 × 10⁻¹⁶ au plus pour les trois autres champs. Le critère de reproduction de 10⁻⁹ est distinct des 10 % mécaniques. La norme de Q exact vaut 0,08892690718 N pour toutes les plaques.

**Cartes élémentaires** · N1 (`results/atlas-N1.png`, arbre complet) · N2 (`results/atlas-N2.png`, arbre complet) · N3 (`results/atlas-N3.png`, arbre complet). Les deux premières colonnes utilisent une échelle logarithmique commune. Les deux composantes signées ont une échelle adaptée à chaque ligne, indiquée à gauche. Aucun lissage entre facettes.

## 2. Où se situe l’erreur ?

Pour une facette T, soient e = Qₕ − Q, A son aire, μ sa moyenne vectorielle d’erreur et E son intégrale quadratique. L’intégrale du terme croisé s’annule puisque ∫(e − μ) = 0. Pour un carré C, μ_C est la moyenne des μ_T pondérée par les aires.

```text
E_T = ∫_T ‖e‖² = A_T ‖μ_T‖² + ∫_T ‖e − μ_T‖²
E_C = A_C ‖μ_C‖² + Σ_T A_T ‖μ_T − μ_C‖² + Σ_T ∫_T ‖e − μ_T‖²
        moyenne M          entre triangles B          interne V
```

Les variances sont intégrées directement après centrage. Le contrôle par carré réintègre aussi ∫_C ‖e − μ_C‖². Les défauts maximaux rapportés à l’intégrale totale locale non nulle valent **3,20 × 10⁻¹⁵** au plus sur 15 120 facettes et **2,22 × 10⁻¹⁵** au plus sur 10 080 carrés, décomposition imbriquée comprise. La limite est 10⁻¹⁰. Pour MITC4, une facette occupe le carré et B vaut exactement zéro.

**Parts de l’erreur quadratique en %**. M + B + V = 100 avant arrondi. M + B donne la contribution des moyennes élémentaires. La colonne ⟂ mesure séparément l’erreur perpendiculaire au champ exact point par point.

| t (mm) | Niveau | MITC3 M | B | V | ⟂ | MITC4 M | V | ⟂ |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 2 | N1 | 92,385 | 2,628 | 4,987 | 71,12 | 0,189 | 99,811 | 47,72 |
| 2 | N2 | 98,538 | 0,691 | 0,771 | 72,68 | 0,046 | 99,954 | 47,86 |
| 2 | N3 | **99,658** | 0,173 | 0,169 | 72,92 | 0,012 | 99,988 | 47,88 |
| 20 | N1 | 93,741 | 2,633 | 3,626 | 71,28 | 0,189 | 99,811 | 47,72 |
| 20 | N2 | 96,649 | 1,048 | 2,303 | 72,16 | 0,046 | 99,954 | 47,86 |
| 20 | N3 | **94,340** | 2,149 | 3,511 | 71,83 | 0,012 | 99,988 | 47,88 |
| 200 | N1 | 6,525 | 42,728 | 50,747 | 55,33 | 0,171 | 99,829 | 47,72 |
| 200 | N2 | 1,805 | 47,337 | 50,858 | 55,77 | 0,042 | 99,958 | 47,86 |
| 200 | N3 | **0,463** | 48,634 | 50,903 | 56,07 | 0,011 | 99,989 | 47,88 |

La fraction ⟂ est ∫ det(e,Q)²/‖Q‖² divisée par ∫ ‖e‖². Les zéros isolés de Q sont de mesure nulle. L’intégration Q24 (`results/quadrature.csv`, arbre complet) change cette fraction Q12 d’au plus 2,24 × 10⁻⁵ sur les 18 cas, et de moins de 5 × 10⁻⁸ sur les deux échecs N3. Le biais signé global ⟨e,Q⟩/‖Q‖² n’est que de −0,122 % et −0,162 %. Une seule erreur multiplicative de matériau, de facteur de cisaillement ou de signe n’explique pas le champ.

### Les compensations changent avec l’épaisseur

| N3 MITC3 | Paires opposées sur la diagonale | Sur arête horizontale | Sur arête verticale | Cosinus médian sur la diagonale |
|---|---:|---:|---:|---:|
| 2 mm | 0 % | 100 % | 100 % | +0,99919 |
| 20 mm | 2,19 % | 99,03 % | 99,36 % | +0,99124 |
| 200 mm | 96,88 % | 51,61 % | 56,09 % | −0,99701 |

Une paire est dite opposée si le produit scalaire des deux erreurs moyennes est négatif. Les arêtes intérieures (`results/adjacency.csv`, arbre complet) sont comptées une seule fois par orientation, soit 1 280 diagonales, 1 240 horizontales et 1 248 verticales à N3. Un triangle intervient dans plusieurs classes. Ces résultats ne s’additionnent pas.

Pour 2 mm, regrouper les carrés deux à deux depuis l’origine selon X ou Y laisse respectivement 0,154 % et 0,240 % de l’erreur quadratique totale dans la moyenne du groupe. À 20 mm, ces parts valent 0,149 % et 0,231 %. Le reste se retrouve dans la variance. Ce regroupement diagnostique (`results/neighbors.csv`, arbre complet) ne change ni Qₕ ni sa norme d’erreur.

### Bords et intérieur

La bande extérieure d’un carré représente 10,94 % de la surface N3. Elle porte 10,58 % de l’erreur quadratique à 2 mm et 10,77 % à 20 mm. Après retrait de la bande, les erreurs relatives MITC3 restent à **75,20 %** et **15,88 %**. Dans le rectangle central de demi-largeur et demi-hauteur, elles valent **75,06 %** et **16,13 %**. La référence est intégrée sur chaque zone. Une couche de bord dominante est exclue ici. À 200 mm, la bande porte 15,39 % de l’erreur et l’intérieur reste à 4,06 %. Voir les zones et parités (`results/zones.csv`, arbre complet).

L’oscillation de Qₕ autour de sa propre moyenne élémentaire, en norme L² rapportée à ‖Q‖, vaut 0,8205 %, 0,0122 % et 0,000132 % pour MITC3 à N3. Cette mesure isole le terme variable de l’opérateur. La variance V inclut aussi la variation du champ exact. Sur le témoin MITC4, cette oscillation vaut environ 2,504 % et la moyenne d’erreur est très faible.

## 3. Mécanisme de la diagonale

Les axes XY sont physiques. On note v = (RY, −RX), σ = +1 sur AC et −1 sur BD, X l’opérateur qui échange les deux composantes. Les coins A, B, C, D partent du bas gauche et tournent en sens trigonométrique. Sur un carré de côté h, définissons deux vecteurs à partir des seuls degrés de liberté de coin.

```text
p = (wB − wA + wC − wD, wD − wA + wC − wB)/(2h) + (vA + vB + vC + vD)/4
r = (vA − vB + vC − vD)/4
```

p combine les pentes et les rotations moyennes des quatre arêtes extérieures. r mesure la différence entre les rotations moyennes des deux diagonales, divisée par deux. **La moyenne du cisaillement MITC3 sur les deux triangles est exactement**, en arithmétique réelle pour la géométrie carrée,

```text
Q̄ₕ = S [ f p + σ k Xp + (f_d / 3) Xr + (f_d / 3) σ r ].
```

S = κGt. Les coefficients f et k sont la demi-somme et la demi-différence des facteurs de condensation f_d et f_n suivant et perpendiculairement à la diagonale. La [dérivation](METHODS.md) relie les six points MITC, la bulle et la stationnarité à cette identité. Le terme de torsion a une moyenne nulle. Pour MITC4 sur ces rectangles, la moyenne vaut S p avec ses propres déplacements. MITC4 ne possède ni arête diagonale ni rotation interne.

### Mesure du motif et attribution signée

La projection descriptive utilise deux fonctions vectorielles constantes par carré, (σ Q̄y,0) et (0,σ Q̄x). Les coefficients aₓ et aᵧ sont obtenus séparément par produit scalaire pondéré par l’aire, sans constante ajustée. Par exemple aₓ = Σ A μₓ σ Q̄y / Σ A Q̄y². La part expliquée est la norme au carré de cette projection divisée par **toute** l’erreur quadratique intégrée. Le choix du motif est exploratoire, postérieur à la lecture des opérateurs. Il ne constitue pas un test prospectif.

| N3 | aₓ | aᵧ | Part projetée | f_d | f_n |
|---|---:|---:|---:|---:|---:|
| MITC3 2 mm | 0,46542 | 1,04519 | 99,6578 % | 0,05725 | 0,09028 |
| MITC3 20 mm | 0,09583 | 0,21486 | 94,3361 % | 0,85861 | 0,90846 |
| MITC3 200 mm | 0,00184 | 0,00332 | 0,3685 % | 0,99836 | 0,99899 |
| MITC4, trois épaisseurs | ≈ 0 | ≈ 0 | < 10⁻¹⁹ % | — | — |

À 2 mm, les deux parités portent chacune 50 % de l’erreur, mais la régression de μᵧ sur Q̄x passe de +1,04519 à −1,04519. Comparer uniquement les normes par parité aurait manqué ce changement de signe.

La linéarité permet de projeter **chaque terme de l’identité** au même déplacement. Les contributions ci-dessous sont signées. Les termes ne sont pas orthogonaux et leurs carrés ne s’additionnent pas. La projection de −Q̄ est nulle à l’arrondi près par symétrie.

| Terme | aₓ à 2 mm | aᵧ à 2 mm | aₓ à 20 mm | aᵧ à 20 mm |
|---|---:|---:|---:|---:|
| S f p | −0,00104 | −0,00011 | +0,00025 | +0,00048 |
| S σ k Xp | −0,09759 | +0,00828 | −0,02479 | −0,02152 |
| S f_d Xr / 3 | −0,45196 | −0,55068 | −0,03211 | −0,00233 |
| **S f_d σ r / 3** | **+1,01603** | **+1,58771** | **+0,15248** | **+0,23823** |
| Somme avant arrondi | 0,46542 | 1,04519 | 0,09583 | 0,21486 |

Le terme explicite en σ r est le plus grand dans les quatre colonnes. Les autres rotations et pentes le compensent partiellement. Pour séparer ce qui vient de l’interpolation du sinus et ce qui vient des valeurs discrètes, on écrit chaque valeur native comme la somme de la valeur analytique au nœud et de son écart. L’identité appliquée à la partie analytique seule prédit (0,54294, 1,28091) et (0,12087, 0,20926). Les écarts nodaux apportent respectivement (−0,07751, −0,23571) et (−0,02504, +0,00560). Cette superposition algébrique conserve intégralement l’état natif. Elle montre pourquoi une erreur de rotation de seulement 0,278 % ou 0,249 % en L² ne garantit pas la précision de Q.

**Pourquoi le cas mince plafonne.** Pour le sinus, la différence mixte r de la partie analytique, multipliée par S et rapportée à la composante croisée de Q̄, croît comme S h²/D, donc comme (h/t)². Lorsque t/h est petit, f_d décroît comme D/(S h²). Leur produit peut rester d’ordre un. De N1 à N3 à 2 mm, la norme relative du terme S f_d σ r / 3 sur les valeurs natives passe par 1,381, 1,415 et 1,361. À 20 mm elle passe par 0,984, 0,543 et 0,192. À 200 mm elle tombe à 0,00223 à N3. Ces trajectoires expliquent le contraste observé. Elles ne fixent pas un ordre asymptotique de la solution globale.

Identité et prédiction sinus (`results/mechanism.csv`, arbre complet) · Attribution terme par terme (`results/terms.csv`, arbre complet) · Valeurs des facettes (`results/elements.csv`, arbre complet) · Valeurs des carrés (`results/macrocells.csv`, arbre complet)

## 4. Contrôles numériques et témoin MITC4

À N3, les termes en gradient de w et rotation se soustraient fortement. Le facteur C est la somme des normes L² des trois contributions MITC (gradient, rotation de coin, correction interne) divisée par la norme de leur somme. Il mesure une sensibilité aux perturbations des termes. Il ne mesure pas une erreur effectivement commise.

| t (mm) | C MITC3 | C MITC4 | Condition 2 du bloc interne MITC3 | Écart maximal aux 60 chiffres, MITC3 (N/m) |
|---:|---:|---:|---:|---:|
| 2 | 55 289 | 69 115 | 1,036 | 4,64 × 10⁻¹⁴ |
| 20 | 684 | 692 | 1,544 | 3,23 × 10⁻¹⁵ |
| 200 | 7,91 | 7,91 | 1,633 | 2,55 × 10⁻¹⁷ |

Le témoin à 2 mm soustrait des termes encore plus proches tout en donnant 2,6274 % d’erreur. Le contrôle décisif est le recalcul indépendant sur les mêmes entrées binaires. L’environnement donne 53 bits pour `longdouble`. La voie `Decimal` à 60 chiffres distingue 1 + 2⁻¹⁰⁰ de 1 et conserve un incrément de 10⁻⁵⁵. Six carrés par état ont été choisis avant analyse, soit 162 facettes et 648 points. L’écart maximal entre le calcul par arêtes et la voie étendue est 5,77 × 10⁻¹³ N/m. Une troisième voie recrée les lignes de matrices locales dans les axes de la facette, où l’indicateur de sensibilité des produits scalaires monte à 1,71 × 10⁷. Son écart avec la précision étendue est au plus 1,71 × 10⁻¹¹ N/m. Le cisaillement exact quadratique moyen sur la plaque est voisin de 0,0994 N/m.

Pour toutes les facettes, le passage du cisaillement natif local en XY donne un écart pondéré maximal de 6,65 × 10⁻¹¹ rapporté à ‖Q exact‖. Les rotations internes coïncident avec la reconstruction B1 à 2,44 × 10⁻¹⁶ près en norme relative. La plus grande variation relative entre l’énergie de cisaillement Q12 reconstruite et celle de B1 à la quadrature de rigidité est 9,71 × 10⁻¹⁴ au plus. Les valeurs natives distribuées à Q12 n’existent pas dans l’export. La comparaison directe avec le produit porte sur les centres.

À 2 mm et N3, avec la même normalisation intégrale, l’erreur ponctuelle pondérée aux centres vaut 74,72 % pour MITC3 et 0,0717 % pour MITC4. L’écart considérable entre 0,0717 % et 2,6274 % chez MITC4 illustre le risque d’évaluer la précision à partir des seuls centres. La réserve B2a concerne une moyenne nodale tensorielle. Aucune valeur nodale moyennée de contrainte ou de déformation n’intervient ici.

Précision étendue (`results/precision.csv`, arbre complet) · Lignes locales (`results/operator.csv`, arbre complet) · Contrôles et maxima (`results/audit.json`, arbre complet)

## 5. Hypothèses et portée

| Conclusion | Élément de preuve |
|---|---|
| **Confirmé à u fixé** — erreur de discrétisation du cisaillement supposé liée à l’orientation | Identité par carré, terme signé de rotation mixte, projection et changement de signe aux arêtes |
| **Confirmé** — sensibilité croissante des soustractions quand t diminue | C et condition des produits scalaires. La condition du bloc local reste inférieure à 1,64 |
| **Réfuté comme cause dominante des deux échecs** — oscillation interne, compensation sur la diagonale, erreur limitée aux bords | Décompositions positives, voisinage par arête et intégration dans le cœur |
| **Réfuté au niveau testé** — inversion de signe ou d’axes, récupération différente de l’opérateur mécanique, arrondi du post-traitement | Voie XY, lignes locales, export central, quadrature, rotations absolues à 60 chiffres |
| **Non tranché** — influence de la topologie sur les valeurs nodales d’équilibre, sensibilité du calcul global, régime asymptotique | Une seule alternance de diagonales dans B1 et des déplacements binary64 déjà calculés |
| **Non étudié** — autres modes de charge, distorsion, coques courbes, validation 3D et qualification | Périmètre des 18 plaques régulières |

La correction directe interne historique du témoin MITC4 mince N3 documentée par B1 fait partie de l’état archivé. Aucune correction n’a été rejouée. L’accord local ne constitue pas une borne sur l’erreur de la résolution initiale.

## 6. Proposition minimale L02-B3b, non exécutée

Deux nouveaux états MITC3 seulement, sous mandat distinct. Réutiliser B1 à **2 mm, N3** comme témoin. Garder la géométrie, le matériau, le sinus, les appuis, les nœuds, le profil numérique et le contrôle de charge cohérente. Réintégrer la même pression sur la nouvelle connectivité. Une permutation globale AC ↔ BD du damier serait redondante par réflexion.

1. **Toutes les diagonales AC.** La composante dépendant de l’orientation devient de signe uniforme. Mesurer les projections croisées avec et sans alternance, le biais, les écarts de p et r, Q brut et ses trois contributions quadratiques. Vérifier si le champ devient un biais orienté ou si l’équilibre modifie les valeurs de coin au point de le compenser.
2. **Diagonales alternées par colonnes, σ = (−1)ⁱ.** Le nombre de cellules par orientation reste identique à B1, la répartition des voisins change. Suivre la phase du motif selon i, selon i+j et sans modulation. Un déplacement du pic vers la phase imposée soutiendrait le rôle de l’orientation. Une forte extinction associée à un changement de r ou de p indiquerait une contribution de la connectivité et de l’équilibre nodal.

Avant toute résolution, prévoir pour chaque nouvelle connectivité la prédiction locale avec les coins B1 gelés. Décomposer ensuite la différence en effet géométrique à valeurs fixes et réponse au changement des valeurs discrètes. Conserver les charges intégrées et les résidus. Cette comparaison inclurait l’effet des charges nodales cohérentes dans la réponse globale. Une preuve de sensibilité de la résolution globale exigerait un contrôle de précision séparé. Aucun lissage ne doit servir de mesure de succès.

**Statut** · Diagnostic local uniquement. Aucune résolution globale, modification du solveur ou des qualifications, publication Git ni fusion. [Méthode détaillée](METHODS.md) · [Reproduction et reçus](README.md) · [Manifeste](SHA256SUMS.txt)
