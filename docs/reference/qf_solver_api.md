---
doc_id: DOC-REF-API-003
revision: 1.5
status: controlled_candidate
applicable_version: 0.3.0
reviewer: "GPT-6 Luna — WP11 contract review (2026-10-25)"
approver: "Owner — WP11 policy decision (2026-10-25; not release approval)"
---

# `qf_solver` public API contract

This page documents the public `qf_solver` API for the 0.3.0 candidate.

This page is the concise contract for the Python surface exported by
`qf_solver`. New integrations should use this namespace. Implementation
modules and private names under `solveur` are not public API.

## Review and approval record

Reviewed for the WP11 v0.2.12 acceptance scope by GPT-6 Luna on 2026-10-25.
The Owner decision of 2026-10-25 approves heterogeneous documented result
DTOs and keeps the scientific statuses at their existing bounded states. This
approval covers the WP11 contract policy only; it does not approve package
publication or close a scientific qualification. This page remains a
`controlled_candidate` pending the separate release-document control process.

The contract is additive for the 0.2.x line. A symbol marked `PROVISIONAL` is
importable and supported for the current documented use, but its signature or
result schema may be refined in a later minor release. No symbol in the
`qf_solver` facade is currently marked `DEPRECATED`.

## Primary workflow

The supported model workflow is:

```python
from qf_solver import check_mesh, load_model, save_result, solve_model

model = load_model("examples/tet4_static.json")
report = check_mesh(model)
if report.status == "FAIL":
    raise RuntimeError(report.errors)
result = solve_model(model)
save_result(result, "result.json")
```

### `load_model`

```python
load_model(path: str | Path) -> FiniteElementModel
```

- `path`: JSON model file path, as `str` or `pathlib.Path`.
- Returns a `FiniteElementModel`.
- Raises `InputValidationError` for an unreadable, malformed, duplicate-key,
  or schema-invalid input.
- The reader preserves the documented JSON model schema and does not solve the
  model.
- Stability: `STABLE`.

### `check_mesh`

```python
check_mesh(model: FiniteElementModel) -> MeshReport
```

- `model`: model returned by `load_model` or constructed with the public model
  type.
- Returns a `MeshReport` with `status` equal to `PASS`, `WARNING`, or `FAIL`,
  plus `errors`, `warnings`, and diagnostic `details`.
- Mesh and boundary-condition problems are reported in the result; callers
  should not proceed when `status == "FAIL"`.
- Stability: `STABLE`.

### `solve_model`

```python
solve_model(model: FiniteElementModel, *, enforce_policy: bool = True,
            telemetry: TelemetryEmitter | None = None,
            source_sha: str | None = None) -> object
```

- `model`: validated finite-element model.
- `enforce_policy`: when `True` (the default), apply the model's documented
  verification profile before returning the result.
- `telemetry`: optional telemetry emitter; instrumentation depends on the
  selected route and does not change its qualification status.
- `source_sha`: optional caller-declared full source revision for the
  experimental `modal_superposition` and `modal_newmark` routes. Other routes
  reject this argument. A caller or environment declaration is not proof that
  the installed wheel or sdist was built from that revision; artifact binding
  remains `NOT_VERIFIED` unless separately established by an artifact contract.
- Returns the analysis result object. Its existing result methods, including
  `to_dict()`, are preserved by the 0.2.x API.
- Raises `InputValidationError` or `MeshValidationError` for invalid input,
  `NumericalConvergenceError` for a failed numerical method, and
  `QualificationGateError` when a completed result is rejected by its active
  verification profile. Runtime/backend failures may raise
  `InfrastructureError`.
- Stability: `STABLE`.

### `save_result`

```python
save_result(result: object, path: str | Path, *, overwrite: bool = False) -> None
```

- `result`: result object returned by `solve_model`.
- `path`: JSON output path, as `str` or `pathlib.Path`.
- Returns `None` after writing a finite JSON result. By default, it creates a
  new path and refuses an existing path with `InputValidationError`.
- `overwrite=True` explicitly replaces an existing JSON result. Existing
  integrations that relied on the former implicit replacement behavior must
  pass this keyword when reusing a path. Calls using two positional arguments
  remain valid when the target is new.
- Raises `InputValidationError` when a result exposing `to_dict()` cannot be
  serialized as finite JSON; an object without `to_dict()` is ordinary caller
  misuse and raises `AttributeError`. Other filesystem errors remain ordinary
  `OSError` failures.
