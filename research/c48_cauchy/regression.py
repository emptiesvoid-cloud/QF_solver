"""Offline regression. Run one named unittest at a time, outside solver test collection."""

import json
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive import ADDENDUM_SHA, V8, crosswalk, read, sha
from reconstruction import EDGES, YOUNG, rational_fields, recover_local
from replay import compare, replay


class Regression(unittest.TestCase):
    def test_sealed(self):
        # The historical addendum is a regression target, never an input to replay().
        aggregate, table, fields = replay()
        json.dumps(aggregate, allow_nan=False)
        old_file = V8 / "postprocess-addendum-v1.json"
        self.assertEqual(sha(old_file), ADDENDUM_SHA)
        old = read(old_file)
        old_end = old["terminal_from_pointwise_only"]
        self.assertEqual(aggregate["prior_comparators"]["public_v6"], (771, 435))
        self.assertEqual(aggregate["prior_comparators"]["kernel_v3"], (771, 435))
        for st in aggregate["states"]:
            k = st["step"]
            original = (
                old_end["historical_free_residual_l2_N"]
                if k == 471
                else old["saved_steps_1_12"][str(k)]["free_residual_l2_N_from_saved_vector"]
            )
            self.assertTrue(st["historical_threshold_pass"])
            self.assertAlmostEqual(st["free_residual_l2_N"], original, delta=1e-20)
        result = aggregate["states"][-1]["terminal_comparators"]
        self.assertEqual(result["checks"]["cauchy_Pa"]["verdict"], "FAIL")
        for key, check in result["checks"].items():
            if key != "cauchy_Pa":
                self.assertEqual(check["verdict"], "PASS", key)
        self.assertEqual(result["energy_J"]["v8"], old_end["energy_J"]["offline_v8"])
        for name, old_name in (
            ("cauchy_pointwise", "cauchy_pointwise"),
            ("hybrid_comparator", "hybrid_cauchy_same_reference"),
        ):
            for k in ("outside_components", "max_abs_difference_Pa", "relative_L2"):
                np.testing.assert_allclose(result[name][k], old_end[old_name][k], atol=0, rtol=2e-14)
        loc = result["locations"]
        self.assertEqual((len(table), loc["sites"], loc["cells"]), (768, 424, 355))
        self.assertEqual(loc["counts"], [[0, 0, 52], [0, 0, 214], [52, 214, 236]])
        self.assertEqual(
            [z["failed_entries"] for z in loc["axial_zones_by_cell_centroid"]], [0, 0, 0, 0, 6, 105, 136, 521]
        )
        self.assertEqual((loc["worst"]["cell"], loc["worst"]["q"], loc["worst"]["ij"]), (4582, 11, "zz"))
        self.assertEqual(fields["rational_sigma_Pa"][4582, 11, 2, 2], float("314622.4960396456577341141"))
        diag = result["reconstruction"]
        self.assertTrue(all(diag["native_replay_bit_equal"].values()))
        self.assertEqual(diag["common_failures"], 764)
        self.assertEqual(diag["rational_vs_reference"]["outside_components"], 770)
        self.assertEqual(diag["substituted_E_outside"], {"yz": 340, "zz": 428, "yz+zz": 0})
        self.assertTrue(diag["identical_classic_mask"])
        self.assertEqual(diag["rational_vs_native"]["outside_components"], 0)
        self.assertEqual(diag["local_vs_rational"]["outside_components"], 0)
        self.assertEqual(diag["local_vs_native"]["outside_components"], 0)
        self.assertLess(diag["local_vs_rational"]["max_abs_difference_Pa"], 1e-6)
        self.assertEqual(diag["local_vs_reference"]["outside_components"], 768)

    def test_analytic_and_pairing(self):
        # Finite simple shear plus a rigid translation. Closed form sigma for nu=0.
        v = np.vstack((np.zeros(3), np.eye(3)))
        x = np.vstack((v, [(v[i] + v[j]) / 2 for i, j in EDGES]))
        cells = np.arange(10)[None, :]
        points = np.array([[0.25, 0.25, 0.25], [0.5, 0, 0]])
        u = np.zeros_like(x) + [2**12, -(2**11), 2**10]
        g = 0.25
        u[:, 0] += g * x[:, 1]
        exact = YOUNG / 2 * np.array([[2 * g * g + g**4, g + g**3, 0], [g + g**3, g * g, 0], [0, 0, 0]])
        for sigma in (rational_fields(x, u, cells, points)[-1], recover_local(x, u, cells, points)):
            np.testing.assert_array_equal(sigma, np.broadcast_to(exact, sigma.shape))
        sites = np.stack((points, points + 2))
        ref = dict(cell_qf_id=np.array([1, 0]), q_coordinates=sites[::-1, ::-1].copy())
        rows, q = crosswalk(ref, sites)
        np.testing.assert_array_equal(ref["q_coordinates"][rows[:, None], q], sites)
        ref["q_coordinates"][0, 0] = ref["q_coordinates"][0, 1]
        with self.assertRaisesRegex(ValueError, "bijection"):
            crosswalk(ref, sites)
        ref["cell_qf_id"][:] = 0
        with self.assertRaisesRegex(ValueError, "cell IDs"):
            crosswalk(ref, sites)
        # Equality is accepted. A single representable step above is rejected.
        tol = dict(atol=1e-4, rtol=1e-10)
        values = np.array([1e-4, np.nextafter(1e-4, np.inf), -1e-4])
        self.assertEqual(compare(values, np.zeros(3), tol)["outside"], 1)


if __name__ == "__main__":
    unittest.main()
