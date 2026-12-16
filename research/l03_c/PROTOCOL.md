# L03-C · Protocole prospectif

## Témoin et échantillonnage

Le modèle TET4 est le blob L01 exact `3eb16e1232d8849175172ef87f067bd5f0ebe45c`. Onze DDL sont fixés et UX au nœud 1 reste libre (indice global 3). L’état initial est u₀ = 10⁻⁴ m, v₀ = 0 et a₀ = −(k/m)u₀. Les charges et les deux coefficients Rayleigh sont nuls. La route choisie est `transient_dynamic/newmark` avec β=1/4 et γ=1/2. Les données d’entrée des quatre cas dérivent du même JSON en changeant uniquement le pas et le nombre de pas. La sonde native reste `vertex_ux`.

| Cas | Pas (µs) | Pas cumulés | Durée (ms) |
|---|---:|---:|---:|
| Δt | 20 | 40 | 0,8 |
| Δt/2 | 10 | 80 | 0,8 |
| Δt/4 | 5 | 160 | 0,8 |
| Δt/8 | 2,5 | 320 | 0,8 |

Le premier historique peut être transféré depuis le run L01 49638318702 après contrôle du modèle, du reçu, du manifeste, de la wheel et du contenu produit. Les roues de la campagne archivée et de la baseline locale doivent contenir les mêmes membres vérifiés. Sur prévol favorable, les trois raffinements sont les seuls nouveaux appels. Chaque cas est réservé une fois. Toute interruption est conservée. Le budget des jobs d’étude est 600 s et 2 Gio de commit avec un fil BLAS.

La comparaison de convergence utilise les 40 instants positifs de la grille Δt. Le pas d’indice j du cas grossier correspond exactement au pas j×facteur sur le cas raffiné. Les écarts de temps enregistrés sont contrôlés à 10⁻¹⁴ s. Les données individuelles de chaque grille sont comparées aussi à leur propre solution discrète, à tous leurs pas. Aucun état de référence n’est construit par interpolation.

## Observables et critères

- Les échelles stables de u, v, a sont U₀, ωU₀ et ω²U₀. La fidélité de la résolution au schéma discret se mesure par le maximum global des erreurs absolues ainsi réduites, sur chaque grille, avec limite 10⁻⁹. Les erreurs vers la solution continue sont aussi publiées en RMS séparément sur les instants communs.
- L’amplitude d’état normalisée est √[(u/U₀)² + (v/(ωU₀))²]. La phase est l’argument déroulé de u/U₀ − i v/(ωU₀), ancré à 0 à l’état initial. La fréquence est la pente ajustée à l’origine en moindres carrés entre phase et temps, en Hz après division par 2π, sur les mêmes instants communs. Son erreur relative vers la fréquence discrète exacte doit rester ≤10⁻⁹.
- L’ordre pair à pair est log₂(e_h/e_{h/2}). Il est contrôlé sur les trois paires, pour les RMS continus de u, v, a et de phase et pour l’erreur relative de fréquence vers la fréquence continue. Intervalle prospectif [1,85, 2,15]. Les normes maximales et les ordres d’oracle sont descriptifs.
- Les énergies cinétique et potentielle sont recalculées sur l’état natif et rapprochées des champs retournés. La différence est rapportée à E₀=kU₀²/2. L’erreur des composantes et la dérive maximale de l’énergie totale sont limitées à 10⁻⁹ sur cette échelle.
- Le résidu de dynamique libre est Ma+Ku, évalué indépendamment avec les nombres représentés en précision étendue. Il est rapporté à kU₀ et la limite est 10⁻⁹. Le rapport |r|/(|Ma|+|Ku|) est fourni séparément. La garde native par pas à 10⁻⁷ divise le résidu par le maximum des termes dynamiques, avec le traitement natif des cas nuls. Le résidu terminal d’audit utilise une autre convention et le seuil 10⁻⁸. Les WARNING observés ou historiques sont conservés sans les substituer aux critères de convergence.
- Les quatre statuts API, verdicts de vérification, options Newmark, matrices et indices réduits sont contrôlés. L’accord des deux oracles doit être ≤10⁻¹² sur les échelles physiques. L’oracle principal est calculé en décimal étendu et le second par récurrence scalaire de Cayley, dans un autre processus.

Déplacements, vitesses, accélérations et énergies sont extraits des sorties natives publiques. Les coefficients de masse et rigidité sont comparés à l’oracle analytique et au résultat L01. La résolution et les factorisations appartiennent à l’API native. Le bâti de relecture enregistre directement les opérandes réduits CSR du produit et les dimensions des conversions historiques.
