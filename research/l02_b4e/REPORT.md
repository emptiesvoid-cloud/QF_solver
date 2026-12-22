# L02-B4e · Quelle rigidité membranaire justifie le champ D₂ ?

**Sur D₂, les sept références physiques soutiennent la suppression d’une rigidité parasite historique.** La surface bilinéaire des 192 quadrilatères donne **12,7687 N/m**. Les six reconstructions objectives sur l’hélicoïde donnent de **12,5835 à 13,3207 N/m**. Le candidat K₁ donne 12,8001 N/m, l’opérateur historique K₀ 63,4175 N/m.

La résistance de K₁ se situe dans l’enveloppe des reconstructions. Le plus grand déficit observé de K₁ vaut 0,5206 N/m sur les 50,6174 N/m supprimés. Le couplage de D₂ avec sa bissectrice reste sensible au choix de l’interpolation. Cette incertitude et les erreurs de flèche de B4b interdisent de conclure à la justesse globale du candidat.

Le [dossier B4e, PR #208](https://github.com/emptiesvoid-cloud/QF_solver/pull/208) situe les comparaisons de rigidité sur D₂. Les sept références sont proches de K₁ selon le critère signé retenu. Cette lecture à état fixé ne démontre pas la précision globale en flèche. Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.

## 1. Deux champs archivés, sans nouvelle recherche propre

La grille GRID48x4 est le maillage M2 de B4. Elle contient 245 nœuds, 1 470 DDL et 1 440 DDL libres. D₂ désigne la différence normalisée issue du deuxième couple principal B4d. BIS2 désigne sa bissectrice M₂. Les deux champs sont orthogonaux pour q = (u,Lθ), L = 0,3048 m. Le signe commun de chaque fichier est fixé par UY positif au nœud 242.

La reconstruction des directions principales a et b à partir des normes avant normalisation donne un angle de 0,704478778°. La somme des erreurs d’appartenance aux deux espaces archivés est 1,74 × 10⁻¹⁵, contre 0,02459 pour le signe relatif opposé. L’inversion fournit a = c BIS2 − s D₂ et b = c BIS2 + s D₂. L’archive contient les quatre vecteurs en coordonnées physiques et homogènes. L’écart maximal des 162 contrôles de la porte A est 9,78 × 10⁻¹¹ pour une limite de 10⁻⁸.

![Normes des translations et rotations par station](figures/01-champs.png)

| Champ et opérateur | Membrane | Flexion | Cisaillement | Perçage | Total en N/m |
|---|---:|---:|---:|---:|---:|
| D₂ · K₀ | 63,417463 | 12,731697 | 0,208729 | 19,485703 | 95,843592 |
| D₂ · K₁ | 12,800103 | 12,731697 | 0,208729 | 19,482671 | 45,223200 |
| BIS2 · K₀ | 0,010554 | 0,355586 | 0,365867 | 6,416976 | 7,148984 |
| BIS2 · K₁ | 0,001101 | 0,355586 | 0,365867 | 6,416438 | 7,139992 |

Les projections de force sur D₂ valent +0,102058 N sous FY et −0,196442 N sous FZ. Avec le quotient total ρ, p²/ρ donne la compliance restreinte à cette seule droite. D₂ ne constitue pas un mode propre supplémentaire.

| Charge | K₀ en µJ | K₁ en µJ | Différence en µJ | ΔC historique en µJ | Rapport |
|---|---:|---:|---:|---:|---:|
| FY | 108,674777 | 230,319415 | +121,644639 | +201,692810 | 60,3118 % |
| FZ | 402,631518 | 853,315356 | +450,683838 | +746,731262 | 60,3542 % |

Ces rapports ne s’additionnent pas aux restrictions de B4d dont les espaces se recouvrent. Les deux déplacements K₀ de B4 demeurent les diagnostics de refus pour défaut de moment. Les deux états B4b ont été retournés avec WARNING.

## 2. Comparaison des résistances sur D₂

Chaque nombre est une forme de rigidité A(D₂,D₂), en N/m pour l’amplitude homogène choisie. Pour une amplitude physique z en mètres, l’énergie associée vaut z² A/2. Les deux ancres utilisent les contractions B4d en pleine précision. Les écarts sont signés dans le sens référence moins opérateur. L’indicateur r = (A_R − A₁)/(A₀ − A₁) reste non borné.

| Référence | D₂ en N/m | Écart à K₀ | Écart à K₁ | r | Sensibilité ou convention |
|---|---:|---:|---:|---:|---|
| K₀ | 63,417463 | 0 | +50,617361 | 1 | Plan historique |
| K₁ | 12,800103 | −50,617361 | 0 | 0 | Plan avec transport |
| PHYS | 12,768719 | −50,648744 | −0,031383 | −0,000620 | Sommets physiques, bilinéaire |
| LIN SEC | 12,771280 | −50,646184 | −0,028823 | −0,000569 | Linéaire, rotation de section |
| LIN FIT | 12,768801 | −50,648662 | −0,031301 | −0,000618 | Linéaire, ajustement global |
| NAK SEC | 13,320688 | −50,096775 | +0,520585 | +0,010285 | Cubique sans nœud, section |
| NAK FIT | 13,320681 | −50,096782 | +0,520579 | +0,010285 | Cubique sans nœud, global |
| NAT SEC | 12,583455 | −50,834008 | −0,216648 | −0,004280 | Cubique naturelle, section |
| NAT FIT | 12,585899 | −50,831565 | −0,214204 | −0,004232 | Cubique naturelle, global |

![Rigidités et agrandissement du rapport signé](figures/02-comparaison.png)

**Sept références sur sept restent dans la classe de proximité de K₁**, définie par |r| ≤ 0,10. En incluant l’incertitude numérique, r va de −0,004281 à +0,010285 en arrondissant vers l’extérieur. Le complément signé 1 − r va donc d’environ 98,97 % à 100,43 %. Un complément supérieur à 100 % signifie que la référence est encore moins rigide que K₁. Ces pourcentages situent des travaux sur D₂. Ils ne mesurent aucune part causale de l’erreur de flèche.

Le surplus de K₀ sur les références va de **50,0968 à 50,8340 N/m**. Le défaut signé éventuel de K₁ va de **−0,2166 à +0,5206 N/m**. Le signe de ce petit solde reste indéterminé entre reconstructions. La baisse affichée à six décimales vaut 50,617360 N/m si l’on soustrait les ancres arrondies et 50,617361 N/m si l’on arrondit leur différence en pleine précision. Les deux calculs sont publiés.

## 3. Ce que changent la géométrie et l’interpolation

PHYS interpole séparément la position et la translation des quatre sommets physiques. Le calcul différentie la métrique de cette surface. La loi de contraintes planes emploie E = 199,948 GPa environ, ν = 0,22 et t = 8,128 mm. Aucun DDL de perçage n’entre dans les références. La géométrie lisse reprend la vrille de 90° autour de X et la largeur de 27,94 mm du contrat. Les aires obtenues sont 0,0085227012 m² sur PHYS et 0,0085234632 m² sur l’hélicoïde. Au contrôle Q12, le minimum de det g sur PHYS vaut 0,9997366 et le cosinus minimal avec la normale analytique dépasse 0,9999999999.

En gardant l’interpolation bilinéaire cartésienne des translations et en changeant seulement la géométrie et sa mesure, on passe de 12,768719 à 12,781260 N/m. Ce contraste déplace r de +0,000248. Sur l’hélicoïde, une interpolation cartésienne brute reproduit une rotation de la surface interpolée IX. L’écart avec la rotation de X explique le travail non nul des témoins RAW. Pour une rotation unitaire autour de Y, LIN RAW donne 1,14312 N/m dans la convention d’amplitude, NAT RAW 0,008227 et NAK RAW 3,84 × 10⁻⁹. Les trois témoins sont publiés séparément.

SEC et FIT ajoutent Ω × (X − IX) et sa dérivée complète. SEC estime la rotation à chaque section, FIT ajuste un solide rigide sur les 245 translations. Ces deux conventions restituent les six mouvements rigides. Leur écart maximal à interpolateur identique vaut 0,002479 N/m, soit 0,000049 en r. L’écart de 0,737233 N/m entre les deux extrêmes provient surtout des choix de spline aux bords. Il décrit la sensibilité de champs imposés, sans valeur d’intervalle de confiance.

![Cartes des travaux de rigidité sur les 192 facettes](figures/03-rigidite.png)

## 4. Localisation et comparaison à B4c

Les quatre facettes de la dernière bande portent 84,57 % du travail PHYS et 84,61 % de celui de K₁, contre 21,93 % sous K₀. Suivant les reconstructions objectives lisses, cette part varie de 81,69 % à 86,78 %. Le profil de déplacement de D₂ est distribué, alors que le travail physique de sa membrane se concentre au bord. L’écart local absolu cumulé entre PHYS et K₁ est 0,046275 N/m, pour une différence signée de −0,031383 N/m. L’écart absolu atteint 1,43623 N/m entre NAK SEC et K₁. Une valeur intégrée proche peut donc cacher des redistributions.

![Moyenne quadratique des déformations tangentielles par facette](figures/04-deformation.png)

| Quart | K₀ en N/m | K₁ en N/m | PHYS en N/m | K₀ − K₁ en N/m | Part de la baisse |
|---|---:|---:|---:|---:|---:|
| 1 · pied | 1,31426 | 0,23016 | 0,23239 | +1,08409 | 2,14 % |
| 2 | 9,87551 | 0,03256 | 0,03458 | +9,84295 | 19,45 % |
| 3 | 20,21515 | 0,16824 | 0,16938 | +20,04690 | 39,60 % |
| 4 · bord | 32,01255 | 12,36914 | 12,33237 | +19,64342 | 38,81 % |

Les deux derniers quarts portent **78,41 %** de la baisse sur D₂. B4c mesure sur les déplacements archivés le terme croisé u₁ᵀ(K₀,mem − K₁,mem)u₀. Il vaut 201,6784 µJ sous FY et 746,69 µJ environ sous FZ, soit 99,992848 % et 99,994039 % de la hausse de compliance. Les deux derniers quarts en portent 94,15 % et 56,05 %. Sur u₁ fixé, les différences d’énergie membranaire de B4c sont encore d’autres observables. Le tableau signé conserve ces trois lectures avec leurs propres unités et dénominateurs.

![Parts signées du travail par quart et par champ](figures/05-quarts.png)

## 5. L’information portée par la bissectrice

M désigne BIS2. Les combinaisons D₂ ± M sont conservées sans renormalisation. Le terme DM est évalué directement puis par la différence des deux formes diagonales divisée par quatre. Les cinq travaux sont exprimés en N/m.

| Référence | DD | MM | DM | D₂ + M | D₂ − M | DM / √(DD MM) |
|---|---:|---:|---:|---:|---:|---:|
| K₀ | 63,417463 | 0,010554 | +0,739414 | 64,906846 | 61,949189 | +0,904 |
| K₁ | 12,800103 | 0,001101 | −0,042366 | 12,716471 | 12,885936 | −0,357 |
| PHYS | 12,768719 | 0,000718 | +0,029379 | 12,828195 | 12,710680 | +0,307 |
| LIN SEC | 12,771280 | 0,000718 | +0,029372 | 12,830742 | 12,713255 | +0,307 |
| LIN FIT | 12,768801 | 0,000718 | +0,029354 | 12,828228 | 12,710812 | +0,306 |
| NAK SEC | 13,320688 | 0,002698 | −0,089114 | 13,145157 | 13,501614 | −0,470 |
| NAK FIT | 13,320681 | 0,002698 | −0,089114 | 13,145151 | 13,501608 | −0,470 |
| NAT SEC | 12,583455 | 0,000910 | −0,017828 | 12,548709 | 12,620021 | −0,167 |
| NAT FIT | 12,585899 | 0,000910 | −0,017824 | 12,551160 | 12,622456 | −0,167 |

Le module du couplage normalisé dépasse 0,10 dans toutes les références objectives. **Son signe dépend de la reconstruction**, à orientation des deux champs inchangée. K₁ inverse le signe de PHYS, mais rejoint celui des cubiques. Le travail de la bissectrice est petit. Le contraste 2DM/(DD+MM) vaut +0,460 % sur PHYS, −1,338 % sur NAK SEC et −0,662 % sous K₁. Un fort couplage normalisé ne garantit donc pas un fort effet absolu sur ces combinaisons.

![Coefficient de couplage signé pour les mêmes deux champs](figures/06-polarisation.png)

## 6. Contrôles et incertitudes

| Contrôle | Résultat |
|---|---|
| Valeurs aux nœuds | Écart relatif maximal 3,10 × 10⁻¹⁶ |
| Q4 à Q12, DD | Écart maximal 3,77 × 10⁻⁷ N/m |
| Q8 à Q12, cinq formes | Écart maximal normalisé 1,31 × 10⁻¹³ |
| Superposition rigide, K₁ et sept références | Maximum relatif 6,67 × 10⁻¹¹ |
| Translation et rotation du repère | Maximum relatif 7,24 × 10⁻¹² |
| Amplitudes 0,5 et 2, métriques L/2 et 2L | Écart nul à la précision calculée |
| Plan limite de la première facette | Identité K₀/K₁ à bras nuls, écart à la référence 5,33 × 10⁻¹⁶ |
| Polarisation directe, tous ordres | Écart normalisé maximal 2,66 × 10⁻¹² |
| Deux lecteurs, 30 720 travaux locaux | Écart normalisé maximal 7,48 × 10⁻¹² |
| 50 chiffres, facettes 0, 54, 188, 191 | 144 comparaisons, maximum normalisé 3,33 × 10⁻¹² |

K₀ donne 1 904,79 N/m en RX unitaire et 1 037,64 N/m en RY et RZ. La superposition imposée modifie DD de +1 290,13 N/m sous K₀ et de +7,51 × 10⁻¹² N/m sous K₁. Les translations rigides passent sur les deux opérateurs. L’enveloppe numérique maximale sur r est 5,92 × 10⁻⁹, arrondi des ancres compris. L’écart entre reconstructions la domine. Les résidus locaux sont rapportés aux travaux globaux du bloc ou à la moyenne géométrique des deux travaux diagonaux.

La seconde implémentation emploie les moments de spline et les invariants de la métrique. Son processus est indépendant. Le même agent a écrit les deux codes. Les données sources sont communes. Aucun avis indépendant de modèle n’est revendiqué. Les incidents de préparation et de vérification, dont la première projection décimale incorrecte, restent dans les preuves.

## 7. Conclusion et limites de décision

**EVIDENCE_SUPPORTS_HISTORICAL_PARASITIC_STIFFNESS_REMOVAL**

H1 et H4 sont confirmées dans le périmètre défini. H2, H3 et H5 ne sont pas soutenues pour la résistance diagonale sur D₂. Le signe du couplage et la petite différence résiduelle entre le candidat et la référence restent sensibles. La suppression d’une résistance historique très supérieure aux sept références est justifiée sur le champ examiné. Il reste impossible d’attribuer chaque terme retiré à une cause physique exclusive.

La précision de la poutre chargée demeure ouverte. B4b conserve des erreurs de 105,18 % sous FY et de 126,61 % sous FZ. Ni les autres directions de déplacement, ni le cisaillement, ni la flexion, ni la stabilisation ne sont validés par cet examen. La positivité établie par B4d reste limitée aux deux réductions encastrées M2. Aucune convergence au raffinement n’est déduite.

**KEEP_EXPERIMENTAL_CANDIDATE pour B4b.** Conserver #200 en brouillon. Aucune restauration arbitraire de K₀, aucun étalonnage du perçage, aucune modification produit ou de qualification. Aucune résolution globale, recherche spectrale, factorisation globale, conversion dense des systèmes, invocation publique ou création de maillage. Aucun jalon suivant engagé.


**Portée des documents publics.** Consulter [`EVIDENCE.md`](EVIDENCE.md). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`REPORT.html`](REPORT.html)
- [`PROTOCOL.md`](PROTOCOL.md)
- [`DERIVATION.md`](DERIVATION.md)
- [`REFERENCE_GEOMETRY.md`](REFERENCE_GEOMETRY.md)
- [`HYPOTHESES.json`](HYPOTHESES.json)
