---
doc_id: DOC-START-PUB-001
revision: 1.0
status: controlled_candidate
applicable_version: 0.3.2-candidate
reviewer: ""
approver: ""
---

# Installation

This guide applies to QF Solver `0.3.2` as an unpublished candidate.
The current published release is `0.3.1`. Its release contract and
checksum manifest identify the published wheel and sdist.
GitHub's automatically generated source archives are outside that audit. See
[What's New in 0.3.1](../whats-new/0.3.1.md) and
[the capability index](../capabilities/index.md) for maturity boundaries.

## Local 0.3.2 candidate

See the [installed examples](0.3.0.md) and [migration guide](../reference/api_stability.md).
Use Python 3.10 or later. The installation matrix covers Python 3.10 through 3.13 on Windows and Linux. Record the artifact hash with each installation result.

Use a fresh virtual environment outside the source checkout. Verify the
supplied wheel against its SHA-256 manifest and record the source commit.
Replace the path below with the path to that exact wheel.

```bash
python -m pip install /path/to/qf_solver-0.3.2-py3-none-any.whl
qf-solver --version
```

The version string alone cannot distinguish builds. Installation does
not establish scientific qualification. See the
installed guide `qf_solver/docs/candidate_examples.md` for
inspection commands and archive restrictions.

## Published 0.3.1 release

```bash
python -m pip install qf-solver==0.3.1
qf-solver --version
```

See the [0.3.1 corrective notes](../whats-new/0.3.1.md) and [0.3.0 erratum](../whats-new/0.3.0-erratum.md) before relying on results from the affected configurations.

## Historical 0.2.12 release

Install the published 0.2.12 source from its fixed tag (requires Git):

```bash
python -m pip install "git+https://github.com/emptiesvoid-cloud/QF_solver.git@v0.2.12"
qf-solver --version
```

For the published 0.2.12 version, install from PyPI:

```bash
python -m pip install "qf-solver==0.2.12"
qf-solver --version
```

A clone without a branch selection follows the default branch (`main`).
For reproducibility, select a commit explicitly. The 0.2.12 release tag selects the published source:

```bash
git clone --branch v0.2.12 --single-branch https://github.com/emptiesvoid-cloud/QF_solver.git
cd QF_solver
python -m pip install .
qf-solver --version
```

The `v0.2.12` tag identifies the source used for the published 0.2.12 release.
The `main` branch advances and is not an immutable source selector.

The published core package requires Python 3.10 or newer. The recommended
public import is:

```python
import qf_solver
print(qf_solver.__version__)
```

## Optional extras

For optional extras, use the same release as the solver. The following
commands select the historical 0.2.12 distribution. For a supplied
0.3.2 wheel, use the local wheel path with its extra, for example
`python -m pip install "./qf_solver-0.3.2-py3-none-any.whl[hdf5]"`.

```bash
python -m pip install "qf-solver[mesh]==0.2.12"
python -m pip install "qf-solver[hdf5]==0.2.12"
python -m pip install "qf-solver[large]==0.2.12"
python -m pip install "qf-solver[hpc]==0.2.12"
python -m pip install "qf-solver[docs]==0.2.12"
```

`mesh` adds mesh tooling. `hdf5` adds only the optional family-aware HDF5
result dependency. `large` adds HDF5 and MPI/PETSc support used by the
large-model route. `hpc` adds the optional SLEPc integration. `docs` adds the
MkDocs/MkDocs Material site builder and the controlled Markdown/PDF tooling.
The candidate also declares the optional eas-diagnostic extra (psutil) for the EAS diagnostic workflow. These extras describe optional workflows. They are not required for core
import or small standard examples.
Calling an HDF5 API without `h5py` raises a typed `InfrastructureError`;
importing `qf_solver` does not require `h5py`.

The `large` and `hpc` extras expose Python bindings to native MPI, PETSc and
SLEPc environments; they do not make those native runtimes universally
installable through pip. The recorded PETSc/MPI environments are Linux
conda/container setups, and native Windows compatibility is environment-specific
and not guaranteed. The mixed distributed PETSc/MPI runtime remains
`NOT_VALIDATED`.

From a repository checkout, the public documentation site can be built with:

```bash
python -m pip install ".[docs]"
python -m mkdocs build --strict -f .github/pages/mkdocs.yml
```

## Development installation

For project development only:

```bash
git clone https://github.com/emptiesvoid-cloud/QF_solver.git
cd QF_solver
python -m pip install -e ".[test,dev]"
```

Development extras do not expand the qualified numerical scope. PETSc/MPI
availability depends on the host and is reported explicitly by the relevant
commands.

## Distribution traceability data

The distribution selection retains the
lightweight traceability set: the consolidated 46-record element-analysis registry and the
HEX8-SRI, mixed-dynamics, mixed-MPC, mixed-multimaterial, `.inp`, mixed-HDF5
and contact owner/delivery records. Historical 0.2.7 capability metadata is
retained separately.

The candidate includes the sealed HCT3 Q12 NPZ resource used at runtime.
Raw campaign arrays, full campaign output, caches, debug artifacts and
temporary files are intentionally excluded from package data. They remain
repository evidence and are not required for importing or using the base
package. Exact source selection, contents and artifact hashes are controlled
by the matching release contract, not inferred from a default-branch build.
Auditing a selected wheel/sdist does not clear the complete repository archive.
