# L02-B3f · Reproduction polynomiale du MITC3

[Rapport scientifique](REPORT.md) · [Version HTML autonome](RAPPORT.html) · [Protocole prospectif](PROTOCOL.md) · [Preuves et rejeu](EVIDENCE.md)

Le contrôle porte sur l’interpolant avant équilibre. La défaillance cubique compatible et la transmission d’une cisaille physique sont nécessaires pour prédire quantitativement la moyenne de l’erreur B3e. La concentration AC après équilibre reste inexpliquée.

| Question | Fichiers |
|---|---|
| Géométrie, monômes et rotations | [Sélection](SELECTION.json), [base](POLYNOMIAL_BASIS.md), [champs](MANUFACTURED_FIELDS.json) |
| Opérateurs et stationnarité | [Dérivation](DERIVATION.md), [contrôles](ELEMENT_OPERATOR_CHECKS.csv), [condensation](CONDENSATION_TERMS.csv), [rigides](RIGID.csv) |
| Premières pertes de reproduction | [Synthèse](FIRST_SUMMARY.csv), [monômes](POLYNOMIAL_REPRODUCTION.csv), [Kirchhoff](KIRCHHOFF_COMPATIBILITY.csv), [liaison](MITC_OPERATOR_COMPARISON.csv), [produits croisés](D5_PRODUCTS.csv) |
| Travail et transmission | [Lecture mécanique](MECHANICS.md), [travail](INTERFACE_VIRTUAL_WORK.csv), [arêtes](EDGE_ACTIONS.csv), [nœuds](NODAL_TRANSFER.csv) |
| Développement et contrôle hors échantillon | [Taylor](TAYLOR_EXPANSION.md), [termes signés](ORIENTATION_TERMS.csv), [prédictions](PREDICTIONS.csv), [validation](VALIDATION.csv) |
| Portée | [Hypothèses](HYPOTHESES.json), [sous-énergie](SHEAR_ENERGY_ROUNDOFF.md), [limites](LIMITATIONS.md) |

Les indices de triangle 0 et 1 correspondent à T1 et T2 des figures. Les composantes x et y sont globales. Dans les tableaux polynomiaux les champs Dn_x et Dn_y sont les moyennes de γ, Dn_Q_x et Dn_Q_y celles de Q. Dn_rms mesure le champ, Dn_error son écart à D0 et Dn_scaled cet écart rapporté à θ. Les moments résultants sont en N, les énergies en J. Dans ORIENTATION_TERMS, rms0 à rms4 désignent les RMS des **erreurs** de γ sur le carré. Dans PREDICTIONS, observed et pred représentent la moyenne signée de Qh−Q exact en N/m. Les lignes DAM à parité paire ont une diagonale AC.

Cette étude n’appelle aucun solveur global et ne change aucune qualification.
