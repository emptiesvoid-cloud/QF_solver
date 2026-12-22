# L02-B4 · Poutre pré-vrillée de 90° sous FY et FZ

**Décision pour 0.3.0.** Conserver les restrictions des deux familles. MITC3 retourne les quatre états mais échoue aux deux objectifs de déplacement fin. MITC4 est refusé quatre fois par le contrôle natif de moment. Les huit chargements et les huit contrôles de présence des champs sont conformes. Aucun changement de formulation ou de qualification.

[Protocole et vérification](METHODS.md) · [Contrat gelé](contract.json) · [Références](references.json) · [CSV](results.csv) · [Données et couplages](results.json) · [Empreintes historiques](archives.json). L’archive intégrale a été retirée de la distribution publique.

## 1. Huit tentatives, sans relance

Poutre épaisse de 0,32 pouce, statique linéaire. Les deux forces de 1 lbf s’appliquent séparément sur toute l’arête libre A. Huit assemblages et résolutions internes ont laissé des opérandes. Quatre appels ont retourné un résultat, quatre ont levé `QualificationGateError`, zéro cellule est restée sans tentative. Les huit routes sont `EXPERIMENTAL_ROUTE`. L’API et les objectifs scientifiques sont évalués séparément.

**†** Dans toutes les tables et figures, MITC4 désigne exclusivement le contenu diagnostique de l’exception. Le champ sérialisé `status=PASS` du calcul interne coexiste avec `run_verdict=FAIL`. L’appel public est **REFUSED**. Aucun déplacement MITC4 n’a été accepté. Le critère de précision d’un résultat public y reste `NOT_VERIFIED`.

| Cas | API | Politique | UY(A) µm | UZ(A) µm | Distance à la bande | Bilans | Précision |
|---|---|---|---:|---:|---:|---|---|
| [MITC3-M1-FY](states/MITC3-M1-FY/metrics.json) | PASS | WARNING | +48,28478 | -56,71172 | 8,0538 % | PASS | DIAGNOSTIC |
| [MITC3-M1-FZ](states/MITC3-M1-FZ/metrics.json) | PASS | WARNING | -56,71201 | +165,65388 | 20,1685 % | PASS | DIAGNOSTIC |
| [MITC4-M1-FY](states/MITC4-M1-FY/metrics.json) † | REFUSED | FAIL | +26,32590 | -14,83548 | 40,9760 % | FAIL | NOT_VERIFIED |
| [MITC4-M1-FZ](states/MITC4-M1-FZ/metrics.json) † | REFUSED | FAIL | -14,82567 | +63,28568 | 54,0836 % | FAIL | NOT_VERIFIED |
| [MITC3-M2-FY](states/MITC3-M2-FY/metrics.json) | PASS | WARNING | +64,88344 | -75,72837 | 45,2237 % | PASS | FAIL |
| [MITC3-M2-FZ](states/MITC3-M2-FZ/metrics.json) | PASS | WARNING | -75,72969 | +218,50339 | 58,5083 % | PASS | FAIL |
| [MITC4-M2-FY](states/MITC4-M2-FY/metrics.json) † | REFUSED | FAIL | +46,30605 | -39,43789 | 3,6228 % | FAIL | NOT_VERIFIED |
| [MITC4-M2-FZ](states/MITC4-M2-FZ/metrics.json) † | REFUSED | FAIL | -39,42956 | +144,51139 | 4,8306 % | FAIL | NOT_VERIFIED |

