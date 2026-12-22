> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# L02-A2 — comparaison expérimentale HEX8, SRI et L1

Les trois formulations ont été étudiées sur les mêmes données nominales et avec le même schéma numérique. Les douze cas ont terminé. Les bilans J7 et les bilans normalisés par les échelles physiques passent à 10⁻¹⁰ dans les douze cas. Ces résultats proviennent d'un banc de recherche et ne sont pas des états acceptés par les API natives.

![Comparaison des flèches et erreurs](comparaison.png)

| Maillage | Formulation | Flèche pondérée (mm) | Erreur maximale sur la référence | Mises à jour | Plus grand bilan physique | Rotation max (rad) | max‖½FᵀF‖ / max‖ε‖¹ |
|---|---|---:|---:|---:|---:|---:|---:|
| M0 | complet | −0,000238867 | 99,9952 % | 2 | 6,71e−16 | 1,67e−8 | 6,03e−8 |
| M0 | SRI | −0,000239195 | 99,9952 % | 2 | 9,98e−17 | 1,67e−8 | 6,04e−8 |
| M0 | L1 | −10,549431 | 115,759 % | 4 | 6,95e−14 | 7,70e−4 | 3,26e−3 |
| M1 | complet | −0,000954402 | 99,9807 % | 2 | 1,00e−13 | 7,04e−8 | 5,06e−7 |
| M1 | SRI | −0,000956563 | 99,9806 % | 2 | 9,44e−14 | 7,05e−8 | 5,07e−7 |
| M1 | L1 | −4,176109 | 15,4329 % | 4 | 3,33e−16 | 3,28e−4 | 2,80e−3 |
| M2 | complet | −0,003809502 | 99,9229 % | 3 | 1,86e−17 | 2,85e−7 | 4,05e−6 |
| M2 | SRI | −0,003822856 | 99,9226 % | 3 | 1,49e−17 | 2,86e−7 | 4,05e−6 |
| M2 | L1 | −4,445836 | 9,9708 % | 5 | 1,85e−14 | 3,47e−4 | 5,09e−3 |
| H | complet | −0,014875803 | 99,6988 % | 3 | 1,50e−17 | 1,12e−6 | 3,17e−5 |
| H | SRI | −0,015250832 | 99,6912 % | 3 | 1,52e−17 | 1,14e−6 | 3,21e−5 |
| H | L1 | −4,933364 | 0,8979 % | 4 | 3,45e−13 | 3,80e−4 | 1,07e−2 |

¹ F désigne ici le gradient du déplacement, et ε sa partie symétrique. Le ratio compare deux maxima éventuellement situés en des points différents. Les grandeurs sont échantillonnées aux points de Gauss, elles ne sont pas une borne globale ni une preuve de validité non linéaire.

M0, M1 et M2 forment la série 3D. La flèche L1 change de signe dans son écart à la référence entre M0 et M1 puis se rapproche à M2. Trois niveaux ne démontrent ni régime asymptotique ni convergence des contraintes. H raffine surtout la longueur et doit être lu séparément. La bonne flèche H confirme le témoin initial à charge réduite, mais les contre-exemples L1 et la sensibilité au maillage interdisent une supériorité générale. Les formulations complètes et SRI produisent ici des flèches proches, très petites devant la référence, et l'amélioration de M0 à M2 ne suffit pas à démontrer leur convergence vers elle.

## Données et méthode

La géométrie nominale, E = 10⁶ Pa, ν = 99/200, l'encastrement et la traction de résultante −10⁻⁵ N sont communs. Les fonctions chapeau sont intégrées exactement contre |y−1/2||w−1/2| et les mêmes poids servent au chargement et à la lecture. Les poids par axe valent [1/2,1/2] pour une subdivision, [1/3,1/3,1/3] pour deux et [5/24,1/4,1/12,1/4,5/24] pour quatre. La traction résultante a un moment nominal (−0,5×10⁻⁵, 20×10⁻⁵, 0) N·m.

