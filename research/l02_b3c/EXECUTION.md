# L02-B3c · Chaîne de preuve

> Les fichiers de résultats cités restent dans l’arbre Git complet de la même révision et sont omis des exports allégés. La lecture d’un export allégé ne permet pas de vérifier ces données ou de rejouer les contrôles correspondants.

La branche cible `0.3.0` a été observée à `cf06504fc3f75ce771b2a365560e60e4cb986da1` à l’ouverture. Avant publication, la cible a avancé à `0ba501209eae907586f7a1db06766318930f2d9f` avec la PR 196, sans changement des fichiers du banc ou de la référence B1. Arbre de travail, environnement virtuel et résultats dédiés. La branche de recherche est `emptiesvoids-cloud/l02-b3c-mitc3-edge-refinement`. L’étude reste indépendante des travaux B4 et Q1.

| Référence | Identité vérifiée |
|---|---|
| Baseline produit B1 | `9221c810d1b25f668c22eb4ef34606a7672dfaad` |
| [B1, PR 189](https://github.com/emptiesvoid-cloud/QF_solver/pull/189) | `aa3edf541a14dc27da97c71a10d585f68bc20402` |
| [B3ab, PR 192](https://github.com/emptiesvoid-cloud/QF_solver/pull/192) | `52b6941ad76eb58b054ef4ce5531efccefd69abf` |
| SHA-256 de la wheel B1 | `0559e9c321dc8b21c8e7b94bf174a6a335a778d8759c7dcf305301ab243480f2` |
| SHA-256 de l’archive B1 | `ece99a88307cff843d2425a4fa504c777dabcf380cf20c441ac8ccb65b1ea541` |
| SHA-256 de l’archive publique B3ab | `2d4c79cc8e15d7e91027078013e3c5f7b1d32ebde5ebcebbdc167b2fb13ccedd` |
| SHA-256 du ZIP Owner B3ab vérifié par le fichier .sha256 | `39f005910cf73c4eba0aa91d2096f0412ef9a5792fafa7725b15f76e36d7162f` |
| Contrat, partitions et signatures | `f9f4ed679ecee78bb5747e49d67b4e1ad9d3748f` |
| Sources de la série 04 | `059a5ac1ddce575305af21fc7f91edff189f9d75` |
| Clôture de la phase A | `9d2b2a96cfd9c3ebb8e0d6f7b3679876a8151960` |
| Sources du prévol et du banc | `687b8896534f0f79c492ede6178b0879b3498cb8` |
| Modèles, manifeste et tête des deux appels | `0fd53d2635921648a043bf2c4b6254b67dc349a2` |
| SHA-256 du manifeste des deux appels | `e73fb879cceb7e87a2d3ed60e5e1a9a889288dc0f3d099abe32bdcea265b5922` |

Le contrôle du ZIP Owner couvre ses 203 membres, dont 200 contrôlés contre les objets Git. Les archives scientifiques B1 et B3ab ont été vérifiées par leurs lecteurs historiques et inventaires. L’installation de la wheel B1 a été vérifiée sur les fichiers installés et leurs sources. Les versions des dépendances sont les mêmes que dans B1. Un seul fil BLAS, processus Python 3.13.1 isolé. L’observateur passif et les deux collectes réussissent avant appel. Le prévol de construction des deux modèles dure 5,39 s pour un pic de 173 490 176 octets. Les [ressources prévues](resources.json) restent distinctes des mesures.

## Exécution du 15 décembre 2026

| Mesure | AC80 | DAM80 |
|---|---:|---:|
| Début UTC | 10 h 30 min 16 s | 10 h 32 min 36 s |
| Durée publique en s | 100,864 | 104,757 |
| Assemblage en s | 27,542 | 30,197 |
| Résolution linéaire en s | 1,722 | 1,834 |
| Durée Job en s | 106,115 | 110,247 |
| Pic de commit Job en octets | 1 086 472 192 | 1 073 823 744 |
| Pic RSS échantillonné en octets | 1 047 875 584 | 1 036 623 872 |
| Processus échantillonnés au pic / restants | 3 / 0 | 3 / 0 |
| Entrées CSR K / réduction | 652 002 / 638 349 | 613 031 / 599 393 |
| Post-traitement indépendant en s | 18,710 | 21,385 |
| Pic de commit du post-traitement en octets | 329 674 752 | 325 722 112 |
| Tentatives / appels publics / relances | 1 / 1 / 0 | 1 / 1 / 0 |

Les deux réservations portent les nœuds exacts, la justification, l’empreinte des modèles et les verrous existants ouverts en lecture. Limites de 4 Gio de commit, 256 processus et 1 800 s par invocation. Le chronomètre commun inclut la préparation et les intervalles d’inactivité. La clôture des états scientifiques intervient après 1 702,62 s et la seconde relecture depuis l’archive publique après 2 087,06 s, pour 7 200 s au maximum. Les [34 reçus](receipts/jobs.json) jusqu’à cette relecture cumulent 612,11 s de Jobs. La vérification externe de CI est rapportée séparément dans la PR. Le temps de reconstruction interne du produit n’est pas instrumenté séparément. Il est inclus dans la durée publique.

## Incidents préservés

- Les trois échecs de préparation de phase A sont détaillés dans [PHASE_A.md](PHASE_A.md). Les répertoires `attempt-01` à `attempt-03`, les journaux et les sorties partielles sont dans l’archive. Ils précèdent toute résolution globale.
- Les deux appels aboutissent sous politique active avec avertissement de maturité expérimentale. La seule défaillance de bilan mécanique B1 est le résidu libre pour les deux états. Le seuil de cisaillement échoue également pour chacun. Les autres contrôles sont détaillés dans le [rapport](REPORT.md).
- Un premier assemblage de l’archive de diffusion a déclenché dans le script de contrôle sa propre chaîne littérale de détection. Le [reçu](receipts/publish-01.json) est préservé. Le contrôle de confidentialité a été corrigé pour analyser également son propre code et limiter le remplacement des noms de machine aux XML. Les sources du banc, les états et les seuils sont inchangés. La copie partielle reste locale.
- Les 30 Jobs de préparation, calcul et analyse sont inventoriés dans l’archive. Les quatre reçus de diffusion sont joints hors de cette archive pour éviter une référence circulaire. Le second [assemblage](receipts/publish-02.json), la [vérification](receipts/verify-02.json) et la [relecture](receipts/public-replay-02.json) ont abouti. Les deux fichiers de résultats de relecture ont la même empreinte `0e21d055961b5a897f2e30c568d25b7481ff33a292cdc468d1bb23fb826b6cda`.

## Limites du constat

L’écart maximal sur les métriques numériques entre les cinq relectures et les mesures sources est nul sur cet environnement. Les tableaux CSV comparés sont identiques octet pour octet et les tableaux numériques rejoués issus des NPZ contiennent les mêmes valeurs. La somme quadratique ferme à 3,20e−15 pour les identités élémentaires, de paires et de directions, et à 1,03e−12 pour les intégrales et partitions régionales. La tolérance de 10⁻¹⁰ est respectée. Ces contrôles ne valident pas la précision mécanique du déplacement discret. Le dénominateur des résidus libres, les valeurs absolues et les positions de leurs maxima sont conservés dans maxima.csv (`results/maxima.csv`, arbre complet).

## Intégration continue de la première publication

La [capture des contrôles](receipts/ci-83b261545.json) couvre les 40 jobs des cinq workflows de la première tête publiée `83b26154580a01dadb6a1c305a67bafdd3cb3be5`, avec pour base `0ba501209eae907586f7a1db06766318930f2d9f`. Les résultats ont été recoupés par identifiants de jobs et de workflows. Les huit jobs de distribution, les 26 jobs L01 et le contrat logiciel ont réussi. Cinq jobs de documentation et de vérification générale ont été ignorés.

Après cette capture, la [PR 195](https://github.com/emptiesvoid-cloud/QF_solver/pull/195) a porté la cible à `69841812d1f9c9f76eec5a017dff1a72c1cbe530` et ajouté trois contrôles finaux. La publication du reçu antérieur ne change aucun état, opérande, seuil, modèle ou script du banc B3c. Les résultats associés à la tête qui porte ce reçu sont consignés séparément dans la [PR 198](https://github.com/emptiesvoid-cloud/QF_solver/pull/198) et le dossier Owner. Les conclusions d’une tête ne sont pas reportées sur l’autre.
