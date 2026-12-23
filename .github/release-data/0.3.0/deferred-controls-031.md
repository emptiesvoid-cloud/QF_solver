# 0.3.1 — Contrôles engineering différés

## Statut et périmètre

Feuille de route prospective, sans autorisation d’exécution. La référence scientifique scellée pour cette analyse est le commit 593e6f339d1cc9b389c53a0d55e723ba4cd156b7 et son arbre 5c20d0556afb12e6458367ebaca2a6067fab78aa. Le commit de fusion historique e869dd4e2b18c12b87a8a9c7873aabb7c4b32f31 est distinct. Toute future source 0.3.1 devra avoir sa propre identité et un examen documenté du transfert de chaque preuve.

Les reçus locaux de la source scellée établissent des contrôles partiels. Ils ne constituent pas une réussite du workflow engineering GitHub, une qualification nouvelle, un certificat, ni une validation du gate de publication actuel. Les critères, profils, exclusions, qualifications et résultats historiques restent inchangés. Aucun prélèvement sur M2-J, aucune étude HCT3 ou MITC4D supplémentaire, aucune publication ou modification des protections ne découle de ce document.

## Éléments déjà établis

- Le contrôle WP14 ciblé a réussi sur neuf cas avec les archives vérifiées. Il ne promeut pas le statut WP14.
- La commande complète MITC4 a réussi sur ses treize résultats, dont Scordelis-Lo. Les vérifications rapides partagent les douze premiers contrôles de la même implémentation. Les deux commandes rapides n’ont pas été lancées séparément et leurs codes de sortie propres ne sont pas prouvés.
- Le contrôle TET10 a réussi, y compris les comparaisons TET4 locales exigées par son implémentation. La compilation des 1 982 fichiers Python inventoriés a réussi avec cache isolé. Ces résultats ne valent pas réussite de la suite pytest.
- Les contrôles documentaires et de packaging nommés ont des reçus partiels. Les quatre contrôles documentaires repris ont réussi avec les quatre PDF historiques vérifiés, projetés en lecture seule et avec redirection du cache de la fixture. La première exécution conserve son FAIL PDF, ses trois ERROR de fixture et ses quatre SKIPPED. Le succès sous overlay ne prouve pas le même résultat dans un checkout nu.
- Les douze tests packaging logiciels ont réussi individuellement. Le test de résolution explicite du solveur n’a pas été relancé dans ce lot. Les rapports #222 restent des preuves de leurs sélections et environnements propres.

Les reçus et leurs empreintes sont conservés dans le dossier de preuves PR222_ACTUAL_MAIN_PUSH. Le fichier engineering-partial-state.json regroupe les résultats locaux. Le reçu docs-recovery-result.json décrit l’overlay et les résultats des quatre reprises. Les originaux docs-only-bounded-result et docs-packaging-bounded-result conservent leurs résultats initiaux.

## Contrôles à traiter avant toute conclusion engineering complète

### Profil engineering

La commande historique est « python qf_solver.py verify-all --profile engineering ». Ses sous-commandes restent distinctes. La sélection pytest suivante n’a pas été exécutée dans son intégralité.

    python -m pytest --ignore=tests/documentation -m "not benchmark and not large and not evidence"

Elle couvre unit, integration et verification. Le succès de la sélection logicielle #222 ne suffit pas à démontrer l’ensemble. Le reçu historique #222 rapporte 5 129 PASS et 9 SKIPPED pour unit et integration, sur sa sélection et son environnement. Les neuf omissions de cette campagne restent distinctes des neuf omissions autorisées du catalogue de référence. Les tests de verification sont inventoriés plus bas. Les fonctions paramétrées, les hooks de collection et les dépendances facultatives doivent être résolus sur la source exacte avant toute exécution.

L’audit statique identifie 318 fonctions candidates dans tests/verification après exclusion de 39 fonctions de modules de preuves optionnelles, 34 fonctions marquées benchmark, large ou evidence, et 16 fonctions de preuves optionnelles. Ce compte n’est pas un décompte de cas pytest collectés. Certaines fonctions peuvent lancer des campagnes et les identifiants paramétrés restent à établir. Les neuf contrôles WP14 locaux constituent un parcours ciblé distinct. La liste statique complète figure en annexe.

Les commandes python qf_solver.py verify --quick et python mitc4_solver.py verify --quick restent sans code de sortie propre. Une décision de transfert doit conserver les identités d’implémentation et les douze contrôles communs vérifiés par le contrôle complet. La compilation et verify-tet10 disposent des reçus locaux précités.

### Benchmarks contrôlés

La commande historique « python -m pytest -m benchmark » demeure NOT_RUN comme étape complète. Son nom couvre 24 sélections statiques, dont 11 paramètres du catalogue maillé et 13 autres fonctions de campagne. La liste exacte est fournie en annexe. Les marquages et dépendances optionnelles doivent être vérifiés lors de la collecte. Le postflambement dépend d’un résultat de flambement préexistant. Les études de maillage requièrent Gmsh. Un SKIPPED ne constitue pas un PASS.

Les onze descripteurs du catalogue comprennent des résolutions multiples. Les convergences membrane, torsion et poutre, les comparaisons de solveurs et les sensibilités J2 nécessitent un inventaire de sous-opérations et une enveloppe justifiable. Le nombre de descripteurs ne suffit pas à budgéter la campagne.

### Régénération documentaire

La commande historique « python scripts/build_docs.py --profile engineering » demeure NOT_RUN. Elle reconstruit les sorties générées et exécute des calculs imbriqués. Le catalogue qualification/campaign.json comporte les treize cas de l’annexe, soit douze résolutions et un contrôle de maillage. Les statuts attendus incluent un WARNING expérimental et un rejet FAIL de maillage intentionnel. Ils restent soumis aux critères originaux.

Le constructeur appelle aussi les exemples statiques, modaux, dynamiques, harmoniques et non linéaires, les contrôles de contact et de coque, le grand modèle, la campagne J2 TET10, les benchmarks maillés et les études de contenu technique. Il réinitialise docs/generated et docs/assets/generated. Les résultats historiques générés proviennent de cd107ec8f1d13996023dac2e4d83cb224f47fdb0. L’identité du catalogue ne démontre pas à elle seule une équivalence des solveurs. Il faut relier entrées, code, paramètres, critères et artefacts par cas avant de réutiliser une preuve. Toute régénération exige des écritures isolées et bornées. Le manifeste historique référence environ 1,1 Go de fichiers générés, sans mesure du pic requis.

### Contrôles Markdown et PDF

La commande historique « QF_SOLVER_RUN_EVIDENCE=1 python -m pytest tests/documentation » demeure NOT_RUN comme étape complète. Les résultats partiels couvrent uniquement les sélections nommées dans les reçus. Les quatre omissions constatées sont listées en annexe. Trois dépendent du corpus V&V optionnel et une des résultats de pagination PDF. Ne pas leur attribuer PASS.

