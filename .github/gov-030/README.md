# Contrôles de fusion de 0.3.0

Le catalogue fixe les noms des jobs, les dépendances, les identités GitHub des workflows et l’émetteur des checks. Les trois jobs terminaux vérifient les résultats de la tentative courante et consignent l’identité du checkout. Ils ne lancent aucun calcul mécanique.

Tests locaux

```sh
python -B -m unittest discover -s .github/gov-030 -p test_verify.py
```

Si la base avance, actualiser la branche de PR puis attendre les nouvelles CI. Une tentative partielle ne peut pas réutiliser les jobs réussis d’une tentative précédente. Pour récupérer d’une tentative partielle, utiliser une exécution complète autorisée sur la tête courante.

GitHub accepte un contrôle obligatoire explicitement ignoré. Les jobs terminaux utilisent toujours `always()` et traitent toute dépendance non réussie comme un échec. Examiner les modifications aux jobs terminaux et au catalogue avant fusion. Éviter les filtres de chemins et toute condition qui ferait ignorer un contrôle terminal.
