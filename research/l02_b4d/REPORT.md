# L02-B4d · Pourquoi deux modes presque identiques révèlent-ils un écart de souplesse ?

**Décision A1 · 15 décembre 2026 · KEEP_EXPERIMENTAL_CANDIDATE**

L’espace commun engendré par les douze directions basses de chaque opérateur porte **62,1954 % sous FY et 63,5736 % sous FZ** de l’augmentation de compliance. Les deux valeurs dépassent le seuil prospectif de 50 %. L’étude s’arrête après la localisation du mécanisme, conformément au mandat. L’hélicoïde manufacturé reste **NOT_EXECUTED**.

La distinction décisive concerne le couplage aux charges. Les douze modes propres de chaque système pris séparément représentent moins de 0,16 % de sa compliance. En soustrayant deux formes propres presque parallèles, leur rotation commune au bord libre s’annule en grande partie. La différence normalisée révèle une déformation distribuée, beaucoup mieux couplée à FY et FZ. Sa rigidité membranaire chute de 63,42 à 12,80 N/m. Ce résultat explique la majeure partie de l’écart entre les deux opérateurs. Il laisse ouverte la valeur physique correcte de cette rigidité.

[Rapport HTML autonome](REPORT.html) · [Dérivation](DERIVATION.md) · [Protocole prospectif](PROTOCOL.md) · [Méthode spectrale](SPECTRAL_METHOD.md) · [Provenance](EVIDENCE.md) · [Limites](LIMITATIONS.md). Les archives historiques complètes ne sont pas redistribuées.

## 1. Les quatre lectures historiques

Le maillage M2 comporte 48 × 4 facettes, 245 nœuds, 1 470 DDL et 1 440 DDL libres. K₀ provient de la wheel B2a utilisée pour B4, K₁ de la wheel expérimentale B4b. Les deux modèles partagent géométrie, connectivités, repères, DDL, encastrement et charges. La projection des translations nodales dans le plan est la différence cinématique étudiée.

| Charge et état | Statut historique | Résidu libre | Moment / PL | C en µJ |
|---|---|---:|---:|---:|
| FY · K₀ | Refus B4 | 9,147 × 10⁻¹⁰ | 0,22044690 | 205,951664 |
| FY · K₁ | Retourné WARNING | 1,351 × 10⁻⁹ | 1,705 × 10⁻¹⁰ | 407,644475 |
| FZ · K₀ | Refus B4 | 1,338 × 10⁻⁹ | 0,52529911 | 642,812017 |
| FZ · K₁ | Retourné WARNING | 3,736 × 10⁻⁹ | 3,976 × 10⁻¹⁰ | 1 389,543279 |

Les déplacements des deux refus demeurent des pièces diagnostiques. Ils satisfont les équations libres à la tolérance historique. Le défaut de moment physique subsiste. Les quatre formes croisées sont reproduites par bloc. La fermeture maximale de l’identité de compliance corrigée des résidus est 2,81 × 10⁻¹¹ sur ΔC. La membrane porte 99,992848 % et 99,994039 % de la hausse totale, conformément à B4c.

C = fᵀu vaut P fois la moyenne du bord chargé. La référence ponctuelle du nœud 242 est distincte. Les flèches B4b restent 91,659146 et 312,381411 µm, avec 105,183253 % et 126,612402 % d’erreur. Le diagnostic spectral ne modifie aucun de ces nombres.

## 2. Douze directions recevables par système

Une LU creuse par opérateur a servi exclusivement à la transformation spectrale, sans décalage. Le contrôle final agit sur S = DᵀKff D en coordonnées (u,Lθ), L = 0,3048 m. Aucune charge n’est entrée dans les facteurs. Les deux recherches rendent douze paires chacune.

| Mesure | K₀ | K₁ |
|---|---:|---:|
| Premier groupe, N/m | 7,145631 · 7,266583 | 7,138552 · 7,266144 |
| Écart entre rangs 2 et 3, N/m | 12,062732 | 12,070700 |
| Rangs 3 à 12, N/m | 19,32931 à 20,38317 | 19,33684 à 20,38964 |
| Résidu direct maximal compensé, N/m | 2,334 × 10⁻⁸ | 2,394 × 10⁻⁸ |
| Résidu relatif maximal compensé | 1,200 × 10⁻⁹ | 1,231 × 10⁻⁹ |
| Défaut d’orthogonalité, borne de Frobenius | 3,89 × 10⁻¹⁵ | 3,78 × 10⁻¹⁵ |
| Applications inverses / passages triangulaires | 115 / 230 | 115 / 230 |

Les 24 résidus de la contre-lecture sont inférieurs à 1,233 × 10⁻⁹, pour une limite fixée à 10⁻⁶. Les intervalles des deux premières valeurs sont distincts. Ces valeurs sont traitées en groupe pour la comparaison des formes proches. Le groupe des dix suivantes peut se poursuivre au-delà du rang 12. Aucun treizième vecteur n’a été recherché.