- Stability: `STABLE`.

## Modal validation policy for 0.2.12

This section describes 0.2.12 behavior; publication does not establish
scientific qualification.

For a modal model, and for the reduced harmonic and modal Newmark routes, the
optional setting is placed in `analysis.parameters`:

```json
{
  "analysis": {
    "type": "modal",
    "method": "eigsh",
    "parameters": {
      "modal_validation_policy": "allow_inconclusive"
    }
  }
}
```

Omit `modal_validation_policy` to use `strict` (the default). In strict mode,
only a basis with `PASS_CERTIFIED` residual validation is usable by the route.
If a candidate was calculated but validation is `INCONCLUSIVE`, the route
refuses use and reports the validation diagnostic; a computed candidate may
be retained in that diagnostic for inspection. `FAIL` and non-finite inputs
or diagnostics are refused under every policy.

`allow_inconclusive` is an explicit compatibility opt-in. It permits access
only when the computed candidate's validation is `INCONCLUSIVE` solely because
one of the bounded certification-work budgets was exceeded and the other
fundamental checks passed. The calculation status remains `COMPUTED`; the
validation status remains `INCONCLUSIVE`; derived results remain
`NOT_ASSESSED` and `usable_as_certified_evidence=false`. It does not promote a
candidate to `PASS_CERTIFIED`, relax a threshold, or establish response error
or physical validity. An inconclusive result for any other reason and every
`FAIL` remain refused.

`PASS_CERTIFIED` refers only to the implemented residual criterion for the
represented operators and candidate modes under its stated bounded contract.
It is not a certificate of eigenvalue or eigenvector accuracy, continuum
solution error, physical validity, or general model qualification.

Modal Newmark checkpoints bind the run, source declaration, prepared
operators, excitation, damping, modal basis and execution settings. A checkpoint
with missing required identity metadata or an identity that does not match the
current policy/basis is rejected. Older checkpoint compatibility is not
promised and no automatic migration is performed; regenerate checkpoints for
the current candidate and matching policy. Direct full-order Newmark uses a
separate checkpoint contract.

## Stability categories

- `STABLE` symbols retain the documented Python interface in the 0.3.0 candidate.
- `PROVISIONAL`: public and tested, but tied to benchmark, V&V, large-model,
  or campaign workflows whose result schemas may evolve.
- `DEPRECATED`: retained for compatibility and not recommended for new code.

## Version 0.2.12 bounded addition — WP-D02 stress recovery

Version 0.2.12 adds three `PROVISIONAL` post-processing wrappers to the public
facade: `recover_solid_stress_field`, `recover_harmonic_stress`, and
`recover_modal_transient_stress`. They recover stress from an existing
full-order displacement or from selected states in a prepared reduced dynamic
result; they do not assemble or solve a model. Their returned dictionaries use
the `qf-dynamic-solid-stress/v1` contract and carry stress convention,
component order, units, element coverage, `maturity=EXPERIMENTAL`, and
`qualification_decision=NOT_ASSESSED`.

The bounded D02 scope is linear isotropic solid stress recovery for TET4,
TET10, HEX8, and HEX20. Contact, BEAM2, nonlinear material recovery, and a
general qualification claim are outside that scope. The relevant API symbol
list and signatures appear in the provisional inventory below; the D02
qualification report records the exact fixtures and evidence.

The `Version 0.2.11` notes below identify when each route was introduced.

In 0.3.0 the top-level compatibility exports from `solveur` are removed.
Import public symbols from `qf_solver`. The internal `solveur` package remains
installed for the engine and its submodules.

## Export inventory

The following inventory is generated from the current `qf_solver.__all__`.
The displayed signatures are normative for this development baseline; the
return annotation is the documented return type where one is available.

### Stable symbols

