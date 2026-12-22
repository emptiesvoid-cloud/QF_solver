# L03-C · Convergence temporelle de Newmark

**PASS_BOUNDED_TEMPORAL_CONVERGENCE** sur le TET4 linéaire non amorti de L01, à un DDL libre. Les ordres observés sur les quatre pas vont de **1,9672 à 1,9991** pour les déplacements, vitesses, accélérations, phases et fréquences étudiés. Le plus grand écart à la solution discrète exacte de Newmark vaut **8,48 × 10⁻¹³** après mise à l’échelle. Le plus grand écart RMS de déplacement à la solution continue semi-discrète vaut **7,72 × 10⁻²**. Les deux erreurs ont ainsi été mesurées séparément.

## Témoin et provenance

La baseline scientifique est `77a92c88f8a85e94fdbf8f13ea2013d9db99a36a`. Le modèle exact de L01 a pour blob Git `3eb16e1232d8849175172ef87f067bd5f0ebe45c`. Seul UX au nœud 1 est libre. Les matrices réduites valent m=130 kg et k≈4,71153846 × 10¹⁰ N/m. La masse est consistante. Le déplacement initial est 10⁻⁴ m, la vitesse initiale est nulle et l’accélération initiale est fournie par l’équilibre non amorti. Aucune charge n’est appliquée. Les quatre cas emploient Newmark à accélération moyenne, β=1/4 et γ=1/2, confirmés par la restitution native. Leur durée physique commune est 800 µs.

Le pas historique de 20 µs provient du run L01 sur `5300c848`. Le résultat, le reçu, le manifeste lié, le blob et les imports installés ont été vérifiés. Les 657 fichiers utiles des wheels Windows/Python 3.13 des deux baselines ont des octets identiques. Les trois raffinements ont chacun fait l’objet d’un seul appel public, sous Job Object et avec la wheel de `77a92c88` installée hors checkout. Son SHA-256 est `6cfc60c9a27a4ee3914bc86cff5c7c1813b30dc91aef50b438ece08da7fb0eb5`. Les exécutables natives ont conservé leurs gardes et leurs options de résolution. La trace enregistre les conversions natives 1 × 1 et 12 × 12 provenant du contrôle de rang, du contrôle de positivité et des audits de matrices. Les comparaisons n’ont ajouté aucune résolution globale.

