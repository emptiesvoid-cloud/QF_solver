# L04-B · Vérification affine d’un cube TET10 en traction

**Verdict proposé pour le témoin affine** · `PASS_NATIVE_NONLINEAR_AFFINE_BENCHMARK`. Les quatre états ont convergé dans une seule invocation publique et satisfont les seuils prospectifs. **La récupération native reste `PARTIAL`**. Les valeurs tensorielles terminales concordent, tandis que les positions exportées des 24 points de Gauss échouent au contrôle de localisation.

## Résultats

| Facteur de charge | UX de la face (mm) | Réaction axiale (N) | Énergie interne relue (J) | Itérations Newton |
|---:|---:|---:|---:|---:|
| 0,25 | 0,775053600 | −164 658,375 | 63,564156 | 3 |
| 0,50 | 1,532754889 | −329 316,750 | 250,475938 | 3 |
| 0,75 | 2,274101412 | −493 975,125 | 555,430244 | 3 |
| 1,00 | 3,000000000 | −658 633,500 | 973,562625 | 3 |

![Courbe analytique continue et quatre états natifs](figures/load-displacement.png)

Le déplacement de tous les nœuds retrouve la solution affine, avec une erreur maximale normalisée de 3,12 × 10⁻¹⁴. Les maxima pour la cinématique, les déformations et les contraintes restent sous 2,87 × 10⁻¹⁴. La déformation axiale terminale vaut 0,03045, la contrainte PK2 63,945 MPa et les contraintes de Piola et de Cauchy 65,86335 MPa. Les erreurs maximales normalisées sur les efforts internes, les réactions et l'énergie sont respectivement de 9,28 × 10⁻¹⁵, 2,80 × 10⁻¹⁴ et 5,56 × 10⁻¹⁴. Les fermetures de force et de moment sont inférieures à 2,80 × 10⁻¹⁴ et 1,41 × 10⁻¹⁴. Les seuils étaient 10⁻⁶ pour les grandeurs physiques et 10⁻⁸ pour les bilans.

![Résidus de Newton des quatre incréments natifs](figures/convergence.png)

Le contrôleur a accepté exactement 0,25, 0,50, 0,75 et 1. Il a enregistré zéro rejet et zéro subdivision. L'énergie continue terminale vaut 973,562625 J et le trapèze des quatre intervalles vaut 974,463099 J, soit un biais d'intégration de +0,900474 J. Le trapèze sur les déplacements natifs retrouve le trapèze analytique. Les travaux cumulés interne et externe natifs retrouvent également ce trapèze.

## Sorties natives et réserve

Le résultat public livre F, J, Green–Lagrange, PK2 et Cauchy aux 24 entrées terminales. Leurs valeurs concordent avec les calculs indépendants. Les efforts internes et les réactions de l'audit terminal concordent avec la relecture des opérateurs. L'export donne le centroïde de l'élément à chaque entrée de Gauss, avec un écart maximal de position en norme composante de 33,54 mm. La source `post/stress.py` transmet la moyenne des coordonnées au constructeur de ces entrées. Le verdict de localisation est `FAIL`. Sur ce champ affine, les valeurs sont constantes dans chaque cellule et la localisation erronée ne change pas le verdict de précision des composantes.

Aux trois étapes intermédiaires, les champs de l'export public sont `NOT_VERIFIED_NATIVE_POST`. Les déplacements y proviennent des checkpoints. Les champs et efforts comparés proviennent d'une lecture des opérateurs à ces déplacements, puis d'une reconstruction indépendante. PK1 et l'énergie stockée sont absents de l'export public en tant que tels. Les bilans natifs utilisent les quantités d'audit définies dans les [méthodes](METHODS.md).

## Route, supervision et portée

Le chargeur JSON et la garde de `geometric_nonlinear_static` refusent quatre incréments. L'Owner a autorisé `nonlinear_static` avec cinématique `total_lagrangian`, Newton complet, StVK et Hammer4 par défaut. La traction nominale uniforme est représentée exactement en travail virtuel par les cinq forces nodales mortes de la face chargée. Les 6 TET10, 27 nœuds, 81 DDL, 54 DDL libres et les faces TRI6 ont été vérifiés avant l'appel.

La wheel 0.3.0 issue de `5300c848c3` a été exécutée dans un environnement isolé. Le Job Object a mesuré 3,612 s et 174 993 408 octets de commit de pointe. L'exécution a utilisé un fil BLAS par bibliothèque. Le compteur de sondage de l'adaptateur a indiqué trois processus au pic alors que le paramètre du Job Object était deux. Le reçu brut conserve cet écart et indique zéro processus actif en fin de supervision. Les huit conversions denses natives observées correspondent à l'autorisation Owner, soit deux de 54 × 54 au diagnostic de rang et trois de chaque dimension 81 × 81 et 54 × 54 dans l'audit final.

L04-A a reproduit les 91 contrôles historiques et les 580 608 composantes à déplacement fixé. Le FAIL de 580 271 composantes entre trajectoires reste acquis. L'objectivité constitutive et la cohérence locale énergie–effort–tangente restent vérifiées. La quadrature non affine reste `PARTIAL` dans L04-A, avec des écarts maximaux de tangente de 1,251 % pour Hammer4 et 0,354 % pour FPG5. Le bloc L04-B affine ne détermine ni la convergence spatiale ni la précision entre trajectoires ou sur des champs non affines. Le transfert C48 et la qualification générale restent `NOT_DEMONSTRATED`. [L04-A, PR #213](https://github.com/emptiesvoid-cloud/QF_solver/pull/213)

La clôture bornée proposée pour 0.3.0 couvre la réponse mécanique et la continuation de ce bloc. Le plus petit diagnostic pour la réserve de récupération est une comparaison hors résolution des abscisses Hammer4 transformées et des coordonnées sérialisées, directement au niveau du post-traitement. Sa poursuite relève d'une décision Owner.

Les pièces et les commandes de rejeu figurent dans [EVIDENCE.md](EVIDENCE.md).