- `__version__` — `str` package version; `STABLE`.
- `assess_result(result: object, model: FiniteElementModel | None = None) -> dict[str, object]` — return a non-raising qualification summary; `STABLE`.
- `ExitCode(*values)` — stable CLI exit-code enum; `STABLE`.
- `InfrastructureError` — missing runtime, dependency, or external backend; `STABLE`.
- `InputValidationError` — invalid input file or schema; `STABLE`.
- `MeshValidationError` — invalid mesh, connectivity, or boundary conditions; `STABLE`.
- `NumericalConvergenceError(message: str, *, reason: NonlinearFailureReason | None = None, diagnostics: dict[str, Any] | None = None) -> None` — numerical failure with diagnostics; `STABLE`.
- `QualificationGateError(message: str, *, result: object | None = None, summary: dict[str, Any] | None = None) -> None` — verification-profile rejection; `STABLE`.
- `RunVerdict(*values)` — stable run-verdict enum; `STABLE`.
- `ConstraintTerm(node: int, dof: str, coefficient: float) -> None` — one linear-constraint term; `STABLE`.
- `FiniteElementModel(nodes: np.ndarray, elements: list[ElementDefinition], materials: dict[str, dict[str, Any]], fixed_dofs: list[BoundaryCondition] = <factory>, loads: list[NodalLoad] = <factory>, distributed_loads: list[DistributedLoad] = <factory>, springs: list[SpringDefinition] = <factory>, concentrated_masses: list[ConcentratedMass | RotatingDisk] = <factory>, multipoint_constraints: list[LinearConstraint] = <factory>, rbe2: list[Rbe2Definition] = <factory>, rbe3: list[Rbe3Definition] = <factory>, contacts: list[FrictionlessContact] = <factory>, analysis: AnalysisSettings = <factory>, schema_version: int = 1, units: dict[str, str] = <factory>, verification_profile: str = 'engineering') -> None` — in-memory model; the `RotatingDisk` alternative is restricted to the experimental rotating scope; `STABLE` container API, not a promotion of disk gyroscopy.
- `LinearConstraint(terms: tuple[ConstraintTerm, ...], value: float = 0.0, name: str = '') -> None` — linear multi-point constraint; `STABLE`.
- `Rbe2Definition(master: int, slaves: tuple[int, ...], tie_rotations: bool = False, name: str = '') -> None` — rigid-body RBE2 definition; `STABLE`.
- `Rbe3Definition(reference: int, independents: tuple[tuple[int, float], ...], dofs: tuple[str, ...] = ('UX', 'UY', 'UZ', 'RX', 'RY', 'RZ'), mode: str = 'rigid_body_projection', name: str = '') -> None` — weighted RBE3 definition; `STABLE`.
- `MeshQualityThresholds(tet_min_signed_volume: float = 1e-14, tet_min_quality: float = 0.05, tet_min_radius_ratio: float = 0.05, tet_max_aspect_ratio: float = 20.0, tet_min_relative_volume: float = 0.0001, tet10_max_mid_edge_deviation_ratio: float = 0.05, tet10_min_sampled_jacobian: float = 1e-14, tet10_min_jacobian_ratio: float = 0.05, mitc4_max_aspect_ratio: float = 10.0, mitc4_max_planarity_ratio: float = 0.001, mitc4_min_angle_degrees: float = 30.0, mitc4_max_angle_degrees: float = 150.0, mitc4_max_warpage_degrees: float = 5.0, mitc3_max_aspect_ratio: float = 10.0, mitc3_min_angle_degrees: float = 20.0, mitc3_max_angle_degrees: float = 140.0, mitc3_min_relative_area: float = 1e-08) -> None` — mesh-quality thresholds; `STABLE`.
- `MeshValidator(thresholds: MeshQualityThresholds | None = None) -> None` — reusable validator; `STABLE`.
- `OrthotropicLamina(E1: float, E2: float, nu12: float, G12: float, density: float = 0.0, G13: float | None = None, G23: float | None = None) -> None` — orthotropic lamina material record; `STABLE`.
- `check_mesh(model: FiniteElementModel) -> MeshReport` — mesh and model consistency report; `STABLE`.
- `import_gmsh_model(mesh_path: str | Path, setup_path: str | Path, *, repair_tetra_orientation: bool = False) -> GmshImportResult` — import MSH 4.1 plus setup; `STABLE`.
- `inspect_model(model: FiniteElementModel, *, detail: str = 'summary') -> SolverAudit` — white-box model audit; `STABLE`.
- `list_methods() -> dict[str, tuple[str, ...]]` — list available analysis methods; `STABLE`.
- `load_model(path: str | Path) -> FiniteElementModel` — load a JSON finite-element model; `STABLE`.
- `save_audit_markdown(result_or_audit: object, path: str | Path) -> None` — write an audit report; `STABLE`.
- `save_evidence(model: FiniteElementModel, result: object, directory: str | Path, *, input_path: str | Path | None = None) -> dict[str, Path]` — write a reproducible evidence bundle; `STABLE`.
- `save_model(model: FiniteElementModel, path: str | Path) -> None` — write strict model JSON; `STABLE`.
- `save_result(result: object, path: str | Path, *, overwrite: bool = False) -> None` — write result JSON; `STABLE`.
- `save_result_csv(result: object, directory: str | Path, model: FiniteElementModel | None = None) -> dict[str, Path]` — write result tables; `STABLE`.
- `save_result_vtu(result: object, model: FiniteElementModel, path: str | Path) -> None` — write an ASCII VTU result; `STABLE`.