![Valeurs et résidus dans la métrique historique](figures/01-spectre.png)

**Positivité des deux réductions M2 certifiée.** Une minoration locale vérifiée sur entiers, propagée depuis l’encastrement, donne au moins 4,6224 × 10⁻⁵ N/m pour chaque matrice homogénéisée à L. La seconde preuve vérifie 384 différences entre formes locales et matrices de Gram. Les erreurs d’assemblage flottant et de changement d’échelle sont incluses. Cette borne conservatrice apporte un argument distinct de la LU et de l’échantillon spectral. Elle concerne les deux matrices réduites archivées. Aucun rang de la coque libre ni stabilité uniforme d’une famille de maillages n’en découle.

## 3. Ce que les forces excitent réellement

Pour une direction propre normalisée, la charge généralisée vaut p = vᵀb et sa contribution p²/λ. Dans l’union V des deux espaces, la compliance restreinte découle du petit système de Galerkin de rang 24. Sa différence signée est comparée à ΔC des archives.

| Charge et opérateur | Somme modale, µJ | Part modale de C | Cᵥ, µJ | Part de C dans V |
|---|---:|---:|---:|---:|
| FY · K₀ | 0,052535 | 0,02551 % | 109,422687 | 53,1303 % |
| FY · K₁ | 0,530235 | 0,13007 % | 234,866338 | 57,6155 % |
| FZ · K₀ | 0,237706 | 0,03698 % | 415,564629 | 64,6479 % |
| FZ · K₁ | 2,174676 | 0,15650 % | 890,288810 | 64,0706 % |

| Mesure signée | FY | FZ |
|---|---:|---:|
| ΔC total, µJ | +201,692810 | +746,731262 |
| ΔCᵥ, µJ | +125,443650 | +474,724181 |
| ΔCᵥ / ΔC | **62,195400 %** | **63,573632 %** |
| Différence des sommes modales / ΔC | 0,236846 % | 0,259393 % |
| Complément énergétique dans V / ΔC | 61,958555 % | 63,314238 % |
| Part extérieure à V | 37,804600 % | 36,426368 % |

La norme de projection euclidienne du déplacement sur V atteint 97,82 à 99,22 % de la norme du champ. L’énergie projetée ne représente que 53,13 à 64,65 % du total. Les deux projecteurs répondent à des questions différentes. Le calcul énergétique sur les déplacements archivés retrouve Cᵥ à moins de 3 × 10⁻¹⁰ de C. La seconde lecture par diagonalisation des seules matrices projetées retrouve les parts à 6 × 10⁻¹² près.

![Comparaison des travaux dans les espaces propres et communs](figures/03-participation.png)

## 4. Le doublet du bord libre et sa différence distribuée

Les deux premières directions de chaque matrice ont 89,84 à 90,44 % d’énergie de perçage. La dernière bande concentre 92,32 à 92,98 % de leur énergie. Les rotations des cinq nœuds du bord libre portent plus de 96,6 % de leur norme homogène au carré. Le second mode est pratiquement orthogonal aux charges réparties. Pour le premier, les modules de p sous FY et FZ sont de 0,605 et 1,278 mN sous K₀, puis 1,859 et 3,693 mN sous K₁. Un fort perçage local ne suffit donc pas à désigner une cause de souplesse.

![Distribution de l’énergie propre sur les facettes M2](figures/02-doublet.png)

Les angles principaux entre les doublets sont 0,018518° et 0,704479°. Les deux espaces sont proches, mais leur union est de rang quatre. Pour chaque paire de vecteurs principaux orientés dans le même sens, construire la bissectrice et la différence normalisées. La seconde différence D₂ correspond au plus grand de ces deux angles. Sa norme avant normalisation vaut 0,0122954. La première différence a un quotient supérieur à 13 000 N/m et un couplage négligeable aux charges. D₂ présente une déformation distribuée sur la portée.

![Les rotations du bord se compensent et une translation distribuée apparaît](figures/04-direction.png)

Sur D₂, le signe est fixé par une composante FY positive au nœud 242. Les projections de la charge valent +0,102058 N sous FY et −0,196442 N sous FZ. Le carré de ces projections divisé par le quotient de Rayleigh donne le travail **restreint à la droite D₂**. Cette droite n’est pas une direction propre supplémentaire.

| Travail restreint | FY | FZ |
|---|---:|---:|
| D₂ sous K₀, µJ | 108,674777 | 402,631518 |
| D₂ sous K₁, µJ | 230,319415 | 853,315356 |
| Variation sur D₂, µJ | +121,644639 | +450,683838 |
| Part de ΔC sur D₂ | **60,3118 %** | **60,3542 %** |
| Part de ΔC dans l’union des doublets | 60,4976 % | 60,5493 % |

