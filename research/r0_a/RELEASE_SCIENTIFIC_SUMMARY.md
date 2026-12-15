# Synthèse scientifique de la release 0.3.0

**Verdict `PARTIAL`.** L’audit décrit la capacité du produit à la base `77a92c88f8a85e94fdbf8f13ea2013d9db99a36a`. Les preuves historiques et les études sur branches sont citées avec leur périmètre. Le verdict ne vaut ni publication ni qualification générale du solveur.

## Lecture des preuves

Une capacité implémentée possède une route accessible sous ses gardes. Une vérification compare une observable à un critère défini. Une qualification bornée requiert une décision enregistrée pour une configuration et des observables identifiées. Une route expérimentale conserve ce statut même lorsque certaines observations passent. Une fonction locale ou un résultat archivé ne suffit pas à rendre une route publique disponible. Les cas non implémentés restent déclarés comme tels dans la matrice.

La [matrice des solides 3D](../../docs/verification/0_3_0/solid3d-audit/portees.md) et son [rapport](../../docs/verification/0_3_0/solid3d-audit/README.md) décrivent les transferts à état imposé, les trajectoires archivées et leurs réserves. Les critères de convergence et les échecs historiques conservent leurs verdicts. La flexion nodale HEX20 regular-L2 et le cas R4 à deux mots ont des contrats distincts. Pour J7 HEX8-L1 16×2×2, seule la composante verticale signée pondérée du déplacement de bout est reconnue. Le modèle et la route expérimentale gardent leurs limites.

## Clôture documentaire des coques

L’Owner approuve `SHELL_RESEARCH_CLOSED_FOR_030` pour le programme de recherche. Le [rapport Q3](https://github.com/emptiesvoid-cloud/QF_solver/blob/53549f5adc7d942da2cf270e37b2366a8585b5b3/research/l02_q3/SHELL_FINAL_REPORT.md) synthétise les cas. La [provenance](https://github.com/emptiesvoid-cloud/QF_solver/blob/53549f5adc7d942da2cf270e37b2366a8585b5b3/research/l02_q3/PROVENANCE.md) identifie les pièces intégrées et les recherches séparées. La clôture ne modifie aucun registre de qualification.

MITC3 et MITC4 conservent `EXPERIMENTAL_ROUTE`. Les résultats de membrane, de plaque et de dynamique concernent les modèles et observables des manifestes. Le toit Scordelis–Lo MITC4 40×40 reconnaît seulement deux déplacements UZ signés. Les échecs de cisaillement MITC3, les résidus de raffinement, les refus de bilan B4 et les erreurs de flèche Raasch restent visibles. Le candidat #200 reste exclu. B3 ne tranche pas la redistribution après équilibre, B4 ne détermine pas une cause physique unique et B5 ne quantifie pas la part causale du couplage discret dans la flèche. Le détail figure dans [les limites](RELEASE_LIMITATIONS.md).

## Dynamique et non-linéarité

- [L03-A](../l03_a/REPORT.md) établit huit comparaisons J23 sur une grille et un pas, avec un résultat public `PASS` et un audit `WARNING`. Le résidu terminal et les avertissements L01 restent consignés. [L03-B1](../l03_b1/REPORT.md) vérifie sur archives un mode simple et un doublet du TET4 discret.
- [L03-B2 bis](https://github.com/emptiesvoid-cloud/QF_solver/blob/485246770874bcd3e23be486704a946b7fd61c76/research/l03_b2/bis/CLOSEOUT.md), sur une branche distincte, rapporte un résultat harmonique borné sur quatre fréquences non amorties après correction de provenance de la wheel. Le premier blocage de restitution reste conservé. Le résultat public corrigé porte `PASS` avec un audit `WARNING`. La récupération native des efforts et réactions reste hors contrôle.
- [L03-C](https://github.com/emptiesvoid-cloud/QF_solver/blob/6ebfa066555fc0f4c5bc090042ecd061a4e43e37/research/l03_c/REPORT.md), sur une branche distincte, propose une convergence temporelle bornée de Newmark sur un TET4 à un DDL libre. Les ordres observés vont de 1,9672 à 1,9991. Trois pas dépassent le seuil absolu de résidu terminal. Les résultats API sont `PASS` et les vérifications `WARNING`. La convergence spatiale et le cas général de résonance restent ouverts.
- [L04-A](https://github.com/emptiesvoid-cloud/QF_solver/blob/f64ecd2d04874691732d582ba001d773409f41c3/research/l04_a/REPORT.md), sur une branche distincte, reproduit les observations globales historiques C48 et constate 580 271 dépassements de composantes Cauchy entre trajectoires. La récupération à cinématique imposée et la cohérence à quadrature fixée ne démontrent pas la précision globale actuelle.
- [L04-B](https://github.com/emptiesvoid-cloud/QF_solver/blob/4cef0cd1463fd3f9ca0507725b2807f8121756d1/research/l04_b/REPORT.md), sur une branche distincte, propose un succès borné pour le bloc affine TET10 StVK à quatre états. La récupération reste partielle et le contrôle de localisation échoue. La qualification générale demeure `NOT_DEMONSTRATED`.

Ces résultats de branches séparées ne sont pas attribués à la base de cet audit. Leur intégration, la vérification des identités produit et les décisions de portée restent à traiter séparément. La localisation L04-B, l’exactitude globale C48, la dynamique HEX8-L1 et la convergence spatiale générale restent ouvertes. Le registre historique conserve ses propres décisions.

## Formulation pour les notes de release

QF Solver 0.3.0 est un candidat de version dont les capacités sont décrites par route et par configuration. Des vérifications numériques et des décisions bornées existent pour les témoins identifiés. Les résultats ne constituent aucune certification industrielle ou validation physique générale. Les limites de récupération, les avertissements et les échecs documentés restent applicables.

Cet audit est documentaire. Il n’a lancé aucune résolution FEM et n’a modifié aucune formulation, aucun seuil, aucune protection ni aucun statut de qualification.
