# Contrat de restitution des points d’intégration

Ce contrat relève les conventions de la tête distante produit 0.3.0
`77a92c88f8a85e94fdbf8f13ea2013d9db99a36a` avant correction.

| Champ ou support | Convention |
| --- | --- |
| `element_results[].integration_points[].coordinates` | Position cartésienne du point dans le repère du maillage de référence, en unités de longueur du modèle. La route finie utilisait les nœuds de référence pour placer chaque entrée au même point. Les routes petites déformations multi-points utilisent déjà la géométrie de référence interpolée. |
| `index`, `location`, `barycentric`, `weight` | Identifiant local à partir de zéro, type d'échantillonnage, champ naturel historique (vide dans la route finie) et poids existant. L’ordre est celui de la règle de la route. |
| `nodal_results` et tableau CSV nodal | Coordonnées du maillage de référence. Les déplacements nodaux sont des champs séparés. |
| JSON public et CSV des éléments | Le JSON conserve la liste imbriquée. La colonne CSV `integration_points` contient cette liste sous forme de JSON, par élément. |
| VTU public | `Points` contient le maillage de référence et `PointData/Displacement` les déplacements nodaux. Les données de cellule sont des agrégats. Le format ne sérialise aucun site de Gauss. |
| Déformation et contraintes | En total lagrangien, F relie les configurations, J est sans dimension, Green–Lagrange et PK2 sont matériels, Cauchy est spatial. En corotation historique, les composantes primaires restent dans le repère local existant. Dans la corotation corrigée, les étiquettes existantes déclarent Cauchy dans la configuration actuelle et Biot dans le repère matériel. Le repère d’un tenseur ne fixe pas le repère des coordonnées du site. |
| Restitutions centroïdales | Les entrées explicitement centroïdales conservent leur sémantique. Le TET4 fini à un site conserve la moyenne de ses quatre nœuds, équivalente à l’application isoparamétrique au barycentre. |

Pour le champ `coordinates`, le contrat applique **X(ξ) = Σ Nₐ(ξ) Xₐ**.
La position actuelle **x(ξ) = Σ Nₐ(ξ) (Xₐ + uₐ)** sert
d’oracle séparé et peut être reconstruite à partir du maillage et des
déplacements. Le contrat public examiné ne possède pas de champ de position
actuelle au site d’intégration. Les positions actuelles dans le CSV de preuve
sont des reconstructions indépendantes étiquetées `current_oracle`.

Les abscisses et les poids existants sont repris dans leur ordre d'intégration.
Les schémas JSON, CSV et VTU et les conventions des tenseurs sont conservés.

L’étiquette historique `type` de la route `total_lagrangian` porte le suffixe
`_COROTATIONAL_J2`. La correction conserve ce libellé et le champ
`kinematics` qui identifie la route.
