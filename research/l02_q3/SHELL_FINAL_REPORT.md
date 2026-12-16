# Clôture scientifique des coques MITC3 et MITC4

QF Solver 0.3.0 · L02-Q3 · Document soumis à Quentin Farinazzo

**Verdict proposé — `SHELL_RESEARCH_CLOSED_FOR_030`**. Les preuves et les restrictions nécessaires à la préparation de la release sont documentées. Les décisions officielles de qualification sont celles du registre, par empreinte et par observable. MITC3 et MITC4 ont une route générique expérimentale.

[Rapport HTML et filtres de la matrice](SHELL_FINAL_REPORT.html) · [MITC3 CSV](MITC3_QUALIFICATION_MATRIX.csv) · [MITC4 CSV](MITC4_QUALIFICATION_MATRIX.csv) · [JSON](QUALIFICATION_MATRIX.json) · [Décision Owner](OWNER_DECISION_DRAFT.md) · [Texte de release](RELEASE_SHELL_LIMITATIONS.md) · [Feuille de route](POST_030_RESEARCH_ROADMAP.md) · [Provenance](PROVENANCE.md)

## Décision de release

| Question | Conclusion |
|---|---|
| Plaque isotrope plane et régulière, déplacement, moments et effort tranchant nécessaires | MITC4 est le premier choix dans le domaine des témoins, avec 15 critères N3 satisfaits à trois épaisseurs discrètes. |
| Membrane affine ou déplacements et moments sur les triangles B1 | Les deux familles ont des preuves bornées. MITC3 atteint les critères étudiés de flèche, travail et moments à N3 et échoue au critère de cisaillement à 2 et 20 mm. |
| Distorsion plane MITC4 | Le patch affine distordu et le modèle E1 exact sont vérifiés dans leurs périmètres respectifs. Le témoin de plaque distordue N2 conserve son écart de Q de 10,432575 % comme résultat diagnostique. |
| Courbure, gauchissement et torsion | Scordelis–Lo 40×40 relève d’une adoption historique limitée à deux UZ signés. Les autres résultats défavorables du toit, les refus de B4 et les échecs de Raasch restent visibles. |
| Post-traitement | Centres et faces natifs contrôlés. Moyennes nodales B2a compatibles. Champs distribués natifs `NOT_VERIFIED_NATIVE_POST`. |
| Stratifiés, dynamique et comparaison 3D | Examiner le registre et les preuves propres à la route. Les témoins isotropes statiques prévus par Q3 ne couvrent pas ces domaines. La plaque de 200 mm a un oracle de plaque. |

Les matrices séparent la décision scientifique (`VERIFIED_IN_SCOPE`, `FAILED_IN_SCOPE`, `PARTIALLY_VERIFIED`, `NOT_VERIFIED`, `NOT_IMPLEMENTED`) du statut de qualification. Une colonne distincte décrit le texte proposé à l’Owner. Une réussite de l’API, un bilan satisfait, un écart de précision dans la tolérance et une adoption de qualification sont quatre observations distinctes.

## 1. Plaques planes et épaisseurs

B1 étudie un état de membrane affine sur quatre patchs et des plaques de Reissner–Mindlin de 1 × 0,8 m sous charge sinusoïdale, à trois épaisseurs discrètes. Les patchs réguliers et distordus restent coplanaires. Aux quatre patchs, les maxima relatifs sur le déplacement, N et l’énergie sont 7,563×10⁻¹⁵, 5,234×10⁻¹⁵ et 2,099×10⁻¹⁵ pour une limite 10⁻⁸. Les mesures nodales B1 avant correction peuvent être erronées si l’on interprète des composantes locales moyennées comme des composantes XY. [B1 et B2a](PROVENANCE.md)

Erreurs N3 régulières relatives exprimées en pourcentage. N3 correspond à 40×32 cellules, subdivisées en deux triangles pour MITC3.

| Famille et épaisseur | Centre ≤1 | Flèche L² ≤1 | Travail ≤2 | Moments L² ≤5 | Q L² ≤10 |
|---|---:|---:|---:|---:|---:|
| MITC3 2 mm | 0,266264 | 0,407838 | 0,397438 | 3,531130 | **74,804911 FAIL** |
| MITC3 20 mm | 0,232727 | 0,375437 | 0,364111 | 2,951744 | **15,811440 FAIL** |
| MITC3 200 mm | 0,173868 | 0,327785 | 0,315061 | 2,909785 | 4,152469 |
| MITC4 2 mm | 0,055054 | 0,191430 | 0,186627 | 2,116073 | 2,627386 |
| MITC4 20 mm | 0,054718 | 0,191103 | 0,186292 | 2,116073 | 2,627386 |
| MITC4 200 mm | 0,028652 | 0,165831 | 0,160260 | 2,116049 | 2,627372 |
| MITC4 20 mm, E1 distordu | 0,144449 | 0,221986 | 0,215223 | 2,344926 | 4,172471 |

