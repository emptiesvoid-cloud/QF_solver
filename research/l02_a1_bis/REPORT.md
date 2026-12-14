# L02-A1 bis — capture des refus HEX8

Le défaut des candidats B0 et D0 dépasse le seuil natif même quand le résidu est
calculé exactement sur les nombres stockés. L'arrondi dans l'évaluation de
`A @ x - b` est également important. L'option publique de raffinement direct
à trois corrections n'a fait accepter aucun des deux cas et a aggravé leur
résidu précis final.

| Cas | Appels API | Corrections effectuées | Ratio natif | Ratio dyadique | Erreur d'évaluation relative¹ | Garde final |
|---|---:|---:|---:|---:|---:|---|
| B0, 16×2×2 | 1 | 0 | 5,126351e−6 | 3,296213e−6 | 4,178736e−6 | `REJECT_RAW` |
| D0, 4×2×2 | 1 | 0 | 6,177460e−7 | 2,957340e−7 | 5,133429e−7 | `REJECT_RAW` |
| B3, 16×2×2 | 1 | 3 | 5,101359e−6 | 4,722890e−6 | 3,930758e−6 | `REJECT_RAW` |
| D3, 4×2×2 | 1 | 3 | 6,285059e−7 | 3,784823e−7 | 3,961833e−7 | `REJECT_RAW` |

¹ Norme de la différence vectorielle entre résidu natif et résidu exact divisée
par la référence précise. Les normes des deux contributions ne s'additionnent
pas en général.

Le garde divise ‖Ax−b‖₂ par max(‖b‖₂, ‖Ax‖₂) et refuse immédiatement au-dessus
de 10⁻⁷. Les quatre refus sont intervenus avant la borne d'arrondi.
Les quatre bilans J7 conservent leur critère à 10⁻¹⁰. Aucun état de ces essais
n'a été retourné par l'API. Les candidats et leurs historiques sont uniquement
diagnostiques. Les états historiques A et C restent les seuls résultats
mécaniques retournés par l'API dans ce banc. Aucun rapprochement mécanique
B3/A ou D3/C n'est disponible.

## Systèmes et mesure

L'archive historique contenait seulement les identités et réservations dans
les dossiers primaires B/D. Les traces tronquaient les opérandes. Les nouvelles
captures utilisent la wheel produit du commit
`7414c468825078ca72c53fbd93d98589c7af1df2`, vérifiée au SHA-256
`c9d77d5826e0b99c4572634b68bde8b6eb8f52e98f5cde736fd55175c7650b94`.
Les modèles B0/D0 ont exactement les octets historiques. B3/D3 ajoutent seulement
`analysis.parameters.experimental_direct_refinement_steps = 3`. Le solveur
effectif est SciPy direct. L'exception de B/D est reproduite avec son ratio
natif et ses diagnostics complets, y compris les compteurs ajoutés par le
parcours direct.

B0/B3 ont un système de 432 DDL libres et 20 260 entrées stockées.
D0/D3 ont 108 DDL libres et 4 406 entrées. Chaque cas comporte 27 DDL fixes.
Les correspondances nœud–DDL, les appuis, les charges et l'ordre des DDL libres
concordent avec le JSON et les objets de réduction. Les seconds membres
coïncident avec les forces libres du modèle. La matrice réduite coïncide en
valeurs avec le bloc libre symétrisé de la matrice assemblée capturée.
L'asymétrie relative observée sur la matrice complète est de l'ordre de 10⁻¹⁷
en norme infinie. Ces contrôles écartent des écarts de routage, d'appui, de
second membre et de réduction sur ce banc. Ils utilisent l'opérateur produit
déjà assemblé. Une erreur commune à l'assemblage ou à la formulation reste
possible.

Sur les binaires archivés, SciPy CSR reproduit les ratios du garde. Le calcul
dyadique accumule chaque produit et différence avec des fractions exactes,
puis calcule exactement le carré du ratio avant sa conversion pour affichage.
Un second calcul en décimal à 100 chiffres reproduit ces ratios. Les deux
lectures ont lieu dans le même diagnostic, sans importer le solveur produit.
Le `longdouble` de cet environnement Windows a les mêmes 52 bits de mantisse
explicites que `float64`. Les fichiers contiennent les résidus natifs, les
résidus dyadiques arrondis par composante et la différence arrondie. La chaîne
de fraction du carré du ratio conserve la valeur exacte utilisée dans la
comparaison au seuil.