Les tests test_open_owner_review_pdfs et test_owner_review_element_pack_pdf construisent des PDF dans des chemins du checkout. Ils restent hors de la reprise locale. Le premier requiert les résultats historiques MITC3 et le second écrit un dossier PDF de revue. Les sorties doivent être isolées et leurs sources vérifiées si ces tests sont retenus. Le test_docs_generation dispose d’un résultat historique #222 de 61 PASS et 2 SKIPPED. La réutilisation exige une vérification d’identité des entrées et dépendances. Les deux omissions concernent le corpus optionnel et le manifeste généré. Les autres contrôles documentaires manquants doivent être rapprochés par nodeid sans exécution scientifique implicite.

## Décisions et conditions d’entrée

Pour 0.3.1, préparer un inventaire de sélection effectif avec paramètres, motifs des omissions, versions des dépendances et empreintes des sources. Séparer les contrôles de lecture, les rendus et les calculs. Pour les calculs, préciser les budgets par opération, les pics mémoire et stockage, les sous-processus, les écritures et les preuves à conserver. Toute enveloppe doit être explicitement approuvée avant exécution. Le temps restant d’une enveloppe précédente ne constitue pas une autorisation.

Le gate actuel exige un workflow_dispatch réussi sur la source exacte de main, tentative 1, avec les trois jobs et leurs étapes nommées. Les reçus locaux n’y satisfont pas. Le vérificateur de référence contient encore une constante SOURCE historique. Toute nouvelle voie exige une politique et un vérificateur d’attestation examinés séparément, sans affaiblir les contrôles. Un changement de source impose de vérifier à nouveau les liens de preuve. Les restrictions G03, les limites de publication sélectionnée et les qualifications restent indépendantes.

## Annexe — omissions documentaires constatées

- tests/documentation/test_extended_element_dossiers.py::test_generated_pdf_page_counts_meet_the_controlled_minimum — SKIPPED, rapport output/pdf/dossier_technique_page_counts.json absent.
- tests/documentation/test_technical_content_closure.py::test_every_implemented_element_analysis_pair_has_an_explicit_oracle_decision — SKIPPED, corpus V&V optionnel absent.
- tests/documentation/test_technical_content_closure.py::test_documented_gaps_are_never_relabelled_as_mechanical_passes — SKIPPED, corpus V&V optionnel absent.
- tests/documentation/test_technical_content_closure.py::test_content_closure_publishes_tables_hashes_and_external_views — SKIPPED, corpus V&V optionnel absent.

## Annexe — campagne documentaire imbriquée

Les lignes suivantes décrivent les identités et résultats métier attendus de qualification/campaign.json. Elles ne représentent pas des résultats exécutés.

| Identité | Entrée | Mode | Profil | Attendu |
| --- | --- | --- | --- | --- |
| SOV-TET4-STATIC-001 | ../examples/tet4_static.json | solve | strict | PASS |
| SOV-TET4-COMPRESSION-001 | ../examples/tet4_compression.json | solve | strict | PASS |
| SOV-TET4-PRESSURE-001 | ../examples/tet4_pressure.json | solve | strict | PASS |
| SOV-TET4-BODY-FORCE-001 | ../examples/tet4_body_force.json | solve | strict | PASS |
| SOV-MITC4-STATIC-001 | ../examples/mitc4_shell_static.json | solve | strict | PASS |
| SOV-TET10-STATIC-001 | ../examples/tet10_static.json | solve | engineering | PASS |
| SOV-MODAL-TET4-001 | ../examples/tet4_modal_unit.json | solve | engineering | PASS |
| SOV-DYN-NEWMARK-001 | ../examples/tet4_transient_dynamic.json | solve | engineering | PASS |
| SOV-DYN-SDOF-001 | ../examples/tet4_dynamic_sdof_free_vibration.json | solve | engineering | PASS |
| SOV-HAR-DIRECT-001 | ../examples/tet4_harmonic_response.json | solve | engineering | PASS |
| SOV-HAR-SDOF-001 | ../examples/tet4_harmonic_sdof_response.json | solve | engineering | PASS |
| SOV-NL-EXPERIMENTAL-001 | ../examples/tet4_nonlinear_static.json | solve | engineering | WARNING |
| SOV-MESH-REJECT-001 | ../examples/invalid_inverted_tet4.json | check_mesh | strict | FAIL |

## Annexe — 24 sélections benchmark statiques différées

- `tests/verification/test_j2_methods_vnv.py::test_j2_nonlinear_methods_campaign_characterizes_all_methods`
- `tests/verification/test_j2_step_sensitivity_vnv.py::test_j2_step_sensitivity_campaign_passes`
- `tests/verification/test_j2_structural_vnv.py::test_j2_structural_cyclic_campaign_passes`
- `tests/verification/test_j2_unified_nonlinear_evidence.py::test_j2_mesh_sensitivity_campaign_is_reproducible`
- `tests/verification/test_meshed_benchmarks.py::test_controlled_meshed_benchmark_campaign[BM-BEAM2-CANTILEVER-001]`
- `tests/verification/test_meshed_benchmarks.py::test_controlled_meshed_benchmark_campaign[BM-DYN-CANTILEVER-001]`
- `tests/verification/test_meshed_benchmarks.py::test_controlled_meshed_benchmark_campaign[BM-NL-J2-BAR-001]`
- `tests/verification/test_meshed_benchmarks.py::test_controlled_meshed_benchmark_campaign[BM-SHL-COOK-001]`
- `tests/verification/test_meshed_benchmarks.py::test_controlled_meshed_benchmark_campaign[BM-SHL-PINCHED-001]`
- `tests/verification/test_meshed_benchmarks.py::test_controlled_meshed_benchmark_campaign[BM-SHL-SCORDELIS-001]`
- `tests/verification/test_meshed_benchmarks.py::test_controlled_meshed_benchmark_campaign[BM-SOL-CANTILEVER-001]`
- `tests/verification/test_meshed_benchmarks.py::test_controlled_meshed_benchmark_campaign[BM-SOL-TET10-LAME-001]`
- `tests/verification/test_meshed_benchmarks.py::test_controlled_meshed_benchmark_campaign[BM-SOL-TET4-MEMBRANE-001]`
- `tests/verification/test_meshed_benchmarks.py::test_controlled_meshed_benchmark_campaign[BM-SOL-TET4-PATCH-001]`
- `tests/verification/test_meshed_benchmarks.py::test_controlled_meshed_benchmark_campaign[BM-SOL-TET4-TORSION-001]`
- `tests/verification/test_mitc4_verification.py::test_full_reinforced_shear_locking_matrix_passes`
- `tests/verification/test_mitc4_verification.py::test_structural_convergence_includes_cook_64_by_64_review`
- `tests/verification/test_tet10_j2_structural_vnv.py::test_tet10_j2_structural_cyclic_campaign_uses_committed_hammer_states`
- `tests/verification/test_tet10_mass_modal_loads_vnv.py::test_tet10_mass_modal_loads_campaign_passes`
- `tests/verification/test_tet10_near_incompressible_vnv.py::test_tet10_near_incompressible_campaign_completes`
- `tests/verification/test_tet10_structural_convergence_vnv.py::test_tet10_structural_convergence_campaign_passes`
- `tests/verification/test_tet4_tl_buckling_vnv.py::test_tet4_total_lagrangian_buckling_campaign`
- `tests/verification/test_tet4_tl_postbuckling_vnv.py::test_tet4_total_lagrangian_postbuckling_campaign`
- `tests/verification/test_tet4_total_lagrangian_vnv.py::test_total_lagrangian_tet4_kernel_campaign_passes`

