# Écarts entre 0.2.12 et le candidat 0.3.0

La comparaison porte sur le tag `v0.2.12` et la base finale `9dfe4cb1571fa80279ca86796fb0448038b3c07d`. Le snapshot antérieur de l’audit était `77a92c88f8a85e94fdbf8f13ea2013d9db99a36a`. Depuis celui-ci, le code produit a changé uniquement pour deux correctifs bornés de provenance de l’harmonique réduite et de localisation des points de Gauss. Les dossiers Q3, L03-B2, L03-C, L04-A, L04-B et L04-B-bis sont intégrés. La présence d’un fichier ou d’une route ne transfère aucune qualification par elle-même.

## Interface et distribution

| Domaine | 0.2.12 | Candidat 0.3.0 |
| --- | --- | --- |
| Python | Exports de premier niveau sous `solveur` | Utiliser `qf_solver` et les symboles documentés. Les anciens exports de premier niveau sont retirés. `solveur` reste le paquet d’implémentation. |
| Ligne de commande | `solveur-ef` et `python main_solveur.py` depuis les sources | Utiliser `qf-solver` et `python qf_solver.py`. Les outils `mitc4-solver` restent disponibles durant leur migration. |
| Contrats | JSON v1 et contrats de résultats propres à chaque route | Les schémas numériques historiques restent distincts. Vérifier les exports et les exceptions dans le contrat public. Les lecteurs INP et les sorties expérimentales gardent leurs limites. |
| Maturité | Matrice et décisions historiques par route | Des requêtes de portée et des gardes reconnaissent des empreintes 0.3.0 précises. Une géométrie modifiée, une autre charge ou une autre méthode peuvent sortir de la portée. |

Sources [journal de changements](../../CHANGELOG.md), [guide de migration](../../docs/reference/api_stability.md), [contrat API](../../docs/reference/qf_solver_api.md), [registre des portées publiques](../../src/solveur/api/qualification_scope.py).

## Capacités et preuves

| Domaine | Différence documentable | Limite conservée |
| --- | --- | --- |
| Solides 3D | Des décisions bornées reconnaissent la flexion nodale HEX20 regular-L2, le cas R4 à deux mots et l’unique déplacement vertical pondéré J7 HEX8-L1 16×2×2. Des gardes et diagnostics de moment et de géométrie sont présents. | Les échecs TET4-L3, HEX8-SRI et le moment R4 en précision simple subsistent. La route dynamique HEX8-L1 n’est pas déclarée. Le résultat J7 ne couvre aucun autre champ. |
| Coques | Des empreintes pour des plaques isotropes, la membrane et des témoins statiques et dynamiques MITC3/4 sont enregistrées. Les sorties nodales compatibles disposent de contrôles de repères. | Les routes génériques restent `EXPERIMENTAL_ROUTE`. Les défauts de cisaillement MITC3, la série Scordelis–Lo et les échecs B3/B4/B5 persistent. Le candidat #200 est exclu. La clôture Q3 est documentaire. |
| Dynamique | Des solveurs modaux bornés, dont des témoins de coques, disposent de gardes spécifiques. Les PR #212 et #216 ajoutent le correctif de provenance de l’harmonique réduite et une étude de convergence temporelle TET4 bornée. | La réduction harmonique et Newmark modal restent expérimentaux. Les `WARNING` de résidu et les limites de récupération restent applicables. La dynamique publique HEX8-L1 est `NOT_IMPLEMENTED`. Aucune convergence spatiale générale n’est établie. |
| Non-linéarité et contact | La continuation géométrique et les diagnostics numériques ont évolué. Le produit conserve les routes de lois et familles sous leurs gardes. | Aucun transfert générique de C48, de la plasticité finie ou du contact frictionnel. Les décisions de petits mouvements restent bornées et WP-C01 conserve `CLOSED_NEGATIVE`. |
| Matériaux et composites | Les contrôles et la traçabilité orthotrope ont évolué avec les routes accessibles. Les capacités des lois et des sections restent dépendantes de la famille et de l’analyse. | Les lois de point matériel et les calculs expérimentaux ne deviennent pas des analyses globales qualifiées. Aucune extension générale des composites n’est déduite des preuves de coques isotropes. |
| Post-traitement | Les contrôles de repères nodaux de coque et la restitution des champs de solides ont évolué. Les sorties VTU de coque exposent certains scalaires et masques de présence. | Les champs natifs distribués de coque conservent `NOT_VERIFIED_NATIVE_POST`. Les résultats reconstruits hors ligne ont un contrat propre. Les champs absents ne sont pas nuls. |