For real MITC3 and MITC4 results, JSON and CSV keep the nodal
`membrane_strain`, `curvature`, and `shear_strain` names. Their components
refer to the common tangent frame in `shell_recovery.axes` when
`shell_recovery.status` is `defined`. The rows of the frame give the axes
in global coordinates. The first two fields use engineering shear or
twist. The transverse shear components form a tangent vector. Each value
is an arithmetic mean of element center or centroid values transformed
before averaging. Element fields and ply results retain their local axes.

At folds, incompatible families or sections, incompatible laminate axes,
missing or invalid frames, or mixed shell and non-shell contributions,
the shell nodal fields and mean face scalars are unavailable. Read the
status and the corresponding element contributions. CSV uses the
`shell_recovery_` column prefix. VTU exports the face von Mises scalars
with point masks `HasShellTopNodalVonMises` and
`HasShellBottomNodalVonMises` and cell masks `HasShellTopVonMises` and
`HasShellBottomVonMises`. A mask of zero indicates missing data. Valid
nodal von Mises values are means of the face scalars. The shell nodal
strain and curvature components are available in JSON and CSV.
- `solve_model(model: FiniteElementModel, *, enforce_policy: bool = True, telemetry: TelemetryEmitter | None = None, source_sha: str | None = None) -> object` — solve through the public router; the `source_sha` extension is experimental and limited to reduced routes.
- `verify_evidence(path: str | Path) -> EvidenceVerificationReport` — verify evidence fingerprints; `STABLE`.

### Experimental `rotating_modal`

Version 0.2.11 added a JSON analysis route consumed through the existing
`load_model`/`solve_model` API. It returns a distinct complex
`RotatingModalResult`, but neither that result schema nor the numerical
capability is declared stable or included in the immutable 0.2.10 contract.
Its maturity remains `EXPERIMENTAL`; see the [bounded rotating-modal
scope](../mechanics/rotating-modal.md). Do not infer Campbell diagrams or
general rotordynamics support from the single-speed route; Campbell orchestration
is a separate experimental route documented below.

### Experimental `campbell`

Version 0.2.11 added an experimental JSON `campbell` route,
consumed through the same `load_model`/`solve_model` workflow. The caller must
provide finite, strictly increasing `spin_speeds_rad_s`, an explicit global
axis/frame, a mode count, and the frozen WP05 QEP/WP06 tracking policy IDs.
It returns a provisional `CampbellResult` with branch lineage and explicit
ambiguity/gaps. Its plot helper is a projection only and cannot assign tracks.
This route is not part of the published 0.2.10 contract, is not a general
rotordynamics capability, and does not predict forced-response amplitudes or
operational critical speeds. See the [Campbell scope](../mechanics/campbell.md).

### Provisional symbols

The following symbols are public but scoped to large-model, benchmark,
campaign, profiling, or V&V workflows. Their signatures and current return
types are explicit below; their result schemas are not a general solver
stability guarantee. They may raise the stable typed errors above, plus
workflow-specific `OSError`, `ValueError`, or backend errors when an external
tool or artifact is unavailable.

