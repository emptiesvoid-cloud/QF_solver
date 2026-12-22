# L02-B4c · Pourquoi le MITC4 transporté est-il si souple sur M2 ?

**Diagnostic sur quatre champs archivés · 15 décembre 2026 · KEEP_EXPERIMENTAL_CANDIDATE**

La modification de l’opérateur de membrane explique **99,9928 % sous FY et 99,9940 % sous FZ** de l’augmentation de compliance entre les deux opérateurs. L’ancienne facette oppose une résistance à sa propre rotation physique. Le transport retire l’essentiel de cette résistance. Un déplacement qui ressemble localement à une rotation rigide peut toutefois participer à une déformation d’ensemble. Cette mesure ne dit donc pas quelle part de résistance manque à la coque réelle.

Le perçage absorbe plus de la moitié de l’énergie finale. Sa modification directe explique moins de 0,008 % de la hausse de compliance. La forte énergie observée accompagne le changement de champ. Les traces nodales restent compatibles, et le spectre global reste **NOT_CERTIFIED**.

[Rapport HTML autonome](REPORT.html) · [Dérivation](DERIVATION.md) · [Protocole prospectif](PROTOCOL.md) · [Méthodes](METHODS.md) · [Provenance historique](EVIDENCE.md) · [Limites](LIMITATIONS.md). La reproduction intégrale exige les objets historiques non redistribués.

## 1. Deux opérateurs, quatre champs et aucune nouvelle résolution

La poutre de longueur 304,8 mm tourne de 90° sur sa portée. Ses 48 × 4 facettes partagent 245 nœuds, 1 470 DDL dont 1 440 libres. Les deux opérateurs utilisent exactement les mêmes nœuds, appuis, cartes de DDL et forces. Les 768 bras mesurent entre 57,0602 et 57,1341 µm. Les deux lectures des wheels retrouvent chacune 192 rigidités et 768 blocs élémentaires. L’écart relatif de réassemblage creux reste sous 1,20 × 10⁻¹⁶.

K₀ désigne B4 et K₁ le candidat B4b. Les déplacements u₀ accompagnent des **refus** du contrôle de moment. Les u₁ sont les états **retournés sous WARNING**. Les petits résidus libres autorisent une comparaison arithmétique. Le défaut de moment physique des états refusés demeure entier.

| Champ | Statut historique | Résidu libre | Force / P | Moment / PL | C/P, µm | Nœud 242, µm |
|---|---|---:|---:|---:|---:|---:|
| FY u₀ | Refus · FAIL | 9,147 × 10⁻¹⁰ | 4,820 × 10⁻¹⁰ | 0,22044690 | 46,299776 | 46,306046 |
| FY u₁ | Retourné · WARNING | 1,351 × 10⁻⁹ | 6,705 × 10⁻¹⁰ | 1,705 × 10⁻¹⁰ | 91,642124 | 91,659146 |
| FZ u₀ | Refus · FAIL | 1,338 × 10⁻⁹ | 8,350 × 10⁻¹⁰ | 0,52529911 | 144,509890 | 144,511392 |
| FZ u₁ | Retourné · WARNING | 3,736 × 10⁻⁹ | 1,508 × 10⁻⁹ | 3,976 × 10⁻¹⁰ | 312,381756 | 312,381411 |

C = fᵀu est le travail de la charge totale appliquée au déplacement final. La moyenne conjuguée C/P pondère les cinq nœuds du bord par (1, 2, 2, 2, 1)/8. La flèche de référence est mesurée séparément au nœud 242. Pour les bandes positives [44,624244, 44,688252] et [137,837164, 137,852658] µm, les erreurs B4b restent **105,183253 % et 126,612402 %** au seuil de 1 %. Les six non-régressions B4b à bras nul ne testaient pas cette cinématique.

![Moyenne chargée et nœud 242](figures/09-directions.png)

## 2. Ce que le transport change à champ fixé

