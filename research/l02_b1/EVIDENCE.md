> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# L02-B1 · Provenance, limites et reproduction

[Rapport](REPORT.md) · [Méthode](METHODS.md) · [Limites de la projection](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md) · [Reçu du conteneur](public-receipt.json) · [Reçus des ZIP](bundle-receipt.json)

## Identités

| Objet | Référence |
|---|---|
| Produit et cible distante vérifiée au départ | `9221c810d1b25f668c22eb4ef34606a7672dfaad` |
| Branche de travail | `emptiesvoids-cloud/l02-b1-mitc-planes` |
| Reprise exacte du superviseur et de ses tests depuis [#188](https://github.com/emptiesvoid-cloud/QF_solver/pull/188) | tête `6a73a69fc472d34456b92effbe03f1aed2f821e3`, commit B1 `2dad56ef694e5a4679c02ea427cd56600c2b0818` |
| Sources scientifiques formatées avant exécution | `405f78d7fe9fc3b16f645ea548c7a384e1292caf` |
| SHA-256 du registre de sources original | `36550c26935ad194a1803c77c251671e4a07897938451ecbc2aed9118cf123f5` |
| SHA-256 du [manifeste](manifest.json) avant le premier appel | `46abcce1b06ed14fe5f0f1a0e0447d8081cee0775b0259479efcd9e0a6ae7384` |
| Supplément arithmétique S1, sans modification des sources gelées | `ee3fc8f0463f3abbf3c7849dd092c4d20b339954` |
| Wheel `qf_solver-0.3.0-py3-none-any.whl`, 1 858 266 octets | `0559e9c321dc8b21c8e7b94bf174a6a335a778d8759c7dcf305301ab243480f2` |
| Contre-vérification, SHA-256 du JSON | `8232ebb4e50033bf2dd1bab951674e8b6614d2155cd78616c6bfe487070def82` |
| [Agrégat](summary/results.json) | `b78a806ea54af8674f62cadd8f40ddd041e348bd7ae504cbe722b431e26f42f1` |
| Archive publique TAR/XZ, 49 998 756 octets | `ece99a88307cff843d2425a4fa504c777dabcf380cf20c441ac8ccb65b1ea541` |
| Archive locale complète `[LOCAL_PATH_WITHHELD_001]` | `9c86a9112e041a3a1823acf217f5e246127ab9ea6247a413531a610e9833656e` |

Les métadonnées de compte et les détails d’orchestration locale sont conservés dans le dossier privé.

## Contrôle du produit

Les entrées de construction de la baseline sont extraites par `git archive` et vérifiées par identifiants de blobs et SHA-256. L’archive `setup/source.json` inclut les sources et les données de distribution. Le premier lancement isolé `python -I -m build` ne trouvait pas le module installé uniquement dans le profil utilisateur. Ce constat est conservé dans `setup/build`. La construction accomplie avec `pip wheel . --no-deps --no-cache-dir --verbose` utilise les mêmes blobs et l’isolation PEP 517, avec setuptools 84.2.1. Les deux flux intégraux sont dans `setup/wheel-build/logs`. Les avertissements d’exclusion de caches Python sont conservés. Le pilote de préparation initial et celui du build réussi sont dans leurs dossiers respectifs. Le chemin du worktree est ensuite résolu par `Path.home()` dans le lanceur gelé.

Windows 10 version 19045, CPython 3.13.1 x64, NumPy 2.2.6, SciPy 1.15.2, Matplotlib 3.10.3, pytest 8.4.1, psutil 7.0.0 et threadpoolctl 3.6.0. L’installation neuve passe `pip check`. Les 569 fichiers des espaces `solveur` et `qf_solver` sont identiques entre sources, wheel et installation, sans fichier produit manquant ou ajouté. Les données installées de la wheel sont également rapprochées des blobs. Le détail est dans `campaign/inventory.json` et `setup/versions/logs/stdout.log`. Les imports proviennent de `[LOCAL_PATH_WITHHELD_002]`. Les deux bibliothèques OpenBLAS indiquent un fil. L’interpréteur est lancé en mode isolé, sans cache bytecode, hors checkout.

## Un seul appel et une capture passive par cellule

Le [point d’entrée de développement](../../scripts/development_autonomous.py) délègue le seul sélecteur `l02-b1` au [superviseur dédié](../../scripts/development_autonomous_l02_b1.py). Le pilote séquentiel historique (script non distribué dans cette projection) passe le nodeid exact, le worktree et la raison. Contrôles de racine, branche, ascendance, empreintes, import enfant, verrou Windows et réservation exclusive précèdent l’appel. Les JUnit correspondent à un seul test chacun. Aucune reprise d’un état retourné, aucune création de cas en plus de la liste de 24.

Chaque entrée demande `linear_static` et `direct`, avec le profil `engineering`, paramètres vides et `enforce_policy=True`. Le backend demandé par défaut est `auto`. SciPy creux et la méthode directe sont utilisés dans les 24 cas sans repli. La garde de résidu produit reste à `10⁻⁷`. Les plus grands modèles ont 8 118 DDL totaux et 7 823 libres. Les diagnostics denses préexistants sont réservés ici aux petits patchs par leurs propres limites. Le [rang mécanique](../../src/solveur/mesh/validation_rank.py) porte sur 72 DDL libres pour 150 totaux, sous la limite totale de 180. La [politique SPD](../../src/solveur/core/solvers/policy.py) permet la preuve de Cholesky jusqu’à 256 DDL libres. L’[audit](../../src/solveur/core/audit.py) est éligible sur les carrés de dimensions 150 et 72 sous la limite 200. C’est une analyse statique des conversions. Les rapports produits confirment les dimensions, le rang et les quatre preuves `dense_cholesky`. Aucune trace dynamique des appels de conversion n’est revendiquée.

La [capture](test_native.py) observe les arguments et le retour de `ConstraintReduction.from_system`, ainsi que les vecteurs passés à `SolverAudit.from_state`. Les fonctions originales sont appelées et leurs retours conservés. La matrice complète, la réduction symétrisée, la transformation et les vecteurs proviennent de cette résolution. Les matrices de microcontrôle restent séparées. La solution, les forces et les réactions sont archivées en binary64. La récupération native et `save_result` fournissent les résultats JSON. Les copies de contrôle n’appellent aucune autre résolution globale.

### Témoin 2 mm / 40 × 32

La [correction lot07](../../src/solveur/core/solvers/mitc4_static_lot07.py) est liée au modèle chargé précis, avec ses paramètres vides, 1 353 nœuds, 1 280 éléments, une réduction homogène et le backend SciPy. Son empreinte chargée est `051fda966c7a4ec47b4a1a64d963dd9ec7d56c2687083c9e01ba8cca38b47992`. Le fichier d’origine a pour SHA-256 `a20a5140cd2ec133d37efeb0a576c1af620ddd88a3e43ca2edb4c8c4c28db7e8`. Le témoin 20 mm à N3 relève d’un autre périmètre borné.

| Mesure native | Initiale | Après une correction interne |
|---|---:|---:|
| Résidu libre binary64 | 1,48486908 × 10⁻⁸ | 1,19763916 × 10⁻⁹ |
| Résidu libre dyadique sur les valeurs stockées | 1,46236711 × 10⁻⁸ | 4,36634008 × 10⁻¹⁰ |

Le contrôle particulier demande les deux valeurs au plus égales à `10⁻⁸`. Le produit a résolu une correction à partir du résidu réduit précis puis réévalué la garde. Cette opération fait partie du même appel public. Les 23 autres états indiquent zéro itération de raffinement direct. Aucune option réservée n’a été fournie. L’activation de cette correction et le statut borné des deux modèles reconnus ne sont pas généralisés.

## Coûts et supervision

Le temps mural mesuré du premier contrôle synthétique à la fin de la synthèse, attentes incluses, est de **371,78 s sur 7 200 s**. Les reçus UTC vont du 15 décembre 2026 à 06 h 37 min 27,547 s à 06 h 43 min 39,328 s. La construction de l’environnement précède la campagne scientifique. Le conditionnement des fichiers, le contrôle d’intégrité des conteneurs et la CI lui sont extérieurs.

| Durée agrégée | Secondes |
|---|---:|
| Appels `solve_model` | 136,611 |
| Dont assemblage rapporté par le produit | 33,786 |
| Dont phase linéaire rapportée par le produit | 6,127 |
| Jobs natifs avec démarrage, audit, exports et pytest | 238,704 |
| Post-traitement indépendant des 24 cas dans ses Jobs | 19,842 |
| Dont calcul et écriture des champs par le post-traitement | 4,364 |
| Contre-vérification séparée | 6,538 |
| Supplément dyadique et nodal S1 | 5,06 |

Les lignes imbriquées ne doivent pas être additionnées. Le plus grand temps API est 27,712 s. La limite par cas est 1 200 s, post-traitement individuel déduit du solde disponible. Le maximum de commit Job observé sur les cellules est **915 595 264 octets** et le maximum de RSS échantillonnée est **821 448 704 octets**. Le plafond de commit de 4 Gio est une limite Windows. La RSS échantillonnée est une observation. Voir les [coûts par cellule](summary/TABLES.md) et les [reçus avant synthèse](summary/jobs_before_summary.csv).

Le [superviseur Windows](../../scripts/development_autonomous_l01_windows.py) crée le processus suspendu, l’affecte au Job et vérifie zéro descendant actif après sortie. 256 processus au plus, un fil BLAS, 8 Mio par flux, 16 Mio au total. Minimum de 2 Gio libres sur les volumes surveillés. Limites observées de 2 Gio pour le temporaire et 2 Gio pour le périmètre d’archive du Job. Les bornes d’espace disque sont des contrôles par sondage. Les neuf tests du correctif de disparition d’entrées temporaires et le test de l’observateur sont réussis. Une sonde non mécanique à expiration volontaire de 2 s a produit `WALL_TIMEOUT_EXCEEDED`, code 124, puis zéro descendant actif. Ce résultat attendu reste dans les reçus. Il ne concerne aucun des 24 états.

## Relecture et indépendance

La [contre-vérification](crosscheck.py) a été écrite dans un autre contexte puis exécutée par le superviseur local. Elle part de la géométrie, des DDL, du CSR, de u, des forces, des réactions et des points natifs. Elle n’importe ni QF ni le premier oracle. Elle vérifie les appuis, rassemble les arêtes exposées du patch, réintègre les charges des plaques à Q8 et évalue les erreurs à Q12. Elle travaille dans les repères locaux avec rotations internes absolues MITC3, alors que le premier calcul emploie les axes XY et des écarts à la rotation moyenne.

Les 24 états sont relus. Appuis concordants dans 24 cas. L’écart maximal de charge vaut `2,432 × 10⁻¹⁵` en relatif. Les écarts absolus entre erreurs relatives atteignent `2,18 × 10⁻¹⁶` sur w, `1,60 × 10⁻¹⁶` sur M et `4,154 × 10⁻¹³` sur Q. Les mêmes réactions et résidus libres sont retrouvés. L’écart maximal relatif entre les énergies Q12 est `1,836 × 10⁻¹⁵`. Voir le [tableau de contre-vérification](summary/review.csv). Les deux codes partagent les mêmes états, les mêmes définitions physiques, les règles de quadrature et les bibliothèques numériques. Aucune seconde solution de référence globale ni expertise externe n’est revendiquée.

Le [supplément S1](supplement.py) est une relecture annoncée séparément après les états, reliée au manifeste primaire par `S1/link.json`. Il vérifie le résidu exact des valeurs binaires par fractions rationnelles et transforme directement les contributions de membrane de l’export JSON. Il ne remplace aucun critère ou résultat initial. Les [résultats S1](READBACK.md) distinguent cette opération de la reconstruction depuis u.

## Vérification hors ligne

L’archive historique, non redistribuée dans cette version ([limites de la projection](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md)), contenait l’arbre `campaign` et la préparation `setup`, avec les modèles, les sources exécutées, la wheel, le journal intégral de build, les contrats, les reçus, les deux flux et les 24 exports JSON. Le fichier `SHA256.json` décrit 837 membres, auxquels s’ajoute l’inventaire lui-même. `public-mapping.json` relie les empreintes des 108 fichiers dont le profil Windows ou le nom du poste ont été masqués. Il recense 34 omissions, le TAR des entrées Git et des fichiers temporaires. Aucun opérande, export JSON natif, modèle ou script scientifique gelé n’a été occulté. Le ZIP complet local conserve les fichiers originaux. Les octets de chaque membre du ZIP public intermédiaire ont été conservés par le [conditionnement TAR/XZ](public_archive.py).

Depuis la racine du dépôt avec Python 3.13, choisir une destination inexistante. La commande suivante vérifie l’empreinte publique avant extraction, puis les fichiers, les identités originales reliées aux occultations, les réservations, les exports, les JUnit et les 70 reçus. Elle n’importe pas QF.

```powershell
python -I -B research/l02_b1/verify_archive.py research/l02_b1/evidence.tar.xz [LOCAL_PATH_WITHHELD_003]
```

Le contrôle a été exécuté sous Job Object sur un répertoire neuf et a retrouvé 24 appels uniques. À l’intérieur du dossier extrait, `campaign/models/<id>` donne le modèle et les contrôles. `campaign/<id>` contient `primary.npz`, `K.npz`, `reduced.npz`, `transform.npz`, `native.json`, `native-fields.npz`, `recovered.npz`, `metrics.json`, l’identité et les reçus. `campaign/jobs/<id>` et `campaign/jobs/post-<id>` donnent les commandes et mesures. Les temps des Jobs de synthèse figurent dans leurs reçus.

Pour une reproduction arithmétique ultérieure, [replay.py](replay.py) accepte le dossier extrait, `--output` vers une destination neuve et éventuellement `--cell MITC3-P-R`. Il compare les métriques recalculées aux valeurs archivées. Utiliser les versions de NumPy et SciPy consignées, un fil par bibliothèque et le superviseur Windows pour cette relecture. Le programme ne contient aucun appel à `solve_model`. Ne pas réutiliser les réservations B1 pour une nouvelle étude.
