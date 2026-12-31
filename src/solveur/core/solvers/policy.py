"""Explainable selection policy for standard sparse linear solvers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.sparse import csr_matrix

from solveur.core.errors import InputValidationError


@dataclass(frozen=True)
class LinearSolverSelection:
    """Auditable recommendation without silently replacing the requested method."""

    requested_method: str
    recommended_method: str
    rationale: str
    warnings: tuple[str, ...]
    matrix_symmetric: bool
    matrix_real: bool
    positive_diagonal: bool
    positive_definite_evidence: str
    nnz: int
    sparse_memory_bytes: int
    direct_memory_estimate_bytes: int
    direct_memory_budget_bytes: int | None
    direct_budget_exceeded: bool
    dense_memory_estimate_bytes: int

    def to_dict(self, *, used_method: str) -> dict[str, object]:
        return {
            "requested_method": self.requested_method,
            "used_method": used_method,
            "recommended_method": self.recommended_method,
            "rationale": self.rationale,
            "warnings": list(self.warnings),
            "matrix_contract": {
                "symmetric": self.matrix_symmetric,
                "real": self.matrix_real,
                "positive_diagonal": self.positive_diagonal,
                "positive_definite_evidence": self.positive_definite_evidence,
                "positive_definite_verified": self.positive_definite_evidence == "dense_cholesky",
                "positive_definite_assumed": self.positive_definite_evidence == "user_declared",
            },
            "resource_estimate": {
                "nnz": self.nnz,
                "sparse_memory_bytes": self.sparse_memory_bytes,
                "direct_memory_estimate_bytes": self.direct_memory_estimate_bytes,
                "direct_memory_budget_bytes": self.direct_memory_budget_bytes,
                "direct_budget_exceeded": self.direct_budget_exceeded,
                "dense_memory_estimate_bytes": self.dense_memory_estimate_bytes,
            },
        }


class LinearSolverPolicy:
    """Classify one reduced matrix and enforce an opt-in direct-memory gate."""

    _DIRECT = {"direct", "spsolve", "direct_frequency", "harmonic_direct"}
    _CG = {"cg", "conjugate_gradient"}
    _AUTO = {"auto", "automatic"}

    @classmethod
    def assess(cls, matrix: csr_matrix, method: str, parameters: dict[str, Any]) -> LinearSolverSelection:
        """Return a conservative solver recommendation for a sparse matrix."""
        reduced = matrix.tocsr()
        requested = str(method).lower()
        relative = _relative_data(reduced)
        symmetry = _is_symmetric(relative)
        matrix_real = _is_real(reduced)
        del relative
        diagonal = reduced.diagonal()
        positive_diagonal = bool(
            matrix_real and diagonal.size and np.all(np.isfinite(diagonal)) and np.all(np.real(diagonal) > 0.0)
        )
        positive_definite_evidence = _positive_definite_evidence(reduced, parameters, matrix_real and symmetry)
        sparse_bytes = _sparse_storage_bytes(reduced)
        direct_bytes = int(sparse_bytes * _positive_float(parameters, "direct_fill_factor_estimate", 10.0))
        dense_bytes = int(reduced.shape[0] * reduced.shape[1] * np.dtype(reduced.dtype).itemsize)
        budget_mb = parameters.get("direct_memory_budget_mb")
        budget_bytes = None if budget_mb is None else int(_positive_float(parameters, "direct_memory_budget_mb", 1.0) * 1024**2)
        direct_over_budget = budget_bytes is not None and direct_bytes > budget_bytes
        warnings: list[str] = []

        if requested in cls._AUTO and reduced.shape[0] <= int(parameters.get("auto_direct_max_dofs", 2000)) and not direct_over_budget:
            recommended, rationale = "direct", "small reduced system; sparse direct solve is preferred by the automatic policy"
        elif not matrix_real:
            recommended, rationale = "direct", "reduced matrix is complex; the standard direct complex route is required"
        elif positive_definite_evidence == "dense_cholesky":
            recommended, rationale = "cg", "reduced matrix is real symmetric positive definite (dense Cholesky verified)"
        elif positive_definite_evidence == "user_declared":
            recommended, rationale = "cg", "reduced matrix is assumed SPD by the explicit user declaration"
        elif symmetry:
            recommended, rationale = "minres", "reduced matrix is symmetric but positive definiteness is not established"
        else:
            recommended, rationale = "gmres", "reduced matrix is not symmetric; a nonsymmetric Krylov method is eligible"

        if requested in cls._DIRECT and direct_over_budget:
            warnings.append("direct sparse factorization estimate exceeds direct_memory_budget_mb")
            if bool(parameters.get("enforce_direct_memory_budget", False)):
                assert budget_bytes is not None
                raise InputValidationError(
                    "Direct solver refused by configured memory budget: "
                    f"estimated={direct_bytes / 1024**2:.1f} MiB, budget={budget_bytes / 1024**2:.1f} MiB."
                )
        if requested in cls._AUTO and direct_over_budget:
            warnings.append("automatic policy avoided direct sparse factorization because its estimate exceeds the memory budget")
        if requested in cls._CG and positive_definite_evidence == "not_proven":
            warnings.append("CG requested without a positive-definite matrix proof or explicit user declaration")
        if requested == "minres" and not (matrix_real and symmetry):
            warnings.append("MINRES requested for a nonsymmetric matrix")
        if requested in {"gmres", "bicgstab"} and symmetry:
            warnings.append("nonsymmetric Krylov method requested although the matrix appears symmetric")

        return LinearSolverSelection(
            requested_method=requested,
            recommended_method=recommended,
            rationale=rationale,
            warnings=tuple(warnings),
            matrix_symmetric=symmetry,
            matrix_real=matrix_real,
            positive_diagonal=positive_diagonal,
            positive_definite_evidence=positive_definite_evidence,
            nnz=int(reduced.nnz),
            sparse_memory_bytes=sparse_bytes,
            direct_memory_estimate_bytes=direct_bytes,
            direct_memory_budget_bytes=budget_bytes,
            direct_budget_exceeded=direct_over_budget,
            dense_memory_estimate_bytes=dense_bytes,
        )

    @classmethod
    def enforce_method_contract(cls, selection: LinearSolverSelection, parameters: dict[str, Any]) -> None:
        """Reject standard Krylov requests that contradict their declared contract."""
        requested = selection.requested_method
        if requested in cls._AUTO:
            return
        preconditioner = str(parameters.get("preconditioner", "none")).lower()
        petsc_preconditioners = {
            "gamg",
            "amg",
            "hypre",
            "asm",
            "bjacobi",
            "block_jacobi",
            "sor",
        }
        if requested in cls._CG and selection.positive_definite_evidence == "not_proven":
            raise InputValidationError(
                "CG requires a verified real SPD reduced matrix. For matrices larger than "
                "spd_dense_check_max_dofs, set assume_spd=true only when the model derivation "
                "establishes positive definiteness. Use MINRES for symmetric indefinite systems "
                "or GMRES/BiCGSTAB for nonsymmetric systems."
            )
        if requested == "minres" and not (selection.matrix_real and selection.matrix_symmetric):
            raise InputValidationError("MINRES requires a real symmetric reduced matrix.")
        if preconditioner in petsc_preconditioners:
            if str(parameters.get("backend", "auto")).lower() != "petsc":
                raise InputValidationError(
                    f"Preconditioner {preconditioner!r} requires backend='petsc'; "
                    "use 'jacobi' or 'ilu' for the SciPy route."
                )
            # PETSc owns the PC contract and configures it in the optional
            # adapter. Do not reject a valid PETSc KSP/PC pairing here.
            return
        if requested in {*cls._CG, "minres"} and preconditioner not in {"", "none", "jacobi"}:
            raise InputValidationError(
                f"{requested.upper()} accepts only 'none' or 'jacobi' preconditioning in the standard solver route."
            )


def linear_execution_settings(
    method: str,
    parameters: dict[str, Any],
    *,
    used_method: str | None = None,
) -> dict[str, object]:
    """Return the effective public settings recorded for one standard solve.

    The dictionary deliberately records only scalar options consumed by the
    SciPy linear route.  It avoids serializing arbitrary user analysis
    parameters into results while keeping a run reproducible enough to explain
    the choice and stopping behavior.
    """
    normalized = str(method).lower()
    effective = str(used_method or normalized).lower()
    iterative = effective not in LinearSolverPolicy._DIRECT
    return {
        "requested_method": normalized,
        "used_method": effective,
        "backend": str(parameters.get("backend", "auto")).lower(),
        "preconditioner": str(parameters.get("preconditioner", "none")).lower(),
        "rtol": float(parameters.get("rtol", 1.0e-10)) if iterative else None,
        "atol": float(parameters.get("atol", 0.0)) if iterative else None,
        "maxiter": parameters.get("maxiter") if iterative else None,
        "residual_failure_tolerance": float(parameters.get("residual_failure_tolerance", 1.0e-7)),
        "fallback_used": False,
    }


def _relative_data(matrix: csr_matrix) -> csr_matrix:
    """Scale before squaring or subtracting, including for subnormal entries."""
    dtype = np.complex128 if np.iscomplexobj(matrix.data) else np.float64
    scaled = matrix.astype(dtype, copy=True)
    data = scaled.data
    if not np.all(np.isfinite(data)):
        raise InputValidationError("Linear solver policy requires finite matrix entries.")
    if data.size:
        peak = max(float(np.max(np.abs(data.real))), float(np.max(np.abs(data.imag))))
        if peak:
            data.real[:] /= peak
            if np.iscomplexobj(data):
                data.imag[:] /= peak
    scaled.sum_duplicates()
    return scaled


def _is_symmetric(matrix: csr_matrix) -> bool:
    if matrix.shape[0] != matrix.shape[1]:
        return False
    return bool(np.linalg.norm((matrix - matrix.T).data) <= 1.0e-9 * np.linalg.norm(matrix.data))


def _is_real(matrix: csr_matrix) -> bool:
    """A real Krylov contract cannot discard even a subnormal imaginary part."""
    return not np.iscomplexobj(matrix.data) or not bool(np.any(matrix.data.imag))


def _positive_definite_evidence(matrix: csr_matrix, parameters: dict[str, Any], eligible: bool) -> str:
    """Return auditable SPD evidence without an implicit dense conversion.

    A Cholesky proof is intentionally restricted to small matrices.  Large
    sparse systems may use CG only after the caller explicitly records the
    modelling argument through ``assume_spd``; a positive diagonal is never a
    proof by itself.
    """
    if not eligible or not matrix.shape[0]:
        return "not_proven"
    if bool(parameters.get("assume_spd", False)):
        return "user_declared"
    maximum = int(parameters.get("spd_dense_check_max_dofs", 256))
    if maximum < 1:
        raise InputValidationError("spd_dense_check_max_dofs must be a positive integer.")
    if matrix.shape[0] > maximum:
        return "not_proven"
    try:
        dense = matrix.toarray()
        # LAPACK reads only one triangle. A tolerance-based routing hint
        # cannot certify the other triangle or discard a complex component.
        if np.any(dense.imag) or not np.array_equal(dense, dense.T):
            return "not_proven"
        factor = np.linalg.cholesky(dense.real)
        if not np.all(np.isfinite(factor)):
            return "not_proven"
    except np.linalg.LinAlgError:
        return "not_proven"
    return "dense_cholesky"


def _sparse_storage_bytes(matrix: csr_matrix) -> int:
    return int(matrix.data.nbytes + matrix.indices.nbytes + matrix.indptr.nbytes)


def _positive_float(parameters: dict[str, Any], name: str, default: float) -> float:
    value = float(parameters.get(name, default))
    if not np.isfinite(value) or value <= 0.0:
        raise InputValidationError(f"{name} must be a finite positive number.")
    return value
