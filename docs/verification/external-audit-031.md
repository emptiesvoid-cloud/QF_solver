# Corrections mécaniques de la candidate 0.3.1

Ce dossier décrit les témoins de développement réalisés le 24 décembre 2026.
La version publique étudiée est `v0.3.0`, commit
`47c6a827fd2a36cfa61e08a67bad1a954e776ca5`. La branche de départ est
`working_0.3.1`, commit d'intégration
`c493bc397b51fa63f01bba08faf425bacfc78a5b`. La candidate est isolée sur
`fix/031-external-audit-20261224`. Le patch externe annoncé n'a pas été
retrouvé dans les répertoires accessibles examinés. Les corrections ont été
établies à partir des formulations et des témoins indépendants.

Les états ci-dessous concernent les témoins décrits. Ils ne constituent pas
une qualification scientifique de la version. Les résultats historiques sont
conservés dans leur contexte d'origine.

## Matrice des dix sujets

| Sujet | État | Démonstration et portée | Limite restante |
| --- | --- | --- | --- |
| P0-01 | CONFIRMED_AND_FIXED | Masse de torsion corrigée, rigidité GJ inchangée. Essais cercle, carré et rectangle mince, convergence et modes axiaux et de flexion. | Poutre droite homogène, torsion uniforme sans gauchissement de section. |
| P0-02 | CONFIRMED_AND_FIXED | Récupération du cisaillement effectif à partir de l'effort élastique local. Deux axes et export vérifiés. | Sous charge répartie, le champ récupéré ne fournit pas le diagramme équilibré complet. |
| P0-03 | CONFIRMED_AND_FIXED | Norme de Frobenius avec cisaillements d'ingénieur, contrainte et tangente conjuguées. Rotation et différences directionnelles vérifiées. | Élasticité non linéaire à petites déformations uniquement. |
| P0-04 | CONFIRMED_AND_FIXED | Contrôle creux borné des paires représentées, symétrie, métrique de masse, modes indépendants. Témoin réel à 144 DDL libres. | Exhaustivité des premiers modes non démontrée. Cas rigides non classés et budgets dépassés restent indéterminés. |
| P0-05 | CONFIRMED_AND_FIXED | Résidu réel évalué sur les coefficients représentés, raffinement direct borné et recherche de pas HEX20. Le seuil 1e-8 reste inchangé. | Témoin équivalent construit, sans identité démontrée avec le benchmark MacNeal rapporté. Aucune borne d'erreur avant. |
| P1-01 | CONFIRMED_AND_BOUNDED | La souplesse excessive de HEX8 EAS6 à une couche est reproduite. Avertissement de raffinement ajouté. | Formulation inchangée et expérimentale. Cause unique et correction générale encore à établir. |
| P1-02 | CONFIRMED_AND_BOUNDED | Le MITC4 gauchi projette la géométrie sur un plan et peut stocker de l'énergie sous mouvement rigide. Avertissement ciblé. | Transport cinématique et équilibre des moments non validés sur facettes gauchies. PR 200 laissée intacte. |
| P1-03 | CONFIRMED_AND_BOUNDED | Seuls les disques contribuent à G. La portée est exposée dans les diagnostics. Une étude illustrative montre le dédoublement possible. | Gyroscopie distribuée de l'arbre non implémentée. Aucune garde d'épaisseur arbitraire. |
| P1-04 | CONFIRMED_AND_FIXED | Équations et unités BEAM2 corrigées, distinction entre J, Ip et GJ. | Les preuves historiques restent attribuées à leur version. |
| P2-01 | CONFIRMED_AND_FIXED | Géométrie HEX8 évaluée une fois par point de Gauss et par appel. Résultats mécaniques comparés à la référence et optimisation isolée. | Gain mesuré sur un seul environnement et une petite configuration. |

## P0-01 et P0-02

