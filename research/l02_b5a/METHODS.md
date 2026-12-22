# Méthodes, précision et rejeu

[Rapport](REPORT.md) · [Calculs analytiques](DERIVATION.md) · [Inventaire](EVIDENCE.md) · [Gel](PREREGISTRATION.json)

## Périmètre et ordre de lecture

Le dossier de recherche n'installe aucun point d'entrée de production. Le traitement ne reçoit que les deux états historiques spécifiés. Le protocole et les six profils ont été scellés à 12 h 17 min 44 s UTC avant le premier Job à 12 h 18 min 15 s UTC. Les résultats publiés par B5 étaient déjà connus. Les seuils de diagnostic ne modifient aucune garde. L'analyse de transfert par identité de rive a été détaillée après le classement H1–H5, sans changer les tests ni les champs.

1. Rejouer le lecteur historique sous le superviseur. Vérifier l'archive, les réservations anciennes, les index de sources et la wheel. Les deux appels publics indiqués dans les fichiers B5 appartiennent à B5. On relit les sorties sans exécuter son pilote de calcul. Comparer les deux jeux de metrics.json, nodes.csv, strips.csv et centers.csv à l'octet et independent.json par valeurs.
2. [audit.py](audit.py) contrôle les fichiers de la distribution installée, les neuf reçus B5, la table résultats CSV/JSON, les deux dossiers, les six régions et les 110 valeurs de profil médian. Il compare le modèle de chaque niveau, la connectivité, les DDL, les charges et les réponses aux références physiques. Les valeurs de milieu de B5 sont des interpolations de trace. Les moyennes de section B5a sont des intégrales sur la largeur.
3. [mechanics.py](mechanics.py) projette les rotations et décompose les actions. Il lit des matrices élémentaires construites par la wheel, sans utiliser de route de résolution. Il calcule les deux côtés de chaque coupe, le travail de chaque bloc avec les six champs, et les déformations avec les matrices B de la wheel.
4. [projection.py](projection.py) regroupe les points, pondère les projections et exécute les règles gelées. [verify.py](verify.py) établit directement les identités cinématiques et les équilibres de couples. Les champs reconstruits sont distincts des sorties natives.
5. [check.py](check.py) utilise une seconde implémentation dans un autre processus, sans import de QF Solver ni des fonctions de calcul du premier lecteur. [tables.py](tables.py) et [figures.py](figures.py) recoupent les séries et tracent les neuf figures. Les calculs sont de la même étude et portent sur les mêmes entrées. Aucun second agent ou modèle indépendant n'est revendiqué.

## Fermetures mécaniques

On lit K, la restriction et le système réduit au format creux. Vérification du produit de restriction, des DDL libres et bloqués, des réactions de l'archive et de Ku. Aucune conversion dense globale ou réduite. Les seules matrices de rigidité denses manipulées ont la taille d'un élément. La traction en bout vaut P/B avec P = 4,4482216152605 N. Les extrémités reçoivent la moitié de la force des nœuds intérieurs, dans le sens +Z. Les six DDL de la première génératrice sont bloqués. On vérifie le travail par intégration de la trace de rive.

Le résidu libre suit B5. Les composantes de moment sont divisées par L avant comparaison à la plus grande force nodale libre. Les forces globales et moments sont divisés par P et PL, l'identité énergétique par la valeur absolue du travail. Les écarts de travail virtuel sont divisés par PL, y compris pour un travail extérieur nul. Le défaut d'équilibre de coupe utilise les normes vectorielles séparées en force et moment. Les énergies non nulles ont pour référence le bloc lui-même. Voir les [bilans et écarts de matrices](AUDIT.json).

| Vérification maximale | N1 | N2 |
|---|---:|---:|
| Défaut élémentaire K − somme des quatre blocs, relatif | 2,09×10⁻¹⁶ | 3,10×10⁻¹⁶ |
| Défaut d'action élémentaire, échelle nodale de B5 | 2,57×10⁻¹¹ | 8,23×10⁻¹¹ |
| Actions sommées contre Ku archivé, même échelle | 1,08×10⁻¹⁰ | 2,92×10⁻¹⁰ |
| Écart des travaux actions / intégration, sur PL | 5,22×10⁻¹¹ | 4,26×10⁻¹⁰ |
| Défaut maximal de symétrie des blocs, relatif | 6,29×10⁻¹⁷ | 6,29×10⁻¹⁷ |
| Minimum spectral normalisé, tous blocs | −4,07×10⁻¹⁶ | −4,54×10⁻¹⁶ |

Les valeurs tabulées sont arrondies. Les seuils sont appliqués aux valeurs complètes. Les petites valeurs propres négatives sont compatibles avec l'arrondi au seuil prospectif de 10⁻¹¹. Le test porte sur les quatre blocs élémentaires, sans diagnostic du conditionnement du système complet.

## Pourquoi la membrane N2 dépasse la tolérance dans une comparaison croisée

