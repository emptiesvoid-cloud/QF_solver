import numpy as np

from solveur.verification.mitc4_modal_plate import (
    Mitc4SimplySupportedPlateStudy,
    _subspace_mac_min,
)


def test_repeated_modes_are_compared_as_an_invariant_subspace() -> None:
    reference = np.array([[1.0, 0.0], [0.0, 1.0], [0.0, 0.0]])
    rotation = np.array([[1.0, 1.0], [-1.0, 1.0]]) / np.sqrt(2.0)

    np.testing.assert_allclose(
        _subspace_mac_min(reference @ rotation, reference),
        1.0,
        atol=1.0e-14,
    )


def test_mitc4_plate_first_four_modes_converge_to_navier_reference(record_property) -> None:
    import pytest
    from solveur.api import solve_model
    from solveur.core.analyses.dynamic_reduction import DynamicDofReducer
    from solveur.core.assembly.assembler import GlobalAssembler
    from solveur.core.errors import ModalResidualValidationError

    # Assert the native decision on each grid. The refused values below are
    # diagnostic observations only, never a successful native modal result.
    study = Mitc4SimplySupportedPlateStudy(meshes=(4, 8, 12))
    rigidity = 70e9 * 0.01**3 / (12 * (1 - 0.3**2))
    hz = np.pi/2 * np.sqrt(rigidity / 27) * np.array([2, 5, 5, 8])
    first_errors = {}
    for size in study.meshes:
        model, _ = study._model(size)
        dofs = model.dof_manager()
        assembler = GlobalAssembler()
        stiff, mass, _, _ = assembler.assemble_stiffness_and_mass(model, dofs)
        reducer = DynamicDofReducer.from_system(model, dofs, mass, stiff, assembler.fixed_indices(model, dofs))
        k, m = reducer.stiffness, reducer.mass
        assert (k.nnz + m.nnz > 100_000) == (size == 12)
        if size == 12:
            with pytest.raises(ModalResidualValidationError, match="sparse_work_budget") as raised:
                solve_model(model, enforce_policy=False)
            error = raised.value
            assert error.validation_status == "INCONCLUSIVE"
            rejected = error.computed_result
            assert rejected["status"] == "INCONCLUSIVE"
            assert rejected["solver"]["modal_use_policy"] == "CERTIFIED_ONLY"
            values, modes = rejected["eigenvalues"], rejected["modes"]
        else:
            result = solve_model(model, enforce_policy=False)
            assert result.solver["modal_validation_status"] == "PASS_CERTIFIED"
            values, modes = result.eigenvalues, result.modes

        assert len(values) == 6 and np.all(np.diff(values) >= 0) and np.all(values > 0)
        x = np.column_stack([reducer.reduce_state(col) for col in modes.T])
        gram = x.T @ (m @ x)
        assert np.isfinite(gram).all() and np.linalg.norm(gram - np.eye(6), ord="fro") <= 1e-7
        # Independently reduce the generalized problem to a standard symmetric
        # problem using Cholesky and a complete dense eigensolve.
        chol = np.linalg.cholesky(m.toarray())
        h = np.linalg.solve(chol, np.linalg.solve(chol, k.toarray()).T)
        ref = np.linalg.eigvalsh((h + h.T) / 2)
        np.testing.assert_allclose(values, ref[:6], rtol=1e-7, atol=0)
        kx, mx = k @ x, (m @ x) * values
        rel = np.linalg.norm(kx - mx, axis=0) / np.maximum(np.linalg.norm(kx, axis=0), np.linalg.norm(mx, axis=0))
        assert np.isfinite(rel).all() and max(rel) <= 1e-7
        errors = abs(np.sqrt(values[:4])/(2*np.pi)/hz - 1)
        first_errors[size] = float(errors[0])
        record_property(f"grid_{size}_dofs", k.shape[0])
        record_property(f"grid_{size}_first_error", first_errors[size])
        record_property(f"grid_{size}_max_relative", float(max(rel)))
        if size == 12:
            assert k.nnz + m.nnz > 100_000
            uz = [dofs.index(i, "UZ") for i in range(model.node_count)]
            observed = modes[uz, :4]
            u, v = model.nodes[:, 0], model.nodes[:, 1] + 0.5
            orders = [(1, 1), (1, 2), (2, 1), (2, 2)]
            exact = np.column_stack([np.sin(i*np.pi*u)*np.sin(j*np.pi*v) for i, j in orders])
            assert max(errors) < 0.035
            for group in ([0], [1, 2], [3]):
                assert _subspace_mac_min(observed[:, group], exact[:, group]) > 0.999
    assert set(first_errors) == {4, 8, 12}
    assert first_errors[12] < first_errors[4]
