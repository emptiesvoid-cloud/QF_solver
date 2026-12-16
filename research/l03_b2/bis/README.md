# L03-B2 bis · Clôture de la restitution harmonique

Le correctif local testé `64f1cc522de6887f7ce7bdb4d064f69148f76040` est reporté dans cette PR sans modification de son diff de produit. Le fichier `preflight.py` est résolu dans le paquet Python chargé. La régression est exécutée hors checkout par la CI de distribution, sur la wheel directe et sur celle issue du sdist. Le test utilise uniquement les métadonnées de l’identité et vérifie le hachage du module importé. Localement, il a échoué avec la wheel d’origine et a réussi avec la wheel corrigée.

L’appel harmonique manuel déjà réalisé a renvoyé **PASS_DISCRETE_HARMONIC_BENCHMARK** sur les quatre fréquences gelées. Aucun rejeu mécanique n’a été ajouté à la clôture. Le rapport scientifique B2, la trace de l’échec initial et le paquet public historique sont conservés dans le dossier parent. Les pièces de B2 bis sont distinctes et liées à la wheel corrigée par le manifeste d’exécution.

- [Clôture du rejeu et verdict](CLOSEOUT.md)
- [Déplacements, amplitudes et phases](HARMONIC_RESULTS.csv)
- [Résidus dynamiques](DYNAMIC_RESIDUALS.csv)
- [Résultat public brut](evidence/NATIVE_RESULT.json)
- [Manifeste gelé](EXECUTION_MANIFEST.json)
- [Empreintes des pièces publiées](SHA256SUMS)

Le dossier contient une sélection vérifiable des preuves du rejeu. Le paquet Owner complet déjà produit contient l’inventaire du venv, la wheel corrigée, les preuves historiques sélectionnées et les journaux supervisés. Son SHA-256 est `5a1b810d9f0f9ee1cdf901eecf3415596d4ce79d0a1b24bac3b282b4829bce5c`. La roue renvoie un statut numérique PASS avec WARNING pour la route expérimentale.
