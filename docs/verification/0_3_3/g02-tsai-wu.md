# First-ply reserve and maximum current index

For proportional loading in material axes, the Tsai–Wu index at a load
multiplier r is Q r² + L r. Magnitudes of the tensile, compressive and
shear strengths must use the same stress unit as the applied stresses.
Indices and reserve factors are dimensionless.

* QF-AUDIT-006. Each entry in `failure_summary.critical_by_criterion` retains
  the maximum current `index`, its `passed` status and its original site
  (`ply_index`, `ply_name`, `location`, `z`). The `reserve_factor` now
  gives the minimum positive finite multiplier over all evaluated sites
  for that criterion. Read its **own** `reserve_location` for the ply,
  section position and thickness coordinate. For a tie the first site in
  recovery order wins. Both reserve fields are null when no finite limit
  exists. A zero current index alone cannot establish that case.
* QF-AUDIT-009. The root calculation uses the norm of the positive
  quadratic form and selects the algebraic branch by the sign of L.
  A small nonzero quadratic term still matters at a large multiplier.
  A zero stress state has no finite reserve. A nonzero stress or positive
  root outside the numerical range can raise a range error. A component
  Q below binary64 range may print as zero while its norm still resolves
  a finite reserve.

For example, consider the three positions through one unrotated ply with
transverse stresses −100, −60 and −20 MPa. With tensile and compressive
magnitudes of 50 and 200 MPa, the maximum index occurs at −20 MPa, where
the local reserve is 10. The proportional limit is 2 at −100 MPa.
A user requiring a reserve greater than one must check the minimum factor.
`all_passed` still describes the current loading under the existing
first-ply index rule.

These experimental indicators cover the sampled points and evaluated
criteria. They do not model progressive damage or an unsampled maximum.
See [software checks](../../../tests/unit/test_g02_tw.py) for prescribed
fields, a high-precision bracketing oracle, scaling and tie cases.
Element recovery on solved fields requires separate validation.