Ces rapports concernent des espaces qui se recouvrent. Ils ne s’additionnent pas. Le complément orthogonal en énergie de l’espace propre dans V fournit la décomposition additive de la section 3.

## 5. À champ identique, la variation est membranaire

| Contribution au quotient de D₂, N/m | K₀ | K₁ |
|---|---:|---:|
| Membrane | 63,417463 | 12,800103 |
| Flexion | 12,731697 | 12,731697 |
| Cisaillement | 0,208729 | 0,208729 |
| Perçage | 19,485703 | 19,482671 |
| Total | **95,843592** | **45,223200** |

L’écart de perçage sur D₂ est de 0,003031 N/m pour une chute totale de 50,620392 N/m. Sa part relative augmente lorsque le dénominateur diminue. Les valeurs de flexion et de cisaillement sont invariantes à cette précision.

![Rigidité comparée à champ D₂ fixé](figures/05-membrane.png)

La forme croisée sur les deux projections dans V attribue à la membrane **99,99508 %** de ΔCᵥ sous FY et **99,99528 %** sous FZ. Les deux derniers quarts de portée portent respectivement 78,18 % et 77,74 % de cette variation projetée. La concentration des modes au bord et la répartition des travaux de déformation sont donc bien distinctes.

![Variation des travaux projetés par bande et par charge](figures/06-travail.png)

## 6. Robustesse et périmètre de la décision

À L, les douze angles principaux vont de 0,009255° à 0,932633°. La plus petite valeur singulière de la juxtaposition vaut 1,1422 × 10⁻⁴ pour une plus grande de 1,4142. Le rang retenu est éloigné du seuil de troncature. Une reconstruction par bissectrices et différences donne les mêmes travaux restreints à 3,82 × 10⁻¹¹ de C près. La décomposition bilinéaire par facette ferme à moins de 1,30 × 10⁻¹⁰ de ΔC.

| Échelle de rotation | Rang commun | Angle maximal du doublet | FY, ΔCᵥ / ΔC | FZ, ΔCᵥ / ΔC |
|---|---:|---:|---:|---:|
| L/2 | 24 | 0,83708° | 62,195400 % | 63,573632 % |
| L | 24 | 0,70448° | 62,195400 % | 63,573632 % |
| 2L | 24 | 0,66722° | 62,195400 % | 63,573632 % |

La faible rigidité relative des deux premières directions est préservée dans les trois métriques. La comparaison transporte les mêmes espaces physiques. L’invariance de leur travail est une propriété de changement de coordonnées. Les vecteurs restreints à L/2 et 2L ont des résidus complets pouvant atteindre 1,04 × 10⁻² pour le doublet. **Ils ne sont pas déclarés convergés dans ces autres métriques.** Aucune nouvelle recherche globale n’a été entreprise.

Le cas A1 concerne le travail dans l’union, critère gelé avant lecture. La faible participation modale directe interdit d’interpréter ce résultat comme un défaut causé par les seuls modes de perçage. L’identification de D₂ est une analyse complémentaire après décision. La certification de positivité exclut un mécanisme nul sur ces deux réductions, sans exclure une réponse physique trop souple.

## 7. Verdict et suite proposée

| Domaine | Verdict |
|---|---|
| Reproduction des archives | PASS |
| Sous-espace spectral bas à L | CONVERGED |
| Positivité globale des deux systèmes réduits encastrés | CERTIFIED |
| Couplage aux charges FY/FZ | QUANTIFIED |
| Part spectrale de la variation de compliance | QUANTIFIED |
| Référence géométrique de l’hélicoïde | NOT_EXECUTED |
| Référence membranaire manufacturée | NOT_EXECUTED |
| Objectivité des opérateurs sur les champs manufacturés | NOT_EXECUTED |
| Précision membranaire du candidat sur les témoins | NOT_EXECUTED |
| Rigidité membranaire physique manquante | INCONCLUSIVE |
| Correction produit | UNCHANGED_CANDIDATE |
| Qualification MITC4 | UNCHANGED |

**Proposition ciblée, sans lancement.** Conserver D₂ comme champ physique figé et sa bissectrice comme témoin. Vérifier indépendamment la variation de métrique sur la surface Q4 physique et sur une reconstruction lisse explicitement choisie. Séparer rotation du bord et déformation distribuée par travaux polarisés, contrôler la superposition rigide et la sensibilité aux conventions de reconstruction. Le but est de mesurer quelle résistance membranaire est justifiée sur ce champ particulier. Aucune restauration arbitraire de K₀ et aucun réglage de perçage.

La PR #200 demeure expérimentale. La proposition ne lance pas B4e. Les [hypothèses](HYPOTHESES.json) et les [limites](LIMITATIONS.md) conservent les questions ouvertes.


**Portée des documents publics.** Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.