La rigidité de torsion utilise `GJ/L`. La masse de rotation axiale utilise
`rho Ip L/6`, avec `Ip=Iy+Iz`. Pour l'encastrement-libre uniforme, la référence
analytique est `f1=sqrt(GJ/(rho Ip))/(4L)`. Les longueurs et propriétés sont
définies dans `tests/test_external_audit_031.py`.

| Section | Référence Hz | 0.3.0, 16 éléments Hz | Candidate, 16 éléments Hz |
| --- | ---: | ---: | ---: |
| Cercle | 400,320385 | 400,481171 | 400,481171 |
| Carré | 367,990036 | 400,481171 | 368,137837 |
| Rectangle mince | 26,3916566 | 400,481171 | 26,4022566 |

Sur la section mince, le rapport avant correction vaut environ 15,17 pour ce
témoin, supérieur au facteur signalé dans l'audit. Après correction les erreurs
relatives sont 10,27 %, 0,644 % et 0,0402 % pour 1, 4 et 16 éléments.
Les fréquences axiale et de flexion obtenues sont 648,854 et 10,8825 Hz,
contre 648,593 et 10,8884 Hz en référence. Le second oracle est la limite
élancée d'Euler-Bernoulli.

Pour la console de 2 m chargée transversalement à 100 N, la restitution
antérieure en direction y donne 0,00442364 au lieu de 1,44676 × 10⁻⁵.
Les valeurs corrigées sont 1,44676 × 10⁻⁵ et 1,14469 × 10⁻⁵ dans les deux
directions, avec des facteurs de cisaillement distincts. Les efforts locaux
et l'export sont contrôlés. Les opérateurs de rigidité et les déplacements
de cette correction de récupération restent inchangés.

## P0-03

La norme euclidienne des six composantes de Voigt comptait deux fois trop
les termes quadratiques de cisaillement pour la norme tensorielle visée.
Avec les cisaillements d'ingénieur, la métrique diagonale vaut
`(1,1,1,1/2,1/2,1/2)`. La contrainte est le gradient de
`psi=1/2 e^T C e + h/4 (e^T W e)^2`. La tangente est donnée dans
[la documentation des matériaux](../fondements/materiaux.md).
Sur les états uniaxial, cisaillement pur et multiaxial tournés arbitrairement,
l'erreur maximale de transformation tensorielle après correction est
2,03 × 10⁻¹⁶. Le premier témoin avant correction donne 0,27694.
La différence directionnelle de tangente donne 1,07 × 10⁻¹¹.
Le cas linéaire à h nul est identique.

## P0-04

Le contrôle rationnel historique limitait notamment la dimension à 128,
ainsi que le nombre de termes et le travail total. Les témoins diagonaux
127 et 128 passent en 0.3.0, 129 est indéterminé. La candidate contrôle
les coefficients creux représentés sans conversion dense, jusqu'à 4096 DDL,
64 paires, 100 000 termes et 2 millions d'opérations estimées. Le calcul
rationnel est limité à 5 s par validation. Le contrôle numérique de la masse
utilise une factorisation symétrique avec pivots positifs. Le contrôle des
vecteurs vérifie leur orthogonalité dans la métrique de masse. Les contrôles
des opérateurs et la factorisation ne sont pas inclus dans le délai rationnel.

La bande MITC4 de 12 éléments possède 156 DDL globaux et 144 libres.
Le validateur historique refuse le témoin pour `aggregate_work_budget`.
La candidate obtient 0,287284, 1,830028 et 5,296356 Hz. Le statut PASS
porte sur les paires calculées et les contrôles décrits. Il ne prouve pas
l'exhaustivité du spectre inférieur. Des vecteurs dupliqués, une masse à
diagonale négative ou un opérateur non symétrique sont refusés. Les modes
rigides ou proches de zéro non classés restent indéterminés. L'option explicite
`allow_inconclusive` permet uniquement une sortie de diagnostic pour un budget
dépassé. Elle ne transforme pas INCONCLUSIVE en PASS.

## P0-05

