# Limites et incidents

## Limites scientifiques

L’expérimentation porte sur AC80 et DAM80, une plaque mince, une charge et les appuis de B3c. Elle démontre une influence négligeable de l’amélioration algébrique observée sur les champs et les classements dans ce périmètre. Elle ne localise pas la cause mécanique précise du défaut de bord. La définition exacte du continuum de Reissner–Mindlin et l’opérateur mécanique résultant de l’assemblage historique restent deux objets distincts.

La référence est la somme de quatre vecteurs binary64. La cible de 10⁻¹⁰ est satisfaite pour cette représentation, mais la copie arrondie en un vecteur reste au niveau 10⁻⁹. Le résidu global corrigé reste supérieur au résidu du réduit symétrisé, d’environ 8,48e−12 et 4,18e−12 en normalisation B1. Cette différence est liée aux opérateurs d’archives effectivement distincts. Aucune conclusion de correction d’assemblage ne découle de ce constat.

La positivité et l’erreur directe n’ont pas été certifiées. Les pivots, la concordance énergétique, la contraction des corrections, la précision étendue, les signatures stables et les recoupements de reconstruction sont des tests numériques. La [discussion de conditionnement](CONDITIONING.md) précise les hypothèses d’une éventuelle borne et fournit un ordre de grandeur conditionnel. Les deux échecs B3c à 10⁻⁸ restent historiques. Les diagnostics B3d hors API n’accordent aucune qualification.

## Incidents conservés

- La première lecture historique s’est arrêtée à l’import du lecteur des points archivés. Le chemin du lecteur a été déclaré dans le second processus, qui reproduit les cinq états.
- Le premier audit supposait l’égalité brute de K_ff et A. L’assertion a échoué. Les octets archivés et la réduction historique établissent une symétrisation. Le contrôle a été corrigé pour identifier séparément les deux résidus. La deuxième paire d’audits a calculé ses résidus mais n’a pu créer le dossier de résultats parent. La troisième paire a abouti.
- La première tentative d’exécution du banc s’est arrêtée à un import amputé par le contrôle statique. Aucun répertoire de facteur ni jeton de substitution n’a été créé. Le précédent manifeste, le journal et le gel corrigé sont conservés. Une seule factorisation a effectivement démarré par système.
- Les premiers lecteurs de propagation n’ont pas chargé le module de référence avant l’import isolé. Le pilote de lecture déclare les chemins historiques avant le lancement. Les sources de résolution et les réglages numériques scellés n’ont pas changé.
- L’ajout initial des fichiers du banc au worktree a été refusé par le périmètre du sparse checkout. Le périmètre a été complété avant le gel. Aucun fichier hors de la branche dédiée n’a été modifié.

## Dépendance d’intégration

Sur [la PR B3c #198](https://github.com/emptiesvoid-cloud/QF_solver/pull/198), les deux séries de CI conservent 35 réussites et 5 ignorés, puis 19 réussites, 2 échecs et 10 ignorés. Le refus du manifeste L01 concerne l’identité Git entre la base annoncée et le premier parent réellement testé. Cette preuve est distincte du diagnostic de mécanique. La résolution du conflit d’identité relève du chantier de gouvernance. Les preuves B3d dépendent des octets de B3c à son commit scientifique. [Refus d’identité L01](https://github.com/emptiesvoid-cloud/QF_solver/actions/runs/49526387312/job/152481957493)
