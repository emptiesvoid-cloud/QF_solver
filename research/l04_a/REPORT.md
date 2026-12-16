# L04-A · Ce que démontre le TET10 non linéaire

**Les 91 observations globales de C48 sont reproduites sur les archives. À la charge finale, 580 271 composantes de Cauchy sur 580 608 restent hors tolérance entre trajectoires.** Les deux constats sont compatibles. Sur le déplacement QF fixé, la reconstruction retrouve les 580 608 composantes exportées.

Sur la branche 0.3.0 examinée, les variations de l’énergie et des efforts du TET10 sont cohérentes avec chacune des deux quadratures disponibles. Toutes deux perdent l’exactitude d’intégration sur le champ quadratique imposé. La route C48 historique à quatorze points est absente. La précision globale du produit actuel reste à démontrer.

[Rapport HTML autonome](REPORT.html) · [Méthodes](METHODS.md) · [Protocole](PROTOCOL.md) · [Dérivation](DERIVATION.md) · [Verdicts](VERDICTS.json)

## 1. Périmètre des preuves

La tête distante au départ était `6aef7a4064f8898ac47af9afa8ebb260a65f9050`. L’exécution locale utilise les sources de cet arbre. L’inventaire porte sur les opérateurs solides, les matériaux et les chemins publics. L’API de résolution a été examinée en lecture seule.

| Objet | Preuve disponible | Limite |
|---|---|---|
| C48 de confirmation | 2 019 fichiers QF et 13 Code_Aster, manifestes et reçus concordants | Paire historique gelée |
| Route QF de confirmation | 557 modules concordent avec Git et l’installation après normalisation CRLF | 15 modules modifiés, 3 absents et 3 nouveaux sur la cible |
| Loi StVK et TET10 cible | Deux matériaux, huit transformations homogènes et un champ P2 non affine | Un seul tétraèdre droit pour les contrôles d’élément |
| Décision Owner | Proposition C48 `PENDING_OWNER`, statut de route `NOT_QUALIFIED_BY_SCOPE` | Aucune extension du domaine d’emploi |

La wheel de confirmation est issue de `555891fd0e9aa4e0d4b0ce0577788d2243447339`. Son SHA-256 est `13082e1f8097b008749bf3e40358c400256d7fb66fee3a8bd24e9b41f6845708`. L’essai v2 antérieur reste FAILED. Le brouillon MITC4 #200 est exclu. La matrice des capacités distingue code, API, observations et décisions.

## 2. Réponse globale historique

Le modèle C48×4×4 comprend 4 608 TET10 droits, 7 857 nœuds, 81 nœuds encastrés et 56 nœuds associés à la charge. La résultante finale vaut 250,339508 N selon +Z. Les 471 incréments suivent le même paramètre jusqu’à p = 1,5. QF utilise Basix14, Code_Aster 18.1.0 utilise FPG5. La flèche est la moyenne surfacique TRI6 du bout libre. Les bras de moment sont mesurés dans la configuration courante.

![Travaux et résidus sur les 471 incréments](figures/paths.png)

La flèche moyenne finale est de 0,411300324 m pour QF et 0,411302787 m pour Code_Aster. Les énergies internes natives atteignent respectivement 46,566613 J et 46,567034 J. Les travaux cumulés sont de 46,569458 J et 46,569878 J.

| Contrôle au dernier niveau | Écart absolu | Limite historique |
|---|---:|---:|
| Flèche moyenne | 2,463591 µm | 84,260065 µm |
| Réactions d’encastrement, norme 2 | 0,076954 N | 16,048154 N |
| Résultantes des réactions | 6,19 × 10⁻¹² N | 4,50 × 10⁻⁵ N |
| Moments des réactions | 0,000323459 N·m | 0,044962118 N·m |
| Énergie en règle commune | 0,000616744 J | 0,023283407 J |
| Énergie avec règles natives | 0,000420384 J | 0,023283407 J |
| Travail moins énergie QF, valeur absolue | 0,002844570 J | 0,232833267 J |
| Travail moins énergie Aster, valeur absolue | 0,002844529 J | 0,232835369 J |

Les 15 contrôles de chacun des six niveaux et le contrôle terminal des efforts exportés QF passent. Le plus grand rapport erreur/limite est de 0,243215 pour le résidu libre Aster au pas 463. Sur l’ensemble des pas, les deux producteurs respectent la limite principale. Le critère secondaire plus strict est franchi 12 fois par Aster, du pas 388 au pas 399 inclus, et zéro fois par QF. Cette réserve est conservée à part.

