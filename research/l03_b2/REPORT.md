# L03-B2 · Réponse harmonique du témoin discret TET4

**BLOCKED sur la restitution publique de la route harmonique réduite dans la wheel installée.** L’unique appel `modal_superposition` a parcouru les quatre fréquences sans amortissement. La construction de l’identité du résultat a ensuite levé `FileNotFoundError`. Aucun objet de résultat public n’a été renvoyé. Les réponses et résidus présentés comme références sont issus des deux calculs hors solveur. Les quatre projections modales internes capturées concordent avec la contraction indépendante.

## Produit, référence et appel

La tête de `0.3.0` au démarrage était `6aef7a4064f8898ac47af9afa8ebb260a65f9050`, arbre `376a2088d5b4e30f89c6f377eb1b523199fa2772`. La wheel directe du run 49623519586 a été installée hors checkout. Ses 657 membres utiles ont été authentifiés à partir de l’artefact de construction, du contenu installé et des sources de la baseline. Son SHA-256 est `a20ad14ee20b985e35874b1cda98fac16fa7d18531bccc7ee0a0ef7ba6d252d1`. Les preuves B1 au commit `602fc2e121ae290f62cc74f4eb636affd4cc13e2` concordent avec les manifestes des archives publique et Owner effectivement relues. La branche de B1 et le candidat #200 sont hors du produit testé.

La façade publique a accepté le prévol du témoin avec `modal_superposition`, trois modes et les quatre valeurs de `frequencies_hz`. La voie directe a été auditée par lecture des sources et prévol, avec calcul de sa référence dans les axes physiques. La voie réduite fournit au contrat public les coordonnées modales en plus des déplacements, ce qui a motivé son choix pour l’unique invocation. La géométrie, le matériau, la masse consistante et les appuis sont ceux de B1. Les charges UX, UY, UZ du nœud 1 valent (1, 2, −3) N, avec α=β=0.

