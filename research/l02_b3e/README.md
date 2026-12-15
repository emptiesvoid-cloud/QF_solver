# L02-B3e · Traces analytiques et cisaillement MITC3

La prescription des rotations analytiques du contour ne réduit pas la concentration d’erreur sur AC. L’interpolant nodal condensé présente déjà une forte erreur de cisaillement sur les deux triangulations. Les quatre nouveaux appels TRACE sont clos. Les échecs du critère de résidu libre au niveau fin sont conservés.

- [Rapport scientifique](REPORT.md) et [revue HTML autonome](REVUE.html) à ouvrir après téléchargement.
- [Protocole avant appels](PROTOCOL.md), [contrat](contract.json) et [manifeste de la porte A](EXECUTION_MANIFEST.json).
- [Solution continue](MANUFACTURED_SOLUTION.md), [équivalence des deux familles](CONTINUUM_EQUIVALENCE.md) et [conditions nodales](BOUNDARY_CONDITIONS.md).
- [Méthodes](METHODS.md), [huit états natifs](GLOBAL_RESULTS.csv), [erreurs sur l’interpolant](INTERPOLATION_ERRORS.csv), [effet des traces](TRACE_EFFECT.csv) et [décisions](HYPOTHESES.json).
- [Limites et incidents](LIMITATIONS.md), [provenance et relecture hors résolution](EVIDENCE.md) et [intégrité](SHA256SUMS).

La commande `python -I -B deliver.py verify` lancée dans ce dossier vérifie l’édition publique sur disque. La relecture numérique indépendante s’effectue avec `archive.py` selon les deux étapes décrites dans le dossier de preuve. Aucune de ces opérations n’effectue de résolution mécanique.
