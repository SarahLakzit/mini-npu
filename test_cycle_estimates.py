"""Standard-library tests for the Step 8 analytical cycle estimates."""

import csv
from pathlib import Path
import tempfile
import unittest

from comparison.architecture_model import CONFIGURATIONS, load_operators
from comparison.cycle_estimates import (
    BASELINE_CONFIGURATION,
    CSV_FIELDS,
    FULL_SHAPE_BASELINE,
    RTL_UNVALIDATED_CONFIG,
    all_rows,
    estimate,
    estimate_operator,
    write_csv,
)

ROOT = Path(__file__).resolve().parents[1]


class CycleEstimateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.operators = {operator.name: operator for operator in load_operators()}
        cls.configs = {config.name: config for config in CONFIGURATIONS}
        cls.rows = all_rows()

    def test_configuration_phase_costs(self):
        expected = {
            "baseline_4x4_tk4": (16, 16, 16, 7, 3, 26),
            "larger_8x8_tk4": (32, 32, 32, 11, 7, 50),
            "larger_16x16_tk4": (64, 64, 64, 19, 15, 98),
            "deeper_4x4_tk8": (32, 32, 32, 11, 3, 46),
        }
        for name, values in expected.items():
            config = self.configs[name]
            row = estimate(128, 2560, 640, config.r, config.c, config.t_k)
            self.assertEqual(
                (
                    row["A_beats"],
                    row["B_beats"],
                    row["concurrent_load_cycles"],
                    row["execute_cycles_per_pass"],
                    row["drain_cycles_per_pass"],
                    row["cycles_per_K_pass"],
                ),
                values,
            )

    def test_unequal_streams_use_concurrent_maximum_not_sum(self):
        row = estimate(8, 4, 4, 8, 4, 4)
        self.assertEqual(row["A_beats"], 32)
        self.assertEqual(row["B_beats"], 16)
        self.assertEqual(row["concurrent_load_cycles"], 32)
        self.assertNotEqual(row["concurrent_load_cycles"], 48)
        self.assertEqual(row["estimated_no_stall_cycles"], 79)

    def test_generalized_baseline_matches_accepted_step7_observations(self):
        expected = {
            "one_tile_full_4x4x4": (4, 4, 4, 43),
            "one_tile_padded_1x1x1": (1, 1, 1, 28),
            "two_k_tiles_k5": (2, 5, 3, 59),
            "multiple_m_n_8x4x8": (8, 4, 8, 172),
            "combined_edges_5x5x5": (5, 5, 5, 237),
        }
        path = ROOT / "results/step_07_timing_results.csv"
        with path.open(newline="", encoding="utf-8") as handle:
            observed_rows = {row["name"]: row for row in csv.DictReader(handle)}
        for name, (m, k, n, cycles) in expected.items():
            observed = observed_rows[name]
            self.assertEqual(observed["status"], "PASS")
            self.assertEqual(int(observed["observed_cycles"]), cycles)
            self.assertEqual(int(observed["predicted_cycles"]), cycles)
            self.assertEqual(estimate(m, k, n, 4, 4, 4)["estimated_no_stall_cycles"], cycles)

    def test_known_full_shape_cycle_totals(self):
        expected = {
            "baseline_4x4_tk4": {"OP1": 85283840, "OP2": 854528, "OP3": 2665600},
            "larger_8x8_tk4": {"OP1": 41043200, "OP2": 821504, "OP3": 2562880},
            "larger_16x16_tk4": {"OP1": 20152640, "OP2": 804992, "OP3": 2511520},
            "deeper_4x4_tk8": {"OP1": 75453440, "OP2": 756224, "OP3": 2358400},
        }
        actual = {
            (row["configuration"], row["operator"]): row["estimated_no_stall_cycles"]
            for row in self.rows
        }
        for config_name, operators in expected.items():
            for operator_name, cycles in operators.items():
                self.assertEqual(actual[(config_name, operator_name)], cycles)

    def test_twelve_rows_have_correct_tiles_copies_and_outputs(self):
        expected = {
            "baseline_4x4_tk4": {
                "OP1": (32, 160, 640, 3276800, 5120),
                "OP2": (1, 512, 64, 32768, 512),
                "OP3": (1, 640, 160, 102400, 640),
            },
            "larger_8x8_tk4": {
                "OP1": (16, 80, 640, 819200, 1280),
                "OP2": (1, 256, 64, 16384, 256),
                "OP3": (1, 320, 160, 51200, 320),
            },
            "larger_16x16_tk4": {
                "OP1": (8, 40, 640, 204800, 320),
                "OP2": (1, 128, 64, 8192, 128),
                "OP3": (1, 160, 160, 25600, 160),
            },
            "deeper_4x4_tk8": {
                "OP1": (32, 160, 320, 1638400, 5120),
                "OP2": (1, 512, 32, 16384, 512),
                "OP3": (1, 640, 80, 51200, 640),
            },
        }
        self.assertEqual(len(self.rows), 12)
        self.assertEqual(len({(row["configuration"], row["operator"]) for row in self.rows}), 12)
        for row in self.rows:
            values = expected[row["configuration"]][row["operator"]]
            self.assertEqual(
                (
                    row["M_tiles"],
                    row["N_tiles"],
                    row["K_tiles"],
                    row["total_K_tile_passes"],
                    row["output_tiles"],
                ),
                values,
            )
            self.assertEqual(row["output_copy_cycles"], row["output_tiles"])
            self.assertEqual(row["real_output_handshakes"], row["M"] * row["N"])

    def test_independent_expanded_and_compact_formulas(self):
        for row in self.rows:
            passes = row["total_K_tile_passes"]
            load = row["T_K"] * max(row["R"], row["C"])
            execute = row["T_K"] + max(row["R"], row["C"]) - 1
            drain = min(row["R"], row["C"]) - 1
            expanded = (
                passes * load
                + passes * execute
                + passes * drain
                + row["output_tiles"]
                + row["M"] * row["N"]
            )
            compact = passes * (load + execute + drain) + row["output_tiles"] + row["M"] * row["N"]
            self.assertEqual(row["concurrent_load_cycles"], load)
            self.assertEqual(row["execute_cycles_per_pass"], execute)
            self.assertEqual(row["drain_cycles_per_pass"], drain)
            self.assertEqual(row["estimated_no_stall_cycles"], expanded)
            self.assertEqual(row["estimated_no_stall_cycles"], compact)

    def test_fixed_operator_dimensions_and_real_mac_metadata(self):
        expected = {
            "OP1": (128, 2560, 640, 209715200),
            "OP2": (1, 256, 2048, 524288),
            "OP3": (1, 640, 2560, 1638400),
        }
        self.assertEqual(set(self.operators), set(expected))
        for name, values in expected.items():
            operator = self.operators[name]
            self.assertEqual((operator.m, operator.k, operator.n, operator.real_macs), values)

    def test_evidence_categories_are_complete_and_unmerged(self):
        baseline = [row for row in self.rows if row["configuration"] == BASELINE_CONFIGURATION]
        alternatives = [row for row in self.rows if row["configuration"] != BASELINE_CONFIGURATION]
        self.assertEqual(len(baseline), 3)
        self.assertEqual(len(alternatives), 9)
        for row in baseline:
            self.assertEqual(row["evidence_category"], FULL_SHAPE_BASELINE)
            self.assertEqual(row["RTL_validated"], "small_cases_only")
        for row in alternatives:
            self.assertEqual(row["evidence_category"], RTL_UNVALIDATED_CONFIG)
            self.assertEqual(row["RTL_validated"], "false")
            self.assertIn("unverified configuration", row["limitations"])

    def test_no_observed_full_workload_or_unsupported_result_is_emitted(self):
        forbidden_fields = {
            "real_chip_seconds",
            "frequency_hz",
            "throughput",
            "power",
            "area",
            "measured_speedup",
        }
        self.assertTrue(forbidden_fields.isdisjoint(CSV_FIELDS))
        for row in self.rows:
            self.assertEqual(row["observed_cycles"], "not_observed")
            self.assertEqual(row["full_workload_RTL_simulation"], "false")
            self.assertEqual(row["stall_assumption"], "no_stalls")
            self.assertEqual(row["output_backpressure"], "none")
            self.assertIsInstance(row["estimated_no_stall_cycles"], int)
            self.assertGreater(row["estimated_no_stall_cycles"], 0)

    def test_csv_is_deterministic_and_committed_output_is_current(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first.csv"
            second = Path(directory) / "second.csv"
            write_csv(first, self.rows)
            write_csv(second, all_rows())
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertEqual(first.read_bytes(), (ROOT / "comparison/cycle_estimates.csv").read_bytes())
            with first.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                self.assertEqual(tuple(reader.fieldnames), CSV_FIELDS)
                self.assertEqual(len(list(reader)), 12)

    def test_no_dot_product_cycle_estimate_is_emitted(self):
        self.assertFalse(any("dot_product" in field for field in CSV_FIELDS))
        for row in self.rows:
            self.assertNotIn("dot", row["configuration"].lower())
            self.assertNotIn("dot", row["operator"].lower())

    def test_positive_integer_validation(self):
        for values in (
            (0, 1, 1, 4, 4, 4),
            (1, -1, 1, 4, 4, 4),
            (1, 1, 1, 0, 4, 4),
            (1, 1, 1, 4, 4, 0),
            (True, 1, 1, 4, 4, 4),
            (1.0, 1, 1, 4, 4, 4),
        ):
            with self.assertRaises(ValueError):
                estimate(*values)


if __name__ == "__main__":
    unittest.main()
