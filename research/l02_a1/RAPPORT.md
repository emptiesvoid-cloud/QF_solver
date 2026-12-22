> **Projection publique expurgée.** Les chemins locaux ont été masqués. Les résultats, statuts et seuils historiques sont inchangés ; ce document n’est pas l’original scellé. Voir la [notice de provenance](../../docs/evidence/g03_public_projection/NOTICE.md).

# L02-A1 — transfert J7 et comparaisons contrôlées

**Résultat de développement, non qualifiant.** Sur le témoin L1 16×2×2, la flèche pondérée vaut −493,336395462386 m et son erreur maximale par rapport à tout l'intervalle continu est 0,897870 % : elle respecte le seuil de 2 % pour cette seule observable. Sur le témoin SRI `mean` 4×2×2, elle vaut −0,0956563380614 m et son erreur est comprise entre 99,980436 % et 99,980629 % : le seuil est exclu. Les quatre bilans J7 de ces deux résultats passent. Les deux appels HEX8 complets ont été refusés par le solveur public avant retour d'un état ; aucune comparaison de flèche A/B ou C/D n'est donc disponible.

La flèche d'environ 493 m pour 20 m de longueur vérifie formellement le problème linéaire demandé. Elle ne valide pas physiquement l'hypothèse des petits déplacements à cette charge. L01 reste clos dans son périmètre de CI mécanique bornée, avec ses réserves de qualification PARTIAL/WARNING. Le résidu continu/reprise L01 reste du ressort de L03.

## Identité et contrat

