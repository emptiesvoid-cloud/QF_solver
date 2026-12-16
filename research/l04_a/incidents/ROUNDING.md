# Reproduction secondaire et précision des seuils

Le processus review au commit 234e083710 s’est terminé avec le code 1. Le classement des 91 tests et celui des contraintes à chaque niveau concordent. Les nombres bruts divergent de deux entrées au pas 437 et de deux au pas 453. L’assertion exigeait aussi l’égalité de ces décomptes. Elle reste en place et le résultat passed reste faux. Les fichiers de ce processus sont conservés sans écrasement.

Après observation, le diagnostic complémentaire compare les **masques entiers** des deux calculs aux six niveaux. Tous les désaccords, y compris d’éventuelles compensations à total égal, seront évalués à 70 chiffres à partir des entrées binaires exactes. Le calcul prolonge les coordonnées barycentriques telles qu’enregistrées, avec les gradients des quatre coordonnées. Il conserve les termes bas QF. Pas de nouvelle trajectoire, de changement de tolérance ou de remplacement du décompte historique.

La condition administrative de conditionnement du banc L04-A supposait à tort que seules les comparaisons réussies seraient livrées. Elle exige désormais la conservation de ce résultat négatif, du reçu d’échec et du relevé de sensibilité. La version d’origine est archivée ici. Les limites Windows, les contrôles du dépôt, les critères et les codes de retour restent inchangés.
