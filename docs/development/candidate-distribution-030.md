# Validation de distribution du candidat 0.3.0

Le rapport lie le SHA et l'arbre d'un checkout Git propre aux empreintes
SHA-256 de la wheel directe, du sdist et de la wheel reconstruite depuis
le sdist. Le workflow applique le contrat sur Linux et Windows avec Python
3.10, 3.11, 3.12 et 3.13.

```bash
python -m pip install build==1.6.1 tomli==2.2.1
python scripts/validate_030_distribution.py --sha <SHA> --output <nouveau-dossier-hors-du-checkout>
```

Le contrôleur construit depuis une copie de l'index, contrôle les archives
et compare les octets du contenu runtime des deux wheels. Il installe chaque
wheel dans son propre environnement sans `PYTHONPATH`, vérifie la provenance
des imports et exécute `pip check`. Il contrôle la lecture et la validation
de modèles, l'inventaire des méthodes, les réponses API/CLI, les refus hors
portée et les contrats de sauvegarde et de sérialisation. Les entrées archivées
servent à interroger les décisions enregistrées. Aucun solve n'est lancé.
Les versions installées figurent dans `report.json`. Les environnements
temporaires sont supprimés à la fin de la validation.

## Contrôles logiciels automatiques

Le workflow `.github/workflows/software-030.yml` s'exécute sur les PR du
même dépôt vers 0.3.0 et sur les pushs de 0.3.0. Il vérifie le SHA et les
parents de la fusion synthétique, puis lance Ruff, mypy, le contrôle de
confidentialité, la compilation, MkDocs strict et les nodeids explicitement
énumérés dans son étape de tests. La sélection couvre l'identité CI, les
contrats documentaires, les déclarations de packaging et les sérialisations
et sauvegardes sans solve. Le résultat pytest est archivé au format JUnit.

Les tests utilisent le superviseur Linux existant, avec 600 secondes,
4 Gio de mémoire, 256 processus et deux CPU. Le job est limité à 45 minutes.
Les contrôles de distribution s'exécutent séparément dans la matrice
Linux/Windows de `candidate-distribution-030.yml`.

Pour 0.3.0 ces deux workflows remplacent le contrôle logiciel P0 prévu
initialement dans Quality et Documentation. Leur sélection est explicitement
plus restreinte que les anciens ensembles. Elle ne fournit pas les mesures de
couverture générales et ne reprend pas les scénarios scientifiques. Les jobs
protégés restent actifs pour main. Les campagnes et la publication conservent
leurs autorisations existantes.

Le profil historique `PYPI_0212_BOUNDED` reste lié au tag 0.2.12. Une publication
ultérieure de 0.3.0 nécessiterait une décision Owner, un contrat de publication
et une identité de source autorisée propres à cette version.
