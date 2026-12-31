# Spring representation and frame admission

Raw Python spring input must specify exactly one of `stiffness` and `stiffness_matrix`. Providing both is refused even when their values happen to agree. A spring coordinate system must be `global` or `local`, case-insensitively. A local spring requires a finite, right-handed orthonormal 3×3 orientation. A global spring cannot carry an orientation. In raw and JSON dictionaries an explicitly present `orientation` key is invalid for a global spring even when its value is `null`. A typed Python object with `orientation=None` represents the absence of an orientation.

The raw parser validates this contract before returning a spring. The typed object's `active_dofs()` and matrix route use the same frame validation before selecting directions, so an unknown frame cannot silently select local behavior. The established stiffness matrix and positive-semidefinite checks remain unchanged. Global springs and local springs with valid orientations retain their documented transformations.

The software tests compare typed, raw and JSON inputs. Synthetic 90-degree and 45-degree rotations are checked against `Q diag(k) Qᵀ` and the corresponding virtual energy. They do not run a finite-element solve or constitute a qualification. The original QF-AUDIT-049 archive is retained in mission evidence.