Avec Eab = uₐᵀKᵦuₐ/2, le premier indice désigne le déplacement. E01 et E10 sont des évaluations hors équilibre. Les valeurs sont en µJ, avant arrondi dans le [tableau croisé](CROSS_ENERGY_MATRIX.csv). L’écart de fermeture reste inférieur à 10⁻⁸ pour les huit évaluations.

| Charge | Énergie | Membrane | Flexion | Cisaillement | Perçage | Total |
|---|---|---:|---:|---:|---:|---:|
| FY | E00 | 65,5244 | 15,5712 | 0,1531 | 21,7271 | 102,9758 |
| FY | E01 | 24,4265 | 15,5712 | 0,1531 | 21,7239 | 61,8747 |
| FY | E10 | 273,4909 | 73,9443 | 0,5095 | 104,5203 | 452,4650 |
| FY | E11 | 24,8645 | 73,9443 | 0,5095 | 104,5040 | 203,8222 |
| FZ | E00 | 161,2776 | 76,5116 | 2,9796 | 80,6373 | 321,4060 |
| FZ | E01 | 2,8224 | 76,5116 | 2,9796 | 80,6274 | 162,9409 |
| FZ | E10 | 908,7705 | 311,7570 | 8,8803 | 368,1501 | 1 597,5580 |
| FZ | E11 | 6,0360 | 311,7570 | 8,8803 | 368,0983 | 694,7716 |

![Les deux champs sont lus avec les deux transformations](figures/04-energies.png)

Sur u₁, la membrane perd 90,9085 % et 99,3358 % de son énergie. La flexion et le cisaillement sont invariants à déplacement fixé. Leurs énergies augmentent lorsque le champ change. Le transport agit par le couplage des translations et des rotations.

Pour la matrice réduite en coordonnées homogènes (u, Lθ), la variation relative de Frobenius vaut 1,07918 × 10⁻⁴. Les normes de ΔK = K₁ − K₀ sont 0 pour TT, 5,24607 × 10⁶ N/m pour TR et RT, 2 303,72 N/m pour RR. Les variations par contribution valent 7 419 244, 0, 6,63 × 10⁻¹⁰ et 314,13 N/m. La somme matricielle ferme à 3,36 × 10⁻¹⁵ près sur la norme du changement. La variation est de signe indéfini. Une faible variation de norme globale peut changer fortement une énergie résultant de termes qui se compensent.

## 3. Attribution signée de la hausse de compliance

| Grandeur en µJ sauf mention | FY | FZ |
|---|---:|---:|
| C₀ | 205,951664 | 642,812017 |
| C₁ | 407,644475 | 1 389,543279 |
| ΔC | +201,692810 | +746,731262 |
| Hausse relative | +97,9321 % | +116,1664 % |
| Membrane | +201,678386 | +746,686750 |
| Flexion | 0 | 0 |
| Cisaillement | −5,02 × 10⁻¹³ | −6,48 × 10⁻¹² |
| Perçage | +0,014425 | +0,044512 |
| Part membranaire signée | 99,992848 % | 99,994039 % |
| Part après valeurs absolues élément par élément | 99,987724 % | 99,990700 % |

Chaque contribution est u₁ᵀ(K₀ⱼ − K₁ⱼ)u₀. Les corrections de résidu et d’asymétrie sont explicitées dans la [dérivation](DERIVATION.md). L’écart relatif maximal atteint 6,84 × 10⁻¹¹ par les blocs, 7,74 × 10⁻¹¹ avec les matrices réduites symétrisées. Cette identité répartit le changement entre les deux états archivés. Elle ne prédit ni une solution obtenue en changeant un seul bloc ni la flèche ponctuelle.

Du pied au bord libre, les quatre quarts portent respectivement −0,56 %, 6,42 %, 37,45 %, 56,68 % de ΔC sous FY et 8,63 %, 35,32 %, 38,28 %, 17,78 % sous FZ. La membrane contribue négativement sur 46 facettes sous FY, aucune sous FZ. La baisse d’énergie à u₁ fixé culmine sur les facettes 161–162 sous FY (2,865 µJ chacune) et 109–110 sous FZ (7,918 µJ). Ces deux répartitions répondent à des questions différentes.