Le témoin est une console HEX20 de 50 × 1 × 1 m, 36 DDL libres,
chargée par une force transverse totale de 1 N. Il est équivalent par son
mécanisme de conditionnement au cas signalé et ne constitue pas une
reproduction identique du benchmark MacNeal. Le conditionnement 2-norme de
la matrice réduite vaut environ 2,83 × 10⁸. Le résidu brut initial vaut
2,34 × 10⁻⁸. Une résolution avec raffinement donne un résidu représenté
de 6,27 × 10⁻⁹. Le bilan de force est de 1,40 × 10⁻⁹ N et le moment
de 1,77 × 10⁻⁷ N·m dans le témoin réduit.

La normalisation reste `||Ku-f|| / max(||f||,||Ku||)` sur les DDL libres.
Les réactions correspondent aux DDL prescrits. Les opérations rationnelles
évaluent les coefficients binaires représentés dans un domaine borné.
Elles ne bornent pas l'erreur d'assemblage ni l'erreur sur la solution.

Dans la route complète, la correction de travail virtuel Gauss à 40 chiffres
peut améliorer le résidu de quadrature tout en dégradant celui de la matrice
CSR. La recherche de pas retient uniquement une amélioration de quadrature
qui satisfait aussi le contrôle CSR. Le témoin 0.3.0 est refusé à
3,28 × 10⁻⁸. La candidate accepte un pas 0,25 avec un résidu relatif
CSR de 7,30 × 10⁻⁹ et un résidu de quadrature passant de
7,97 × 10⁻⁹ à 6,41 × 10⁻⁹ N. Aucun seuil global n'a changé.
Un dépassement démontré reste un refus. Le contrôle d'erreur avant exige
une analyse indépendante du conditionnement et de la formulation.

## P1-01 à P1-04

Le témoin de flexion EAS utilise une console 8 × 1 × 1 m et une référence
de poutre de Timoshenko de 2,07296 × 10⁻⁴ m. Avec une couche suivant la
direction de flexion, les rapports flèche/référence sont 2,104, 2,344 et
2,451 pour 2, 4 et 8 éléments longitudinaux. Avec deux couches et quatre
éléments longitudinaux, le rapport vaut 1,046. Une déformation de flexion
prescrite donne une énergie EAS de 0,713 fois la référence pour les trois
rapports d'aspect étudiés. HEX8 standard donne 1,54, 7,31 et 25,77.
La divergence moyenne et l'enrichissement modifient l'énergie intégrée.
Ces témoins ne permettent pas d'attribuer le défaut à un seul terme.
L'intégration, la condensation QR et les modes enrichis restent inchangés.

Le témoin MITC4 gauchi stocke une énergie de 211 103 J sous le mouvement
rigide prescrit de ce test. Sa valeur dépend de l'amplitude et des unités
du modèle. Le comportement planaire et les limitations historiques de la
PR 200 sont distincts. Un avertissement signale désormais la projection
sur facette plane et les limites de transport des moments.