- `preflight_model(model: Any) -> ModelCompatibilityReport` — inspect model compatibility before assembly. This does not run an analysis or qualify a result. `PROVISIONAL`.
- `qualification_scope(path: str | Path) -> dict[str, Any]` — inspect the registered scope of a JSON input and any bounded archived observations. This does not qualify a new solution. `PROVISIONAL`.
- `analyze_large_scaling(benchmark_paths: tuple[str | Path, ...], output_dir: str | Path, *, mode: str, weak_work_tolerance: float = 0.1, efficiency_warning_threshold: float = 0.6) -> dict[str, object]` — large scaling analysis; `PROVISIONAL`.
- `analyze_petsc_tuning(benchmark_paths: tuple[str | Path, ...], output_dir: str | Path, *, topologies: tuple[str, ...], presets: tuple[str, ...], displacement_tolerance: float = 1e-08) -> dict[str, object]` — PETSc tuning comparison; `PROVISIONAL`.
- `StructuredTet4ConvergencePlan(base_nx: int = 20, base_ny: int = 4, base_nz: int = 4, refinement_factors: tuple[int, ...] = (1, 2, 4, 8), decomposition: str = 'six', load_distribution: str = 'tributary') -> None` — structured TET4 study plan; `PROVISIONAL`.
- `benchmark_large_model(input_path: str | Path, output_dir: str | Path, *, solver_backend: str = 'scipy', preconditioner: str | None = None, chunk_size: int = 4096, matrix_format: str = 'baij', partition_strategy: str = 'contiguous', graph_partitioner: str = 'ptscotch', restart_from: str | Path | None = None) -> dict[str, object]` — large-model benchmark; `PROVISIONAL`.
- `collect_large_runtime_environment(metadata: dict[str, object] | None = None) -> dict[str, object]` — runtime metadata; `PROVISIONAL`.
- `check_large_readiness(output_dir: str | Path, *, target_dofs: int = 1000000, nx: int | None = None, ny: int | None = None, nz: int | None = None, solver_backend: str = 'petsc', chunk_size: int = 4096, memory_budget_bytes: int | None = None) -> dict[str, object]` — large-run readiness report; `PROVISIONAL`.
- `convert_model_to_large(input_path: str | Path, output_path: str | Path) -> LargeModel` — convert a model to large-model storage; `PROVISIONAL`.
- `generate_large_tet4_block(path: str | Path, *, nx: int, ny: int, nz: int, **kwargs: object) -> LargeModel` — generate a large TET4 block; `PROVISIONAL`.
- `generate_large_tet4_cantilever(path: str | Path, *, nx: int, ny: int, nz: int, **kwargs: object) -> LargeModel` — generate a large TET4 cantilever; `PROVISIONAL`.
- `inspect_large_model(model: LargeModel) -> LargeAuditReport` — audit large-model structure; `PROVISIONAL`.
- `import_cantilever_vnv_study(output_dir: str | Path, *, source_dir: str | Path | None = None, overwrite: bool = False) -> Path` — import controlled cantilever V&V artifacts; `PROVISIONAL`.
- `import_torsion_vnv_study(output_dir: str | Path, *, source_dir: str | Path | None = None, overwrite: bool = False) -> Path` — import controlled torsion V&V artifacts; `PROVISIONAL`.
- `list_benchmarks() -> tuple[BenchmarkDescriptor, ...]` — list benchmark descriptors; `PROVISIONAL`.
- `list_demonstrations(*, family: str | None = None, method: str | None = None, maturity: str | None = None) -> tuple[DemonstrationDescriptor, ...]` — list demonstration descriptors; `PROVISIONAL`.
- `load_large_model(path: str | Path) -> LargeModel` — load large-model storage; `PROVISIONAL`.
- `load_distributed_large_model(path: str | Path, *, partition_strategy: str = 'contiguous', graph_partitioner: str = 'ptscotch') -> object` — load a distributed partition; `PROVISIONAL`.
- `load_mixed_results_hdf5(path: str | Path, *, families: tuple[str, ...] | list[str] | None = None, fields: tuple[str, ...] | list[str] | None = None, region_id: int | None = None) -> dict[str, object]` — read family-aware mixed HDF5 results with optional family, field, and region selectors; `PROVISIONAL`.
- `read_inp(path: str | Path) -> InpImportResult` — import the bounded Abaqus/CalculiX `.inp` subset; `PROVISIONAL`.
- `parse_petsc_log_view(path: str | Path) -> dict[str, object]` — parse PETSc log output; `PROVISIONAL`.
- `postprocess_large_model(model_path: str | Path, displacement_path: str | Path, output_dir: str | Path, *, chunk_size: int = 65536, resume: bool = False, overwrite: bool = False, max_chunks: int | None = None) -> dict[str, object]` — post-process a large result; `PROVISIONAL`.
- `qualify_large_tet4_pipeline(output_dir: str | Path, *, target_dofs: int = 1000000, nx: int | None = None, ny: int | None = None, nz: int | None = None, solver_backend: str = 'petsc', preconditioner: str | None = None, chunk_size: int = 4096, **kwargs: object) -> dict[str, object]` — run the large TET4 qualification pipeline; `PROVISIONAL`.
- `qualification_readiness(scope: str, registry_path: str | Path | None = None) -> QualificationReadiness` — evaluate evidence readiness; `PROVISIONAL`.
- `recover_harmonic_stress(model: FiniteElementModel, result: object, *, prepared: object, basis: object, selected_frequencies_hz: list[float] | tuple[float, ...], stress_convention: str = 'GLOBAL_SMALL_STRAIN_CAUCHY_VOIGT_XX_YY_ZZ_XY_YZ_ZX') -> dict[str, object]` — recover phase-preserving stress for selected reduced harmonic frequencies; `PROVISIONAL`.
- `recover_modal_transient_stress(model: FiniteElementModel, result: object, *, prepared: object, basis: object, selected_times_s: list[float] | tuple[float, ...], stress_convention: str = 'GLOBAL_SMALL_STRAIN_CAUCHY_VOIGT_XX_YY_ZZ_XY_YZ_ZX') -> dict[str, object]` — recover stress at selected stored modal Newmark times; `PROVISIONAL`.
- `recover_solid_stress_field(model: FiniteElementModel, displacement: object, *, stress_convention: str = 'GLOBAL_SMALL_STRAIN_CAUCHY_VOIGT_XX_YY_ZZ_XY_YZ_ZX') -> dict[str, object]` — recover a supported solid stress field from a full-order displacement vector; `PROVISIONAL`.
- `recommended_large_block(target_dofs: int) -> tuple[int, int, int]` — recommend a large block shape; `PROVISIONAL`.
- `run_large_scale_campaign(output_dir: str | Path, *, targets: tuple[int, ...] = (100000, 1000000, 3000000), solver_backend: str = 'petsc', preconditioner: str | None = None, chunk_size: int = 4096, memory_budget_bytes: int | None = None, execute: bool = False, stop_on_failure: bool = True) -> dict[str, object]` — execute or plan large-scale targets; `PROVISIONAL`.
- `run_large_preconditioner_campaign(input_path: str | Path, output_dir: str | Path, *, preconditioners: tuple[str, ...] = ('gamg', 'hypre'), chunk_size: int = 4096, matrix_format: str = 'baij', displacement_tolerance: float = 1e-08, partition_strategy: str = 'contiguous', graph_partitioner: str = 'ptscotch') -> dict[str, object]` — compare large-model preconditioners; `PROVISIONAL`.
- `run_qualification_campaign(manifest_path: str | Path, output_dir: str | Path) -> dict[str, object]` — execute a qualification manifest; `PROVISIONAL`.
- `run_qualification_case(identifier: str, output_dir: str | Path, *, manifest_path: str | Path = DEFAULT_QUALIFICATION_CAMPAIGN) -> dict[str, object]` — execute one named qualification case; `PROVISIONAL`.
- `run_release_vv(output_dir: str | Path, *, registry_path: str | Path | None = None, execute_campaign: bool = False, campaign_manifest: str | Path | None = None) -> dict[str, object]` — build release V&V readiness artifacts; `PROVISIONAL`.
- `run_benchmark(identifier: str, output_dir: str | Path, *, profile: str = 'engineering') -> BenchmarkRun` — execute one catalogued benchmark; `PROVISIONAL`.
- `run_demonstration(identifier: str, output_dir: str | Path, *, profile: str = 'engineering') -> object` — execute one documented demonstration; `PROVISIONAL`.
- `run_contact_verification(output_dir: str | Path) -> dict[str, object]` — run the contact evidence suite; `PROVISIONAL`.
- `run_linear_solver_verification(output_dir: str | Path) -> dict[str, object]` — run sparse-solver comparisons; `PROVISIONAL`.
- `run_mitc4_validation(output_dir: str | Path, *, quick: bool = False) -> dict[str, object]` — generate MITC4 validation evidence; `PROVISIONAL`.
- `run_torsion_stress_probe(output_dir: str | Path, *, overwrite: bool = False) -> dict[str, object]` — run the controlled torsion stress probe; `PROVISIONAL`.
- `run_structured_tet4_study(output_dir: str | Path, *, plan: StructuredTet4ConvergencePlan | None = None, length: float = 4.0, width: float = 0.4, height: float = 0.4, young: float = 70000000000.0, poisson: float = 0.3, total_load: float = -1.0, relative_limit: float = 0.01, residual_limit: float = 1e-08, chunk_size: int = 8192, maxiter: int = 10000, solver_backend: str = 'matrix_free', preconditioner: str = 'gamg', study_id: str = 'VNV-TET4-STRUCTURED-FLEXION-001', container_image: str | None = None, container_digest: str | None = None) -> dict[str, Any]` — run a structured TET4 V&V study; `PROVISIONAL`.
- `run_vnv_study(study_path: str | Path, output_dir: str | Path) -> VnvStudyRun` — compare normalized study results; `PROVISIONAL`.
- `save_large_readiness(report: dict[str, object], output_dir: str | Path) -> dict[str, Path]` — persist large-readiness artifacts; `PROVISIONAL`.
- `save_large_runtime_environment(output_dir: str | Path, metadata: dict[str, object] | None = None) -> Path` — persist runtime metadata; `PROVISIONAL`.
- `save_large_verification(report: LargeQualificationVerification, *, json_path: str | Path | None = None, markdown_path: str | Path | None = None) -> dict[str, Path]` — persist large qualification verification; `PROVISIONAL`.
- `save_mixed_results_hdf5(path: str | Path, model: object, results: object, *, reactions: object | None = None, source_sha: str, metadata: dict[str, object] | None = None) -> Path` — write family-aware mixed HDF5 results; `PROVISIONAL`.
- `solve_large_model(model: LargeModel, output_dir: str | Path | None = None, *, solver_backend: str = 'scipy', preconditioner: str = 'jacobi', chunk_size: int = 4096, matrix_format: str = 'baij') -> LargeSolveResult` — solve a large-model representation; `PROVISIONAL`.
- `mixed_results_semantic_digest(path: str | Path) -> str` — digest logical family-aware mixed-result content; `PROVISIONAL`.
- `verify_large_qualification(path: str | Path, *, target_dofs: int = 1000000, max_solver_residual: float = 1e-06) -> LargeQualificationVerification` — verify large qualification evidence; `PROVISIONAL`.
- `write_petsc_profile_report(profile_paths: tuple[str | Path, ...], output_dir: str | Path, *, labels: tuple[str, ...] | None = None) -> dict[str, object]` — write PETSc profile reports; `PROVISIONAL`.