## Annexe — 318 fonctions verification candidates

Identifiants de base de l’audit statique. Ils ne sont pas des identifiants de paramètres collectés. Leur présence ne signifie pas que chaque fonction exécute un calcul ni qu’elle a été autorisée. Les contrôles WP14 déjà isolés ne sont pas ajoutés à cette liste.

- `tests/verification/test_028_beam2_discrete_dynamic_vnv.py::test_wp03b_machine_evidence_preserves_wp03a_and_declares_dynamic_scope`
- `tests/verification/test_028_beam2_discrete_dynamic_vnv.py::test_wp03b_dynamic_cases_pass_frozen_tolerances_and_replay`
- `tests/verification/test_028_beam2_discrete_vnv.py::test_wp03_machine_evidence_declares_bounded_scope_and_decisions`
- `tests/verification/test_028_beam2_discrete_vnv.py::test_wp03_analytic_cases_pass_frozen_tolerances_and_replay`
- `tests/verification/test_028_beam2_discrete_vnv.py::test_wp03_external_oracle_is_not_claimed`
- `tests/verification/test_028_hex8_buckling_vnv.py::test_wp06_keeps_hex8_buckling_not_qualified_and_reconciles_46`
- `tests/verification/test_028_hex8_buckling_vnv.py::test_wp06_frozen_gates_and_failed_closure_are_recorded`
- `tests/verification/test_028_hex8_buckling_vnv.py::test_wp06_primary_rows_have_internal_residual_and_kg_passes`
- `tests/verification/test_028_mitc_vnv.py::test_wp04_contract_classifies_unclosed_mitc3_dynamic_routes`
- `tests/verification/test_028_mitc_vnv.py::test_wp04_mitc3_static_replays_and_frozen_gates`
- `tests/verification/test_028_mitc_vnv.py::test_wp04_mitc4_static_replays_and_frozen_gates`
- `tests/verification/test_028_mitc_vnv.py::test_wp04_mitc4_modal_replays_and_preserves_failed_frozen_gate`
- `tests/verification/test_028_mitc_vnv.py::test_wp04_mitc4_newmark_replays_and_frozen_gates`
- `tests/verification/test_028_mitc_vnv.py::test_wp04_mitc4_harmonic_replays_and_frozen_gates`
- `tests/verification/test_028_wedge6_static_campaign.py::test_wp05_contract_evidence_and_matrix_are_bounded`
- `tests/verification/test_028_wedge6_static_campaign.py::test_wp05_replays_and_declared_verdicts_are_deterministic`
- `tests/verification/test_028_wedge6_static_campaign.py::test_wp05_current_elemental_face_and_geometry_gates_hold`
- `tests/verification/test_028_wedge6_static_campaign.py::test_wp05_external_artifact_is_independent_complete_and_not_rewritten`
- `tests/verification/test_028_wp03_owner_gate_final.py::test_wp03_owner_gate_pins_technical_evidence_and_finalizes_only_allowed_routes`
- `tests/verification/test_028_wp04_owner_gate_final.py::test_wp04_owner_gate_reconciles_all_source_combinations`
- `tests/verification/test_028_wp04_owner_gate_final.py::test_wp04_owner_gate_evidence_digests_and_scope_are_intact`
- `tests/verification/test_028_wp05_owner_gate_final.py::test_wp05_owner_gate_reconciles_all_source_combinations`
- `tests/verification/test_028_wp05_owner_gate_final.py::test_wp05_owner_gate_evidence_digests_and_scope_are_intact`
- `tests/verification/test_028_wp06b_hex8_buckling.py::test_wp06b_root_causes_and_frozen_policy_are_recorded`
- `tests/verification/test_028_wp06b_hex8_buckling.py::test_wp06b_repeated_sparse_solves_are_exactly_replayable`
- `tests/verification/test_028_wp06b_hex8_buckling.py::test_wp06b_invalid_orientation_is_rejected_and_primary_gates_remain_failed`
- `tests/verification/test_028_wp06b_hex8_buckling.py::test_wp06b_preserves_wp06_and_global_maturity_state`
- `tests/verification/test_028_wp07_mixed_static.py::test_wp07_contract_is_frozen_and_owner_gated`
- `tests/verification/test_028_wp07_mixed_static.py::test_wp07_all_campaign_gates_and_replays_pass`
- `tests/verification/test_028_wp07_mixed_static.py::test_wp07_runtime_pairwise_import_and_failure_contract`
- `tests/verification/test_028_wp07_owner_gate_final.py::test_wp07_owner_gate_approves_only_the_bounded_mixed_workflow`
- `tests/verification/test_028_wp07_owner_gate_final.py::test_wp07_owner_gate_preserves_the_46_combination_registry`
- `tests/verification/test_028_wp08_mixed_modal.py::test_wp08_contract_is_frozen_and_keeps_the_mixed_registry_separate`
- `tests/verification/test_028_wp08_mixed_modal.py::test_wp08_pairwise_campaign_passes_but_refinement_blocks_candidate`
- `tests/verification/test_028_wp08_mixed_modal.py::test_wp08_modal_interface_and_failure_contracts_pass`
- `tests/verification/test_028_wp08b_mixed_modal.py::test_wp08b_preserves_wp08_and_freezes_a_separate_follow_up_contract`
- `tests/verification/test_028_wp08b_mixed_modal.py::test_wp08b_full_chain_preserves_the_domain_and_refinement_gates_pass`
- `tests/verification/test_028_wp08b_mixed_modal.py::test_wp08b_bounded_candidate_gates_and_integrity_pass`
- `tests/verification/test_028_wp08b_owner_gate_final.py::test_wp08b_owner_gate_closes_only_the_bounded_mixed_modal_workflow`
- `tests/verification/test_028_wp08b_owner_gate_final.py::test_wp08b_owner_gate_preserves_the_original_gate_and_evidence`
- `tests/verification/test_028_wp08b_owner_gate_final.py::test_wp08b_owner_gate_reconciles_the_registry_without_adding_a_mixed_record`
- `tests/verification/test_028_wp09_pyramid5.py::test_wp09_contract_precedes_the_feasibility_campaign`
- `tests/verification/test_028_wp09_pyramid5.py::test_pyramid5_elemental_mathematical_gates_pass`
- `tests/verification/test_028_wp09_pyramid5.py::test_pyramid5_geometry_rejects_the_bounded_invalid_cases`
- `tests/verification/test_028_wp09_pyramid5.py::test_pyramid5_patch_load_import_and_transition_gates_pass`
- `tests/verification/test_028_wp09_pyramid5.py::test_wp09_replays_are_exact_and_no_maturity_is_promoted`
- `tests/verification/test_028_wp10_hex8_sri.py::test_wp10_contract_is_predeclared_and_standard_hex8_is_excluded`
- `tests/verification/test_028_wp10_hex8_sri.py::test_wp10_campaign_gates_gain_and_replays_pass`
- `tests/verification/test_028_wp10_hex8_sri.py::test_wp10_matrix_keeps_candidate_out_of_public_maturity`
- `tests/verification/test_028_wp10_owner_gate_final.py::test_wp10_owner_gate_approves_only_separate_experimental_scope`
- `tests/verification/test_028_wp10_owner_gate_final.py::test_wp10_owner_gate_preserves_historical_integrity`
- `tests/verification/test_028_wp11_mixed_large.py::test_wp11_mandatory_pack_passes_without_expanding_scope`
- `tests/verification/test_028_wp11_mixed_large.py::test_wp11_matrix_preserves_bounded_claim_and_integrity`
- `tests/verification/test_028_wp11b_hex8_buckling_experimental.py::test_wp11b_is_experimental_candidate_only`
- `tests/verification/test_028_wp11b_hex8_buckling_experimental.py::test_wp11b_preserves_wp06_failures_and_integrity`
- `tests/verification/test_028_wp11b_owner_gate_final.py::test_wp11b_owner_gate_approves_only_experimental_scope`
- `tests/verification/test_028_wp11b_owner_gate_final.py::test_wp11b_reconciles_46_and_preserves_wp06_records`
- `tests/verification/test_028_wp13_02b12_contract_compliance.py::test_b12_evidence_schema_and_contract_metrics_are_machine_checked`
- `tests/verification/test_028_wp13_02b12_contract_compliance.py::test_b12_archives_fit_coefficients_and_replay_step_iterations`
- `tests/verification/test_028_wp13_02b12_contract_compliance.py::test_b12_failure_contract_reports_real_variant_execution_and_blockers`
- `tests/verification/test_028_wp13_02b12_contract_compliance.py::test_b12_keeps_distinct_historical_records`
- `tests/verification/test_028_wp13_02b12b_validation_fix.py::test_b12b_manifest_is_valid_and_distinct`
- `tests/verification/test_028_wp13_02b12b_validation_fix.py::test_b12b_three_blockers_and_valid_controls_pass`
- `tests/verification/test_028_wp13_02b12b_validation_fix.py::test_b12_historical_manifest_is_unchanged`
- `tests/verification/test_028_wp13_02b15_residual_normalization.py::test_b15_schema_and_source_digests_are_valid`
- `tests/verification/test_028_wp13_02b15_residual_normalization.py::test_b15_histories_use_fstar_and_replay_arrays_match`
- `tests/verification/test_028_wp13_02b15_residual_normalization.py::test_schema_rejects_old_b13_and_variable_denominator_evidence`
- `tests/verification/test_028_wp13_02b15_residual_normalization.py::test_iterations_and_history_records_are_preserved`
- `tests/verification/test_028_wp13_02b2_evidence_closure.py::test_wp13_02b2_preserves_contract_and_records_ambiguity`
- `tests/verification/test_028_wp13_02b2_evidence_closure.py::test_wp13_02b2_archive_contains_all_levels_and_full_replays`
- `tests/verification/test_028_wp13_02b2_evidence_closure.py::test_wp13_02b2_replays_interface_energy_and_failure_contract_are_archived`
- `tests/verification/test_028_wp13_02b5_newmark_v2.py::test_wp13_02b5_contract_and_prechecks_are_frozen`
- `tests/verification/test_028_wp13_02b5_newmark_v2.py::test_wp13_02b5_acceptance_convergence_and_interfaces_are_archived`
- `tests/verification/test_028_wp13_02b5_newmark_v2.py::test_wp13_02b5_archive_and_replays_are_integrity_checked`
- `tests/verification/test_028_wp13_02b5_newmark_v2.py::test_wp13_02b5_failure_contract_failure_is_explicit`
- `tests/verification/test_028_wp13_02b7_newmark_v2.py::test_wp13_02b7_contract_prechecks_and_history_are_preserved`
- `tests/verification/test_028_wp13_02b7_newmark_v2.py::test_wp13_02b7_convergence_acceptance_and_interface_gates_pass`
- `tests/verification/test_028_wp13_02b7_newmark_v2.py::test_wp13_02b7_archive_oracle_replays_and_failure_contract`
- `tests/verification/test_028_wp13_02b9_harness.py::test_b9_reads_replay_and_history_fields_from_frozen_contract`
- `tests/verification/test_028_wp13_02b9_harness.py::test_b9_executes_all_failure_categories_through_runtime`
- `tests/verification/test_028_wp13_02b9_harness.py::test_b9_continuity_is_derived_from_family_fields`
- `tests/verification/test_028_wp13_02b9_harness.py::test_b9_replay_comparator_covers_full_contract_fields`
- `tests/verification/test_028_wp13_02b9_harness.py::test_b9_conditioning_prechecks_execute_against_contract`
- `tests/verification/test_028_wp13_02b_mixed_newmark.py::test_wp13_02b_evidence_preserves_frozen_contract_and_scope`
- `tests/verification/test_028_wp13_02b_mixed_newmark.py::test_wp13_02b_fine_levels_and_replays_pass_without_promotion`
- `tests/verification/test_028_wp13_02c2_harmonic_harness.py::test_c2_positive_evidence_schema_and_old_campaign_negative_guard`
- `tests/verification/test_028_wp13_02c2_harmonic_harness.py::test_interface_collection_is_independent_and_energy_formula_is_fixed`
- `tests/verification/test_028_wp13_02c2_harmonic_harness.py::test_replay_comparator_covers_interface_and_status_fields`
- `tests/verification/test_028_wp13_02c2_harmonic_harness.py::test_failure_cases_require_strict_provenance_matches`
- `tests/verification/test_028_wp13_02c2_harmonic_harness.py::test_provenance_modal_coordinate_and_archive_are_complete`
- `tests/verification/test_028_wp13_02c3_harmonic_final.py::test_c3_schema_and_contract_freeze_are_valid`
- `tests/verification/test_028_wp13_02c3_harmonic_final.py::test_exact_frequency_grid_oracle_and_all_numerical_gates_pass`
- `tests/verification/test_028_wp13_02c3_harmonic_final.py::test_independent_interface_evidence_uses_contract_energy_product`
- `tests/verification/test_028_wp13_02c3_harmonic_final.py::test_modal_replay_failure_and_archive_evidence_are_complete`
- `tests/verification/test_028_wp13_02c3_harmonic_final.py::test_historical_c_and_c2_records_are_unchanged`
- `tests/verification/test_028_wp13_02c5_pipeline.py::test_literal_energy_formula_and_components`
- `tests/verification/test_028_wp13_02c5_pipeline.py::test_actual_failure_inputs_are_executed_and_strictly_serialized`
- `tests/verification/test_028_wp13_02c5_pipeline.py::test_pipeline_freeze_and_c4_record`
- `tests/verification/test_028_wp13_02c5_pipeline.py::test_modal_projection_is_in_pipeline_and_replay_has_no_synthetic_fields`
- `tests/verification/test_028_wp13_02c5_pipeline.py::test_c3_manifest_is_rejected_by_semantic_c5_validator`
- `tests/verification/test_028_wp13_02c5_pipeline.py::test_positive_schema_fixture_is_valid_and_negative_mutations_fail`
- `tests/verification/test_028_wp13_02c5_pipeline.py::test_each_c5_semantic_negative_guard_is_active`
- `tests/verification/test_028_wp13_02c6b_sequence.py::test_valid_candidate_promotes_only_after_both_validations`
- `tests/verification/test_028_wp13_02c6b_sequence.py::test_invalid_candidate_does_not_claim_final_validity`
- `tests/verification/test_028_wp13_02c6b_sequence.py::test_semantic_failure_has_no_qualified_manifest`
- `tests/verification/test_028_wp13_02c6b_sequence.py::test_failure_contract_failure_is_recorded_without_qualification`
- `tests/verification/test_028_wp13_02c6b_sequence.py::test_replay_failure_is_recorded_without_qualification`
- `tests/verification/test_028_wp13_02c6b_sequence.py::test_freeze_mismatch_is_blocked`
- `tests/verification/test_028_wp13_02c6b_sequence.py::test_final_manifest_and_npz_are_write_once`
- `tests/verification/test_028_wp13_02c6b_sequence.py::test_c6_partial_evidence_and_status_record_are_preserved`
- `tests/verification/test_028_wp13_02c6b_sequence.py::test_c6c_prospective_digest_is_not_the_old_c5_digest`
- `tests/verification/test_028_wp13_02c_mixed_harmonic.py::test_wp13_02c_contract_is_frozen_and_machine_readable`
- `tests/verification/test_028_wp13_02c_mixed_harmonic.py::test_wp13_02c_connected_harmonic_gates_and_interfaces_pass`
- `tests/verification/test_028_wp13_02c_mixed_harmonic.py::test_wp13_02c_archive_replays_and_real_failure_cases`
- `tests/verification/test_additional_owner_review_evidence.py::test_controlled_additional_contact_models_pass`
- `tests/verification/test_additional_owner_review_evidence.py::test_controlled_code_aster_contact_curves_pass_after_refinement`
- `tests/verification/test_additional_owner_review_evidence.py::test_controlled_ten_thousand_element_contact_confirmation_passes`
- `tests/verification/test_additional_owner_review_evidence.py::test_controlled_additional_orthotropic_stress_cases_pass`
- `tests/verification/test_code_aster_beam2_modal_vnv.py::test_code_aster_beam2_modal_matches_qf_solver`
- `tests/verification/test_code_aster_beam2_newmark_vnv.py::test_code_aster_beam2_newmark_matches_qf_solver`
- `tests/verification/test_code_aster_beam2_transverse_vnv.py::test_code_aster_beam2_transverse_matches_qf_solver`
- `tests/verification/test_code_aster_beam2_vnv.py::test_code_aster_beam2_matches_qf_solver`
- `tests/verification/test_code_aster_contact_folded_search_vnv.py::test_code_aster_autonomous_folded_search_matches_qf_patch`
- `tests/verification/test_code_aster_contact_folded_vnv.py::test_code_aster_folded_final_normal_matches_qf_solver`
- `tests/verification/test_code_aster_contact_tet4_vnv.py::test_code_aster_tet4_master_contact_matches_qf_solver`
- `tests/verification/test_code_aster_contact_vnv.py::test_code_aster_unilateral_contact_matches_qf_solver`
- `tests/verification/test_code_aster_discrete_vnv.py::test_code_aster_discrete_matches_qf_solver`
- `tests/verification/test_code_aster_friction_contact_vnv.py::test_code_aster_saturated_sliding_matches_qf_solver`
- `tests/verification/test_code_aster_j2_vnv.py::test_controlled_code_aster_j2_digest_passes`
- `tests/verification/test_code_aster_mitc3_dynamic_vnv.py::test_code_aster_mitc3_dynamics_matches_qf_solver`
- `tests/verification/test_code_aster_rbe_vnv.py::test_code_aster_rbe2_matches_qf_solver`
- `tests/verification/test_code_aster_tet10_dynamic_vnv.py::test_code_aster_tet10_dynamics_matches_qf_solver`
- `tests/verification/test_code_aster_tet4_dynamic_vnv.py::test_code_aster_tet4_dynamics_matches_qf_solver`
- `tests/verification/test_composite_analytic_vnv.py::test_composite_analytical_campaign_passes_and_writes_review_artifacts`
- `tests/verification/test_composite_conical_cutout_vnv.py::test_composite_conical_cutout_has_projected_laminate_and_valid_mesh`
- `tests/verification/test_composite_conical_cutout_vnv.py::test_composite_conical_cutout_campaign_publishes_evidence`
- `tests/verification/test_composite_curved_assembly_vnv.py::test_composite_curved_assembly_campaign_passes`
- `tests/verification/test_composite_ply_stress_vnv.py::test_composite_ply_stress_campaign_passes`
- `tests/verification/test_composite_structural_vnv.py::test_composite_structural_convergence_campaign_passes`
- `tests/verification/test_contact_additional_models_vnv.py::test_three_additional_contact_models_pass`
- `tests/verification/test_contact_deformable_master_vnv.py::test_elastic_master_contact_matches_closed_form_and_writes_evidence`
- `tests/verification/test_contact_master_surface_vnv.py::test_master_surface_selection_is_closed_form_and_reviewable`
- `tests/verification/test_contact_tet4_master_vnv.py::test_tet4_master_face_contact_matches_separate_compliance_reference`
- `tests/verification/test_dynamic_family_campaign.py::test_linear_dynamic_family_campaign_is_reproducible`
- `tests/verification/test_frictional_contact_structural_vnv.py::test_frictional_structural_contact_refinement_is_reviewable`
- `tests/verification/test_frictional_contact_vnv.py::test_frictional_contact_block_matches_the_regularized_analytical_solution`
- `tests/verification/test_frictional_contact_vnv.py::test_frictional_contact_campaign_writes_a_reviewable_json_and_markdown`
- `tests/verification/test_frictionless_contact_structural_vnv.py::test_structural_tet4_contact_refinement_is_closed_convergent_and_reviewable`
- `tests/verification/test_g08_comparison_case.py::test_g08_before`
- `tests/verification/test_g08_comparison_case.py::test_g08_after`
- `tests/verification/test_j2_material_vnv.py::test_j2_uniaxial_reports_absent_abaqus_reference_without_fabrication`
- `tests/verification/test_j2_unified_nonlinear_evidence.py::test_j2_unified_nonlinear_digest_keeps_bounded_scope`
- `tests/verification/test_j2_unified_nonlinear_evidence.py::test_j2_gate_status_does_not_claim_release_closure`
- `tests/verification/test_j2_unified_nonlinear_evidence.py::test_robustness_digest_is_internal_and_keeps_external_gate_open`
- `tests/verification/test_j2_unified_nonlinear_evidence.py::test_rqg08_external_j2_correlation_is_archived_and_bounded`
- `tests/verification/test_j2_unified_nonlinear_evidence.py::test_rqg08_hex20_mesh_uses_validated_code_aster_connectivity`
- `tests/verification/test_m4_coulomb_ramps.py::test_instrumented_m4_coulomb_ramp`
- `tests/verification/test_mitc3_campaign.py::test_mitc3_quick_campaign_generates_reviewable_evidence`
- `tests/verification/test_mitc3_dynamic_extended_vnv.py::test_extended_mitc3_dynamic_campaign_passes`
- `tests/verification/test_mitc3_dynamic_extended_vnv.py::test_extended_mitc3_dynamic_writer_emits_reports_and_figures`
- `tests/verification/test_mitc3_laminate_dynamic_vnv.py::test_mitc3_laminate_dynamic_campaign_passes_internal_invariants`
- `tests/verification/test_mitc3_laminate_dynamic_vnv.py::test_mitc3_laminate_dynamic_evidence_is_complete`
- `tests/verification/test_mitc3_refined.py::test_refined_shell_meshes_preserve_expected_counts_and_ratios`
- `tests/verification/test_mitc3_temporal_refinement.py::test_mitc3_temporal_refinement_passes_at_80_160_320`
- `tests/verification/test_mitc3_temporal_refinement.py::test_mitc3_temporal_refinement_rejects_insufficient_levels`
- `tests/verification/test_mitc3_temporal_refinement.py::test_mitc3_temporal_refinement_writes_complete_bundle`
- `tests/verification/test_mitc4_conical_cutout_vnv.py::test_conical_cutout_facets_are_planar_and_mesh_is_accepted`
- `tests/verification/test_mitc4_conical_cutout_vnv.py::test_conical_cutout_campaign_publishes_convergence_evidence`
- `tests/verification/test_mitc4_harmonic_condensation_vnv.py::test_harmonic_condensation_matches_full_complex_system`
- `tests/verification/test_mitc4_harmonic_vnv.py::test_mitc4_harmonic_matches_modal_closed_form_and_static_limit`
- `tests/verification/test_mitc4_laminate_dynamic_vnv.py::test_mitc4_laminate_dynamic_campaign_proves_internal_consistency`
- `tests/verification/test_mitc4_laminate_dynamic_vnv.py::test_mitc4_one_ply_orthotropic_case_passes_internal_dynamic_checks`
- `tests/verification/test_mitc4_lot07_archived_evidence.py::test_archived_payload_hashes_are_consistent`
- `tests/verification/test_mitc4_lot07_archived_evidence.py::test_archived_partition_supports_and_native_reduction`
- `tests/verification/test_mitc4_lot07_archived_evidence.py::test_archived_algebraic_verdicts_preserve_the_known_failure`
- `tests/verification/test_mitc4_lot07_archived_evidence.py::test_archived_analytic_errors_and_prospective_scope`
- `tests/verification/test_mitc4_lot07_archived_evidence.py::test_archived_20mm_three_level_refinement_is_monotone`
- `tests/verification/test_mitc4_lot07_archived_evidence.py::test_archived_fine_2mm_precision_pass_does_not_override_residual_fail`
- `tests/verification/test_mitc4_lot07_archived_evidence.py::test_public_manifest_binds_all_selected_original_files`
- `tests/verification/test_mitc4_lot07_archived_evidence.py::test_public_decision_preserves_the_scope_and_four_failures`
- `tests/verification/test_mitc4_modal_extended.py::test_folded_shell_has_six_correlated_rigid_modes`
- `tests/verification/test_mitc4_modal_extended.py::test_curved_distorted_shell_modal_invariants_pass`
- `tests/verification/test_mitc4_modal_extended.py::test_sparse_modal_solver_matches_dense_and_scales`
- `tests/verification/test_mitc4_modal_extended.py::test_independent_review_stays_unsigned_until_an_external_reviewer_acts`
- `tests/verification/test_mitc4_modal_plate_vnv.py::test_repeated_modes_are_compared_as_an_invariant_subspace`
- `tests/verification/test_mitc4_modal_plate_vnv.py::test_mitc4_plate_first_four_modes_converge_to_navier_reference`
- `tests/verification/test_mitc4_modal_vnv.py::test_mitc4_modal_cantilever_converges_to_slender_beam_reference`
- `tests/verification/test_mitc4_newmark_extended_vnv.py::test_mitc4_newmark_damped_and_forced_histories_converge_quadratically`
- `tests/verification/test_mitc4_newmark_operational_vnv.py::test_newmark_operational_study_passes`
- `tests/verification/test_mitc4_newmark_operational_vnv.py::test_newmark_operational_evidence_is_complete`
- `tests/verification/test_mitc4_newmark_vnv.py::test_mitc4_newmark_converges_at_second_order_on_verified_mode`
- `tests/verification/test_mitc4_orthotropic_curved_dynamic_vnv.py::test_curved_one_ply_modal_newmark_harmonic_passes`
- `tests/verification/test_mitc4_orthotropic_static_vnv.py::test_one_ply_orthotropic_static_campaign_passes`
- `tests/verification/test_mitc4_verification.py::test_existing_mitc4_quick_verification_passes`
- `tests/verification/test_mitc4_verification.py::test_reinforced_shear_locking_acceptance_on_reduced_matrix`
- `tests/verification/test_mitc4_verification.py::test_drilling_scale_has_a_stable_response_plateau`
- `tests/verification/test_orthotropic_completion_vnv.py::test_orthotropic_isotropic_performance_campaign_passes`
- `tests/verification/test_orthotropic_large_static_vnv.py::test_orthotropic_large_static_campaign_passes`
- `tests/verification/test_orthotropic_modal_newmark_vnv.py::test_orthotropic_modal_newmark_internal_campaign_passes`
- `tests/verification/test_orthotropic_singularity_controlled_vnv.py::test_controlled_orthotropic_singular_stress_digest_passes`
- `tests/verification/test_orthotropic_solid_vnv.py::test_orthotropic_solid_kernel_campaign_passes`
- `tests/verification/test_robustness_common_benchmark_vnv.py::test_common_global_benchmark_runs_same_history_on_all_elements`
- `tests/verification/test_robustness_distorted_hex_vnv.py::test_distorted_hex8_and_hex20_keep_positive_jacobians_and_finite_plastic_response`
- `tests/verification/test_robustness_newton_rate_vnv.py::test_newton_rate_evidence_records_iterations_and_residuals`
- `tests/verification/test_robustness_solid_matrix_vnv.py::test_common_j2_element_matrix_covers_all_four_solid_families`
- `tests/verification/test_tet10_geometry_quadrature_vnv.py::test_tet10_geometry_quadrature_campaign_passes`
- `tests/verification/test_tet10_verification.py::test_tet10_mechanical_verification_campaign_passes`
- `tests/verification/test_tet4_total_lagrangian_assembly_vnv.py::test_structured_assembly_has_expected_size_and_positive_orientation`
- `tests/verification/test_tet4_total_lagrangian_assembly_vnv.py::test_assembled_patch_and_rotation_invariants_on_192_elements`
- `tests/verification/test_tet4_total_lagrangian_assembly_vnv.py::test_reference_error_is_normalized_by_the_reference_value`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b01_b04_tet4_objectivity`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b05_b08_hex8_objectivity`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b09_b12_tet4_affine_patch`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b13_b16_hex8_affine_patch`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b17_b19_tet4_energy_gradient`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b20_b22_hex8_energy_gradient`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b23_b26_tet4_tangent`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b27_b30_hex8_tangent`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b31_accepted_state_observer_runs_only_after_acceptance`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b32_rejected_trial_is_not_captured_by_accepted_state_observer`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b33_accepted_snapshots_are_detached_from_later_trial_mutation`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b34_b37_tet4_accepted_path_work`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b38_b41_hex8_accepted_path_work`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b42_historical_wp13_11_work_value_is_immutable`
- `tests/verification/test_wp04_b_geometric_identities.py::test_b43_mechanics_evidence_is_deterministic_on_replay`
- `tests/verification/test_wp04_c1_tet4_mesh_diagnosis.py::test_c1_original_failure_reproduces_exactly`
- `tests/verification/test_wp04_c1_tet4_mesh_diagnosis.py::test_c1_linear_and_nonlinear_share_refinement_direction`
- `tests/verification/test_wp04_c1_tet4_mesh_diagnosis.py::test_c1_load_and_mesh_audits_are_invariant`
- `tests/verification/test_wp04_c1_tet4_mesh_diagnosis.py::test_c1_preserves_the_failed_gate`
- `tests/verification/test_wp04_c1_tet4_mesh_diagnosis.py::test_c1_nonuniform_order_requires_five_levels`
- `tests/verification/test_wp04_c1_tet4_mesh_diagnosis.py::test_c1_alternate_body_diagonal_is_a_bounded_bias_audit`
- `tests/verification/test_wp04_c1_tet4_mesh_diagnosis.py::test_c1_write_controlled_diagnostic_evidence`
- `tests/verification/test_wp04_c2_tet4_requalification.py::test_c2_contract_is_frozen_before_results`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c01_campaign_definition_is_frozen_before_results`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c02_c04_tet4_mesh_structural_solves`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c06_mesh_reaction_convergence`
- `tests/verification/test_wp04_c_tet4_structural.py::test_historical_coarse_campaign_live_mesh_gates_remain_failed`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c09_deformation_envelope_across_meshes`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c10_c12_small_load_levels`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c13_nonlinear_displacement_converges_to_linear_limit`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c14_nonlinear_reaction_converges_to_linear_limit`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c15_c17_direct_force_equilibrium`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c18_c20_direct_moment_equilibrium`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c21_c24_load_step_runs`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c25_final_equilibrium_is_load_step_stable`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c26_c28_independent_replay_runs`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c29_replay_numerical_comparison`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c30_replay_semantic_digest_comparison`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c31_stress_sampling_region_is_fixed_across_refinements`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c32_no_singular_zone_stress_is_used`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c33_invalid_geometry_material_and_unconstrained_fail_deterministically`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c34_impossible_convergence_fails_deterministically`
- `tests/verification/test_wp04_c_tet4_structural.py::test_c35_nonfinite_state_fails_explicitly_and_deterministically`
- `tests/verification/test_wp04_d_hex8_structural.py::test_hex8_contract_is_frozen_before_structural_results`
- `tests/verification/test_wp04_d_hex8_structural.py::test_required_hex8_meshes_and_consistent_load_are_recorded`
- `tests/verification/test_wp04_d_hex8_structural.py::test_h2_to_h3_passes_the_frozen_mesh_thresholds_without_h4`
- `tests/verification/test_wp04_d_hex8_structural.py::test_hex8_equilibrium_and_deformation_envelope_pass_for_required_meshes`
- `tests/verification/test_wp04_d_hex8_structural.py::test_h1_replay_matches_required_observables_and_accepted_path`
- `tests/verification/test_wp04_d_hex8_structural.py::test_hex8_telemetry_is_immediate_flush_jsonl_with_no_fallbacks`
- `tests/verification/test_wp04_d_hex8_structural.py::test_small_load_support_is_retained_as_explicit_campaign_evidence`
- `tests/verification/test_wp05_cd_structural_harness.py::test_frozen_structural_contract_values`
- `tests/verification/test_wp05_cd_structural_harness.py::test_machine_readable_contract_is_valid_and_pending_structural_execution`
- `tests/verification/test_wp05_cd_structural_harness.py::test_frozen_benchmark_mesh_levels_and_counts`
- `tests/verification/test_wp05_cd_structural_harness.py::test_h1_generation_is_deterministic_and_qualitatively_valid`
- `tests/verification/test_wp05_cd_structural_harness.py::test_load_and_reference_volume_are_mesh_independent`
- `tests/verification/test_wp05_cd_structural_harness.py::test_consistent_traction_is_physically_equivalent_across_families_and_levels`
- `tests/verification/test_wp05_cd_structural_harness.py::test_consistent_traction_is_not_equal_node_heuristic`
- `tests/verification/test_wp05_cd_structural_harness.py::test_force_and_moment_equilibrium_evaluator_checks_all_components`
- `tests/verification/test_wp05_cd_structural_harness.py::test_observable_extraction_and_deformation_envelope_are_explicit`
- `tests/verification/test_wp05_cd_structural_harness.py::test_replay_checker_is_deterministic_and_uses_frozen_tolerance`
- `tests/verification/test_wp05_cd_structural_harness.py::test_complete_replay_checks_vectors_history_and_exact_newton_count`
- `tests/verification/test_wp05_cd_structural_harness.py::test_h2_to_h3_threshold_evaluator_is_explicit_and_fail_closed`
- `tests/verification/test_wp05_cd_structural_harness.py::test_nonfinite_observable_input_is_rejected`
- `tests/verification/test_wp05_cd_structural_harness.py::test_sampling_region_rejects_missing_physical_samples`
- `tests/verification/test_wp05_cd_structural_harness.py::test_sampling_requires_reference_coordinates_and_reference_measure`
- `tests/verification/test_wp05_stress_window_candidate.py::test_candidate_contract_preserves_inputs_and_frozen_stress_limit`
- `tests/verification/test_wp05_stress_window_candidate.py::test_exact_candidate_window_has_the_declared_reference_volume`
- `tests/verification/test_wp05_stress_window_candidate.py::test_affine_deformation_observable_is_partition_invariant`
- `tests/verification/test_wp05_stress_window_candidate.py::test_candidate_rejects_a_non_hex20_mesh`
- `tests/verification/test_wp05a_tet10_high_order_identity.py::test_tet10_objectivity_uses_multiple_finite_rotations`
- `tests/verification/test_wp05a_tet10_high_order_identity.py::test_tet10_affine_patch_matches_independent_stvk_oracle`
- `tests/verification/test_wp05a_tet10_high_order_identity.py::test_tet10_internal_force_is_energy_gradient_with_declared_step`
- `tests/verification/test_wp05a_tet10_high_order_identity.py::test_tet10_tangent_matches_finite_difference_at_corner_and_midside_dofs`
- `tests/verification/test_wp05a_tet10_high_order_identity.py::test_tet10_small_displacement_limit_matches_linear_route`
- `tests/verification/test_wp05a_tet10_high_order_identity.py::test_tet10_gmsh_ordering_maps_to_internal_order`
- `tests/verification/test_wp05a_tet10_high_order_identity.py::test_tet10_default_and_code_aster5_rules_are_explicitly_distinct`
- `tests/verification/test_wp05a_tet10_high_order_identity.py::test_tet10_tl_rejects_inverted_and_nonfinite_reference_geometry`
- `tests/verification/test_wp05b_hex20_high_order_identity.py::test_hex20_objectivity_uses_multiple_finite_rotations`
- `tests/verification/test_wp05b_hex20_high_order_identity.py::test_hex20_affine_patch_matches_independent_stvk_oracle`
- `tests/verification/test_wp05b_hex20_high_order_identity.py::test_hex20_internal_force_is_energy_gradient_with_declared_step`
- `tests/verification/test_wp05b_hex20_high_order_identity.py::test_hex20_tangent_matches_finite_difference_at_corner_and_midside_dofs`
- `tests/verification/test_wp05b_hex20_high_order_identity.py::test_hex20_small_displacement_limit_matches_linear_route`
- `tests/verification/test_wp05b_hex20_high_order_identity.py::test_hex20_has_positive_finite_jacobians_at_all_27_gauss_points`
- `tests/verification/test_wp05b_hex20_high_order_identity.py::test_hex20_tl_rejects_inverted_and_nonfinite_reference_geometry`
- `tests/verification/test_wp05cde_integration.py::test_wp05cde_integration_records_owner_scope_and_score`
- `tests/verification/test_wp05cde_integration.py::test_wp05cde_cross_family_gates_and_external_limit_are_explicit`
- `tests/verification/test_wp05cde_integration.py::test_release_ledger_includes_wp05_and_wp07_owner_awards`
- `tests/verification/test_wp05cde_integration.py::test_wp05cde_raw_archives_match_frozen_manifest`
- `tests/verification/test_wp05d_formal_requalification.py::test_independent_reference_has_no_production_or_candidate_import`
- `tests/verification/test_wp05d_formal_requalification.py::test_independent_reference_zero_field_has_exact_window_volume`
- `tests/verification/test_wp09_hex20_extension.py::test_hex20_extension_contract_is_hex20_only`
- `tests/verification/test_wp09_hex20_extension.py::test_hex20_mesh_has_shared_quadratic_nodes_and_valid_dofs`
- `tests/verification/test_wp09_hex20_extension.py::test_independent_recomputation_rejects_missing_observables`
- `tests/verification/test_wp09_hex20_r2_consistent_traction.py::test_r2_contract_freezes_consistent_traction_and_3d_levels`
- `tests/verification/test_wp09_hex20_r2_consistent_traction.py::test_consistent_quad8_face_load_preserves_resultant_and_moment`
- `tests/verification/test_wp09_hex20_r2_consistent_traction.py::test_full_3d_hex20_mesh_has_expected_topology_and_dofs`
- `tests/verification/test_wp09_tet10_r2_consistent_traction.py::test_contract_freezes_tet10_full_3d_hierarchy`
- `tests/verification/test_wp09_tet10_r2_consistent_traction.py::test_tet10_meshes_have_positive_quality_and_shared_nodes`
- `tests/verification/test_wp09_tet10_r2_consistent_traction.py::test_consistent_tet10_surface_load_preserves_resultant_and_moment`
- `tests/verification/test_wp09_tet10_r2_consistent_traction.py::test_reference_accepts_compact_displacement_and_nested_equilibrium`
- `tests/verification/test_wp09_tet4_consistent_traction_study.py::test_tet4_structured_hierarchy_has_expected_counts_and_positive_volumes`
- `tests/verification/test_wp09_tet4_consistent_traction_study.py::test_tet4_uses_consistent_surface_traction_and_preserves_resultant_moment`
- `tests/verification/test_wp09_tet4_consistent_traction_study.py::test_tet4_study_keeps_bounded_r2_inputs_and_meshes_are_valid`
- `tests/verification/test_wp09_tet4_consistent_traction_study.py::test_independent_observable_checker_has_no_production_imports`
- `tests/verification/test_wp09_tet4_consistent_traction_study.py::test_reference_recomputes_canonical_nodal_displacement_serialization`
- `tests/verification/test_wp09_tet4_consistent_traction_study.py::test_contract_structural_gate_schema_is_consumed_by_runner`
- `tests/verification/test_wp13_12_hex8_sri_maturation.py::test_wp13_12_contract_freezes_the_separate_sri_scope`
- `tests/verification/test_wp13_12_hex8_sri_maturation.py::test_wp13_12_final_evidence_preserves_the_predeclared_failure_diagnosis`

Audit source engineering-pytest-static-audit.json, SHA-256 4da4508233bfc926271f5aa41689f1fe40b8a4392eb87e6cbc1cfab959eed6ba. Les identifiants doivent être réévalués sur toute future source.
