# Scordelis–Lo · Quatre calculs sur le toit complet

**L02-B2b · QF Solver 0.3.0 · Étude de développement**

**Seul MITC4 à 40×40 respecte la limite de 1 % sur les deux rives.** MITC3 se rapproche de la bande avec le raffinement, mais sa flèche reste trop faible en module de 4,290 mm à 40×40. La tolérance de distance vaut 3,0202 mm. Les quatre systèmes satisfont les contrôles d’équilibre et d’énergie. La récupération nodale B2a signale correctement chaque jonction non coplanaire.

[Protocole et vérification](METHODS.md) · [Contrat gelé](contract.json) · [Tableau CSV](results.csv) · [Résultats JSON](results.json) · [Contre-calcul](crosscheck.json) · [Inventaire historique](SHA256.json). L’archive complète n’est pas redistribuée.

## Décision pour les deux rives

Le point A− est à x = 25 m, θ = −40°. A+ est à x = 25 m, θ = +40°. Les valeurs sont des déplacements globaux UZ signés. La distance de chaque point à la bande fermée [−302,04 mm, −302,00 mm] est divisée par 302,02 mm. La bande est une estimation numérique pour les coques déformables au cisaillement. [Krysl et Chen, §6.1](https://link.springer.com/article/10.1007/s11831-022-09798-5)

| Cas | Éléments | A− (mm) | A+ (mm) | Distance A− | Distance A+ | Décision A− / A+ |
|---|---:|---:|---:|---:|---:|---|
| [MITC4 20×20](states/MITC4-20/metrics.json) | 400 | −297,6371777894 | −297,6371777864 | 1,444547 % | 1,444547 % | FAIL / FAIL |
| [MITC3 20×20](states/MITC3-20/metrics.json) | 800 | −278,4740132616 | −278,4740132615 | 7,789546 % | 7,789546 % | FAIL / FAIL |
| [MITC4 40×40](states/MITC4-40/metrics.json) | 1600 | −302,6087355667 | −302,6087355663 | 0,188311 % | 0,188311 % | PASS / PASS |
| [MITC3 40×40](states/MITC3-40/metrics.json) | 3200 | −297,7101418904 | −297,7101418933 | 1,420389 % | 1,420389 % | FAIL / FAIL |

Quatre tentatives, quatre états API `PASS`, quatre verdicts `WARNING`, zéro refus, zéro interruption, zéro cas omis. Les deux comparaisons de MITC4 à 40×40 donnent les deux succès sur huit. Aucun appel n’a été répété. Les distances brutes et les deux verdicts restent séparés dans chaque fichier de métriques.

![Distances à la bande et profils de rive](errors.png)

Le trait horizontal du profil situe la référence au seul milieu de rive. La courbe entière est diagnostique. MITC4 passe d’une sous-estimation à une légère surestimation en module. MITC3 reste au-dessus de la bande en UZ signé. À mêmes sommets, la différence MITC3 moins MITC4 en A− passe de +19,1632 mm à +4,8986 mm. Deux niveaux donnent une seule variation par famille. Ils ne suffisent pas à établir un ordre asymptotique.

## Géométrie et chargement

Les deux familles partagent tous les sommets à chaque niveau. Le modèle MITC4 à 40×40 conserve les octets historiques. Les quatre prévols donnent `VALID` et `EXPERIMENTAL_ROUTE`. Les DDL contraints sont identiques entre familles et toutes les rotations restent libres.

| Grille | Nœuds | DDL totaux / fixes / libres | Aire facettisée (m²) | Déficit d’aire | Écart radial maximal (mm) | Fz (N) | My à l’origine (N·m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 20×20 | 441 | 2 646 / 85 / 2 561 | 1 744,974835 | 0,0203066 % | 15,2293 | −157 047,735161 | +3 926 193,379031 |
| 40×40 | 1 681 | 10 086 / 165 / 9 921 | 1 745,240644 | 0,00507688 % | 3,8076 | −157 071,657936 | +3 926 791,448389 |

L’aire lisse vaut 1 745,329252 m². L’erreur d’aire entraîne la même variation relative de force totale. L’erreur sur UZ regroupe aussi la représentation de la surface, les espaces cinématiques et le travail des charges discrètes. Soustraire le déficit d’aire de l’erreur de flèche ne séparerait pas ces effets.

**Les vecteurs de charges sont distincts.** Pour une macrocellule d’aire A, chaque coin du quadrilatère reçoit qA/4. Avec deux triangles, les extrémités de la diagonale reçoivent qA/3 et les deux autres sommets qA/6. L’alternance choisie conserve ce contraste sur tout le damier. Les 441 puis 1 681 charges nodales diffèrent. Leur écart maximal est 130,8731 puis 32,7233 N. La norme 2 de la différence rapportée à celle de MITC4 vaut 1/3 aux deux niveaux. Chaque vecteur est cohérent avec ses fonctions de forme. L’écart maximal aux charges, résultantes et moments indépendants est 1,705e−14 pour une limite de 10⁻¹⁰.

## Bilans sur les états natifs

Les quatre cas satisfont les contrôles à 10⁻⁸, y compris la relecture dyadique. La première colonne numérique est le résidu relatif rapporté par le produit. Son garde reste à 10⁻⁷. Les autres colonnes présentent les contrôles de l’étude avec les échelles et normes des [méthodes](METHODS.md#bilans-mécaniques).

| Cas | Natif relatif L2 | Libre CSR | Libre dyadique | Forces | Moments | Travail CSR | Travail dyadique |
|---|---:|---:|---:|---:|---:|---:|---:|
| MITC4 20×20 | 2,566e−11 | 1,338e−10 | 1,270e−10 | 9,456e−13 | 5,294e−13 | 1,260e−12 | 4,904e−13 |
| MITC3 20×20 | 2,061e−11 | 5,763e−11 | 4,945e−11 | 1,212e−12 | 4,860e−13 | 4,438e−12 | 4,507e−12 |
| MITC4 40×40 | 2,722e−10 | 2,993e−9 | 2,996e−9 | 1,032e−11 | 3,425e−12 | 1,031e−11 | 1,115e−11 |
| MITC3 40×40 | 2,006e−10 | 1,306e−9 | 1,284e−9 | 2,812e−12 | 2,249e−12 | 2,088e−12 | 1,647e−12 |

| Cas | Rz à x = 0 (N) | Rz à x = 50 (N) | fᵀu (J) | Énergie (J) | Symétrie axiale | Symétrie transversale | Max. rotation (rad) |
|---|---:|---:|---:|---:|---:|---:|---:|
| MITC4 20×20 | 78523,867581 | 78523,867581 | 9507,055612 | 4753,527806 | 9,406e−13 | 9,944e−12 | 0,030457 |
| MITC3 20×20 | 78523,867581 | 78523,867581 | 8846,087034 | 4423,043517 | 2,259e−12 | 2,252e−12 | 0,028739 |
| MITC4 40×40 | 78535,828967 | 78535,828967 | 9680,496753 | 4840,248377 | 2,669e−12 | 2,077e−12 | 0,030866 |
| MITC3 40×40 | 78535,828968 | 78535,828968 | 9504,814315 | 4752,407157 | 1,705e−12 | 1,002e−11 | 0,030439 |

Les déplacements imposés et les réactions libres sont nuls. Les réactions aux appuis coïncident avec les lignes contraintes de Ku−f en CSR. Leur plus grand écart à la relecture dyadique est 2,083e−12 à l’échelle de charge nodale. Après correction de la jauge de translation UX pour les réflexions, les défauts de symétrie des translations restent sous 1,01×10⁻¹¹. Le plus grand écart entre les deux flèches d’un même cas est 2,96×10⁻⁹ mm. Les rotations sont traitées comme pseudovecteurs, avec un défaut relatif maximal de 3,03×10⁻¹¹.

Les énergies sont positives pour ces chargements. La dissymétrie maximale de K rapportée à son plus grand coefficient est 1,55×10⁻¹⁶. Ces mesures, les résidus faibles et les réactions équilibrées étayent la stabilité observée sur ces quatre états. Elles ne prouvent ni la coercivité générale ni l’absence de modes parasites sur d’autres géométries. Aucun spectre global ni flambement n’a été calculé.

![Quatre déformées à échelle commune](deformed.png)

## Récupération du candidat B2a

| Cas | Définis | Non coplanaires | Contributions locales | Plus grand écart relatif sur les cinq champs | Éléments inchangés |
|---|---:|---:|---:|---:|---|
| MITC4 20×20 | 42 | 399 | 1600 | 2,067e−16 | Oui |
| MITC3 20×20 | 42 | 399 | 2400 | 2,240e−16 | Oui |
| MITC4 40×40 | 82 | 1599 | 6400 | 2,135e−16 | Oui |
| MITC3 40×40 | 82 | 1599 | 9600 | 1,584e−16 | Oui |

Les deux contrôles géométriques et les statuts natifs concordent nœud par nœud. Les 248 occurrences compatibles sur les quatre modèles suivent la règle de moyenne arithmétique dans le plan tangent. Aux 3 996 occurrences `non_coplanar`, les trois champs tensoriels ou vectoriels et les deux scalaires de face sont absents. Aucune valeur nulle de substitution. Les indices parents, les contributions locales et les déplacements restent accessibles. Le contrôle par empreinte avant et après récupération puis dans le JSON porte sur la totalité des 6 000 résultats élémentaires.

Le contrôle valide la décision de compatibilité et le transport sur les bandes planes de ce toit. Il ne valide pas les contraintes mécaniques N/M/Q par un oracle de champs. La récupération distribuée Q12 conserve `NOT_VERIFIED_NATIVE_POST`. Les échecs de cisaillement MITC3 en B1 à 2 et 20 mm, respectivement 74,8049 % et 15,8114 % face à 10 %, et les réserves de quadrature B1 restent ouverts.

## Coûts et décision de périmètre

| Cas | Assemblage natif (s) | Résolution native (s) | Total natif (s) | Job avec capture (s) | Relecture locale (s) | Pic de commit (Mio) | Pic RSS échantillonné (Mio) |
|---|---:|---:|---:|---:|---:|---:|---:|
| MITC4 20×20 | 0,404 | 0,214 | 1,803 | 6,037 | 1,232 | 432,34 | 374,29 |
| MITC3 20×20 | 2,302 | 0,209 | 8,417 | 12,956 | 1,388 | 485,29 | 410,61 |
| MITC4 40×40 | 1,655 | 1,138 | 7,355 | 16,118 | 3,026 | 1225,60 | 1127,36 |
| MITC3 40×40 | 9,292 | 0,906 | 33,186 | 43,449 | 3,641 | 1425,36 | 1361,60 |

Les temps natifs incluent l’observation passive pendant la récupération. Le temps du Job inclut aussi Python, pytest, les copies, les vérifications et l’export. Le chronomètre cumulé atteint 213,27 s à la clôture scientifique et 436,13 s après emballage, rejeu des fichiers et illustration, pour 7 200 s allouées. Tous les [reçus](jobs.json) donnent zéro descendant. Les mesures sur ce poste partagé n’établissent aucun classement de performance isolée.

- **MITC4.** Retenir la reproduction des deux points du témoin 40×40. L’écart maximal aux deux valeurs historiques est inférieur à 6,0×10⁻⁹ mm. Les archives Code_Aster sur éléments courbes donnent environ −302,03915 mm à ces mêmes points. Ces éléments de comparaison n’étendent pas la portée de l’approbation.
- **MITC3.** Conserver la limitation à 40×40. Le dépassement du budget de distance atteint 1,2697 mm. La cause ne peut être attribuée à la seule formulation à partir de ces quatre calculs. La récupération nodale intervient après le calcul de u.
- **Historique.** Le [contrat](../../qualification/studies/mitc4_static_030_scordelis_lo_40x40/contract40.json) est une proposition et l’[évaluation](../../qualification/studies/mitc4_static_030_scordelis_lo_40x40/evaluation40.json) conserve `FAIL_SERIES`. La [décision Owner](../../src/solveur/compatibility/mitc4_static_scordelis_lo_030_owner_promotion.json) adopte uniquement `MITC4-SCORD-SOFT-030-A-40x40`, `QUALIFIED_BOUNDED / SIGNED_OBSERVATIONS_ONLY`, sur les preuves historiques. Le verdict du modèle reste `NOT_QUALIFIED_BY_SCOPE`. La hausse de distance de 0,471512 point de 40 à 60 dépasse la limite historique de 0,25 point. Le résidu libre historique à 80 atteint 1,154988×10⁻⁸. Aucun de ces niveaux supplémentaires n’a été relancé.
- **Suite proposée.** La poutre vrillée de [Krysl et Chen, §6.2](https://link.springer.com/article/10.1007/s11831-022-09798-5) introduit un gauchissement que les facettes planes du cylindre évitent. Avant tout calcul, vérifier la recevabilité du voilement par la route publique, les normales, l’encastrement, l’intégration de la force répartie en rive et la référence associée à la direction choisie. Limiter une éventuelle étude distincte à une direction, deux maillages et deux familles. Conserver un refus si le gauchissement est hors domaine.

Aucune modification de formulation, de seuil ou de registre de qualification. L02-B3a reste une mission indépendante.


La [notice sur les archives de rejeu](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md) précise les limites de diffusion et de vérification des pièces natives. Les résultats décrits ici conservent leur statut historique.
