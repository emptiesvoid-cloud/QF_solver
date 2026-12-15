# L04-B · Proposition soumise à une décision Owner distincte

**Question unique.** L’assemblage, le pilotage et la récupération du produit courant retrouvent-ils une solution affine finie sous charge morte lorsque l’erreur quartique observée sur le champ non affine est écartée ?

Un seul petit bloc droit, par exemple un cube découpé en six TET10 compatibles, utiliserait le matériau de C48, Y = 2,1 GPa et ν = 0. Bloquer les translations normales sur les trois faces de coordonnées nulles. Charger la face initiale X = a par une traction uniforme de Piola dirigée selon X. Les faces restantes sont libres. Les contraintes de symétrie éliminent les modes rigides et permettent l’extension homogène. Ne pas imposer la flèche inconnue.

La solution de référence est F = diag(λ,1,1) sur la branche λ ≥ 1. Pour une traction nominale T prescrite, l’équation scalaire est T = Y λ(λ² − 1)/2. Une bissection indépendante en arithmétique étendue suffit à chaque niveau. La translation finale vaut a(λ − 1), la réaction axiale totale −Ta² et l’énergie a³Y(λ² − 1)²/8. Vérifier les charges nodales cohérentes TRI6 et les réactions locales, les efforts, les moments courants, les mesures GL, PK2 et Cauchy, et la politique publique. Le travail continu s’obtient par l’intégrale de T dλ. Distinguer sa valeur de la somme trapézoïdale sur quatre intervalles.

Proposer une seule invocation publique non linéaire, avec quatre incréments fixés jusqu’à la traction correspondant à λ = 1,03 et la règle par défaut. Plafond proposé de 300 secondes, 2 Gio de commit, un fil BLAS, aucune relance. Avant tout appel, vérifier l’admissibilité de la route et les diagnostics natifs, figer le modèle, la wheel, les échelles et les seuils. Tout refus reste un résultat.

Ce témoin traiterait exclusivement le passage du noyau à l’assemblage et à la continuation. Sa réussite ne transférerait aucune qualification C48. Aucun calcul L04-B n’a été engagé.
