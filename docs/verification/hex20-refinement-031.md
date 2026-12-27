# Clôture ciblée du raffinement HEX20

Ce dossier complète [les corrections externes 0.3.1](external-audit-031.md).
Il couvre le défaut reproduit sur `f2023d8514267c333a7600e0c114b77578d27d7d`
et les contrôles de développement associés. Il ne modifie aucun statut de
qualification. La revue indépendante de cette modification reste requise.

## Cause et périmètre

Pour les équations libres représentées par la matrice CSR `K`, le résidu
algébrique est `r = K u - f`. Le contrôle utilise
`||r||₂ / max(||f||₂, ||K u||₂)`. Les réactions sont évaluées sur les
équations prescrites et les bilans de force et de moment sont examinés
séparément.

Le raffinement HEX20 évalue le travail virtuel aux points de Gauss à 40
chiffres décimaux à partir des coefficients représentés. L’action ainsi
évaluée et celle du CSR peuvent différer par les arrondis d’assemblage.
L’incrément résout `K δu = -r_Gauss` sur les DDL libres. Pour certains
seconds membres très petits, la résolution directe ordinaire rejetait son
propre résidu relatif avant la recherche de pas.

La correction demande le raffinement direct exact déjà disponible pour
cette seule résolution auxiliaire. Ce mécanisme effectue au plus deux
itérations et garde le contrôle de résidu du solveur. Un pas n’est retenu
que si le contrôle CSR final est satisfait et si le résidu de quadrature
diminue. La recherche essaie au plus cinq facteurs de 1 à 1/16. Le seuil
contractuel `1e-8` des témoins reste inchangé. Un échec du solveur auxiliaire
ou une valeur non finie reste un refus. Le raffinement ne garantit pas
l’erreur avant sur un système mal conditionné.

Le chemin est limité aux problèmes statiques HEX20 isotropes admissibles
par `supports_refinement` avec solveur direct SciPy. Les autres chemins
conservent leurs conditions d’accès. Les bornes de disponibilité de
l’évaluation exacte restent celles du solveur existant.

## Témoins et limites

Les tests `tests/integration/test_hex20_refinement_cantilever_closeout.py` couvrent
une console équivalente de 6 × 0,2 × 0,1, avec `E=10⁷` et `ν=0,3`,
maillages de 1, 2, 4 et 6 éléments, dans les deux directions. Les charges
de face sont distribuées avec les poids cohérents de la face quadratique.
Le jeu de données natif MacNeal n’est pas disponible. Chaque cas contrôle
le résidu CSR représenté par un calcul indépendant en fractions, les bilans
de force et de moment et une comparaison de flèche à la référence de poutre
de Timoshenko. Les écarts de discrétisation des maillages grossiers restent
visibles.

Les tests `tests/unit/test_hex20_refinement_closeout.py` vérifient les
refus de dépassement réel, l’indétermination numérique, l’absence
d’amélioration, la contradiction entre contrôles et les valeurs non
finies. Les tests historiques ciblés de raffinement et de périmètre restent
applicables. Les reçus d’exécution et la comparaison avant/après sont
conservés dans le dossier de passation de cette intervention.

## Transfert des preuves

Le changement de noyau se limite à l’appel auxiliaire dans
`hex20_refinement.refine`. Les sources BEAM2, matériau, validation modale,
HEX8, EAS6, MITC4 et rotor restent identiques à la candidate précédente.
Leurs preuves ciblées antérieures restent attachées à leur identité
d’origine. La qualification HEX20 historique et les résultats des autres
routes ne sont pas promus par cette intervention. Toute nouvelle
qualification exige son admission propre.
