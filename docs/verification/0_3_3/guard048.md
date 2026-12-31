# Concentrated-mass center admission

`ConcentratedMass.active_dofs()` and `ConcentratedMass.matrix()` now share a check that the center of mass has exactly three finite components. An invalid center is refused before it can select translational or rotational degrees of freedom. This protects both directly constructed Python objects and models built with `FiniteElementModel.from_raw`. The JSON input validator already checks the same center shape and finiteness. Invalid definitions now raise an input validation error instead of being interpreted as a centered mass.

A zero center without rotary inertia retains three translational degrees of freedom. A nonzero center or a supplied rotary inertia retains six degrees of freedom. The existing inertia and positive-semidefinite matrix checks are unchanged. The accompanying software tests use the rigid-body energy `0.5 m |v + omega × c|² + 0.5 omegaᵀ I omega` for centered and offset cases, with and without inertia, and exercise the typed, raw and JSON input routes. They do not execute a finite-element solve or constitute a qualification.

The original QF-AUDIT-048 archive is retained in mission evidence. This change addresses center admission. It does not expand the domain of admissible inertia tensors or establish dynamic-solver qualification.
