# Écarts entre 0.2.12 et le candidat 0.3.0

La comparaison porte sur le tag `v0.2.12` et la base cible `77a92c88f8a85e94fdbf8f13ea2013d9db99a36a`. La cible a avancé à `6ec3203a7658fbe6335ae534a27b67b39ea28041` avec les dossiers L02-B3f et B4e. Les sources produit sous `src/solveur` restent identiques sur cet intervalle. Les preuves Q3 et les campagnes ouvertes sont recensées séparément. La présence d’un fichier ou d’une route à la cible ne transfère aucune qualification par elle-même.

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
| Dynamique | Des solveurs modaux bornés, dont des témoins de coques, disposent de gardes spécifiques. Des preuves L03 décrivent le transfert J23 et un mode simple avec un doublet TET4. | La réduction harmonique et Newmark modal étaient déjà expérimentaux en 0.2.12. Les `WARNING` de résidu et les limites de récupération restent applicables. Aucune convergence spatiale générale n’est établie. |
| Non-linéarité et contact | La continuation géométrique et les diagnostics numériques ont évolué. Le produit conserve les routes de lois et familles sous leurs gardes. | Aucun transfert générique de C48, de la plasticité finie ou du contact frictionnel. Les décisions de petits mouvements restent bornées et WP-C01 conserve `CLOSED_NEGATIVE`. |
| Matériaux et composites | Les contrôles et la traçabilité orthotrope ont évolué avec les routes accessibles. Les capacités des lois et des sections restent dépendantes de la famille et de l’analyse. | Les lois de point matériel et les calculs expérimentaux ne deviennent pas des analyses globales qualifiées. Aucune extension générale des composites n’est déduite des preuves de coques isotropes. |
| Post-traitement | Les contrôles de repères nodaux de coque et la restitution des champs de solides ont évolué. Les sorties VTU de coque exposent certains scalaires et masques de présence. | Les champs natifs distribués de coque conservent `NOT_VERIFIED_NATIVE_POST`. Les résultats reconstruits hors ligne ont un contrat propre. Les champs absents ne sont pas nuls. |

Voir le [registre des solides](../../docs/verification/0_3_0/solid3d-audit/README.md), [L03-A](../l03_a/REPORT.md), [L03-B1](../l03_b1/REPORT.md) et le [rapport Q3](https://github.com/emptiesvoid-cloud/QF_solver/blob/53549f5adc7d942da2cf270e37b2366a8585b5b3/research/l02_q3/SHELL_FINAL_REPORT.md). Le rapport Q3 décrit la clôture documentaire proposée à la tête #214 et les travaux de recherche non intégrés qu’il cite.

## Études séparées

La [PR #212](https://github.com/emptiesvoid-cloud/QF_solver/pull/212) rapporte un rejeu harmonique corrigé sur quatre fréquences TET4 sans amortissement. Le correctif de provenance de la wheel est absent de la base de cet audit. Le résultat `PASS_DISCRETE_HARMONIC_BENCHMARK` coexiste avec le blocage initial et le `WARNING` natif. Efforts et réactions restent hors vérification native.

La [PR #216](https://github.com/emptiesvoid-cloud/QF_solver/pull/216) propose un ordre temporel Newmark de 1,9672 à 1,9991 sur le seul TET4 L01 à un DDL libre. Les trois pas raffinés dépassent le seuil absolu de résidu terminal. Les audits restent `WARNING`. La convergence spatiale et les résonances mal conditionnées restent ouvertes.

La [PR #215](https://github.com/emptiesvoid-cloud/QF_solver/pull/215) propose un succès borné pour quatre états de traction affine TET10 StVK. Le contrôle des coordonnées natives échoue de 33,54 mm au maximum et la récupération reste `PARTIAL`. Le cas C48 non affine reste distinct, avec échec local entre trajectoires et défaut d’exactitude des quadratures natives. Les résultats des PR #212, #215 et #216 restent attachés à leurs identités. Leur intégration et les décisions de portée ne sont pas anticipées.

La [PR #218](https://github.com/emptiesvoid-cloud/QF_solver/pull/218) propose la correction de restitution des positions de référence des points d’intégration. La décision Owner approuve `PASS_GAUSS_POINT_LOCALIZATION_FIX` pour les routes et familles contrôlées. La wheel candidate vérifie 24 sites terminaux et 96 positions sur quatre états, avec un écart maximal de 8,01 × 10⁻¹⁷ du diamètre pour une limite de 10⁻¹⁰. La matrice de régression couvre 20 combinaisons et 200 sites. Les autres champs comparés restent identiques. Le correctif produit de cette branche est absent de la cible `6ec3203a`. La proposition `L04_RESEARCH_CLOSED_FOR_030` dépend de l’intégration conforme et conserve les échecs historiques de localisation et de Cauchy. Elle ne modifie pas la qualification générale du post-traitement.

Cette comparaison n’a lancé aucune résolution FEM. Les différences de code existantes ne sont pas des modifications de formulation réalisées par cet audit.