Les coordonnées, le matériau, l'assemblage et le résidu utilisent Decimal à 80 chiffres. Chaque système utilise une seule factorisation LU dense SciPy binary64 et des corrections à résidu précis, accumulées en Decimal. Le premier calcul depuis zéro compte dans les huit mises à jour maximum. Le seuil interne de résidu du banc, enregistré avant la campagne, vaut 10⁻¹² relativement à ‖f‖₂. Il s'ajoute aux bilans et ne modifie aucun seuil produit. Les déplacements Decimal complets et leurs deux mots binary64 sont sauvegardés. La valeur de ν est rationnelle exacte dans ce banc, tandis que les témoins A1 utilisaient le binary64 de 0,495. L'intervalle de référence [4,88946295, 4,93821700] mm correspond à la traction continue et à sa lecture pondérée. Les comparaisons utilisent ses bornes rationnelles d'origine multipliées par 10⁻⁵. Le transfert à la géométrie et au matériau nominaux de ce banc est cohérent avec ces définitions, sans nouvelle borne rigoureuse sur l'erreur de représentation du calcul.

Le noyau L1 est le noyau expérimental existant appliqué à des paires disjointes généralisées. Le SRI utilise la partie déviatorique intégrée à huit points et une divergence moyenne par brique. Le complet utilise la loi complète aux huit points. Les trois utilisent les mêmes quadratures géométriques et le même ordre de DDL. Les routes et gardes natifs n'ont pas été appelés ni modifiés.

Avant les douze résolutions, une paire de chaque maillage et de chaque formulation a été contrôlée pour les Jacobiennes aux points de Gauss, les six modes rigides, la symétrie et un champ affine. Le rang SVD binary64 observé est 30 sur 36 pour ces douze paires ; ce rang est un diagnostic numérique et non un certificat de stabilité globale. La condensation L1 vérifie sa propre identité de travail virtuel. Les deux contre-exemples historiques L1 ont été reproduits. Pour les autres éléments, les Jacobiennes positives ont été contrôlées lors de leur construction, donc après le prévol et avant chaque résolution, plutôt que toutes évaluées avant la première résolution. Le déterminant analytique de la carte nominale structurée vaut Δx Δy Δw / 200 par élément de référence et reste positif sur les quatre maillages. Cette portée du prévol est une limite de procédure.

## Bilans, champs et coût

Pour chaque cas, les quatre numérateurs sont |uᵀKu−uᵀf|/2, ‖(Ku−f)_libre‖₂, ‖Σ(R+f)‖₂ et ‖Σx×(R+f)‖₂. Les dénominateurs physiques sont respectivement |uᵀf|/2, ‖f‖₂, ‖f‖₂ et 20‖f‖₂ ; les dénominateurs J7 historiques appliquent en plus un plancher de 1 J, 1 N, 1 N et 1 N·m. Les douze cas passent les deux familles de seuils. Les numérateurs et dénominateurs de chaque cas sont conservés dans `postprocess/summary.json` de l'archive.

La compliance uᵀf va de 2,39×10⁻¹² J pour complet M0 à 1,055×10⁻⁷ J pour L1 M0. Par exemple, pour L1 H, elle vaut 4,93336×10⁻⁸ J, dont la moitié correspond à l'énergie élastique, répartie en 2,45134×10⁻⁸ J déviatoriques et 1,53452×10⁻¹⁰ J volumiques. L'énergie de cisaillement xz intégrée est 5,02551×10⁻¹¹ J. Les contributions et valeurs par point de Gauss sont archivées pour tous les cas. Elles réutilisent les opérateurs du banc et ne constituent pas une référence indépendante de contraintes ou de champs énergétiques.

L'assemblage a pris de 0,061 s à 14,5 s et la résolution avec estimation de stabilité de 0,002 s à 0,614 s. Le post-traitement a pris de 0,007 s à 1,48 s. L1 M2 est le cas le plus coûteux : 17,8 s supervisées, pic de commit Job 468,7 Mio et pic RSS observé 427,6 Mio. Le plus grand conditionnement 2 estimé sur la matrice arrondie atteint 1,77×10¹⁴ pour L1 M2 ; les estimations d'autovaleur minimale sont positives, sans borne rigoureuse. Les résidus multiprécision, après arrondi et CSR natif sont conservés dans le résumé. L'arrondi et le produit CSR natif peuvent à nouveau dégrader fortement le résidu, notamment pour L1. Aucun résultat de ce banc ne passe par le garde public.