![Marge des contrôles globaux par niveau](figures/global.png)

## 3. Contraintes locales et origine des écarts

Les 14 points Basix et les cinq points FPG5 ne coïncident dans aucune cellule. Leur distance minimale vaut 1,640545 mm. Comparer les numéros locaux de Gauss mélangerait des positions différentes. Nous reconstruisons donc sur les 64 512 mêmes sites Basix, dans la configuration initiale, avec la même loi et chaque déplacement propre. La règle par composante vaut 0,0001 Pa + 10⁻¹⁰ fois la valeur absolue de la contrainte Aster reconstruite.

| État comparé | Dépassements sur neuf composantes | Maximum absolu |
|---|---:|---:|
| Export QF terminal et reconstruction sur son propre champ | 0 | 0 Pa en lecture principale |
| Trajectoires QF et Aster au pas 471 | 580 271 | 935,612172 Pa |
| QF v8 et archive DOLFINx à déplacement identique | 768 | 307,244 µPa |
| Sondes Aster et archive DOLFINx | 772 | 305,492 µPa |
| QF v8 et R1 à H fixé | 0 | 3,247 µPa |
| Sondes Aster et QF v8 | 0 | 4,884 µPa |

![Comparaison entre trajectoires et contrôles sur cinématique imposée](figures/stress.png)

Au pas 471, les 64 512 sites sont touchés. En ne comptant qu’une fois les composantes symétriques, il reste 386 747 dépassements. Les maxima de l’écart nodal en norme 2, de l’écart composante par composante de H et de celui de Green–Lagrange valent 2,799006 µm, 3,058268 × 10⁻⁶ et 4,278926 × 10⁻⁷. Avec ν nul, ce dernier écart donne 898,575 Pa en PK2.

Dans la décomposition ordonnée de Cauchy, la variation de S poussée par F de QF atteint 917,182 Pa et le changement de transport à S Aster fixé atteint 81,572 Pa. Ces maxima n’ont aucune raison de s’additionner. La fermeture composante par composante vaut au pire 2,70 × 10⁻⁸ Pa. Les deux champs sont évalués avec la même loi. Cette expérience isole l’effet cinématique sans identifier la cause unique des deux trajectoires.

À déplacement QF fixé, le passage virtuel à FPG5 change l’énergie de −0,000196340 J et donne un résidu libre de 0,555997 N. Sur Aster, le passage à Basix14 donne +0,000196360 J et 0,556039 N. Ce sont des réévaluations hors équilibre. Ignorer les termes bas du déplacement compensé QF déplace certaines contraintes de 44,531 µPa au maximum. R1 est une reconstruction distincte. L’ajout de la contribution de déformation à la contrainte DOLFINx archivée ferme les 768 écarts, sans renseigner les opérations internes non conservées de DOLFINx.

## 4. Loi et objectivité sur la cible

Pour Y = 2,1 GPa et ν = 0 ou 0,29, la loi de Saint-Venant–Kirchhoff vérifie l’énergie, les mesures GL, PK2, PK1 et Cauchy, les symétries attendues, la transformation par rotation et les dérivées analytiques. L’écart maximal d’objectivité vaut 3,60 × 10⁻¹⁶ sur les échelles gelées. La limite linéaire présente un écart de 3,07 × 10⁻⁹ au dernier pas pour une borne de 10⁻⁶. Les 505 contrôles constitutifs de décision passent.

![Balayage des différences centrées au point matériel et sur le TET10](figures/steps.png)

Les 624 comparaisons différentielles retenues à 10⁻⁵ et 10⁻⁶ satisfont la limite de 10⁻⁸. Les maxima sont 3,07 × 10⁻¹⁰ au point et 9,13 × 10⁻¹⁰ sur l’élément. Les grands pas montrent la troncature quadratique. Au pas 10⁻⁸, 26 des 108 dérivées d’effort dépassent la limite indicative et l’écart atteint 4,89 × 10⁻⁸. Les lignes diagnostiques sont conservées, y compris les 208 dépassements constitutifs et 610 élémentaires hors pas de décision.

## 5. Efforts, tangente et quadrature du TET10