Deux lectures sont archivées. B5 forme les actions matricielles en double précision dans les axes globaux. Son lecteur indépendant intègre les déformations sur les rectangles par Simpson. Pour comprendre la différence, B5a contracte aussi les coefficients binaires déjà arrondis en arithmétique décimale à 60 chiffres. On garde le vecteur de déplacement inchangé. Les écarts ci-dessous sont les différences **signées** entre deux étapes successives de la chaîne. Ils s'additionnent.

| Étape ajoutée à la précédente | Δ N1 en J | Δ N2 en J |
|---|---:|---:|
| Simpson B5 vers déformations de Gauss, opérateurs de la wheel | −7,3292×10⁻¹⁷ | −6,8522×10⁻¹⁷ |
| Vers contraction décimale du bloc local stocké en double | +1,9789×10⁻¹¹ | +2,1043×10⁻¹⁰ |
| Vers contraction décimale du bloc transformé en global | −1,3224×10⁻¹³ | +1,3584×10⁻¹² |
| Vers produit matriciel natif et sommation B5 | −5,4406×10⁻¹² | −1,9094×10⁻¹¹ |
| Écart final rapporté à la membrane de Simpson | 4,8306×10⁻⁹ | **6,4434×10⁻⁸** |

La contraction décimale ne restaure aucune précision perdue à la formation de la matrice. Elle montre que le défaut principal est déjà présent au stade du bloc local arrondi, avant la rotation globale. Les termes signés de la forme étendue s'annulent fortement sur les déplacements quasi rigides. Leur somme absolue divisée par la forme nette vaut 6,59×10⁸ puis 3,76×10⁹. Ce quotient mesure le potentiel d'annulation pour cet état, sans estimer le conditionnement global. Le [détail par intervalle](REGION_COMPARISON.csv) localise l'essentiel de l'écart de membrane sur le grand arc. Aucune renormalisation par l'énergie totale ne le fait passer.

La fermeture demandée est vérifiée séparément pour les valeurs matricielles et pour les intégrales de déformation selon le [protocole](PROTOCOL.md). Les décompositions utilisent la seconde forme et les travaux par actions gardent les quatre blocs originaux. La [table de fermeture](ENERGY_CLOSURE.csv) affiche explicitement le seul FAIL croisé entre les huit valeurs globales par bloc.

## Projections et seconde lecture

Chaque empreinte couvre les intervalles (i,j) du niveau N1. N2 y place quatre rectangles. Les 4 ou 16 points sont ordonnés sur une grille 2×2 ou 4×4. Le poids est la mesure de la facette, sans redistribution sur l'aire théorique de l'arc. Les 36 bandes longitudinales et les cinq bandes de largeur sont comparées à support développé identique. Les zones de bord et de raccord recouvrent d'autres régions. Le total est calculé une seule fois sur toutes les empreintes.

Le lecteur indépendant retrouve la base par le rayon depuis le centre du cercle. Il intègre la trace de section par Simpson. Il évalue directement les différences de côtés et les quatre valeurs liées, puis dérive les actions par le jacobien local des déformations et les contraintes. Les 24 dérivées locales ne représentent aucune configuration ou sollicitation de plus. Simpson 3×3 intègre exactement les polynômes concernés sur les rectangles. Les normes projetées sont contrôlées par différences de moments et inclusion-exclusion sur les points de Gauss originaux. Les rotations transportées gardent cette quadrature car le repère analytique dépend de s.

Le [second calcul](INDEPENDENT.json) retrouve les 1 060 lignes de torseurs à 6,88×10⁻¹¹ près sur les échelles physiques, les intégrales énergétiques à 2,23×10⁻¹⁴ près, les projections énergétiques globales à 3,44×10⁻¹⁴ près et les travaux à 4,26×10⁻¹⁰ PL près. Toutes les valeurs des opérateurs de déformation appliqués aux états et aux profils sont comparées, y compris le signe du perçage. Les répartitions H3 issues de la quadrature recoupent celles des actions natives dans [TABLES.json](TABLES.json).

## Rejeu public isolé sous Windows

Le rejeu historique B5a contrôlait l’index et comparait les tableaux, JSON et CSV sous supervision Windows. Les derniers bits peuvent dépendre de l’environnement numérique. La procédure exécutable et les entrées retirées ne sont plus distribuées. Voir [PR #202](https://github.com/emptiesvoid-cloud/QF_solver/pull/202). Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.

Le contrôleur historique comparait les tableaux NPZ par valeur et les JSON et CSV à l’octet, avec un plafond de 2 Gio de commit et une limite cumulée de 300 s. Les rendus et derniers bits peuvent varier selon les bibliothèques. Les anciens points d’entrée de calcul B5 ne sont pas distribués pour un rejeu public.


**Portée des documents publics.** Consulter [`l02_b5a-projection.tar.xz`](../../docs/evidence/g03_public_archives/l02_b5a-projection.tar.xz). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`SHA256SUMS`](SHA256SUMS)