![Attribution signée et quarts de portée](figures/05-compliance.png)

![Localisation à champ candidat fixé](figures/06-localisation.png)

## 4. La rotation physique locale domine la baisse de membrane

Un mouvement rigide de l’espace est ajusté aux positions physiques de chaque voisinage. La partie restante est appelée déformante. La différence d’énergie de membrane sur u₁ se décompose ainsi, en µJ, pour la partition par facette.

| Charge | Rigide pur | Croisé signé | Reste déformant | Baisse nette |
|---|---:|---:|---:|---:|
| FY | 264,8625 | −16,3950 | 0,1590 | 248,6265 |
| FZ | 863,5073 | +39,1019 | 0,1252 | 902,7345 |

Après retrait du mouvement rigide, 99,936 % et 99,986 % de la baisse nette disparaissent. Sur les bandes transversales, ces proportions restent de 99,932 % et 99,982 %. Sur les bandes longitudinales complètes, elles descendent à 86,21 % et 90,24 %. Les mouvements ajustés dépendent de la taille du support et les termes croisés changent de signe. La projection cinématique n’est pas orthogonale pour l’énergie.

Sur les seuls restes de facette, le rapport des variations absolues aux variations absolues du champ complet est de 0,0637 % et 0,0139 % sur u₁, de 0,1303 % et 0,0303 % sur u₀. Il reste sous le seuil descriptif de 1 %. La contrainte parasite ancienne est mesurable. Une déformation réelle de la poutre peut inclure des rotations locales presque rigides successives. Leur faible coût dans le candidat doit être confronté à une métrique indépendante de coque.

![Rigide, terme croisé et reste](figures/03-membrane.png)

## 5. Deux façons de revenir sur l’arête physique

Les 332 arêtes intérieures ont deux parcours opposés. Chaque extrémité porte un seul déplacement et une seule rotation physiques. Les valeurs transportées à des points projetés distincts diffèrent jusqu’à 83,95 et 135,46 nm sur u₁. Un retour nodal avant interpolation rétablit la continuité à 3,58 × 10⁻¹⁶ U et 5,91 × 10⁻¹⁶ U/L près sur les quatre lectures par direction.

![Positions physiques et deux projections voisines](figures/01-projections.png)

Si l’on interpole d’abord les translations planes puis que l’on revient au point physique avec le directeur interpolé, les deux traces diffèrent d’un terme quadratique explicite. Sous FY et FZ, les maxima sur u₁ valent 0,7035 et 2,4747 nm, soit 2,46 et 5,36 millionièmes de U. Sur 108 et 89 arêtes, le seuil descriptif de 10⁻⁶ U est franchi. Ce prolongement ne constitue pas une trace physique unique prescrite par le produit. Aucune rupture de l’assemblage C0 n’est détectée.

![Écarts avant et après retour au même point](figures/02-traces.png)

Un contrôle supplémentaire compare l’allongement tangent à celui de la corde physique sur chacun des deux côtés. L’écart quadratique moyen sur u₁ passe de 5,985 × 10⁻⁶ à 1,422 × 10⁻⁹ sous FY et de 1,081 × 10⁻⁵ à 1,847 × 10⁻⁸ sous FZ. L’identité de corde ferme à 2,47 × 10⁻¹⁷ près. Cela appuie la correction de la cinématique tangentielle aux arêtes. Les composantes membranaires intérieures restent à vérifier.

Les [coupes](SECTION_TRANSFER.csv) additionnent les actions des facettes du côté isolé, couples nodaux compris. L’écart maximal de moment sur PL passe de 0,23039 à 1,65 × 10⁻¹⁰ au plus sous FY et de 0,52407 à 3,84 × 10⁻¹⁰ au plus sous FZ. Le transfert physique des moments est rétabli. Un saut de résultante locale n’est pas à lui seul un défaut de déplacement.