Pour B0 et D0, ‖b‖₂ = 1/3 N environ, alors que ‖|A||x|‖₂ vaut
respectivement 1,77×10¹⁰ N et 2,06×10⁹ N. Cette échelle rend le calcul
du résidu sensible à l'annulation. Les estimations des erreurs arrière fondées sur le résidu exact en
norme infinie valent 7,35×10⁻¹⁷ et 3,62×10⁻¹⁷. Les rapports entre valeurs
singulières extrêmes donnent des estimations de κ₂ de 1,46×10¹¹ et
1,64×10¹⁰. Une mise à l'échelle diagonale symétrique, évaluée hors solveur
sur les mêmes matrices, les ramène à 1,03×10¹¹ et 7,07×10⁹. Le fort
conditionnement et une faible erreur arrière ne bornent pas ici l'erreur de
déplacement à un niveau utile. Ces chiffres décrivent les systèmes stockés et
n'isolent ni la part imputable à la factorisation ni celle imputable à la
discrétisation.

## Exécution et preuves

Le prévol a collecté individuellement les quatre nodeids et exécuté quatre
tests synthétiques. Le test du banc vérifie l'acceptation, le refus, la
propagation des diagnostics, le contenu binaire et le SHA-256 des opérandes.
Les trois tests Windows vérifient le délai avec extinction d'un descendant,
la limite mémoire et la limite de processus. Les quatre réservations
distinctes ont exécuté un appel public chacune, séquentiellement, sous un
Job Object de 4 Gio et 256 processus, avec un fil BLAS et 600 s par appel.
Les fenêtres de diagnostic utilisent les mêmes limites. La dernière mesure
de la série locale donne 71,4 s, sous le budget de 3 600 s.

| Cas | Temps Job | Pic commit Job | Pic RSS échantillonné | Pic processus échantillonné | Processus restants |
|---|---:|---:|---:|---:|---:|
| B0 | 3,383 s | 181,781 Mio | 139,945 Mio | 3 | 0 |
| D0 | 3,125 s | 173,895 Mio | 140,902 Mio | 3 | 0 |
| B3 | 3,226 s | 182,273 Mio | 140,938 Mio | 3 | 0 |
| D3 | 3,121 s | 173,137 Mio | 138,789 Mio | 3 | 0 |

Les ratios natifs aux étapes 0→3 valent, pour B3, 5,126→5,934→7,290→5,101
fois 10⁻⁶ et, pour D3, 6,177→6,364→5,290→6,285 fois 10⁻⁷. Le lot totalise
quatre appels FEM, six corrections internes et quatre traitements algébriques
hors ligne. Chaque traitement compte une évaluation CSR native, une
évaluation dyadique et une évaluation décimale, sans nouvelle résolution.

Une contre-vérification par un agent dans un contexte séparé a reproduit les
ratios natifs à l'arrondi près et les ratios dyadiques sur les 4 captures.
Pour les paires B0/B3 et D0/D3, les tableaux CSR et b sont identiques bit à
bit. Le premier candidat de chaque raffinement est aussi identique à son
candidat de référence sans raffinement.

[L'archive publiée](evidence/L02-A1-bis-captures.zip) contient les entrées,
les captures binaires originales, les historiques et les diagnostics.
Son [SHA-256](evidence/L02-A1-bis-captures.zip.sha256) est
`ef8eea0b4bb4f326bd8a519563c7de4032db1be2d2073d20db199792553f836f`.
L'archive complète locale, `L02-A1-bis-evidence.zip`, conserve aussi les logs,
les chemins d'exécution et les sources gelées. Son SHA-256 est
`8b09a0b2a9ead10781a605b0a1a7e69533884c4f7b52ff8c84547c502a717f7b`.
Les 38 pièces publiées et 87 pièces locales ont été relues et vérifiées
avec `SHA256SUMS.json` dans chaque archive. La version publiée a en plus
un skip pour les quatre nodeids hors superviseur. Ce skip a été vérifié sur
B0, sans appel au produit.

Pour rejouer hors ligne une capture publiée, utiliser un Python avec
NumPy et SciPy et exécuter `research/l02_a1_bis/diagnose.py` depuis le
dépôt. Passer le dossier extrait `B0/primary` (ou le cas choisi) puis un
dossier de sortie distinct déjà créé.

La relance L01 de la tête historique `7160e7e` s'est achevée avec succès
à la [tentative 2](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49328726383/attempts/2).
Les [contrôles de la PR](https://github.com/emptiesvoid-cloud/QF_solver/pull/185/checks)
donnent l'état de la tête publiée. Les réserves de L01 et les échecs initiaux
restent applicables. Portée du travail : diagnostic de développement.

## Suite

Une proposition numérique distincte pourrait comparer, hors FEM sur ces
matrices, des corrections calculées à partir d'un résidu évalué avec plus de
précision, une mise à l'échelle et une représentation de la solution dont la
précision est vérifiable. Une éventuelle voie d'acceptation statique doit
ensuite être spécifiée et testée séparément, avec le seuil 10⁻⁷ inchangé et
les contrôles J7 indépendants. Le chemin actuel d'acceptation exacte du
garde est réservé à `direct_frequency`.

Pour L02-A2, préparer des maillages communs, des précisions et algorithmes
comparables, une étude de convergence et un contrôle cinématique à charge
réduite.