## Choix par domaine

| Formulation | Domaine d'emploi et décision |
|---|---|
| HEX8 complet | Chemin standard pour son domaine pris en charge ; vérifier le verrouillage, la distorsion, le raffinement et les gardes propres au problème. Sur ce témoin mince proche de l'incompressibilité, la flèche reste très sous-estimée. |
| HEX8-SRI divergence moyenne | Piste expérimentale à examiner pour l'effet volumique, avec contrôles de rang et de modes parasites. Ici, son résultat reste proche du complet et très sous la référence. La route existante reste restreinte au témoin spécialisé. |
| HEX8-L1 par paires | Priorité d'innovation pour les structures minces et maillages compatibles par paires. H retrouve la flèche nominale, mais la forte dépendance à la discrétisation et les contre-exemples de cisaillement empêchent un emploi général. La route produit reste limitée à son témoin. |
| HEX20 | Option d'ordre supérieur à considérer dans les domaines et routes effectivement pris en charge ; aucun HEX20 n'a été exécuté dans cette campagne, donc aucun classement quantitatif ne découle de ce tableau. |

## Intégration bornée et suite

Étudier séparément une API expérimentale L1 paramétrée, avec vérification explicite des paires, conservation de la représentation précise, récupération des actions et contrôle du comportement sur cisaillement opposé et flexion distordue. Établir des tests d'invariance, de rang et de distorsion sur un ensemble borné avant toute extension de périmètre. Une spécification distincte doit traiter le stockage de précision, les réactions et le garde statique. Le présent banc ne change pas la décision du propriétaire qui accepte la limitation HEX8 standard sur J7 pour 0.3.0.

Poursuivre les autres familles de solides et de coques du lot L02 sur leurs domaines et références propres. Limiter les études J7 supplémentaires aux questions précises soulevées par les contre-exemples et l'intégration, sans prolonger cette campagne pour rechercher un PASS.

## Traçabilité

Base intégrée `fb5f839d32577f8d69b5b80f685ba418cfcbdd6a` ; produit installé `7414c468825078ca72c53fbd93d98589c7af1df2`, wheel SHA-256 `c9d77d5826e0b99c4572634b68bde8b6eb8f52e98f5cde736fd55175c7650b94`. La PR #186 était encore ouverte lors du départ du banc. Le premier prévol a échoué avant résolution à cause d'un import local sous Python isolé. Sa trace, son manifeste et ses sources sont conservés. Une correction de lancement a été formatée puis gelée sous une nouvelle identité avant le prévol concluant et les douze calculs. Le temps de la première tentative est inclus dans la même enveloppe.

La campagne et ses microcontrôles et post-traitements ont pris 215,94 s sur 3 600 s. Chaque cas disposait de 600 s, 4 Gio de commit Job Object, 256 processus et un fil BLAS. L'exécution était séquentielle, sans reprise automatique. Les scripts exécutés, copiés après formatage et avant calcul, ont été relus et leurs empreintes vérifiées. Les logs et reçus complets restent dans l'archive locale `[LOCAL_PATH_WITHHELD_001]`, SHA-256 `f11a3d91c184e0110a80303ffda42e00d697c3ce875a7574541f2cba322dd011`. L'archive historique, non redistribuée dans cette version ([limites de la projection](../../docs/evidence/g03_public_projection/ARCHIVE_LIMITATIONS.md)), SHA-256 `d1aa7f332a5e83c288085b4ec070c0ccbc3fa123d79a4014286c4acbdfba4e61`, contient les scripts gelés exacts, les modèles, les états, les métriques et les résumés de reçus. Les chemins personnels ont été retirés des métadonnées JSON publiées ; les fichiers originaux intégraux sont dans l'archive locale. Les empreintes des contenus publiés figurent dans son `SHA256SUMS.json`.
