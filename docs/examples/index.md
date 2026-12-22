---
doc_id: DOC-EXAMPLES-000
revision: 1.0
status: controlled
applicable_version: 0.2.11
reviewer: ""
approver: ""
---

# Examples

For the 0.3.0 wheel, start with the [installed examples](../getting-started/0.3.0.md).
That guide separates ordinary models, frozen scope lookups and inspection-only
shell inputs. Historical J23 and F36 archives require separate access.

The maintained examples live in the repository `examples/` directory and use
the public `qf_solver` API or the `qf-solver` CLI. Start with
[`tet4_static.json`](https://github.com/emptiesvoid-cloud/QF_solver/blob/59bd232785db66a56594c45f797d4dc4a1b99833/examples/tet4_static.json) and the
[first-calculation guide](../getting-started/quickstart.md).

Examples demonstrate a concrete workflow; they do not qualify every possible
combination of element, load, material and solver.

Version 0.2.12 introduced an example for [experimental B* frictional
contact](https://github.com/emptiesvoid-cloud/QF_solver/blob/58e707da328c46a8797246a7ca75cdf6ca967dc4/examples/contact/frictional_bstar_small_rotation/README.md).
It is explicitly opt-in, never runs during test or documentation generation,
and does not change the published 0.2.11 capability claims.

Use examples from the same source revision as the installed solver. For a
bounded nonlinear workflow, see the
[nonlinear example](../getting-started/nonlinear-example.md). It is a smoke
test for one research-profile Total-Lagrangian TET4 route, not a general
qualification claim.

The [rotating-modal guide](../mechanics/rotating-modal.md) and
[Campbell guide](../mechanics/campbell.md) cover the experimental disk-gyroscopic
API. Their scope is not general rotordynamics; see the explicit limitations
and ambiguity diagnostics before interpreting results.
