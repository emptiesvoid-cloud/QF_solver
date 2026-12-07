# Décision proposée pour MITC3-FRF-030-24x6

**Décision Owner en attente.** Enregistrer comme témoin comparatif qualifié dans son périmètre le déplacement moyen signé en pointe de la console isotrope plane 24 × 6, aux quatre fréquences du lot R2, avec le garde exact du banc scientifique `0c894169ed036e8f9e4653d2c72b258768e9fbc6`. L’objet de la décision est l’exécution archivée. La qualification de la route CLI ou API par défaut demanderait un candidat produit qui reproduise les décisions du banc.

## Contrat soumis à l’Owner

| Paramètre | Valeur |
|---|---|
| Modèle SI, profil `quick` | Console rectangulaire 1 × 0,2 m dans XY, épaisseur constante 0,01 m. 175 nœuds, 288 triangles, connectivité et ordre du fichier gelé. |
| QF | MITC3+ Reissner–Mindlin à rotations bulle condensées, matériau homogène `shell_isotropic`, E = 70 GPa, ν = 0,3, ρ = 2700 kg/m³, `drilling_scale=0.0001`. Petits déplacements, masse cohérente. |
| Appuis et force | Les six DDL des sept nœuds à x = 0 sont bloqués. Force globale Z réelle de −1/7 N par nœud aux sept nœuds à x = 1 m. |
| Analyse | `harmonic_response/direct_frequency`, Rayleigh α = β = 0, grille ordonnée 0,8225 / 2,0563 / 4,1126 / 6,1689 Hz. Le témoin appelle `HarmonicResponseSolver(experimental_exact_mitc3_guard=True, observer=...)` depuis Python. Gardes réduit et global à 1e−7. |
| Référence et observable | Code_Aster 18.1.0, DKT/TRIA3 de Kirchhoff, même numérotation après conversion 1→0, 288 connectivités conformes, écart maximal de coordonnées dû à la sérialisation 5,56e−17 m. Moyenne complexe spatiale du déplacement global UZ/DZ sur les nœuds QF 168 à 174, en mètres. |
| Limites | Un seul maillage et quatre points sous la première fréquence estimée. Le témoin porte sur cette moyenne. Amortissement, voisinage du pic, phase dissipative, autres charges, contraintes, réactions, modal, Newmark, stratifiés, courbure et MITC4 sont hors de sa portée. |

## Résultat relu dans l’archive

Les deux séries couvrent 4/4 fréquences. Toutes les parties imaginaires sont nulles. L’écart de phase enveloppé arg(U_QF/U_Aster) vaut 0° à chaque point. Les valeurs suivantes sont les parties réelles en mètres. Les deux dernières colonnes donnent les ratios sans dimension des gardes réduit et global.

| Hz | QF | Aster | QF − Aster | Borne réduite | Ratio précis | Ratio global |
|---:|---:|---:|---:|---:|---:|---:|
| 0,8225 | −0,000282235437233 | −0,000282456019790 | +2,20582558e−7 | 6,11828e−7 | 2,34092e−10 | 3,05443e−10 |
| 2,0563 | −0,000297152105701 | −0,000297395840227 | +2,43734526e−7 | 6,45124e−7 | 2,47576e−10 | 2,96749e−10 |
| 4,1126 | −0,000366854769007 | −0,000367224691542 | +3,69922535e−7 | 8,00799e−7 | 3,63321e−10 | 4,04412e−10 |
| 6,1689 | −0,000607815349330 | −0,000608850712252 | +1,03536292e−6 | 1,33890e−6 | 4,63061e−10 | 4,88709e−10 |

Le RMS complexe des quatre écarts vaut 5,73777449642124e−7 m. Le maximum de |U_Aster| vaut 6,088507122523995e−4 m. Leur rapport vaut **0,09423943145594353 %**, sous le seuil global gelé de 1 %. Les quatre décisions réduites sont `ACCEPT_EXACT` et les quatre décisions globales `ACCEPT`. Le script relit les moyennes natives par point, vérifie les deux composantes contre les agrégats, vérifie les conditions des décisions sur les scalaires consignés et recalcule la métrique. Les journaux portent sur les moyennes, sans les sept champs nodaux individuels. Le banc calcule ces moyennes avant écriture.

La capture R1 du premier point contient A, b et x. Son rejeu algébrique retrouve 2,340919617538063e−10, avec la même valeur que le reçu R2. Aux trois autres points, la décision se vérifie sur les journaux R2. Un recalcul indépendant des trois produits matriciels exacts demanderait leurs opérandes. Le ZIP R2 ne les contient pas.

## Décisions et transfert sur 0.3.0

