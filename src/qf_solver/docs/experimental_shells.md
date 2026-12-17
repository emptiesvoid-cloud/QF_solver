# Experimental shell inputs in the 0.3.0 candidate

This document describes an unpublished technical candidate. The historical
`MITC3` and `MITC4` routes keep their own inputs, defaults, and qualification
boundaries. They are never substituted for the experimental identities.

The candidate can read, save, and inspect three explicit selections using the
separate `qf.experimental.shell/1` envelope. Inspection validates structure; it
does not establish that the domain is covered or that a model can be solved.
Public mechanical execution, recovery and result export for these new shells
remain unavailable pending the applicable integration and M2-J validation.
The `KERNEL_NOT_IMPLEMENTED` availability code describes the closed public
service; experimental kernels do exist internally. `qualification` is `NONE`.

| Input `formulation` | `stabilization` | Resolved identity |
| --- | --- | --- |
| `QF-HCT3` | Key must be absent | `QF-HCT3` |
| `QF-MITC4D` | `N` | `QF-MITC4D-N` |
| `QF-MITC4D` | `D` | `QF-MITC4D-D` |

The suffixed MITC4D identities are output identities, not input aliases.
There is no default variant or automatic conversion from a historical model.
The three `examples/experimental_shell_*_inspect.json` files are deliberately
unloaded and are examples of input handling, not executable analysis cases.

```python
from qf_solver import load_experimental_model, inspect_experimental_model, save_experimental_model

model = load_experimental_model("experimental_shell_hct3_inspect.json")
inspection = inspect_experimental_model(model)
print(inspection.resolved_id.value, inspection.status.value)
save_experimental_model(model, "hct3-copy.json")  # writes a new file
```

The legacy CLI and API do not accept this envelope. Do not construct an
internal authority from the request or bypass the public preflight: MITC4D
needs independent source and local-coordinate attestations. N03 is rejected
before assembly for both variants. An installed wheel can expose this guide via
`importlib.resources.files("qf_solver").joinpath("docs").joinpath("experimental_shells.md")`.

The bundled Q12 resource retains the original SHA-256
`0b43be510d37c39b261c87ef1fe021573f8a45b084cf8dcfd2ad5b6ca50a339c`.
The HCT3 AC80 warning and failed alternative stiffness representation remain;
REC-T and QUATER limits apply. MITC4D Scordelis–Lo 20×20 remains a failure,
40×40 is limited to the recorded signed displacements, curved local shear is
inconclusive, and B2a recovery masks and provenance remain required. These
statements do not qualify any new formulation or wheel.