Voir le [run L01 du cas transféré](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49638318702), le [run de référence](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49645279782) et [PR #216](https://github.com/emptiesvoid-cloud/QF_solver/pull/216). Le témoin TET4 libre à un DDL couvre quatre pas sur 0,8 ms. Les trois raffinements dépassent le seuil absolu de résidu terminal et gardent WARNING. Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.

## Discrétisation et phase

La fréquence continue du système semi-discret vaut 3 029,910679374876 Hz. Pour un pas h, la fréquence discrète exacte vaut 2 atan(ωh/2)/(2πh). Les fréquences natives sont calculées par la pente de la phase déroulée aux 40 instants positifs de la grille commune. La phase est celle du vecteur d’état u/U₀−i v/(ωU₀). La vitesse et l’accélération restent signées. L’amplitude d’état correspond à la norme de ce vecteur, rapportée à sa valeur initiale. Les comparaisons utilisent l’indice de pas exact et les temps rapportés par le produit. Aucune interpolation n’entre dans les mesures.

| Pas (µs) | Étapes | Fréquence native (Hz) | Déphasage terminal (rad) | RMS déplacement | RMS vitesse | Écart max au schéma exact |
|---:|---:|---:|---:|---:|---:|---:|
| 20 | 40 | 2 994,082660657 | −0,1800913 | 7,7200 × 10⁻² | 7,2396 × 10⁻² | 1,49 × 10⁻¹⁴ |
| 10 | 80 | 3 020,809120375 | −0,0457494 | 1,9523 × 10⁻² | 1,8515 × 10⁻² | 2,47 × 10⁻¹⁴ |
| 5 | 160 | 3 027,626036717 | −0,0114839 | 4,8940 × 10⁻³ | 4,6552 × 10⁻³ | 3,26 × 10⁻¹³ |
| 2,5 | 320 | 3 029,338936899 | −0,0028739 | 1,2243 × 10⁻³ | 1,1655 × 10⁻³ | 8,48 × 10⁻¹³ |

Les RMS portent sur les erreurs à la solution continue, ramenées aux échelles initiales de chaque observable. Le dernier écart est le maximum sur u, v et a aux propres instants de chaque grille par comparaison à la solution discrète exacte, avec les mêmes échelles. La deuxième implémentation calcule ses trajectoires discrètes par récurrence scalaire de Cayley et utilise la référence continue trigonométrique en binaire64. Ses trajectoires diffèrent de l’oracle décimal de **7,33 × 10⁻¹⁵** au maximum après normalisation.

| Observable | 20 → 10 µs | 10 → 5 µs | 5 → 2,5 µs |
|---|---:|---:|---:|
| Déplacement RMS | 1,9834 | 1,9961 | 1,9991 |
| Vitesse RMS | 1,9672 | 1,9918 | 1,9979 |
| Accélération RMS | 1,9834 | 1,9961 | 1,9991 |
| Phase RMS | 1,9769 | 1,9941 | 1,9985 |
| Fréquence relative | 1,9769 | 1,9941 | 1,9985 |

![Ordres de convergence sur la grille commune](figures/convergence.png)

![Déplacements, vitesses et accélérations signés aux temps communs](figures/historiques.png)

[Dérivation](DERIVATION.md) · [Historiques complets](TIME_HISTORIES.csv) · [Instants communs](COMMON_TIMES.csv) · [Ordres numériques](CONVERGENCE_ORDERS.csv)

## Énergie, équilibre et WARNING

L’énergie initiale vaut 235,576923 J. Les contributions cinétique et potentielle s’échangent pendant l’oscillation. La plus forte dérive relative de la somme des deux est **1,74 × 10⁻¹³**, au pas de 2,5 µs. L’amplitude d’état reste égale à 1 à **8,69 × 10⁻¹⁴** près. La conservation énergétique est donc compatible avec un déphasage temporel mesurable.

| Pas (µs) | Dérive relative maximale d’énergie | Résidu indépendant max / kU₀ | Résidu terminal natif (N) | Seuil à 10⁻⁸ N |
|---:|---:|---:|---:|---|
| 20 | 6,27 × 10⁻¹⁵ | 5,77 × 10⁻¹⁵ | 5,59 × 10⁻⁹ | Respecté |
| 10 | 2,50 × 10⁻¹⁴ | 1,87 × 10⁻¹⁴ | 5,96 × 10⁻⁸ | Dépassé |
| 5 | 4,71 × 10⁻¹⁴ | 1,14 × 10⁻¹³ | 1,55 × 10⁻⁷ | Dépassé |
| 2,5 | 1,74 × 10⁻¹³ | 4,53 × 10⁻¹³ | 6,57 × 10⁻⁷ | Dépassé |

Chaque résolution publique est PASS et chaque verdict de vérification est WARNING. Les trois raffinements dépassent le seuil absolu terminal. Le contrôle par pas divise le résidu libre par la plus grande contribution dynamique. Le contrôle terminal emploie la force appliquée avec un plancher de 1 N. Pour ce système non chargé, son rapport a donc la même valeur numérique que le résidu exprimé en newtons. Le calcul indépendant utilise les états représentés et les coefficients analytiques, rapporte le résidu à kU₀ et fournit aussi le rapport à la somme des normes. La hausse du résidu terminal absolu au raffinement et la diminution de l’erreur de phase sont deux mesures distinctes.

Les WARNING Newmark L01 et L03-A restent conservés. En particulier, les deux états terminaux de reprise L01 archivés dépassent 10⁻⁸ N avec un résidu de 1,3038516 × 10⁻⁸ N. Le WARNING terminal J23 de L03-A reste attaché à son propre calcul et son propre maillage.

![Échange des énergies et écarts de bilan](figures/energie.png)

[Énergies et dérives](ENERGY_BALANCE.csv) · [Résidus natifs et indépendants](DYNAMIC_RESIDUALS.csv) · [Statuts et résultats JSON](RESULTS.json) · [Réserves L03-A](https://github.com/emptiesvoid-cloud/QF_solver/blob/5300c848c3908b248cdc355327105fc070441b3e/research/l03_a/REPORT.md)

## Décision de clôture

Proposer la **clôture bornée de L03 pour la release 0.3.0**. Cette décision porte sur le témoin Newmark linéaire libre, les quatre pas étudiés et l’horizon de 0,8 ms. La convergence spatiale générale, les résonances mal conditionnées, la dynamique HEX8-L1 et la validation expérimentale demeurent hors de cette conclusion. Le rejeu des données, des bilans et des ordres n’appelle aucun solveur.

[Archives, reçus et manifestes](EVIDENCE.md)


**Portée des documents publics.** Consulter [`PROVENANCE.json`](PROVENANCE.json). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`PROTOCOL.md`](PROTOCOL.md)