Sur 1 839 contrôles élémentaires de décision, 1 819 passent. Les 20 échecs concernent exclusivement l’intégration du champ quadratique. Sur chaque règle native, les efforts, les deux parts de la tangente, les transformations de contrainte et le travail sont cohérents. Les actions analytiques s’écartent au plus de 4,51 × 10⁻¹⁵ sur l’échelle de force. Le noyau refuse F inversé, l’orientation inversée du tétraèdre et l’option historique absente.

Pour le champ non affine, le tableau donne l’énergie native moins l’intégrale exacte et les normes relatives d’écart aux références non nulles. La décision utilise les échelles physiques fixées avant mesure.

| ν | Règle | ΔΠ | Énergie | Effort | Tangente |
|---|---|---:|---:|---:|---:|
| 0 | Hammer4 | +5,192 J | 0,0292 % | 0,2732 % | 1,0972 % |
| 0 | FPG5 | −7,247 J | 0,0408 % | 0,1498 % | 0,2941 % |
| 0,29 | Hammer4 | +6,748 J | 0,0359 % | 0,3731 % | 1,2507 % |
| 0,29 | FPG5 | −11,878 J | 0,0632 % | 0,1893 % | 0,3535 % |

![Écarts d’intégration du champ quadratique par grandeur](figures/quadrature.png)

Le gradient d’un déplacement P2 sur ce tétraèdre est affine. L’énergie peut atteindre le degré quatre. Les règles de degrés deux et trois intègrent les témoins homogènes, mais aucune ne garantit l’exactitude sur le champ enrichi. La tangente peut donc bien dériver l’effort discret tout en différant de la variation exacte intégrée. Le contrôle par pas complexe et Basix14 confirme en 808 comparaisons l’analyse des deux règles et de la référence Duffy.

## 6. Limites et contre-vérification

La seconde lecture en processus distinct retrouve les 91 verdicts, la carte terminale complète des dépassements et zéro dépassement sur l’export QF imposé. Sa reconstruction de ce dernier diffère au plus de 4,89 µPa. L’égalité stricte des décomptes intermédiaires échoue. Elle donne 570 354 contre 570 352 au pas 437 et 578 370 contre 578 368 au pas 453. Le processus a rendu le code 1. Le relevé conserve cet incident.

![Marges signées des quatre composantes divergentes](figures/rounding.png)

L’examen à 70 chiffres des quatre entrées différentes sur l’ensemble des six masques les place sous leur seuil de 0,170257 µPa pour YZ/ZY et de 0,009748 µPa pour XY/YX. Cette sensibilité à l’ordre des opérations ne change aucun verdict. Les deux programmes partagent les pièces d’entrée et le même auteur. L’indépendance concerne les calculs et les processus. Aucune validation indépendante de modèle, expérience physique ou convergence en maillage n’est acquise.

## 7. Décision pour 0.3.0

| Domaine | Verdict | Portée |
|---|---|---|
| Provenance C48 | PASS | Confirmation gelée |
| Transfert au produit actuel | NOT_DEMONSTRATED | Assemblage et règle historiques absents |
| Objectivité constitutive | PASS | StVK, rotations imposées |
| Cohérence énergétique | PASS | À quadrature identique |
| Contraintes et déformations | PASS | Point matériel et sites du témoin |
| Efforts internes | PASS | Variation de l’énergie discrète |
| Tangente | PASS | Deux contributions et actions |
| Quadrature élémentaire | PARTIAL | FAIL d’exactitude P2 non affine |
| Récupération locale | PASS | Cinématique fixée uniquement |
| Réponse globale historique | PASS | 91 observations aux six niveaux |
| Précision locale entre trajectoires | FAIL | 580 271 composantes au dernier niveau |
| Qualification produit | NOT_DEMONSTRATED | Aucune décision modifiée |

Zéro résolution, appel public de résolution, factorisation globale, conversion dense globale ou réduite, relance C48 ou F36. Les reçus distinguent les calculs manuels et les CI de publication. Les statuts existants restent en vigueur.

**Seul jalon proposé, sur décision Owner distincte.** Un petit bloc TET10 droit à solution affine finie, avec une traction analytique de Piola et quelques incréments, testerait l’assemblage global, la continuation et les réactions du produit courant sans confondre ces effets avec l’erreur d’intégration quartique. L04-B n’est pas lancé.
