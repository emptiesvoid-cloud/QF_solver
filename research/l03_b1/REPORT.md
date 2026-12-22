# L03-B1 · Vérification modale du témoin TET4

**PASS_ARCHIVED_MODAL_TRANSFER** pour les trois DDL du témoin discret. Les archives attestent un doublet à **1 619,555382106894 Hz** dans le plan YZ et un mode simple à **3 029,910679374876 Hz** dans la direction X. Les comparaisons satisfont la limite prospective de 10⁻⁸. Le plus grand écart relatif, évalué en précision étendue, vaut 4,68 × 10⁻¹⁷ sur les fréquences et 1,62 × 10⁻¹⁶ sur les valeurs propres. L03-B1 a effectué **zéro nouvel appel modal public** et zéro autre analyse.

## 1. Transfert des preuves L01

La tête distante au démarrage était `cd30baa31fab2b03cc5b22014ca873d4825efb22` après l'intégration de #205. La différence depuis la base de L03-A (`97dc84e80c8d24b9725672b2e3a12499a3157d91`) est entièrement sous `research/l02_b5b/`. L'arbre produit `src` est `b60d0c3b331f5e320a0bf038f2606135c1926e44`. La formulation candidate #200 est hors de son ascendance. Les preuves L02 sont conservées.

L'audit a examiné les résultats associés aux PR #183 et #184, dont le run initial 49284142140. Son témoin et ses données modales sont cohérents, avec trois membres de la wheel différents sur les sources de post-traitement. Le transfert s'appuie sur le run 49609538043 et sur les 657 membres identiques de la wheel directe, de la wheel reconstruite depuis le sdist et de la wheel de la baseline, hors fichier d'index RECORD. Le run 49616468985, lancé par l'intégration de #205 et déjà en cours au démarrage du mandat, corrobore la relecture sur le commit gelé. Les trois modes et les fractions des résidus natifs sont identiques dans les deux extractions Windows/Python 3.13 des wheels directes.

| Wheel directe | SHA-256 |
|---|---|
| Archive L01 sur 97dc84e, référence de relecture | `2b45b4c9d25e238d13e404eb812092855fc6c5b980fdfa57d16d7bc4e88f240a` |
| Baseline cd30baa, wheel authentifiée et installée hors checkout | `d27d47ece3e9e9bd422c4a560c2ab32c69e2ded22aa6c30c93d594bba2373d65` |

Les artefacts GitHub, les manifestes, les résultats primaires, les reçus et le blob exact `cefe3e5a590e871434deb9ff6610b6bc3dc71503` sont reliés par leurs empreintes. Le hachage du modèle dans les jobs Windows tient compte des fins de ligne du checkout. La version installée est 0.3.0. Les origines de `qf_solver` et de `solveur` se trouvent dans le venv hors dépôt. La séquence publique archivée utilise `qf_solver.load_model`, `qf_solver.solve_model` et `qf_solver.save_result`. Les rapports de construction, les dépendances, les chemins d'import et la comparaison de la charge utile sont archivés. Le résultat public L01 est **PASS**, son audit reste **WARNING** sur la disponibilité de la qualification TET4 modale. Le contrôle natif des résidus s'intitule `PASS_CERTIFIED` dans le produit et porte sur les opérandes algébriques représentés.