Le produit est la wheel `qf_solver-0.3.0-py3-none-any.whl`, construite sur le commit `7414c468825078ca72c53fbd93d98589c7af1df2`, arbre `ebe19c6a0802b9865b3dc417a39b2829f3581943`. Au lancement, `0.3.0` distant pointait sur le même commit. Le banc était une branche distincte, sur E:, avec uniquement les changements de banc et d'enregistrement ; la wheel était installée hors checkout. SHA-256 de la wheel : `c9d77d5826e0b99c4572634b68bde8b6eb8f52e98f5cde736fd55175c7650b94`. Le prévol a comparé 569 fichiers Python/JSON du produit installé à la fois aux sources et à la wheel. Python Windows 3.13.1 ; NumPy 2.2.6 ; SciPy 1.15.2 ; matplotlib 3.11.2 ; pytest 9.2.0 ; psutil 7.2.2 ; threadpoolctl 3.8.0. Les origines des imports et l'inventaire complet figurent dans le reçu de prévol conservé en privé, non distribué ici ; les wheels de dépendances et leurs empreintes sont dans [l'inventaire](dependencies.json).

[Le contrat établi avant calcul](CONTRACT.md), [le manifeste enregistré](manifest.json), [les modèles](models/) et [le tableau machine](results.json) décrivent les quatre identités et les conventions. A/B ont les mêmes champs JSON, sauf la famille des éléments. C/D utilisent le même JSON ; le prévol confronte aux entrées effectivement fixées par l'API spécialisée `mean`. Aucun alias SRI JSON n'a été créé et les gardes des parcours figés ne sont pas modifiées.

Les deux maillages représentent le domaine nominal x∈[0,20], y,w∈[0,1], z=w/25+3x(y−1/2)/10000 m. Le maximum d'écart des coordonnées binary64 à cette carte est 3,50×10⁻¹⁸ m. Les 64 et 16 cellules ont des Jacobiennes positives aux huit points de Gauss, autour de 1/640 et 1/160 m³ respectivement. E=10⁶ Pa ; ν est représenté par `fl(0,495)`. Les neuf noeuds de la face x=0 portent 27 déplacements imposés nuls. La traction nominale à x=20 est −400|y−1/2||w−1/2| e_z Pa, avec dS=0,04 dy dw. Elle donne une résultante (0,0,−1) N et un moment en O (−0,5,20,0) N·m.

Les intégrales des fonctions chapeau donnent trois poids de 1/3 par axe et neuf poids de **1/9** pour la lecture signée D=Σu_z/9. Les valeurs de charge stockées sont −fl(1/9) N ; leur résultante exacte a l'échelle `s=9 fl(1/9)=(2^54−1)/2^54`. Une somme flottante ordinaire peut arrondir autrement. Le certificat indépendant `J7-DX-TRACTION-REPARTIE-FLECHE-V1` encadre le module continu nominal dans [488,946295052500320811 ; 493,821700198167070863] m. Il concerne la traction répartie et cette lecture pondérée ; les charges nodales sont sa représentation cohérente sur la trace Q1, pas neuf charges ponctuelles servant de problème continu de référence. Le transfert s'appuie sur le problème nominal et les écarts de représentation quantifiés ci-dessus ; il ne constitue pas ici une nouvelle borne d'incertitude rigoureuse pour les arrondis des coordonnées et de ν.

## Quatre essais

| Cas | Route et maillage | Résultat et précision de la flèche | Processus / qualification | Temps supervisé | Pic commit / RSS observé | Pic processus |
|---|---|---|---|---:|---:|---:|
| A | `solve_model` → L1 par paires, 16×2×2 | −493,336395462386 m ; erreur [0 ; 0,897870] %, seuil 2 % respecté | Achevé ; résultat numérique PASS, `run_verdict=WARNING` ; aucune nouvelle qualification | 30,685 s | 513 671 168 / 438 996 992 octets | 5 |
| B | `solve_model` → HEX8 complet à 8 points, 16×2×2 | Indisponible : aucun état retourné | Refus `NumericalConvergenceError` : résidu relatif natif 5,126351×10⁻⁶ > 10⁻⁷ ; échec de processus, non qualifié | 3,185 s | 187 535 360 / 141 447 168 octets | 3 |
| C | `solve_distorted_j7(..., formulation="mean")`, 4×2×2 | −0,0956563380614 m ; erreur [99,980436 ; 99,980629] %, seuil 2 % exclu | Achevé et état retourné ; formulation expérimentale, aucune nouvelle qualification | 4,838 s | 232 361 984 / 253 972 480 octets | 5 |
| D | `solve_model` → HEX8 complet à 8 points, 4×2×2 | Indisponible : aucun état retourné | Refus `NumericalConvergenceError` : résidu relatif natif 6,177460×10⁻⁷ > 10⁻⁷ ; échec de processus, non qualifié | 3,017 s | 179 359 744 / 141 303 808 octets | 3 |

Le ratio de résidu du solveur qui refuse B/D et sa limite de 10⁻⁷ sont ceux du garde natif ; ils ne sont pas le ratio J7 de seuil 10⁻¹⁰. Les traces d'exception et reçus des cas B/D restent conservés en privé ; ils ne sont pas distribués dans cette projection. Les tableaux partiels de solution affichés dans les traces ne sont pas un état complet retourné par l'API et ne sont pas utilisés pour inférer une flèche ou un bilan.

Le calcul A et sa sauvegarde ont pris 13,152 s dans l'enfant ; sa relecture en processus distinct est comprise dans les 30,685 s. L'appel et la sauvegarde C ont pris 0,0417 s, leur relecture comprise dans les 4,838 s. Les sorties de A et C conservent les deux mots de déplacement ; C conserve aussi les deux mots de chaque bloc de rigidité. Leurs producteurs et lecteurs ont des PID différents. La qualification préexistante bornée de l'ancienne observation L1 archivée reste inchangée et ne constitue pas une attestation de ce nouvel essai. Les autres déplacements, réactions et contraintes ne sont pas qualifiés ici.

## Bilans sur les états relus

Le contrat [précise](CONTRACT.md) tous les numérateurs, dénominateurs, unités et signes. Dans le tableau ci-dessous, les quatre ratios ont le même seuil inclusif **10⁻¹⁰**. Le travail complet uᵀKu est distinct de la demi-énergie ; l'identité compare les demi-travaux. Les réactions sont R=(Ku−F) sur les degrés fixés, zéro ailleurs.

| Contrôle | A : numérateur / dénominateur → ratio | C : numérateur / dénominateur → ratio |
|---|---|---|
| Identité d'énergie | 1,201934×10⁻²² J / 246,668198 J → 4,872676×10⁻²⁵ | 1,168990×10⁻²⁵ J / 1 J → 1,168990×10⁻²⁵ |
| Résidu libre | 2,427194×10⁻²¹ N / 1 N → 2,427194×10⁻²¹ | 4,887712×10⁻²⁴ N / 1 N → 4,887712×10⁻²⁴ |
| Résultante | 6,057578×10⁻²⁵ N / 1 N → 6,057578×10⁻²⁵ | 8,008281×10⁻²⁵ N / 1 N → 8,008281×10⁻²⁵ |
| Moment en O | 1,054205×10⁻²³ N·m / 6,666667 N·m → 1,581308×10⁻²⁴ | 4,812568×10⁻²⁴ N·m / 6,666667 N·m → 7,218851×10⁻²⁵ |

Pour A les actions physiques reconstruites et condensées satisfont chacune les quatre ratios, ainsi que les contrôles de récupération et de liaison. uᵀF et uᵀKu valent chacun environ 493,336395462386 J ; la demi-énergie vaut environ 246,668198 J. Pour C, uᵀF et uᵀKu valent chacun environ 0,0956563380614 J et la demi-énergie 0,0478281690307 J. Les quatre contrôles ne sont pas disponibles pour B/D puisque le solveur a levé une exception avant restitution.

## Deux contre-exemples locaux distincts

Les [contrôles](evidence/microchecks/primary/microchecks.json) imposent des champs à l'opérateur L1 installé, sans résolution globale. Les références physiques sont calculées indépendamment en fractions rationnelles.

- **Pente de cisaillement inversée :** deux champs donnent les mêmes 36 translations nodales. La contribution physique xz à uᵀKu vaut exactement 125/28704 J, soit 4,354793757 mJ ; L1 donne environ 2,42×10⁻¹⁴¹ J sur ce canal. Le demi-travail physique correspondant vaut 2,177396878 mJ.
- **Flexion gauchie :** pour deux longueurs de 1,25 m, L1 donne uᵀKu=1,523485 µJ ; la loi complète donne 114,837403 µJ et la loi à divergence moyenne 1,523330 µJ. Le déficit L1 face à la loi complète est 98,6734 %. La demi-énergie L1 vaut 0,761743 µJ.

L'action reconstruite, l'intégrale des déformations récupérées et la contraction de la matrice proviennent du même opérateur ; leurs fermetures ne sont pas trois preuves indépendantes. Les références analytiques de champ imposé sont distinctes de cet opérateur.

## Supervision, refus et relecture

Après les essais, le contrôle logiciel de la PR a relevé des erreurs de style dans le contrôleur et le module de tests. Ces deux fichiers actifs ont été mis en forme sans nouvelle résolution, puis leurs contrôles synthétiques et Ruff ont été relancés. Leurs versions exactes au moment des essais sont conservées comme textes inertes dans [evidence/frozen](evidence/frozen/) et leurs SHA-256 correspondent au manifeste historique ; l’archive contient également ces versions. Les fichiers actifs mis en forme nécessitent une nouvelle inscription pour toute utilisation future. Les nodeids natifs publiés sont ignorés hors de leur superviseur ; le contrôle de refus du registre est limité à Windows.

Les quatre nodeids exacts ont été collectés avant calcul. Le prévol a testé les refus d'une flèche hors plage, de données manquantes/non finies, d'identités incohérentes et d'une représentation à deux mots incomplète. Les essais synthétiques du Job Object ont vérifié le délai, l'arrêt des descendants et les refus de dépassement mémoire et processus. Chaque essai dispose de sa propre réservation 1/1 ; aucune tentative n'a été relancée. La série de calculs et contrôles locaux a pris 81,356 s sur 3 600 s. Chaque cas disposait de 600 s, d'un seul fil BLAS, de 256 processus et de 4 Gio de commit imposés par Job Object. Les pics RSS sont des échantillons, avec arrêt soft, et ne mesurent pas la même chose que le commit ; espace libre minimal, sorties, temporaires et disparition des descendants ont également été contrôlés.

Le [contrôle arithmétique séparé](evidence/audit2/primary/independent-audit.json) relit les sorties primaires sans importer le solveur et sans nouvelle résolution. Il recalcule les poids, les bornes, les lectures et erreurs en fractions exactes ; pour A il recalcule le travail extérieur, les résultantes et moments depuis les réactions stockées. Le résidu libre et l'action de rigidité A restent issus de la reconstruction du produit. Pour C il reconstruit les quatre bilans par contractions rationnelles des deux mots des blocs élémentaires enregistrés. Cette arithmétique exacte donne de petits écarts avec les contractions double-double du lecteur produit, mais tous les ratios restent très inférieurs à 10⁻¹⁰. Elle ne redérive pas indépendamment la loi de l'élément. Il s'agit d'une contre-vérification arithmétique par le même agent dans un autre processus, pas d'une revue humaine indépendante ni d'une revue Luna : le disque C: plein a empêché la création d'un contexte d'agent séparé. Une première tentative d'audit a échoué sur une ponctuation dans l'extraction des messages B/D ; elle n'a lancé aucun solve et ses traces restent conservées en privé et ne sont pas distribuées ici. La correction a été relue dans `audit2`.

## Rejeu et archive

Depuis un checkout de la PR avec Python 3.13 et NumPy installés, cette commande relit les pièces publiées, contrôle leurs SHA-256 et recalcule les comparateurs **sans lancer de résolution** :

```powershell
python -I -B research/l02_a1/audit_primary.py research/l02_a1/evidence audit-rejeu.json
python -B research/l02_a1/make_summary.py research/l02_a1/evidence table-rejeu.json
```

L'audit effectué sur les pièces copiées a produit le même SHA-256 que l'audit initial. Les commandes et nodeids réellement exécutés figurent dans chaque `evidence/<cas>/receipt.json`. Pour préparer un nouveau banc, utiliser le commit produit exact dans un checkout isolé, copier les scripts de cette étude, construire/installer la wheel, puis créer une **nouvelle** inscription avec `register.py` et exécuter le prévol via `scripts/development_autonomous.py l02-a1 preflight`. Le registre historique et ses quatre réservations ne sont pas réutilisables ; toute nouvelle tentative physique demande un mandat distinct. Le mode automatique L01 n'a pas été étendu à L02.

L'archive locale `[LOCAL_PATH_WITHHELD_001]` contient les scripts, contrats, modèles, reçus, sorties, wheel et 22 wheels de dépendances ; elle a été relue membre par membre. Taille : **79 092 035 octets** ; SHA-256 : **481287b6d5d55d2219b002d01fd805ed389f2e362c501457c721b62fabaf4ad2**. Le présent rapport est conservé séparément pour éviter une empreinte circulaire. La sélection publiée ici comprend les sorties primaires et leurs reçus ; elle ne convertit aucun résultat en qualification.

## Proposition L02-A2

Développer une voie expérimentale explicitement distincte des témoins figés, capable d'assembler L1 par paires et SRI à divergence moyenne sur **les mêmes** maillages J7, puis comparer aussi HEX8 complet sur les mêmes données. Prévoir des contrôles de formulation, de positivité, de modes rigides, de forces récupérées et des deux contre-exemples avant toute campagne ; conserver les gardes et les seuils existants des routes figées. Étudier séparément la robustesse de résolution du HEX8 complet qui a refusé B/D, sans masquer le résidu ni assouplir le garde.

Sur cette nouvelle voie, définir une vraie suite de raffinement commun, par exemple 4×2×2, 8×4×4 puis 16×8×8, et l'adapter aux contraintes de paires et aux ressources après prévol. Comparer les flèches et bilans aux bornes continues indépendantes, les écarts entre maillages et, si disponibles, des champs d'énergie et de contrainte de référence ; ne pas déduire une convergence de ces seuls essais initiaux. Ajouter une étude à charge réduite, par exemple 10⁻⁵ N donnant formellement environ 4,93 mm, puis vérifier les rotations et la validité des hypothèses cinématiques. Aucun résultat de L02-A1 ne démontre une supériorité générale de L1 sur SRI, une convergence, ni une qualification des contraintes.