## Explicit experimental shell imports

The 0.3.0 facade adds twelve explicit names outside `__all__`.
Use `experimental_model_from_dict` or `load_experimental_model` for the
separate `qf.experimental.shell/1` envelope. Use `inspect_experimental_model`
and `save_experimental_model` for inspection and input serialization.
`ExperimentalShellModel`, `ShellIdentity`, `ShellAvailability`,
`ShellInspection` and `ExperimentalShellError` identify the model, its
selection, status, report and errors.

`solve_experimental_model` refuses all three public solves before assembly.
`recover_experimental_shell` and `save_experimental_result` retain separate
provenance and verdict checks for eligible HCT3 archives. Validated MITC4D
recovery and export remain closed. The [inspection example](../getting-started/0.3.0.md)
uses this separate interface. The normal `preflight_model` and
`qualification_scope` contracts are described in the [scope tables](../verification/0.3.0.md).

## Public CLI boundary

The supported console command is `qf-solver`. It exposes the documented model,
mesh, result, evidence, import, benchmark, V&V, and large-model commands. The
`solveur-ef` entry point and `main_solveur.py` source launcher were removed
from this candidate. Use `qf-solver` or, in a source checkout,
`python qf_solver.py`. The separate MITC4 compatibility command remains
available during migration of its scripts and evidence tools.

For the overview and compatibility boundary, see
[`api_stability.md`](api_stability.md). The active capability limits remain in
the [0.2.8 consolidated registry](https://github.com/emptiesvoid-cloud/QF_solver/blob/v0.2.8/qualification/0_2_8/consolidated_registry.json)
and linked mixed-workflow/capability records.

The current cross-registry public orientation is maintained by the
[capability index](../capabilities/index.md); the linked 0.2.8
registry remains the authority for its original published decisions.