| Source | Portée et conséquence |
|---|---|
| [Revue classique du 21 août](../../docs/verification/mitc3_classic_stable_owner_review.md) et [décision électronique](../../qualification/reviews/mitc3_classic_stable_owner_review_pending.json) | `owner_reviewed / accepted_with_recommendations`, malgré le suffixe du fichier. Le [registre signé](../../qualification/reviews/owner_stable_promotion_2026-08-21.json) accepte les domaines documentés. Les trois maillages historiques aboutissent à 0,096638 % en harmonique à 24 × 6. Les fréquences historiques dépendent du premier mode calculé. R2 impose quatre valeurs arrondies à partir de l’estimation de poutre de 8,2252 Hz. R2 constitue une corrélation distincte. |
| [Matrice historique](../../qualification/element_analysis_matrix.json) et [gate WP04](../../qualification/0_2_8/wp04_owner_gate_final.json) | La matrice rapporte `stable` pour le domaine classique. WP04 a refusé la promotion agrégée `COMB-MITC3-harmonic` faute d’oracle FRF indépendant sur le même maillage. Le [registre consolidé](../../qualification/0_2_8/consolidated_registry.json) porte `EXPERIMENTAL`. R2 apporte cet oracle pour son propre modèle, son observable et son garde. |
| Produit `aa5678f23d969465d2b89956a462fb8041a1f5b0` | Le préflight du modèle gelé renvoie `EXPERIMENTAL_ROUTE`, maturité `EXPERIMENTAL`. Le routeur commun à la CLI et à l’API construit `HarmonicResponseSolver()`. Sur les coefficients R1 le garde produit rejette à 6,118283075959763e−7. L’option du constructeur expérimental est absente du produit. |
| Diff scientifique R2 → produit | Cinq fichiers diffèrent sous `src`. Le noyau MITC3, l’assemblage, la masse, la réduction des DDL, le routeur et le post-traitement sont identiques par blob Git. Les différences déterminantes sont dans `harmonic.py`, `linear.py` et l’absence de `exact_residual.py`. Le changement de descripteur touche les matériaux orthotropes. L’autre différence concerne le comparateur de la campagne historique, hors du chemin R2. |
| Refus hors portée | Le rattachement exige le SHA du banc, le mode de garde et les octets exacts du modèle. Tests négatifs sur la géométrie, la connectivité, la famille, le matériau, l’épaisseur, l’appui, la force, l’amortissement, la grille et la méthode. Sur le solveur expérimental, des sondes arrêtées avant assemblage confirment le refus de MITC4, de l’alias `harmonic_direct` et d’une modification de chacun des deux seuils. Son constructeur filtre type d’élément, méthode et seuils. La restriction au maillage et au matériau précis relève du banc gelé et du rattachement documentaire. |

**Recommandation.** Approuver le témoin R2 à partir de l’archive existante. Sa référence indépendante et son critère préétabli répondent à la question mécanique posée. La branche locale ajoute la preuve et sa relecture à 0.3.0. Pour transférer l’admission à une route produit, il faudrait y intégrer l’activation bornée du garde et vérifier l’identité du chemin effectivement appelé. La maturité générale du garde reste expérimentale. Le mandat de calcul consigné au reçu R2 autorisait l’exécution. La présente décision de portée appartient à l’Owner.

## Pièces et rejeu

Le ZIP de 37 fichiers, le reçu du lot `9b3a9e34e1c9` et le ledger 1/1 sont joints octet pour octet. Le manifeste exact_guard est dans `native/manifest.json`. Le reçu lie le SHA scientifique, le contrôleur `a4895eff3f9ea26ced0542cba6097e4aa30ade3c`, le child, le nodeid, l’inventaire et le préflight `pf-358eb67b85c9`. Le rejeu vérifie chaque taille et SHA-256. Les deux lots historiques `f0adf0cb1c85` et `c2e4e71b388c` conservent le verdict TECHNICAL_STOP. Leurs ledgers correspondent aux empreintes du manifeste. Les deux ZIP historiques ont été relus par SHA-256 (respectivement `bf03d82c372475dca380042cefc4adbd033db5f261dccaa97ce75c74a6a897b8` et `94f4e6d7b1e92026df2c2a57a7edc9dfe963443e0369db7b9d6ec47961600ffe`).

Depuis la racine du candidat, la bibliothèque standard Python suffit pour le rejeu de l’archive et des refus de rattachement.

~~~powershell
python -B research/mitc3_frf_030_owner/replay.py
python -B research/mitc3_frf_030_owner/test_scope.py -v
~~~

Pour contrôler également les worktrees d’origine, les sources et les coefficients R1 sur le poste du lot, utiliser l’environnement scientifique enregistré.

~~~powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$r1 = 'C:/qf_mitc030_evidence/qf-capture-r1/bundle-readcheck/attempt/capture/rejection/system.npz'
& C:/Python313/python -B research/mitc3_frf_030_owner/check_transfer.py C:/qf_mitc030_exact C:/qf_mitc030_exact_controller $r1
$env:PYTHONPATH = 'C:/qf_mitc030_exact/src'
& C:/Python313/python -B C:/qf_mitc030_exact/research/mitc3_frf_030/exact_guard/replay_guard.py $r1
~~~