La distance vaut zéro dans l’intervalle S3–S4 et se rapporte à son milieu hors intervalle. Le [tableau 10 de Krysl et Chen](https://link.springer.com/content/pdf/10.1007/s11831-022-09798-5.pdf#page=9) donne après conversion **44,624244 à 44,688252 µm sous FY** et **137,837164 à 137,852658 µm sous FZ**. Ces bandes numériques sont issues d’extrapolations. Le seuil de 1 % concerne uniquement M2. La composante chargée est toujours positive. Le CSV conserve aussi UX et les écarts signés en µm à chaque source.

![Distance à la bande S3–S4 par DDL totaux et libres. Les losanges désignent les données refusées.](distances.svg)

- **FY.** MITC3 devient trop souple. Sa distance croît de 8,054 % à 45,224 %. Le déplacement refusé MITC4 passe d’un déficit à un excès. Sa distance de 3,623 % sur M2 excède encore la cible.
- **FZ.** MITC3 s’écarte davantage de la bande, de 20,168 % à 58,508 %. Le déplacement refusé MITC4 passe aussi d’un déficit à un excès, avec 4,831 % sur M2.
- Les deux niveaux documentent une tendance. Ils ne suffisent à identifier ni un régime asymptotique ni la cause de la souplesse MITC3.

### Écarts signés aux références épaisses

Chaque colonne donne 100 × (QF − référence) / référence. Seules S4 et S3 forment la bande. S4R5 et STRI3 correspondent au groupe rigide au cisaillement de la publication. La dernière colonne est un repère historique approximatif, dont le détail du chargement d’origine reste incertain.

| Cas | S4 % | S3 % | S4R5 % | STRI3 % | MacNeal–Harder % |
|---|---:|---:|---:|---:|---:|
| MITC3-M1-FY | +8,2030 | +8,0480 | +8,3733 | +8,5701 | +8,3795 |
| MITC3-M1-FZ | +20,1673 | +20,1809 | +20,4114 | +20,7916 | +20,2398 |
| MITC4-M1-FY † | -41,0054 | -41,0899 | -40,9126 | -40,8053 | -40,9092 |
| MITC4-M1-FZ † | -54,0918 | -54,0866 | -53,9986 | -53,8533 | -54,0641 |
| MITC3-M2-FY | +45,3995 | +45,1913 | +45,6283 | +45,8928 | +45,6366 |
| MITC3-M2-FZ | +58,5050 | +58,5228 | +58,8269 | +59,3285 | +58,6006 |
| MITC4-M2-FY † | +3,7688 | +3,6202 | +3,9321 | +4,1208 | +3,9380 |
| MITC4-M2-FZ † | +4,8303 | +4,8421 | +5,0432 | +5,3749 | +4,8935 |

## 2. Mécanique et contrôle public

[Les données par cas](states/) incluent les réactions d’encastrement par nœud, les torseurs, les échelles, les extrema et les quatre énergies par élément. Les lignes ci-dessous utilisent les opérandes binary64 natifs. [La seconde lecture](readback/crosscheck.json) additionne exactement les produits dyadiques des matrices stockées, puis arrondit les normes ou rapports. Les verdicts aux seuils sont identiques.

| Cas | Charge, max | Résidu libre | Force | Moment / PL | Travail | Résidu natif L2 |
|---|---:|---:|---:|---:|---:|---:|
| MITC3-M1-FY | 2,00e-16 | 2,32e-10 | 2,04e-10 | 1,08e-10 | 5,79e-11 | 4,86e-10 |
| MITC3-M1-FZ | 2,00e-16 | 4,74e-10 | 2,78e-10 | 1,15e-10 | 1,12e-11 | 1,01e-9 |
| MITC4-M1-FY † | 2,00e-16 | 9,68e-11 | 4,70e-11 | 2,97e-1 | 3,88e-12 | 2,38e-10 |
| MITC4-M1-FZ † | 2,00e-16 | 2,31e-10 | 2,44e-10 | 8,08e-1 | 1,47e-10 | 6,27e-10 |
| MITC3-M2-FY | 2,00e-16 | 7,29e-10 | 6,54e-10 | 9,00e-11 | 2,70e-11 | 1,80e-9 |
| MITC3-M2-FZ | 2,00e-16 | 2,45e-9 | 1,17e-9 | 1,87e-10 | 2,99e-10 | 4,26e-9 |
| MITC4-M2-FY † | 2,00e-16 | 9,15e-10 | 4,82e-10 | 2,20e-1 | 9,31e-11 | 2,21e-9 |
| MITC4-M2-FZ † | 2,00e-16 | 1,34e-9 | 8,35e-10 | 5,25e-1 | 4,06e-11 | 4,33e-9 |

- **Charges PASS 8/8.** Maximum 2,00e-16 pour 1e-10. Les vecteurs assemblés des deux familles sont identiques octet pour octet en valeur binary64 aux quatre couples maillage–direction. Aucun moment nodal ajouté.
- **Résidu, force, travail et réactions PASS 8/8** sur les données accessibles au seuil de 1e-8. Les déplacements imposés et les réactions libres sont nuls. Le résidu L2 du solveur reste sous son garde de 1e-7.
- **Moment PASS 4/8.** Les quatre échecs concernent MITC4. L’unique contrôle bloquant natif est `equilibrium:global_moment_balance` dans chaque cas. MITC3 conserve ses avertissements de politique et de fermeture numérique, même lorsque B4 passe. Les valeurs natives et celles rapportées à PL coïncident ici à l’arrondi près.

### Pourquoi le moment de MITC4 échoue

Le [calcul de la rigidité MITC4](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/elements/shell/mitc4/element.py#L239-L245) projette les sommets sur le plan au centre, puis transforme séparément translations et rotations par blocs orthogonaux. La [transformation des DDL](https://github.com/emptiesvoid-cloud/QF_solver/blob/0bf5612c2a99108897b9654d5383bd568d784457/src/solveur/elements/shell/mitc4/element.py#L99-L110) ne comporte aucun bras de levier entre sommet physique et projection. Une rotation rigide sur la géométrie réelle ajoute donc une translation ω × (x − x′) par rapport au mouvement du plan.

Pour chaque action élémentaire capturée `Kₑuₑ`, on évalue son moment sur les deux jeux de bras. La différence vaut Σ (x − x′) × fₑ. Le tableau compare cette prédiction au défaut extérieur, en tenant compte du petit résidu libre. La [relecture des moments](readback/torque.json) conserve les trois composantes, y compris X, et refait les produits à partir des blocs archivés et des repères exportés.

| MITC4 † | Défaut My (N·m) | Défaut Mz (N·m) | Prédit My | Prédit Mz | Écart / PL |
|---|---:|---:|---:|---:|---:|
| M1 FY | +0,0704402 | +0,3959280 | +0,0704402 | +0,3959280 | 7,17e-12 |
| M1 FZ | -0,8229080 | -0,7236137 | -0,8229080 | -0,7236137 | 5,36e-11 |
| M2 FY | +0,1025457 | +0,2807439 | +0,1025457 | +0,2807439 | 3,74e-11 |
| M2 FZ | -0,4955770 | -0,5115139 | -0,4955770 | -0,5115139 | 6,83e-11 |

L’écart restant est inférieur à 7e-11 sur les quatre lectures MITC4. Le rapport d’action des rotations rigides élémentaires atteint 5,79e-3 sur M1 et 2,90e-3 sur M2 aux sommets physiques, contre au plus 1,07e-16 aux sommets projetés. Le transport des efforts explique quantitativement la rupture de moment sur ces deux géométries. **Le bilan d’origine reste FAIL.** Aucune réaction corrigée n’a été substituée. La récupération nodale intervient en aval.

### Stabilité, énergie et couplages

Toutes les matrices élémentaires mises à l’échelle présentent six valeurs propres classées nulles et aucune valeur négative significative au rapport gelé de 1e-10. Le contrôle des rotations physiques MITC3 reste sous 8,8e-17. MITC4 montre pourquoi le décompte des modes seuls est insuffisant. Les travaux positifs des deux cas et les petits résidus ne prouvent pas la coercivité globale. Aucun spectre global dense n’a été calculé.

| Cas | U (µJ) | Membrane % | Flexion % | Cisaillement % | Perçage % |
|---|---:|---:|---:|---:|---:|
| MITC3-M1-FY | 107,38147 | 15,003 | 72,880 | 11,154 | 0,964 |
| MITC3-M1-FZ | 368,43252 | 1,068 | 85,974 | 11,948 | 1,011 |
| MITC4-M1-FY † | 58,56656 | 86,123 | 5,794 | 0,064 | 8,020 |
| MITC4-M1-FZ † | 140,75557 | 71,833 | 14,131 | 0,374 | 13,661 |
| MITC3-M2-FY | 144,29139 | 15,408 | 53,253 | 26,206 | 5,133 |
| MITC3-M2-FZ | 485,97632 | 1,115 | 64,890 | 28,475 | 5,520 |
| MITC4-M2-FY † | 102,97583 | 63,631 | 15,121 | 0,149 | 21,099 |
| MITC4-M2-FZ † | 321,40601 | 50,179 | 23,805 | 0,927 | 25,089 |

Les quatre parts proviennent des blocs natifs capturés pendant l’assemblage. L’écart cumulé de partition ne dépasse pas 8,86e-10, et la somme des énergies élémentaires diffère de ½uᵀKu d’au plus 9,64e-11 en relatif. Le perçage est une stabilisation. Sur MITC3, sa part s’élève à plus de 5 % sur M2. La part de cisaillement dépasse alors 26 % pour les deux charges. Cette évolution motive une investigation distincte, sans établir de causalité avec les écarts de B1. Sur MITC4 refusé, la forte contribution de membrane et la stabilisation rendent une lecture de la seule flèche particulièrement trompeuse.

| Couple | fYᵀuZ (µJ) | fZᵀuY (µJ) | Défaut de réciprocité | Couplage normalisé |
|---|---:|---:|---:|---:|
| MITC3-M1 | -252,2662311 | -252,2662311 | 9,51e-11 | -0,63414 |
| MITC3-M2 | -336,8566231 | -336,8566231 | 1,94e-12 | -0,63604 |
| MITC4-M1 † | -65,9802346 | -65,9802346 | 3,37e-11 | -0,36335 |
| MITC4-M2 † | -175,4086271 | -175,4086271 | 1,14e-11 | -0,48209 |

Les deux travaux croisés sont négatifs. Le rapport entre leur moyenne et la moyenne géométrique des travaux directs est proche de −0,635 sur MITC3. Les valeurs de déplacement au seul milieu A ne sont pas conjuguées à la force distribuée. La réciprocité utilise toute l’arête.

![Déformées amplifiées 120 fois, y compris les diagnostics refusés](deformed.svg)

## 3. Récupération nodale B2a

| Famille | Maillage | Définis | Non coplanaires | Lecture |
|---|---|---:|---:|---|
| MITC3 | M1 | 37 | 38 | États retournés |
| MITC3 | M2 | 122 | 123 | États retournés |
| MITC4 † | M1 | 0 | 75 | Exceptions uniquement |
| MITC4 † | M2 | 0 | 245 | Exceptions uniquement |

**Contrat PASS dans les huit exports observés.** Ces comptes sont identiques sous FY et FZ. Les masques de tenseurs et des deux scalaires de face concordent avec la géométrie. Les groupes non coplanaires conservent leurs indices parents sans tenseur, repère moyen ou zéro de substitution. Chaque quadrilatère est lui-même gauchi, y compris au coin d’une seule facette. À l’inverse, la diagonale alternée laisse des groupes de triangles localement coplanaires. Aux endroits définis, l’écart relatif maximal de reconstruction est 4,37e-16. Déplacements accessibles et résultats élémentaires inchangés avant/après regroupement. Récupération distribuée Q12 **NOT_VERIFIED_NATIVE_POST**. Les sorties contenues dans une exception ne deviennent pas des résultats publics acceptés.

## 4. Ressources et décision

| Cas | Assemblage s | Résolution linéaire s | Job natif s | Pic commit Mio | RSS échantillonnée Mio |
|---|---:|---:|---:|---:|---:|
| MITC3-M1-FY | 0,2596 | 0,0327 | 4,25 | 206,55 | 166,46 |
| MITC3-M1-FZ | 0,2603 | 0,0320 | 4,04 | 207,02 | 157,89 |
| MITC4-M1-FY † | 0,0328 | 0,0328 | 3,43 | 199,98 | 152,75 |
| MITC4-M1-FZ † | 0,0327 | 0,0325 | 3,44 | 199,94 | 159,48 |
| MITC3-M2-FY | 1,0345 | 0,1046 | 7,72 | 338,70 | 270,91 |
| MITC3-M2-FZ | 1,0593 | 0,1110 | 8,10 | 338,12 | 287,96 |
| MITC4-M2-FY † | 0,1251 | 0,1088 | 5,53 | 303,55 | 264,27 |
| MITC4-M2-FZ † | 0,1243 | 0,1080 | 4,76 | 303,55 | 250,97 |

Le temps du job inclut Python, les observateurs et l’écriture des preuves. Les temps détaillés du produit ne sont pas des mesures isolées de performance. Horloge cumulée de 143,99 s à la clôture initiale, 348,73 s avec l’étude des refus, 405,14 s après livraison des ZIP et **464,99 s** après la relecture publique complète, sur 7 200 s. Les [41 reçus](jobs.json) indiquent zéro descendant à chaque sortie, y compris le test volontaire de dépassement. La [chronologie](METHODS.md) conserve aussi l’échec initial du vérificateur de présentation.

**Suite minimale proposée, non exécutée.** Isoler le premier quadrilatère M1 et ses quatre coordonnées projetées comme témoin. Imposer les six mouvements rigides, puis comparer travail virtuel et moment aux deux jeux de bras, sans résolution globale. Ce test local séparerait l’effet cinématique de projection de la récupération de champs. Conserver MITC3 dans l’étude séparée du cisaillement et du perçage. Ne pas étendre le domaine d’emploi depuis deux seuls raffinements.

Les limites antérieures persistent. [B1](https://github.com/emptiesvoid-cloud/QF_solver/blob/aa3edf541a14dc27da97c71a10d585f68bc20402/research/l02_b1/REPORT.md) conserve les écarts de cisaillement MITC3 de 74,8049 % et 15,8114 % au seuil de 10 %. [B2b](https://github.com/emptiesvoid-cloud/QF_solver/blob/95c5274b51b579d5ccc98b8ace8ee7a93c9feb4e/research/l02_b2b/REPORT.md) conserve les distances de 7,7895 % puis 1,4204 % pour MITC3, 1,4445 % puis 0,1883 % pour MITC4 sur facettes planes. Les réserves de quadrature, TET4 N3 et L01 historique restent inchangés. Aucun calcul B3, aucune variante très mince, aucun changement de seuil.


La [notice sur les archives de rejeu](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md) précise les limites de diffusion et de vérification des pièces natives. Les résultats décrits ici conservent leur statut historique.
