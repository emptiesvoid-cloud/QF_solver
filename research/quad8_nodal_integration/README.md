# Revue d’intégration de la traction nodale QUAD8

Le candidat est proposé pour une intégration locale sur la base `47767e67`,
avec la limite de qualification publique décrite ci-dessous.
La branche locale `0.3.0` diverge de cette base et demanderait une décision
de réconciliation avant d’y intégrer le port.

## Base et périmètre

Le port part de `47767e67ff996c94ef81adf67874fce26f071d6e`, tête de la
branche `0.3.0` annoncée par le serveur. La branche locale `0.3.0` et
`work/quad8-nodal-traction` pointaient vers
`6dd15ea007439a37327298690232cf81bf4c7f69`. Les historiques divergent.
L’implémentation expérimentale était un diff local de sept fichiers, avec
un test et un témoin non suivis. Le port conserve les changements concurrents,
dont les chemins de chargement HEX8 EAS.

Sur le port initial, le lecteur JSON et l’assembleur acceptaient la charge,
mais l’API publique renvoyait `LOAD_NOT_SUPPORTED` pour les deux HEX20 du
témoin. La déclaration de compatibilité prend désormais en compte la catégorie
sur son élément cible. Le test de dispatch emploie à la fois un HEX8 non ciblé
par la nouvelle charge et une traction constante sur cet élément.

