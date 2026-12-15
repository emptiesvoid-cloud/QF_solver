# L03-B2 bis · Provenance de la wheel et rejeu harmonique

**PASS_DISCRETE_HARMONIC_BENCHMARK** pour le TET4 non amorti de L03-B2, sur les quatre fréquences gelées. La wheel corrigée a renvoyé le résultat public complet de la route `modal_superposition`. Le résultat numérique natif est `PASS`. La route garde sa maturité expérimentale et son verdict natif `WARNING`.

Le commit local `64f1cc522de6887f7ce7bdb4d064f69148f76040` modifie une seule ligne dans `src/solveur/core/analyses/reduced_harmonic.py`. Le chemin du fichier de compatibilité prend pour point de départ le paquet installé. Le prévol hors checkout a exécuté la fonction de provenance avec des objets d’identité factices. Elle a haché les fichiers installés sans lancer de résolution. La valeur de `preflight.py` est identique dans le prévol et le résultat natif.

La wheel corrigée porte le SHA-256 `68462c3cd8fcf4a89f00b2fd8bcd697b265acc4ae6d8c825014f34544db4b301`. Le manifeste d’exécution a scellé l’identité produit, la wheel, l’environnement et les octets du modèle, des critères et des quatre fréquences B2. Le Job Object a exécuté un appel public harmonique, avec quatre résolutions linéaires internes et une extraction modale interne. Le journal relève six conversions denses natives de 3 × 3. Le banc a conservé les opérandes natifs en CSR. Les reçus ne signalent aucun descendant actif résiduel.

| Mesure | Maximum |
|---|---:|
| Erreur relative des déplacements complexes et des amplitudes | 2,579 × 10⁻¹⁵ |
| Écart de phase circulaire | 0 rad |
| Résidu dynamique normalisé par la charge | 7,244 × 10⁻¹⁶ |
| Erreur rétrograde dynamique | 1,085 × 10⁻¹⁶ |
| Écart relatif des coordonnées modales | 2,755 × 10⁻¹⁵ |

Les quatre fréquences sont 1 538,577613001549 Hz, 1 700,5331512122384 Hz, 2 878,4151454061325 Hz et 3 181,40621334362 Hz. L’archive contient la restitution complète, les comparaisons CSV et JSON, les reçus, la wheel et le correctif. Le rejeu des fichiers numériques est une post-vérification hors solveur.

Le verdict `BLOCKED` et le `FileNotFoundError` de la première tentative figurent dans `initial-failure/`. La PR #212 et ses archives publiques et Owner ont conservé leurs empreintes. Le correctif et ses preuves de rejeu sont locaux. La qualification produit n’a pas été évaluée et aucune fusion n’a eu lieu.