Quinze critères N3 réguliers sur quinze sont satisfaits pour MITC4. Les cinq critères et les bilans E1 passent. Les adoptions Lot07 concernent les modèles exacts T2 et T20. Le modèle mince T2 a bénéficié d’une correction de résidu documentée et limitée à son empreinte. La version, les appuis, la charge, le facteur de cisaillement et la phase de distorsion font partie des preuves. La qualification proposée n’interpole pas les épaisseurs. À 200 mm, la comparaison établit des observables de plaque face à Reissner–Mindlin. [Proposition et identités Q2](OWNER_DECISION_DRAFT.md)

## 2. MITC3, cisaillement transverse et représentation

- **B3a et B3b.** Le motif dépend de la distribution des diagonales. À 2 mm, Q L² vaut 74,8049 % pour le damier N3 historique, 31,1756 % pour AC uniforme et 107,3915 % pour les colonnes alternées. Les deux variantes échouent à 10 %. AC concentre davantage son défaut au pourtour, tandis que le damier et les colonnes donnent des signatures alternées. Une faible erreur de rotation ou de flèche ne suffit pas pour garantir Q.
- **B3c.** De 40×32 à 80×64, la bande AC qui contient 80 % de l’erreur quadratique se resserre de 16,41–17,19 mm à 7,81–8,59 mm. Le Q L² d’AC80 reste à 17,5046 %, celui de DAM80 à 66,9692 %. Les deux états fins ont un résidu historique supérieur à 10⁻⁸, respectivement 3,1911×10⁻⁸ et 2,6266×10⁻⁸. **FAIL conservés**.
- **B3d.** Sur les deux systèmes archivés MIXTE, les variations de Q dues à la correction algébrique valent 9,18×10⁻¹⁰ et 2,84×10⁻¹⁰ de la norme L² de l’erreur initiale. Le diagnostic algébrique ne réécrit pas les FAIL de B3c. Les champs archivés conservent leurs défauts de discrétisation.
- **B3e.** Prescrire les rotations exactes des sommets de bord ne supprime pas le défaut AC. L’intégrale quadratique AC dans les 25 premiers mm augmente de 0,6452 % sur AC40 et de 0,1618 % sur AC80. Les deux TRACE fins échouent au seuil de résidu 10⁻⁸, avec 2,5902×10⁻⁸ et 1,4941×10⁻⁸ en relecture dyadique. **FAIL conservés**. La correction B3d des systèmes MIXTE ne s’étend pas à ces systèmes TRACE.
- **B3f, preuve en PR.** Les champs compatibles de Kirchhoff à flèche quadratique sont reproduits par le cisaillement lié condensé sur les facettes testées. Quatre cubiques échouent. Une partie du cisaillement physique est aussi atténuée par la condensation stationnaire à second membre interne nul. Sur 12 792 carrés réservés, la prédiction de la moyenne avant équilibre donne au plus 0,120 % d’écart de norme par groupe et un cosinus minimal de 0,999999948. La redistribution après équilibre, notamment l’erreur AC au bord, reste ouverte. Aucune correction mécanique validée ne résulte de ces essais. [B3a à B3f](PROVENANCE.md)

## 3. Courbure, gauchissement et torsion

### Scordelis–Lo

Comparaison séparée des deux UZ globaux aux rives A− et A+ avec une bande de −302,04 à −302,00 mm. Seuil de distance normalisée 1 % à chaque rive.

| Famille | 20×20 | 40×40 |
|---|---|---|
| MITC3 | 7,789546 %, **FAIL** | 1,420389 %, **FAIL** |
| MITC4 | 1,444547 %, **FAIL** | 0,188311 %, **PASS** |

La différence en norme 2 entre charges nodales triangulaires et quadrilatérales vaut 33,33 % de la norme MITC4 aux deux niveaux. Chaque chargement est cohérent avec ses fonctions de forme. Les quatre bilans passent et les quatre valeurs d’API sont PASS avec WARNING. Deux niveaux donnent une comparaison de ces maillages uniquement. L’adoption par empreinte du 40×40 MITC4 porte sur les seuls UZ signés, aucune convergence, aucun champ interne ni autre agrégat. L’évaluation historique `FAIL_SERIES` demeure. [Décision officielle et B2b](PROVENANCE.md)

### Poutre pré-vrillée et candidat de transport

