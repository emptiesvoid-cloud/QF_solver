# Petite sous-énergie de cisaillement · PARTIAL

## Protocole local

Les deux triangles du carré AC80 intérieur et les deux du carré DAM80 sud ont été désignés avant calcul. Pour chacun, les vecteurs ui, um et ut sont les coins de l’interpolant, de MIXTE et de TRACE issus de B3e. Aucune valeur n’est corrigée. Les [douze lignes](SHEAR_ENERGY_ROUNDOFF.csv) donnent les énergies en J et les écarts signés divisés par la référence locale de cisaillement.

Avec la convention matricielle de [la dérivation](DERIVATION.md), le terme variable covariant lié est τ(s−1/3,1/3−r). Sa moyenne est nulle et sa covariance sur l’aire du triangle est τ² [[2,1],[1,2]] / 36. La référence indépendante de la matrice de cisaillement est donc

    U* = (A S/2) [ |Fσ g|² + τ² tr(J⁻¹ [[2,1],[1,2]] J⁻ᵀ)/36 ].

[roundoff.py](roundoff.py) évalue les circulations, le bloc interne, sa résolution par cofacteurs et cette intégrale avec 70 chiffres décimaux de travail. Les flottants d’entrée sont convertis sans perte par Decimal.from_float. Les constantes mécaniques sont écrites en décimal. Le test 1 + 10⁻⁶⁰ > 1 passe dans ce contexte et échoue en binaire64. La précision des données stockées reste celle d’origine.

## Séparer la construction et l’évaluation

Soient x les coins locaux, P la prolongation stationnaire issue de la rigidité complète, Aₛ le bloc de cisaillement élargi, Kₛ le bloc projeté et Bₛ les déformations liées aux sept points. La projection est Pᵀ Aₛ P. Une condensation autonome du seul cisaillement emploierait une autre prolongation. Elle n’est pas effectuée.

| Lecture | Maximum de la valeur absolue de U/U*−1 |
|---|---:|
| xᵀ Kₛ x / 2 en binaire64 | 1,762 × 10⁻⁴ |
| Même matrice stockée contractée à 70 chiffres | 1,687 × 10⁻⁴ |
| (Px)ᵀ Aₛ (Px) / 2 en binaire64 | 1,129 × 10⁻⁴ |
| Même projection et bloc élargi à 70 chiffres | 1,107 × 10⁻⁴ |
| Somme directe AS ⟨‖Bₛ Px‖²⟩ / 2 en binaire64 | 1,742 × 10⁻¹⁰ |
| Même lecture aux points à 70 chiffres | 6,198 × 10⁻¹¹ |
| Matrice B3e en axes globaux, binaire64 | 5,120 × 10⁻⁵ |
| Même matrice B3e, contraction à 70 chiffres | 4,592 × 10⁻⁵ |

Le rapport |x|ᵀ |Kₛ| |x| / |xᵀ Kₛ x| atteint 6,08 × 10¹¹. La somme de grands termes de signes opposés est sensible aux erreurs introduites avant la dernière contraction. Les différences successives enregistrées sont la contraction, la projection, la construction du bloc élargi, le changement de repère des coins et l’écart résiduel des opérateurs et constantes stockés. Chaque somme signée retrouve U₆₄−U* à moins de 10⁻⁴⁰ U*. Les maxima entre lignes ne s’additionnent pas.

Sur AC80 intérieur, première facette MIXTE, U* = 6,492477455 × 10⁻¹⁵ J. L’écart relatif de −1,76190 × 10⁻⁴ se décompose principalement en −7,4541 × 10⁻⁶ pour la contraction, −1,65880 × 10⁻⁴ pour la projection et −2,85574 × 10⁻⁶ pour la construction élargie. Les deux autres termes valent zéro et +6,20 × 10⁻¹¹ à l’arrondi indiqué. L’énergie totale locale de ce témoin vaut environ 4,745 × 10⁻¹⁰ J. L’écart de contraction de cette forme totale stockée est −1,36 × 10⁻¹⁰ en relatif. Ce dernier contrôle ne mesure pas toute l’erreur de construction de la rigidité.

## Portée

Les annulations et la construction des matrices expliquent une partie mesurable de la dispersion locale. Même une contraction très précise d’une matrice déjà arrondie conserve une erreur. La lecture directe des champs s’accorde beaucoup mieux avec la référence locale. Ces quatre facettes ne reconstituent pas le cumul signé sur toute la plaque. La réserve B3e de 7,90 × 10⁻⁶ demeure ouverte au niveau global. Rien dans ce contrôle n’autorise un changement de seuil, ni une correction des états archivés.
