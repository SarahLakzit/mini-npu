"""Standard-library tests for the Step 6 analytical comparison."""

import csv
from pathlib import Path
import tempfile
import unittest

from comparison.architecture_model import (
    CONFIGURATIONS,
    all_dot_product_rows,
    all_systolic_rows,
    ceil_div,
    compare,
    dot_product_decode,
    load_operators,
    write_csv,
)


class ArchitectureModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.operators = {operator.name: operator for operator in load_operators()}
        cls.configs = {config.name: config for config in CONFIGURATIONS}
        cls.rows = all_systolic_rows()

    def test_fixed_operator_dimensions_and_macs(self):
        expected = {
            "OP1": (128, 2560, 640, 209715200),
            "OP2": (1, 256, 2048, 524288),
            "OP3": (1, 640, 2560, 1638400),
        }
        for name, values in expected.items():
            operator = self.operators[name]
            self.assertEqual(
                (operator.m, operator.k, operator.n, operator.real_macs), values
            )

    def test_twelve_unique_configuration_operator_rows(self):
        self.assertEqual(len(self.rows), 12)
        self.assertEqual(
            len({(row["configuration"], row["operator"]) for row in self.rows}), 12
        )

    def test_baseline_tile_counts_and_passes(self):
        expected = {
            "OP1": (32, 160, 640, 3276800),
            "OP2": (1, 512, 64, 32768),
            "OP3": (1, 640, 160, 102400),
        }
        baseline = self.configs["baseline_4x4_tk4"]
        for name, values in expected.items():
            row = compare(self.operators[name], baseline)
            self.assertEqual(
                (
                    row["M_tiles"],
                    row["N_tiles"],
                    row["K_tiles"],
                    row["total_K_tile_passes"],
                ),
                values,
            )

    def test_listed_storage_values(self):
        expected = {
            "baseline_4x4_tk4": 160,
            "larger_8x8_tk4": 576,
            "larger_16x16_tk4": 2176,
            "deeper_4x4_tk8": 192,
        }
        for name, storage in expected.items():
            row = compare(self.operators["OP1"], self.configs[name])
            self.assertEqual(row["listed_storage_bytes"], storage)

    def test_real_and_padded_macs_with_structural_ratio(self):
        for row in self.rows:
            self.assertEqual(row["real_MACs"], row["M"] * row["K"] * row["N"])
            padded_m = row["M_tiles"] * row["R"]
            padded_k = row["K_tiles"] * row["T_K"]
            padded_n = row["N_tiles"] * row["C"]
            self.assertEqual(row["padded_MACs"], padded_m * padded_k * padded_n)
            self.assertAlmostEqual(
                row["structural_active_PE_ratio"],
                row["real_MACs"] / row["padded_MACs"],
            )

        baseline = self.configs["baseline_4x4_tk4"]
        self.assertEqual(compare(self.operators["OP1"], baseline)["padded_MACs"], 209715200)
        self.assertEqual(compare(self.operators["OP2"], baseline)["padded_MACs"], 2097152)
        self.assertEqual(compare(self.operators["OP3"], baseline)["padded_MACs"], 6553600)

    def test_decode_structural_ratio_drops_with_array_rows(self):
        expected = {
            "baseline_4x4_tk4": 0.25,
            "larger_8x8_tk4": 0.125,
            "larger_16x16_tk4": 0.0625,
            "deeper_4x4_tk8": 0.25,
        }
        for config_name, ratio in expected.items():
            for operator_name in ("OP2", "OP3"):
                row = compare(self.operators[operator_name], self.configs[config_name])
                self.assertAlmostEqual(row["structural_active_PE_ratio"], ratio)

    def test_tile_stream_data_movement_formulas(self):
        for row in self.rows:
            passes = row["total_K_tile_passes"]
            self.assertEqual(row["A_input_bytes"], passes * row["R"] * row["T_K"])
            self.assertEqual(row["B_input_bytes"], passes * row["T_K"] * row["C"])
            self.assertEqual(row["output_bytes"], row["M"] * row["N"] * 4)
            self.assertEqual(
                row["total_data_movement_bytes"],
                row["A_input_bytes"] + row["B_input_bytes"] + row["output_bytes"],
            )

    def test_known_data_movement_values(self):
        baseline = self.configs["baseline_4x4_tk4"]
        expected = {
            "OP1": (52428800, 52428800, 327680, 105185280),
            "OP2": (524288, 524288, 8192, 1056768),
            "OP3": (1638400, 1638400, 10240, 3287040),
        }
        for name, values in expected.items():
            row = compare(self.operators[name], baseline)
            self.assertEqual(
                (
                    row["A_input_bytes"],
                    row["B_input_bytes"],
                    row["output_bytes"],
                    row["total_data_movement_bytes"],
                ),
                values,
            )

    def test_larger_arrays_and_deeper_k_have_expected_op1_effects(self):
        op1 = self.operators["OP1"]
        rows = {
            name: compare(op1, config)
            for name, config in self.configs.items()
        }
        self.assertEqual(rows["larger_8x8_tk4"]["total_K_tile_passes"], 819200)
        self.assertEqual(rows["larger_16x16_tk4"]["total_K_tile_passes"], 204800)
        self.assertEqual(rows["deeper_4x4_tk8"]["total_K_tile_passes"], 1638400)
        self.assertEqual(rows["larger_8x8_tk4"]["total_data_movement_bytes"], 52756480)
        self.assertEqual(rows["larger_16x16_tk4"]["total_data_movement_bytes"], 26542080)
        self.assertEqual(
            rows["deeper_4x4_tk8"]["total_data_movement_bytes"],
            rows["baseline_4x4_tk4"]["total_data_movement_bytes"],
        )

    def test_dot_product_decode_analysis(self):
        rows = {row["operator"]: row for row in all_dot_product_rows()}
        self.assertEqual(set(rows), {"OP2", "OP3"})
        self.assertEqual(rows["OP2"]["K_chunks_per_output"], 16)
        self.assertEqual(rows["OP3"]["K_chunks_per_output"], 40)
        for row in rows.values():
            self.assertEqual(row["structural_active_lane_ratio"], 1.0)
            self.assertEqual(row["chunk_storage_bytes"], 40)
        self.assertEqual(rows["OP2"]["retained_total_bytes"], 532736)
        self.assertEqual(rows["OP3"]["retained_total_bytes"], 1649280)
        self.assertEqual(rows["OP2"]["retained_total_listed_storage_bytes"], 296)
        self.assertEqual(rows["OP3"]["retained_total_listed_storage_bytes"], 680)
        with self.assertRaises(ValueError):
            dot_product_decode(self.operators["OP1"])

    def test_csv_output_is_deterministic_and_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first.csv"
            second = Path(directory) / "second.csv"
            write_csv(first, self.rows)
            write_csv(second, self.rows)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with first.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 12)
            self.assertEqual(rows[0]["configuration"], "baseline_4x4_tk4")
            self.assertEqual(rows[0]["operator"], "OP1")

    def test_ceil_div_validation(self):
        self.assertEqual(ceil_div(5, 4), 2)
        self.assertEqual(ceil_div(4, 4), 1)
        with self.assertRaises(ValueError):
            ceil_div(0, 4)
        with self.assertRaises(ValueError):
            ceil_div(4, 0)


if __name__ == "__main__":
    unittest.main()