Voir [PR #183](https://github.com/emptiesvoid-cloud/QF_solver/pull/183), [PR #184](https://github.com/emptiesvoid-cloud/QF_solver/pull/184) et [PR #210](https://github.com/emptiesvoid-cloud/QF_solver/pull/210) pour le transfert des preuves L01 et l’étude J23 TET10. Le résultat L03-A garde son avertissement de résidu terminal. Le [rapport L03-A](https://github.com/emptiesvoid-cloud/QF_solver/blob/ee8ad7c07f040a5619ca3fae3fcfcafe2ad86b99/research/l03_a/REPORT.md) décrit les limites du témoin. Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.

## 2. Assemblage et stabilité

Le Jacobien affine reconstruit est I₃ m, de déterminant +1 m³. Le volume signé de l'audit vaut 1/6 m³, ce qui donne le même déterminant. Les gradients et la loi de Lamé donnent les matrices de référence 12 × 12. La relecture des entrées élémentaires et de leur adressage confirme l'ordre par nœud UX, UY, UZ. Le seul élément utilise l'identité comme adressage global. Les indices libres [3,4,5] retiennent les trois translations du nœud 1. Les entrées globales et réduites sont reconstituées à partir des matrices locales archivées et des indices observés. Les résumés globaux et réduits de l'audit corroborent cette reconstruction par leurs dimensions, nombres d'entrées, normes, diagonales et rangs. Les résidus rationnels reproduisent exactement les trois fractions archivées sur K_ff et M_ff.

| Contrôle | Résultat |
|---|---:|
| Masse physique obtenue par contraction de chaque translation rigide | 1 300 kg |
| Diagonale de M_ff | 130 kg dans chaque direction |
| Diagonale de K_ff (N/m), ordre UX, UY, UZ | 47 115 384 615,38461 · 13 461 538 461,538462 · 13 461 538 461,538462 |
| Écart spectral relatif maximal sur les six matrices | 7,23 × 10⁻¹⁷ |
| Défaut de symétrie maximal | 0 |
| Plus petite valeur propre de M locale | ≈ 65 kg |
| Plus petite valeur propre de K_ff | ≈ 1,346 × 10¹⁰ N/m |
| Noyau de K locale libre | Six mouvements rigides, résidu relatif de leur base 1,75 × 10⁻¹⁷ |

Les six valeurs propres quasi nulles de K locale sont comprises entre −1,13 × 10⁻⁵ et 5,16 × 10⁻⁵ N/m. La plus petite des six valeurs positives vaut 2,692 × 10¹⁰ N/m. La masse locale et les deux matrices réduites sont définies positives. Chaque masse généralisée après normalisation vaut 1 à l'arrondi près. La masse directionnelle disponible sur les DDL libres vaut 130 kg pour chaque translation unitaire du nœud 1. Les masses effectives des deux vecteurs transverses individuels dépendent de la base choisie. Leur somme pour chaque direction transverse est invariante.

L'inventaire des conversions natives est issu du code et des diagnostics archivés. La garde de rang `mesh/validation_rank.py` convertit en dense la rigidité réduite 3 × 3. `core/audit.py` convertit les deux CSR globales 12 × 12 et les deux CSR réduites 3 × 3 pour le spectre et le rang, avec deux matérialisations pour la symétrisation et une pour le rang à chaque passage. Ses audits locaux utilisent directement les deux tableaux 12 × 12 des noyaux élémentaires. `core/analyses/modal_dense.py` matérialise les deux matrices 3 × 3 pour la mise à l'échelle et `eigh`. L'assemblage natif opère dans le sens tableaux élémentaires vers matrices creuses, et la réduction native utilise les sous-matrices CSR. Le contrôle rationnel natif parcourt les coefficients stockés. La relecture L03-B1 matérialise les matrices 12 × 12 à partir du JSON, les réduit par indices en 3 × 3 et calcule les spectres de stabilité, racines de masse, Gram et projecteurs dans ces dimensions. Aucun changement de garde ou de seuil.

[Oracle analytique](ANALYTICAL_REFERENCE.md) · [Comparaison des coefficients](MATRIX_COMPARISON.csv) · [Données pour L03-B2](MODAL_BASIS.json)

## 3. Spectre, résidus et orthogonalité

| Mode | Valeur propre ω² (s⁻²) | Pulsation ω (rad/s) | Fréquence (Hz) | Résidu η | Résidu natif flottant | Diagonale de G_M brut |
|---|---:|---:|---:|---:|---:|---:|
| 1 · doublet | 103 550 295,85798815 | 10 175,966581017656 | 1 619,5553821068938 | 1,010 × 10⁻¹⁶ | 2,019 × 10⁻¹⁶ | 1,0000000000000002 |
| 2 · doublet | 103 550 295,85798815 | 10 175,966581017656 | 1 619,5553821068938 | 1,010 × 10⁻¹⁶ | 2,019 × 10⁻¹⁶ | 1,0000000000000002 |
| 3 · simple | 362 426 035,50295854 | 19 037,49026271474 | 3 029,910679374876 | 0 | 0 | 1,0000000000000002 |

Les trois valeurs propres sont positives. La séparation du doublet représenté vaut 0 Hz et 0 s⁻². Le mode simple se situe 1 410,3552972679822 Hz et 258 875 739,6449704 s⁻² au-dessus. Toutes les composantes bloquées sont exactement nulles.

Le résidu indépendant utilise la somme des deux normes, vérifiée strictement positive pour chaque mode. Le résidu natif flottant utilise le maximum des deux normes et de 1. Le contrôle natif rationnel compare les carrés et utilise le maximum des deux normes au carré, avec le seuil produit de 10⁻⁷. À 80 chiffres décimaux, le résidu indépendant des opérandes représentés vaut 8,63 × 10⁻¹⁷ pour le doublet et 3,54 × 10⁻¹⁷ pour le mode simple. Le zéro flottant du mode simple vient de l'arrondi des opérations. Le seuil indépendant s'applique également aux matrices de l'oracle.

La route dense native équilibre le système par la diagonale de M puis restitue des colonnes à masse unitaire à l'arrondi près. La copie de contrôle divise chaque colonne par la racine de sa masse généralisée. Dans ce cas, cette racine s'arrondit à 1 en binary64. Avant et après cette opération, les termes hors diagonale sont nuls, ‖G_M−I‖₂ vaut 2,22 × 10⁻¹⁶ et l'erreur relative de G_K par rapport à la diagonale analytique vaut 8,22 × 10⁻¹⁷. Le diagnostic natif hors diagonale en masse vaut zéro. Son erreur de rigidité vaut 5,39 × 10⁻¹⁷, avec sa propre cible diag(ω² diag(G_M)). Le CSV conserve les deux Gram complets et leurs contractions rationnelles.

![Les trois fréquences propres et l'oracle](figures/frequencies.png)

[Valeurs propres, fréquences et résidus](EIGENPAIR_COMPARISON.csv) · [Gram bruts et normalisés](MASS_ORTHOGONALITY.csv)

## 4. Sous-espaces et invariance

Le mode longitudinal a un MAC pondéré par M de 1 avec e_X et un résidu de projection nul. Pour le doublet massiquement orthonormé, les deux valeurs singulières de WᵀMV valent 1 et les angles principaux 0 rad. Les résidus de projection dans les deux sens et les normes spectrale et de Frobenius de P_V−P_W valent zéro. Le calcul rationnel du projecteur à partir des colonnes brutes donne aussi exactement diag(0,1,1).

Les essais d'inversion de signe, de permutation et de rotation de 37° du doublet changent le projecteur d'au plus 1,91 × 10⁻¹⁷ en norme spectrale. L'inversion du mode simple conserve son projecteur. Le disque transverse représente le sous-espace complet. Les flèches du mode simple indiquent sa direction avec les deux signes admissibles. Les amplitudes des dessins sont schématiques.

![Direction X et plan YZ au nœud libre](figures/subspaces.png)

La seconde implémentation assemble K par contractions tensorielles et M par intégrales monomiales. Elle retrouve les matrices rationnelles de l'oracle cinématique. Les contractions du Gram, des résidus et du projecteur utilisent leurs propres boucles et l'arithmétique rationnelle sur les entrées représentées. Cette indépendance est une indépendance de code et de procédure sur le même modèle discret.

[Angles, MAC et projecteurs](SUBSPACE_COMPARISON.csv) · [Transformations de base](PROJECTION_INVARIANCE.csv) · [Comparaison des archives L01](ARCHIVE_COMPARISON.csv)

## 5. Rejeu, budget et portée

Le fichier de base modale fournit M_ff, K_ff, la liste des DDL, les valeurs propres, les douze composantes natives par mode, la copie massiquement normalisée et les projecteurs. Les colonnes couvrent les trois DDL libres de ce modèle. Ces opérandes sont utilisables pour préparer le futur contrôle harmonique direct et réduit L03-B2. Cette étude a traité exclusivement le problème modal archivé.

La relecture est supervisée sous Job Object Windows. Les reçus conservent les limites de 2 Gio et 1 800 s cumulées, les pics observés, le nombre de descendants résiduels et la configuration à un fil BLAS. Ils distinguent les reprises de vérifications documentaires du calcul historique. Les budgets du workflow L01 existant et ses contrôles GOV-030-C relèvent de la CI de gouvernance.

Les **WARNING Newmark** de L01 et L03-A restent applicables, y compris les résidus terminaux déjà relevés. Un TET4 et trois DDL caractérisent ce système discret. La convergence modale spatiale et la convergence temporelle demeurent à établir. La dynamique HEX8-L1 reste hors qualification. Ce transfert ne promeut aucune qualification.

[Protocole prospectif](PROTOCOL.md) · [Rejeu, archives et reçus](EVIDENCE.md) · [Sommes SHA-256](SHA256SUMS)


**Portée des documents publics.** Consulter [`PROVENANCE.json`](PROVENANCE.json). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.
