# VNV-CONTACT-CODEASTER-G09-LOT3-MESH6-011

Statut automatise : **PASS_WITH_EXTERNAL_WARNING**.

Dix niveaux de charge identiques sont compares entre QF_solver et Code_Aster 18.1.0. Les courbes couvrent l'ouverture, la fermeture progressive et l'etat final actif.

| Modele | Ecart courbe U | Ecart courbe gap | Gap final max |
| --- | ---: | ---: | ---: |
| dual_stop_corner | 4.16334e-14 % | 5.20417e-14 % | 0.000e+00 m |
| faceted_ramp_patch | 2.09476e-14 % | 2.50167e-14 % | 5.551e-17 m |
| deformable_tet4_two_slaves | 5.25653 % | 57.0042 % | 4.580e-16 m |

Les courbes d’origine ne sont pas distribuées avec ce rapport. Le tableau
précédent conserve les écarts entre QF Solver et Code_Aster pour ce
maillage, y compris le cas déformable à deux nœuds esclaves. Les valeurs
récapitulatives ne permettent pas de restituer les courbes point par point.

Cette campagne ne qualifie ni frottement, ni impact, ni grand glissement, ni contact surface-surface general.

Sur le bloc TET4 raffine, Code_Aster ferme un esclave plus tot au premier palier. Pour le cas déformable à deux esclaves de ce maillage, l’écart de courbe U de 5,25653 % dépasse 5 %. La valeur inférieure à 5 % concerne le [maillage 8](../g09_lot3_mesh8/report.md). Le statut historique `PASS_WITH_EXTERNAL_WARNING` est conservé. QF_solver et CalculiX coincident avant contact, puis QF_solver et Code_Aster coincident sur la branche fermee.