Voir [PR #211](https://github.com/emptiesvoid-cloud/QF_solver/pull/211) pour le témoin modal B1 et [PR #212](https://github.com/emptiesvoid-cloud/QF_solver/pull/212) pour le témoin harmonique B2. Le prévol a accepté la route modale à trois modes. La restitution publique B2 est restée bloquée après le balayage. Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.

## Cause du blocage après le balayage

Dans `_execution_identity`, la source de `reduced_harmonic.py` calcule le chemin du module de compatibilité via `Path(__file__).resolve().parents[4] / "src" / "solveur" / "compatibility" / "preflight.py"`. Dans le venv Windows, cette expression désigne `venv/Lib/src/solveur/compatibility/preflight.py`. Le module vérifié de la wheel réside dans `venv/Lib/site-packages/solveur/compatibility/preflight.py`. La lecture erronée se produit après la boucle fréquentielle et avant la construction du résultat réduit. Les quatre résolutions linéaires complexes, l’extraction modale interne et les quatre projections de charges ont été observées. Les déplacements et coordonnées de la boucle, eux, n’ont pas été capturés par le protocole de profilage et la façade ne les a pas retournés. Les champs natifs correspondants sont vides dans les CSV et nuls dans les JSON au sens JSON `null`.

Le Job Object a exécuté un appel public harmonique, aucune invocation modale autonome, aucune résolution transitoire et aucune relance. Le traceur a identifié exactement six appels `toarray`, chacun en 3 × 3. La garde de rang en a réalisé deux, le contrôle de positivité de M et K deux, et la préparation de `eigh` deux. Le banc a relevé les coefficients des matrices natives dans leur stockage CSR. Les coefficients ainsi lus sont identiques aux matrices B1, et les opérateurs natifs n’ont fait l’objet d’aucune densification par le banc.

Dans [la source historique de l’identité de résultat](https://github.com/emptiesvoid-cloud/QF_solver/blob/6aef7a4064f8898ac47af9afa8ebb260a65f9050/src/solveur/core/analyses/reduced_harmonic.py#L1085-L1105), l’étape de restitution a échoué après les quatre fréquences. La trace historique relève six conversions denses 3×3 dues aux contrôles et à la préparation modale. Aucun résultat public n’a été renvoyé. Voir [PR #212](https://github.com/emptiesvoid-cloud/QF_solver/pull/212). Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.

## Réponse de référence hors solveur

La réponse affichée est réelle en l’absence d’amortissement et hors pôles. Les valeurs sont des déplacements signés en nanomètres. La source CSV conserve leur précision de calcul, les amplitudes et les phases absolues et relatives à la charge.

| Cas | Fréquence (Hz) | UX (nm) | UY (nm) | UZ (nm) |
|---|---:|---:|---:|---:|
| H1 | 1 538,577613001549 | +0,028599 | +1,523810 | −2,285714 |
| H2 | 1 700,533151212238 | +0,030985 | −1,449477 | +2,174216 |
| H3 | 2 878,415145406133 | +0,217687 | −0,068823 | +0,103234 |
| H4 | 3 181,406213343620 | −0,207068 | −0,051971 | +0,077956 |

Les signes de UY et UZ s’inversent entre H1 et H2. Celui de UX s’inverse entre H3 et H4. Pour chaque axe, le déphasage de la réponse par rapport à sa propre charge passe de 0° à 180° quand sa pulsation propre est franchie. Les modes excités sont le mode X et le sous-espace YZ. Les courbes et les symboles aux quatre fréquences représentent exclusivement la référence.

![Amplitudes analytiques des trois DDL et abscisses du balayage](figures/amplitudes.png)

![Phases analytiques par rapport aux charges de chaque axe](figures/phases.png)

L’oracle direct à 80 chiffres décimaux et la reconstruction par la base archivée B1 concordent à **1,90 × 10⁻¹⁵** au maximum par composante. Le résidu libre normalisé de cette reconstruction par ‖f‖₂=√14 N vaut au plus **7,60 × 10⁻¹⁶**. Son erreur rétrograde vaut au plus **1,36 × 10⁻¹⁶**. Le calcul d’appui de référence utilise K_cf−ω²M_cf et conserve l’inertie de couplage. Les efforts et réactions du produit ont le statut `NOT_VERIFIED_NATIVE_POST`.

[Déplacements et phases](HARMONIC_RESULTS.csv) · [Résidus](DYNAMIC_RESIDUALS.csv) · [Dérivation](DERIVATION.md)

## Doublet et projections

La base interne a les trois valeurs propres de B1 et un défaut de Gram en norme de Frobenius de **3,85 × 10⁻¹⁶**. Pour chaque fréquence, le vecteur modal lu au retour de la projection vaut (0,17541160386140586, −0,2631174057921088, 0,08770580193070293) dans l’ordre Y, Z, X de la base observée. La contraction indépendante Φᵀf retrouve ces valeurs à l’arrondi exact des données capturées.

La relecture de B1 teste inversions, permutation et rotations de 37° et 113°. La reconstruction physique varie d’au plus **3,27 × 10⁻¹⁶** relativement, et son résidu normalisé reste inférieur à 7,60 × 10⁻¹⁶. Les coordonnées et charges se transforment par la transposée de la rotation. En ne gardant qu’un seul vecteur transverse et le mode X, la réponse transverse H1 est +1,523810 nm sur Y dans la première orientation et −2,285714 nm sur Z dans la seconde. Cette différence est produite par la troncature volontaire hors solveur.

La relecture historique du doublet a testé inversions, permutation et rotations de 37° et 113°. La reconstruction physique variait au plus de 3,27×10⁻¹⁶ relativement. La troncature volontaire à un seul vecteur transverse dépend de l’orientation. Ces valeurs sont des références hors solveur. Voir [PR #212](https://github.com/emptiesvoid-cloud/QF_solver/pull/212). Les archives retirées et les données tierces ne sont pas redistribuées ici. Ce résumé ne permet pas un rejeu à l’identique.

## Verdicts par contrôle

| Contrôle | Verdict |
|---|---|
| Disponibilité publique harmonique | Réduite installée bloquée à la restitution. Directe auditée hors résolution |
| Authenticité B1 | PASS, archives publique et Owner vérifiées |
| Réponse longitudinale et transverse | Références établies. Résultats publics indisponibles |
| Amplitudes et phases | Références établies. Comparaison publique indisponible |
| Résidus dynamiques | PASS hors solveur. Résidus publics indisponibles |
| Reconstruction modale | PASS hors solveur. Reconstruction renvoyée par la façade indisponible |
| Projection modale des charges | PASS sur les quatre observations internes |
| Invariance du doublet | PASS hors solveur |
| Récupération native | NOT_VERIFIED_NATIVE_POST |
| Amortissement | Capacités auditées. Témoin non amorti |
| Convergence spatiale et qualification produit | Hors évaluation sur ce témoin |

La double implémentation est indépendante en code et en processus, sur le même modèle discret. Le verdict `PASS_DISCRETE_HARMONIC_BENCHMARK` requiert une restitution native exploitable. Les WARNING Newmark L01 et L03-A demeurent. La convergence spatiale et la dynamique HEX8-L1 demeurent hors qualification de cette campagne. La feuille de route L03-B3 précise un futur essai de convergence temporelle Newmark.

[Verdicts structurés](VERDICTS.json) · [Rejeu, archives et manifestes](EVIDENCE.md) · [Feuille de route L03-B3](ROADMAP_L03_B3.md)


**Portée des documents publics.** Consulter [`PREFLIGHT.json`](PREFLIGHT.json), [`NATIVE_TRACE.json`](evidence/NATIVE_TRACE.json), [`HARMONIC_RESULTS.json`](HARMONIC_RESULTS.json). Les pièces expurgées conservent les informations publiables de cette étape. Les empreintes historiques se rapportent aux originaux. Elles ne permettent pas d’authentifier les copies publiques ni de reconstituer les contextes retirés.


### Repères pour la lecture des résultats

Ces pièces documentent l’étude initiale. Elles se consultent séparément des archives retirées. Les empreintes et reçus identifient les opérations historiques et ne démontrent pas un nouveau rejeu.

- [`METHODS.md`](METHODS.md)
- [`PROTOCOL.md`](PROTOCOL.md)
- [`RECEIPTS.json`](RECEIPTS.json)
- [`MODAL_INVARIANCE.csv`](MODAL_INVARIANCE.csv)