Voir le [registre des solides](../../docs/verification/0_3_0/solid3d-audit/README.md), [L03-A](../l03_a/REPORT.md), [L03-B1](../l03_b1/REPORT.md) et le [rapport Q3](https://github.com/emptiesvoid-cloud/QF_solver/blob/53549f5adc7d942da2cf270e37b2366a8585b5b3/research/l02_q3/SHELL_FINAL_REPORT.md). Q3 et sa décision Owner sont intégrés par #214. Les échecs et les limites cités dans les rapports restent applicables.

## Preuves intégrées et limites qui subsistent

La [PR #212](https://github.com/emptiesvoid-cloud/QF_solver/pull/212) est intégrée. Le rejeu harmonique corrigé couvre quatre fréquences TET4 sans amortissement. Le correctif de provenance de la wheel est dans la base finale. Le résultat `PASS_DISCRETE_HARMONIC_BENCHMARK` coexiste avec le blocage initial conservé et le `WARNING` natif. Efforts et réactions restent hors vérification native.

La [PR #216](https://github.com/emptiesvoid-cloud/QF_solver/pull/216) est intégrée. Le message Owner du 15 décembre clôt L03 pour 0.3.0 sur quatre verdicts bornés. `PASS_TRANSFER` J23, `PASS_ARCHIVED_MODAL_TRANSFER` du TET4, `PASS_DISCRETE_HARMONIC_BENCHMARK` sur quatre fréquences et `PASS_BOUNDED_TEMPORAL_CONVERGENCE` sur un TET4 non amorti à un degré de liberté. La source primaire est le message `01a27bb9-1f59-76c1-977e-af68fe3b16bb` dans le fil `01a27bb9-170b-7250-ba7f-c95e9cffdfd8`, sous le mandat « MANDAT — CLÔTURE L03 ET PRÉPARATION M2-A ». Les ordres observés vont de 1,9672 à 1,9991. Les trois pas raffinés dépassent le seuil absolu de résidu terminal et les audits restent `WARNING`. La convergence spatiale, les résonances mal conditionnées et la validation expérimentale restent hors de la clôture. La dynamique publique HEX8-L1 est `NOT_IMPLEMENTED`.

La [PR #215](https://github.com/emptiesvoid-cloud/QF_solver/pull/215) est intégrée et propose un succès borné pour quatre états de traction affine TET10 StVK. Le contrôle des coordonnées natives échoue historiquement de 33,54 mm au maximum et la récupération était `PARTIAL`. Le correctif L04-B-bis est documenté séparément ci-dessous. Le cas C48 non affine reste distinct, avec échec local entre trajectoires et défaut d’exactitude des quadratures natives.

La [PR #213](https://github.com/emptiesvoid-cloud/QF_solver/pull/213) est intégrée. L04-A préserve les observations globales historiques C48 et l’échec inter-trajectoires, ainsi que l’exactitude non atteinte des quadratures sur le champ P2 non affine. Ces pièces ne démontrent pas le transfert C48 vers le produit courant.

La [PR #218](https://github.com/emptiesvoid-cloud/QF_solver/pull/218) est intégrée. La décision Owner approuve `PASS_GAUSS_POINT_LOCALIZATION_FIX` pour les routes et familles contrôlées. La wheel candidate vérifie 24 sites terminaux et 96 positions sur quatre états, avec un écart maximal de 8,01 × 10⁻¹⁷ du diamètre pour une limite de 10⁻¹⁰. La matrice de régression couvre 20 combinaisons et 200 sites. Les autres champs comparés restent identiques. Le correctif est présent à la base `9dfe4cb`. La proposition `L04_RESEARCH_CLOSED_FOR_030` reste propositionnelle. Le `FAIL` historique de localisation avant correction et le `FAIL` Cauchy inter-trajectoires restent consignés. Le transfert C48 et la qualification générale du post-traitement restent `NOT_DEMONSTRATED`.

La [PR #214](https://github.com/emptiesvoid-cloud/QF_solver/pull/214) a intégré Q3 sous le verdict Owner `SHELL_RESEARCH_CLOSED_FOR_030`. Les trois contrôles GOV-030-C ont réussi sur sa tête synchronisée `b302aa3a` et la cible `cc1fa90c`. Cela n’accorde aucune qualification générale MITC3 ou MITC4. La [PR #217](https://github.com/emptiesvoid-cloud/QF_solver/pull/217) de R0-A est synchronisée localement sur la base de référence ; ses contrôles de gouvernance restent à attester sur sa tête publiée.

L04-B-bis dispose d’une approbation Owner pour la seule correction de localisation aux routes, éléments, configurations et sorties contrôlés. Aucune approbation Owner de clôture L04 n’est établie. `L04_RESEARCH_CLOSED_FOR_030` reste propositionnel. La clôture bornée L03 est approuvée séparément selon le mandat Owner du 15 décembre et les quatre verdicts cités ci-dessus.

Cette comparaison n’a lancé aucune résolution FEM. Les différences de code existantes ne sont pas des modifications de formulation réalisées par cet audit.
