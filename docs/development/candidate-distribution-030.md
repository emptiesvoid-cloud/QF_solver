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

Quality et Documentation conservent l'environnement `qf-fem-ci-approval`
et leurs signatures. En PR vers 0.3.0, les deux manifestes doivent inclure
`base_ref: "0.3.0"` en plus des SHA du head, de la base et de la fusion
synthétique, de l'arbre, des parents, des empreintes des deux workflows,
du run et du numéro de tentative. Pour le dispatch Quality, le
`privacy_base_sha` signé doit correspondre à l'entrée et être un ancêtre du
candidat. L'environnement doit aussi autoriser `refs/heads/0.3.0` pour les
pushs et dispatchs. La branche doit contenir le workflow avant de pouvoir
dispatcher cette version sur la branche cible.

| Manifeste | Profil 0.3.0 | Python |
| --- | --- | --- |
| Quality | `quality-030-software` | 3.13 |
| Documentation | `docs-030-contracts` | 3.12 |

Pour chaque profil, `python_args` reprend les arguments exacts qui suivent
`--` dans le workflow correspondant. L'Owner fournit les cinq limites
requises par `scripts/ci_run_bounded_step.py` et autorise la tentative exacte.
Une relance exige un manifeste lié à son nouveau numéro de tentative.
Le workflow de distribution, à lecture seule, vérifie le SHA GitHub et
les parents de la fusion synthétique pour les PR du même dépôt.

Le profil historique `PYPI_0212_BOUNDED` reste lié au tag 0.2.12. Une publication
ultérieure de 0.3.0 nécessiterait une décision Owner, un contrat de publication
et une identité de source autorisée propres à cette version.