## 6. Pourquoi le perçage devient-il majoritaire ?

| Effet sur le perçage | FY | FZ |
|---|---:|---:|
| Changement total E11 − E00, µJ | +82,77689 | +287,46098 |
| Changement direct E01 − E00, µJ | −0,00321 | −0,00993 |
| Changement direct E11 − E10, µJ | −0,01631 | −0,05183 |
| Part de l’énergie finale | 51,2721 % | 52,9812 % |
| Part du premier quart dans le perçage final | 12,4143 % | 62,6771 % |
| Part du reste de la portée | 87,5857 % | 37,3229 % |
| Première bande / dernière bande | 0,00925 % / 0,03024 % | 1,58053 % / 0,00021 % |
| Dérivée conditionnelle de C en α = 1, µJ | −209,0080 | −736,1966 |

L’effet direct sur l’énergie de perçage reste inférieur à 0,020 % de sa hausse nette et son signe est opposé. Sur les deux chemins, le changement de champ suffit à expliquer la hausse à ce petit terme près. La moyenne pondérée de l’écart de perçage dans chaque facette porte 99,960 % et 99,529 % de l’énergie finale. L’essentiel du coût vient d’un écart local persistant.

![Rotation normale, rotation tangentielle et écart de perçage](figures/07-drilling.png)

Au milieu de la largeur, la normale continue vaut (0, −sin φ, cos φ). Près du pied, FZ est presque normale à la surface, FY presque tangentielle. La composante normale de FY augmente avec la vrille tandis que le bras extérieur décroît. Dans Q1, les termes en rotation normale au carré, spin au carré et produit croisé représentent respectivement 13,909, 0,018 et −0,954 µJ sous FY contre 210,261, 0,879 et +19,573 µJ sous FZ. La concentration FZ suit surtout la rotation normale près du pied. La seule orientation de la charge ne détermine pas ce champ. Aucune cause commune avec le crochet de Raasch à facettes planes n’est acquise.

## 7. Stabilité et décision

Les [diagnostics spectraux](SPECTRAL_DIAGNOSTICS.md) trouvent deux directions d’essai peu énergétiques, proches dans les deux opérateurs et riches en perçage. Aucun des quatre vecteurs de Ritz de chaque opérateur ne satisfait le critère de résidu. Aucune forme propre n’est publiée. Les matrices réduites restent **NOT_CERTIFIED**. Les [sept hypothèses](HYPOTHESES.json) distinguent cette incertitude de l’attribution de compliance.

| Domaine | Verdict |
|---|---|
| Reproduction des états | PASS |
| Fermeture des énergies croisées | PASS |
| Attribution algébrique de compliance | ESTABLISHED |
| Compatibilité des DDL physiques | PASS |
| Compatibilité des champs aux arêtes | INCONCLUSIVE |
| Modification membranaire | QUANTIFIED |
| Rôle du perçage | PARTIAL |
| Stabilité globale | NOT_CERTIFIED |
| Origine dominante de la souplesse | PARTIAL |
| Correction produit | UNCHANGED_CANDIDATE |
| Qualification MITC4 | UNCHANGED |

**Proposition B4d, sans lancement.** Examiner d’abord le sous-espace faible commun sur les mêmes archives. Encadrer ses valeurs et sa projection sur les champs FY et FZ avant d’y voir un mécanisme parasite. Si ce signal ne rend pas compte de l’écart, utiliser un témoin déformant manufacturé sur l’hélicoïde, avec métrique exacte, gradients de rotation et superposition rigide contrôlée. La [proposition détaillée](LIMITATIONS.md) sépare les deux décisions. Maintenir le candidat expérimental et la PR #200 ouverte sans fusion. Aucun réglage du perçage, aucune modification produit ou de qualification.


**Portée des documents publics.** Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.