L'assembleur rotor additionne uniquement les matrices des disques.
L'illustration séparée de l'arbre circulaire donne 10,935 Hz pour deux modes
à vitesse nulle et 10,912 et 10,958 Hz à 1000 rad/s. Ce calcul illustratif
n'est pas une validation de la route rotor. La proposition d'opérateur est
documentée dans [la dynamique tournante](../mechanics/rotating-modal.md).
Les expressions BEAM2 corrigées sont dans
[la page de l'élément](../elements/beam2.md) et
[les matrices](../elements/beam2/interpolation_matrices.md).

## P2-01

Le calcul des Jacobiennes, déterminants et gradients reste propre à chaque
point de Gauss. Les déterminants sont vérifiés avant inversion. Les données
ne sont pas conservées entre appels, ce qui évite une réutilisation après
modification des coordonnées. Les témoins vérifient l'identité des matrices
de rigidité et de masse et des forces et tangentes non linéaires sur une
géométrie déformée, ainsi que le rejet d'un élément inversé.

Sur 8 éléments, un échauffement et 7 répétitions, avec un seul thread BLAS,
la médiane passe de 21,47 ms à 3,54 ms, soit 6,06 fois plus rapide.
Les étendues sont 21,20–22,21 ms et 3,50–3,66 ms. Mesure sur Windows 10,
AMD Ryzen 5 5500, Python 3.13.1, NumPy 2.2.6 et SciPy 1.15.2.
Le profilage est désactivé pendant les chronométrages. Les manifestes des
essais 44 et 46 diffèrent uniquement par `hex8.py` dans les sources du produit.
Ce gain ne prédit pas celui d'une application complète.

## Impact sur les preuves historiques

La [matrice publique 0.3.0](../capabilities/0.3.0.md) et le
[dossier historique](0.3.0.md) restent attachés à leur version.
Les preuves `VNV-BEAM2-CODEASTER-POUDE-001` et
`VNV-BEAM2-MODAL-CODEASTER-POUDE-002` couvrent des cas bornés.
La correction de masse exige de rejouer les cas dynamiques non circulaires.
Les routes statiques et les sections où J=Ip ne changent pas au titre de
cette correction. La récupération et l'export des efforts doivent être
réexaminés séparément. Les résultats de la loi non linéaire isotrope avec
cisaillement ne sont pas transférables. Les preuves modales et de résidu
restent liées aux opérateurs, contrôles et politiques de leur version.
Les études EAS du 25 et 26 novembre, les essais MITC4 gauchis et la
PR 200 gardent leurs résultats et leur provenance. Les études de rotor
n'incluent pas la contribution d'arbre. Une optimisation à résultats
identiques ne renouvelle aucune qualification.

## Registre et reproductibilité

Le [registre de développement](external-audit-031/development-attempts.json)
contient les 91 tentatives, durées, compteurs instrumentés d'assemblages et
de résolutions, et empreintes des journaux. Les compteurs décrivent les
fonctions instrumentées, pas tous les appels internes des bibliothèques.
Les [sources figées](external-audit-031/frozen-sources.json) identifient la
dernière capture locale. Les empreintes portent sur les octets du poste
Windows. Les fins de ligne peuvent différer après un autre checkout.
Les journaux bruts et manifestes complets sont conservés avec le dossier
de travail du chantier. Empreinte SHA-256 du registre brut
`9a49db2c458697ba4962a19fbbbc17266ac3c9458ded79dafae7391f456fc361`. Le registre ne constitue pas un reçu de qualification.

La sélection finale comporte 19 témoins de correction et 9 régressions
historiques ciblées. Les échecs de reproduction et d'instrumentation restent
visibles. Les essais 57 à 65 couvrent les régressions historiques. Les
essais 66 à 84 couvrent les témoins finaux avant la dernière garde modale.
Les essais 85 à 90 vérifient la garde et la route HEX20 complète.
Les essais antérieurs identifient la version et le manifeste employés.
Le lanceur `scripts/qf_external_audit_031.py` fige l'inventaire, contrôle
l'origine des imports et exécute un seul cas par tentative. Sa limite est de
100 tentatives, 1800 s cumulées et 60 s par cas. Les limites de taille des
témoins sont indiquées dans le manifeste. Aucun crédit M2-J n'a été utilisé.

## Décision de préparation

La candidate est proposée pour validation finale dans le périmètre ci-dessus.
Aucune qualification scientifique indépendante n'a été exécutée. Le verdict
VALIDATED reste réservé à une campagne indépendante autorisée. Les limites
EAS, MITC4 gauchi et arbre tournant demeurent ouvertes. Le
[plan final](external-audit-031/validation-plan.md) précise les décisions
restantes.

La proposition de verdict de préparation est
`QF_031_EXTERNAL_AUDIT_CORRECTIONS_READY_FOR_FINAL_VALIDATION`, sous réserve
de la CI rapide de la PR et de l'identité de son commit. Le
[reçu de packaging](external-audit-031/packaging-receipt.json) décrit les
archives locales, leur comparaison, les installations propres et le contrôle
des métadonnées. Ces contrôles ne font aucune résolution globale. La version
0.3.1 reste une candidate non publiée.