Le périmètre est `linear_static`, avec des vecteurs globaux prescrits par unité
d’aire de référence. Le guide JSON documente les six tables de connectivité,
la validation, la quadrature et les entrées Python et JSON.
Voir [le schéma JSON](../../docs/schema_json.md#traction-nodale-sur-une-face-hex20).

## Lien avec le témoin archivé

L’inventaire historique de 520 fichiers correspond aux octets relevés sur les
sources expérimentales, avec la copie conservée pour le worker exécuté.
La comparaison avec le candidat relève 27 fichiers source différents parmi
les fichiers verrouillés, dont le solveur statique et le post-traitement.
Le témoin fourni avec le test est identique à l’entrée du calcul archivé.

| Pièce historique | SHA-256 |
|---|---|
| Témoin | `00a9bcad218eed5ef7009b994727331b9bda43b32ac9b6c68ecf9145a0e7caf1` |
| Verrou source | `809d6568d84850fe79e7b746a0636fd80e6a0e331e453bd96f84428bf6a1e97d` |
| Run officiel | `fd76c1956736ad2799547f1237e7920a24fcdeeef58b7f63fd8443dbf02e9d12` |
| Ledger | `e1d9eac73b559eada1ad7d6f6c65a817f297a1febf17c394351003bd5e670a86` |
| Manifeste de capture | `08703580fdb26a381a7b928e7bc5512dc78fa58c82d4f8506a76d2d96a3fdd2c` |
| Rapport JSON de rejeu | `558829cbcd6ed8345cbd57097410500fd8d29592c501f3ff475c1fc93ade77c3` |

Le ledger contient une tentative `PYTEST_FAILED` suite à l’erreur d’écriture du
rapport. Le solveur archivé a convergé et la capture est complète et valide.
Le rejeu historique donne six critères vrais et identifie 54 points de Gauss.
Le déplacement, les contraintes, l’énergie, le résidu et les bilans y ont
le statut diagnostique prévu par le contrat.

La wheel du candidat reproduit à l’identique, bit pour bit, les indices et
les valeurs des dix contributions de face et le vecteur assemblé `F`. Cette
comparaison a exécuté le lecteur ou le constructeur Python, le routeur et
l’assembleur installé. Un substitut de solveur arrête le parcours après
l’assemblage des charges. La preuve FEM historique reste attachée à son
inventaire d’exécution.

## Vérification de l’installation

`python -m build --wheel` a construit `qf_solver-0.3.0-py3-none-any.whl`, SHA-256
`f6e1feeab7ad8f93b9ed17c52b390341d7aff13d8e4d5e4a94a3392c7ab805c4`.
Les 514 modules embarqués correspondent aux fichiers du candidat octet pour
octet. La wheel a été installée dans un venv neuf hors checkout avec Python
3.13.1, NumPy 2.5.5 et SciPy 1.18.1. `pip check` réussit. Les chemins testés
couvrent l’import public, la construction Python, l’écriture et la relecture
de fichier JSON, le refus d’une composante booléenne et le dispatch jusqu’à
l’assemblage. Les autres versions de Python et plateformes restent à vérifier.

## Tests ciblés

Chaque fonction a été exécutée séparément avec
`python -m pytest -q chemin::fonction` sur Python 3.13.1 (NumPy 2.2.6,
SciPy 1.15.2). Les 82 cas ont réussi.

| Sélection | Cas |
|---|---:|
| `test_quad8_nodal_traction.py`, dix faces, oracle rationnel, ordre, charges constantes, refus, dispatch et contraintes sur champ imposé | 22 |
| `test_element_descriptor_preflight.py`, registres et contrôles de compatibilité | 7 |
| `test_distributed_loads.py`, parsing, intégration et assemblage des chargements existants | 48 |
| `test_hex20_element.py`, résultantes HEX20 et champ affine aux points de Gauss | 2 |
| `test_hex8_eas_experimental_integration.py`, contrôle du périmètre EAS | 1 |
| `test_gmsh_importer.py`, pression TET4 et traction de bord MITC4 | 2 |

Les quatre tests de `test_distributed_loads.py` qui appellent un solveur
ont été exclus. La mission couvre les tests hors résolution et la wheel
installée sur Windows. Les nombres ci-dessus décrivent la revue initiale.

## Confirmation du candidat et limite publique

Une tentative ultérieure sur `5acc4aba23dfcb1d94e4a9c81ed1ece62f9707a7`
a capturé les dix faces, F, K, les appuis et la solution du même appel.
Le solveur interne a retourné `PASS` avec convergence; les six contrôles
figés de faces, assemblage, K·u, appuis, solveur et identité des 54 points
de Gauss sont satisfaits. Les comparaisons du déplacement, des contraintes et
de l'énergie restent diagnostiques selon le contrat de cette tentative.

La route publique a rejeté le résultat avec `QualificationGateError` : les
bilans globaux de force et de moment valent respectivement `3.3131563343e-8`
et `3.3668405970e-8`, pour des dénominateurs de 1 N et 1 N·m. La limite
supérieure de `WARNING` est `1e-8`. L'archive de capture est complète et
valide; le processus et son ledger restent `PYTEST_FAILED`. La capture ne
transforme pas ce rejet en acceptation publique. Un test synthétique vérifie
la propagation de l'exception et du résultat joint sans lancer de FEM.

La comparaison des sommes en précision exacte sur les valeurs binaires
stockées révèle une sensibilité aux annulations, sans borner les erreurs
de chargement, d'assemblage ou de solution. Elle ne justifie pas une nouvelle
règle ou un changement de seuil. Le verdict historique R4 reste `FAIL`.
L'intégration de cette fonctionnalité conserve donc la limite connue : un
cas similaire peut être rejeté par la qualification publique malgré un
solveur interne convergé. Le manifeste de capture de cette confirmation a
pour SHA-256 `76c0f9c56ca68db9f6a934a6394698372bf62904219c8e8f5ccd7a185a756dd3`.

## Vérification finale hors résolution

Sur la branche de finalisation, 23 cas ciblés QUAD8, dont le test de rejet
public, et 20 cas de régression de chargement, compatibilité et éléments ont
réussi. Chaque fonction a été exécutée séparément. La wheel a été construite
sur Windows avec Python 3.13 puis installée dans un environnement isolé;
`pip check` a réussi. Le lecteur JSON et le constructeur Python ont chacun
reproduit les dix faces et leur assemblage face à l'oracle, et le dispatch
public a atteint l'assembleur produit avec un solveur substitué, sans FEM.
Le SHA-256 de cette wheel est
`ec3e4205d7031d9cd769539062e6a8cfd7a29065bf5d51a622812e22c2887c6e`.
Ces essais d'installation ne couvrent que cet environnement Windows.
