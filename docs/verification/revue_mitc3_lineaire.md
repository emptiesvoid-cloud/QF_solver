---
doc_id: DOC-REV-MITC3-001
revision: 1.0
status: controlled
applicable_version: ">=0.3.0"
reviewer: ""
approver: ""
---

# Owner review MITC3+ statique lineaire

## Etat soumis

Le MITC3+ est implemente et utilisable par JSON, API, CLI et import Gmsh. La
campagne raffinee conclut `PASS`. Quentin Farinazzo a ferme la revue le
1er aout 2026. Le registre autoritatif est
`qualification/reviews/mitc3_linear_static_2026-08-01.json`.

## Resultats a examiner

| Preuve | Resultat | Interpretation proposee |
| --- | ---: | --- |
| patch affine | PASS | erreur membrane 2,23e-16 |
| cisaillement transverse constant | PASS | erreur d'interpolation 1,81e-16 |
| interface MITC3/MITC4 | PASS | compatibilite de bord |
| distorsion 0 a 30 % | PASS rapide | ecart de reponse borne |
| plaque mince | PASS | ratio fin 0,97951 sur 2 048 triangles |
| Cook | PASS | erreur finale 0,6435 % |
| Scordelis-Lo | PASS | 3,5392 % a 2 048 puis 0,4044 % a 20 000 triangles |
| cylindre pince | PASS | 10,2320 % a 4 096 puis 2,0899 % a 19 600 triangles |
| Code_Aster DKT membrane | 5,96e-8 | excellent accord |
| Code_Aster DKT flexion | 0,007116 % | excellent accord sur formulation differente |
| patch flexion explicite | PASS | `kappa_x`, `kappa_y`, `kappa_xy` a 2e-13 |
| hemisphere pince / reference | 0,5912 % | coque doublement courbe, six maillages |
| hemisphere pince / Code_Aster | 0,0927 % | sonde fine; champ complet 0,1536 % |
| CalculiX S3 membrane | 0,0086 % | accord |
| CalculiX S3 flexion | 113,086 % | temoin negatif, pas oracle |

## Figures

Synthèses publiques des éléments de la revue :

- La revue statique MITC3+ couvre les patches, les cas structuraux raffinés et les comparaisons externes décrits ci-dessous. Elle conserve les limites de l’usage statique étudié.
- Scordelis–Lo sur 20 000 triangles présente une erreur de 0,4044 % contre la référence du cas. Cette mesure complète la valeur de 3,5392 % sur 2 048 triangles.
- Le cylindre pincé atteint 2,0899 % d’erreur sur 19 600 triangles, contre 10,2320 % sur 4 096 triangles. Le raffinement est important pour cet observable.
- Pour l’hémisphère pincé, le quart fin atteint 0,5912 % d’écart à la référence et 0,1536 % sur le champ complet face à Code_Aster. Les contraintes au point de charge restent informatives.

![Membrane Code_Aster](../assets/reviews/mitc3_code_aster_membrane.png)

Le patch de membrane sur 512 triangles donne un écart relatif UX de 5,9607e−8 avec Code_Aster DKT. Cette comparaison porte sur la réponse membranaire.

![Flexion Code_Aster](../assets/reviews/mitc3_code_aster_bending.png)

Le patch de flexion sur 512 triangles donne 0,007116 % d’écart UZ avec Code_Aster DKT. Les formulations de coque restent distinctes.

![Flexion CalculiX S3](../assets/reviews/mitc3_calculix_bending.png)

CalculiX S3 donne un accord de 0,0086 % en membrane et un écart de 113,086 % en flexion. Le témoin de flexion reste un WARNING et ne sert pas de référence positive.

![Convergence raffinee](../assets/reviews/mitc3_refined_convergence.png)

![Scordelis-Lo 20 000 triangles](../assets/reviews/mitc3_scordelis_h20k.png)

![Cylindre pince 19 600 triangles](../assets/reviews/mitc3_pinched_h20k.png)

![Hemisphere : geometrie et chargements](../assets/reviews/mitc3_hemisphere_geometry.png)

![Hemisphere : convergence](../assets/reviews/mitc3_hemisphere_convergence.png)

![Hemisphere : deformees comparees](../assets/reviews/mitc3_hemisphere_qf_aster.png)

Les déformées de l’hémisphère pincé sont comparées sur le quart symétrique. Sur 2 048 triangles, le champ nodal complet diffère de 0,1536 % de Code_Aster DKT.

![Hemisphere : resultat Code_Aster](../assets/reviews/mitc3_hemisphere_code_aster.png)

Le champ Code_Aster DKT sert de comparaison sur le quart d’hémisphère. L’écart au point suivi est de 0,0927 % sur le maillage fin. Les contraintes au point de charge restent informatives.

## Reponses de l'Owner

1. Q1 : **OUI**. La condition demandee, ajouter l'hemisphere pince a quatre
   quadrants avec convergence, est satisfaite.
2. Q2 : **OUI**.
3. Q3 : **OUI** pour la correlation Code_Aster.
4. Q4 : **OUI**. La condition de verification sur l'hemisphere pince est
   satisfaite; CalculiX S3 reste uniquement un temoin negatif.
5. Q5 : **OUI**. Les affichages Code_Aster demandes sont inclus ci-dessus et
   dans le PDF.
6. Q6 : **OUI**, usage engineering borne accepte.

## Decision

**ACCEPTED_FOR_BOUNDED_ENGINEERING_USE**, le 1er aout 2026 par Quentin
Farinazzo, en Owner review non independante et sans revendication de
certification externe. Cette decision couvre uniquement la statique lineaire
MITC3+ dans le domaine documente; modal, Newmark et harmonique conservent des
scopes distincts en developpement.

> Certaines pièces détaillées de cette série ne sont pas redistribuées avec la documentation. Le résumé ne permet pas de reproduire la figure, le dossier ou le calcul. Une reproduction nécessite les entrées, paramètres et preuves obtenus séparément avec les droits appropriés.
