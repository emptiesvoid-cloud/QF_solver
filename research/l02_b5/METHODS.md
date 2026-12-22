# B5 · Métrologie et traçabilité

## Périmètre et versions

Le mandat E3 autorise un appel statique public par cellule, soit deux au total. Le [contrat](contract.json) et le [manifeste](manifest.json) ont été scellés avant N1. SHA-256 du manifeste `10ec34c8b80b27f0caf256c890b21a9346a1d86d5c5ff66300c1e308ff0afde9`. L'[index des sources](sources.json) est relatif au répertoire campaign dans l'archive. Les [références](REFERENCES.md) indiquent les données choisies et les différences de lecture à l'extrémité.

| Objet | Révision ou empreinte |
|---|---|
| Cible Git au gel, fusion de Q2 | [0ba501209eae907586f7a1db06766318930f2d9f](https://github.com/emptiesvoid-cloud/QF_solver/commit/0ba501209eae907586f7a1db06766318930f2d9f) |
| Baseline antérieure | `cf06504fc3f75ce771b2a365560e60e4cb986da1` |
| [Q1 #194](https://github.com/emptiesvoid-cloud/QF_solver/pull/194) | `07d4d347631010cc302c08d81335ade096c1c4b9` |
| [Q2 #196](https://github.com/emptiesvoid-cloud/QF_solver/pull/196) | `286526958edfe000cb1ce1ee0954b845c069ebe8` |
| [B4 #193](https://github.com/emptiesvoid-cloud/QF_solver/pull/193) | `9b42c0659ed2922c2ce07d22b9ddc0316b67cffd` |
| [B2a · PR #190](https://github.com/emptiesvoid-cloud/QF_solver/pull/190) | `70085225b084ed6bc5b1795013cb2a3af987d911232c39a411f79980fa7cdaab` |
| Révision de construction | `0bf5612c2a99108897b9654d5383bd568d784457` |
| Wheel 0.3.0 B2a | `ee0564ed12181b5af989197f8a1e78e65be6eca7f3857d6647b9c4e810cabe39` |

L'extraction part du blob Git de B2a. Vérification du ZIP, de la wheel, des identifiants de blobs de 1 649 membres correspondant à des fichiers Git et des octets installés. L'inventaire des deux paquets comprend 570 fichiers. Environnement dédié CPython 3.13.1 hors checkout, mode isolé, dépendances [épinglées](requirements-windows.txt). Les deux bibliothèques OpenBLAS indiquent un fil. Le lanceur de développement commun a reçu localement un aiguillage de quatre lignes, conservé dans la photographie gelée de l'archive. La PR contient exclusivement le dossier de recherche. Le contrôleur vérifie la racine, la révision, l'absence de changement produit, les gardes amont, les empreintes, les ressources et la concurrence locale. Sous verrou Windows, une réservation exclusive par cellule précède l'appel et subsiste après sa fin. Les deux nodeids exacts sont enregistrés dans le contrat. La collecte préalable a identifié les deux tests sans les exécuter.

## Prévol des modèles

La longueur développée de 3,431247496 m donne, par arrondi du nombre de segments du premier arc, 4 sur 36 puis 8 sur 72. Les coordonnées trigonométriques concordent avec la somme indépendante des cordes orientées à moins de 9×10⁻¹⁶ m. Les nœuds communs sont identiques. Une seule ligne de nœuds est partagée au raccord tangent. Tous les coins vérifient le même déterminant signé par rectangle. La coplanarité est établie sur les positions 3D originales, avant tout calcul dans le repère du produit. Le changement de normale entre deux bandes distinctes reste physique. Les six mouvements rigides, translations et rotations autour du centre, ont été appliqués aux matrices élémentaires. Les rotations sont mises à l'échelle par la longueur du plus grand côté. Le rapport ‖Kr‖₂/(‖K‖₂‖r‖₂) est inférieur à 1,17×10⁻¹⁶ sur les 900 rectangles, pour un contrôle à 10⁻¹⁰. [Prévol](preflight.json) · [Sondes](probe.json)

| Indicateur | [N1](B5-N1/checks.json) | [N2](B5-N2/checks.json) |
|---|---:|---:|
| Nœuds, indice A base zéro | 222, 221 | 803, 802 |
| Rapport de côtés maximal | 1,09447 | 1,09213 |
| Écart maximal au plan, m | 3,539×10⁻¹⁶ | 3,747×10⁻¹⁶ |
| Déterminant minimal, m² | 0,00235789 | 0,000590737 |
| Aire facettisée, m² | 1,742101 | 1,742830 |
| Rotation signée entre bandes, petit arc / raccord / grand arc | +15° / +5,15625° / −4,6875° | +7,5° / +2,578125° / −2,34375° |

[Modèle N1](B5-N1/model.json) et [modèle N2](B5-N2/model.json) incluent coordonnées SI, connectivités, matière et chargement. Les indices suivent la longueur puis la largeur, Z croissant. Chaque cellule visite le coin de départ, son voisin longitudinal, le coin opposé puis le voisin en Z. Chaque facette a pour premier axe la corde, pour deuxième axe +Z, pour troisième leur produit vectoriel. Le modèle utilise la section isotrope homogène de 50,8 mm, E=22 752 699,067 Pa, ν=0,35, facteur 5/6 et stabilisation native 10⁻⁴. La densité unitaire n'intervient dans aucune force de cette statique. La rive initiale bloque les six DDL. Les tractions globales d'arête sont statiques et non suiveuses. Aucun couplage artificiel n'est ajouté.

## Bilans et lectures

La charge vaut +8,756341762 N/m sur 0,508 m. Chaque segment donne qh/2 à chaque extrémité. Une intégration indépendante à trois points retrouve les poids nodaux et le travail d'une trace virtuelle non uniforme. Les vecteurs assemblés concordent avant et après résolution, écart maximal 3,744×10⁻¹⁶ rapporté au pic. À l'origine, la force est +4,448221615 N suivant Z et le moment vaut (−1,807757264, −11,068166066, 0) N·m. La réaction d'encastrement équilibre ces deux résultantes. Le résidu libre utilise la norme infinie de Ku−f divisée par le pic de charge libre, en divisant les lignes de couple par L développé. La norme euclidienne des défauts de force et de moment utilise P et PL. L'écart de travail vaut |uᵀKu−fᵀu|/|fᵀu|. Les réactions libres et DDL imposés valent zéro. Les matrices globale, réduite et de transformation capturées sont CSR.

Pour chaque élément, les actions de membrane, flexion, cisaillement et perçage sont calculées sur u archivé avec les opérateurs 24×24 de la wheel. L'énergie de chaque terme est la moitié du produit de u par son action. L'écart de réassemblage, ramené au pic de charge nodale, reste sous 3×10⁻¹⁰. À la coupure, chaque arc fournit ses forces et couples nodaux en coordonnées globales. La somme de (x−xJ)×F et des couples est transportée au milieu de rive J du raccord, puis projetée sur (t, Z, t×Z), t=(1/2,√3/2,0). Le côté petit arc a le signe de la charge libre. Les deux contrôles portent sur chaque côté avec les mêmes échelles P et PL. Les profils par bande rapportent aussi les composantes de Q intégrées à partir des centres et les énergies par longueur développée. Les zones de comparaison regroupent une bande N1 ou deux bandes N2 de même étendue.

Le contrôle B2a reprend le lecteur B2b avec l'axe tangent Z des génératrices terminales. Il vérifie repères, incidences, transport tensoriel avec cisaillement d'ingénieur, présence des cinq champs nodaux contrôlés et constance des empreintes élémentaires avant et après récupération. Dans nodes.csv les trois translations sont en m, les rotations en rad et les réactions en N et N·m. Les énergies des fichiers centers.csv et strips.csv sont en J. Mxy et Q sont des sorties aux centres, les énergies sont reconstruites.

La seconde implémentation lit les opérandes CSR sans importer le solveur. Elle somme les produits par ligne avec math.fsum, intègre le travail par trapèzes et retrouve les moments par les bras analytiques. Elle vérifie les torseurs à partir des actions de coupure archivées. Elle recalcule les champs sur rectangles par différences bilinéaires et interpolations de cisaillement aux milieux d'arêtes. La règle de Simpson tensorielle intègre les énergies quadratiques sur chaque rectangle. Le désaccord maximal par composante d'énergie rapporté au total vaut 4,83×10⁻¹⁰ au plus. Les processus et implémentations diffèrent. Les deux lectures sont conduites par le même agent et partagent les mêmes états.

## Ressources et rejeu

| Cellule | Appel API | Job complet | Pic de commit en octets | Tentatives |
|---|---:|---:|---:|---:|
| N1 | 0,952 s | 4,339 s | 299 720 704 | 1 |
| N2 | 3,197 s | 8,654 s | 675 749 888 | 1 |

La politique engineering est active. Chaque état enregistre une réduction et un audit. Le solveur direct SciPy a terminé sans repli. Aucun descendant actif en fin de Job, plafonds 180 s et 4 Gio. La décision conditionnelle positive après N1 est conservée dans ses métriques. Les travaux manuels et les workflows hébergés sont comptés séparément. [Reçus](jobs.json) · [Reçu du rejeu](replay-receipt.json)

Le rejeu historique B5 a comparé huit fichiers de métriques et tableaux des deux niveaux et un bilan JSON. Les différences de rendu dépendent de la plateforme. L’identité de l’archive historique est SHA-256 `7393733714c97be0c6ee9a5cccc3e041643b42e3218895bf3dbddc8445317dc6`. Les instructions d’extraction et de rejeu ont été retirées. Voir [PR #199](https://github.com/emptiesvoid-cloud/QF_solver/pull/199). Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.
Les lectures historiques comparaient les métriques et les rendus des niveaux N1 et N2. Les données retirées ne permettent plus de reproduire publiquement le rejeu strict. Les résultats restent attachés aux identités de campagne.

## CI

La [base au gel](https://github.com/emptiesvoid-cloud/QF_solver/commit/0ba501209eae907586f7a1db06766318930f2d9f) dispose de résultats pour [logiciel](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49522008207) et [distribution](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49522008487), tous deux SUCCESS. [Quality](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49522008419) est SKIPPED. Le [workflow L01 de base](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49522008237) est distinct de la campagne manuelle. Les résultats des workflows déclenchés par la publication du brouillon sont consignés dans la description de la PR avec leurs identifiants GitHub.


**Portée des documents publics.** Consulter [`l02_b5-projection.tar.xz`](../../docs/evidence/g03_public_archives/l02_b5-projection.tar.xz). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`SHA256SUMS`](SHA256SUMS)
- [`replay.json`](replay.json)