B4 refuse les quatre cas MITC4 pour bilan de moment. Les déplacements internes capturés avant refus restent diagnostiques. MITC3 retourne les quatre états, avec 45,2237 % et 58,5083 % de distance à la référence sur les deux charges fines, pour 1 %. B4a localise un défaut de transport entre sommets physiques et projections planes. Le candidat B4b restaure les invariances visées et le bilan de moment dans le témoin. Il donne **105,18 %** et **126,61 %** d’erreur de déplacement. Sa recommandation reste `KEEP_EXPERIMENTAL_CANDIDATE`.

B4c relie plus de 99,99 % de l’augmentation de compliance entre les deux opérateurs M2 à la modification du bloc de membrane. Cette identité de comparaison entre opérateurs ne détermine pas quelle est la résistance physique. B4d localise 62,1954 % et 63,5736 % de l’écart dans l’espace commun des directions basses, avec positivité limitée aux deux réductions traitées. Le volet hélicoïde manufacturé B4d est `NOT_EXECUTED`.

Sur le seul champ imposé **D₂**, les références objectives de B4e vont de **12,583455 à 13,320688 N/m**. L’opérateur historique donne **63,417463 N/m** et le candidat **12,800103 N/m**. Le résultat soutient la suppression du surplus de rigidité membranaire historique sur D₂. Le couplage croisé avec la bissectrice reste sensible à la reconstruction. Une proximité sur cette direction ne règle ni la précision globale de la poutre ni l’admissibilité du candidat. La PR #200 et les lectures utilisant ses opérateurs sont identifiées en recherche. [B4 à B4e et comparaison des sources](PROVENANCE.md)

### Crochet de Raasch et bande cylindrique

B5 obtient 149,189634 et 179,704727 mm pour un UZ(A) de référence de +127,5588 mm issu de calculs 3D extrapolés. Les erreurs **16,9575 %** et **40,8799 %** et la variation **23,9224 %** préservent les deux échecs prospectifs à 2 %. Les bilans passent et le moment tangent au raccord est de −9,698298 N·m aux deux niveaux. B5a constate que 93,33 % de la hausse de densité de perçage relève des moyennes régionales et mesure un transfert de couples différent sous raffinement. Le **FAIL brut de membrane N2 demeure à 6,4434×10⁻⁸ pour 10⁻⁸**.

B5b isole sur deux facettes le couplage de rotation normale avec la torsion et le cisaillement brut. B5c vérifie à rayon fixé la neutralité du directeur continu par la dérivée totale. Dans la représentation facettisée, l’écart de variation du directeur et le cisaillement décroissent, mais la torsion par facette persiste. Son énergie tend analytiquement vers **2,619750 µJ** pour la rotation normale constante et **1,309875 µJ** pour la rotation normale sinusoïdale. Le cisaillement normal parasite tend vers zéro. Le perçage conserve un coût séparé. Les profils tangentiels retrouvent les limites physiques prévues. Le pli de B5b, à deux directeurs physiques distincts, reste cohérent avec son oracle.

**B5c — `PERSISTENT_DISCRETE_DIRECTOR_COUPLING`**, 14 210 identités satisfaites, tête scientifique `73cd7332f09868ae6959db14417a237d979f698a`. La signature est compatible avec B5a, avec H8 `PARTIALLY_SUPPORTED`. La part causale dans la flèche de Raasch et la précision de ses champs physiques restent indéterminées. Sur Raasch l’origine dominante reste `PARTIAL`. [B5 à B5c](PROVENANCE.md)

## 4. Récupération et preuves de produit

B2a a relu 24 états à déplacement fixé et préservé les 16 176 résultats élémentaires. Les déformations de membrane, courbures et cisaillement nodaux compatibles sont transformés dans un repère tangent commun puis moyennés. B2b vérifie 248 occurrences compatibles et 3 996 `non_coplanar` sur les quatre modèles du toit. Pour ces dernières, les champs concernés restent absents, avec accès aux contributions et aux repères parents. L’export VTU B2a porte les scalaires de face avec masques. La reconstitution à Q12 et les champs aux points natifs ne sont pas interchangeables. Le dossier de release précise comment lire chaque sortie. [Limites d’exploitation](RELEASE_SHELL_LIMITATIONS.md)

La matrice JSON indexe les décisions historiques trouvées dans les manifestes produit dédiés aux coques, y compris les témoins statiques et dynamiques. Les statuts génériques, les restrictions de route et les seuils historiques conservent leur interprétation. L’audit ne revendique pas d’indépendance d’équipe ou de modèle. Il relit les comparaisons et les contre-vérifications consignées, avec les réserves d’accès détaillées dans la provenance.

La proposition est prête pour une décision documentaire de l’Owner. Pour les preuves postérieures à 0.3.0, les trois axes portent sur la représentation MITC3, l’objectivité du MITC4 gauchi et la neutralité du directeur continu. [Projet de décision](OWNER_DECISION_DRAFT.md) · [Feuille de route](POST_030_RESEARCH_ROADMAP.md)
