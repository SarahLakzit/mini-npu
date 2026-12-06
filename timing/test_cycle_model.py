"""Unit tests for the Step 7 exact small-case cycle model."""

import unittest

from timing.cycle_model import (
    DEFAULT_RANDOM_CASES,
    DEFAULT_RANDOM_SEED,
    DRAIN_CYCLES,
    EXECUTE_CYCLES,
    FIXED_CYCLES_PER_K_PASS,
    LOAD_BEATS_PER_STREAM,
    all_cases,
    ceil_div,
    directed_cases,
    make_case,
    output_tile_rows,
    predict_case,
    randomized_cases,
    tile_counts,
)


class CycleModelTests(unittest.TestCase):
    def test_fixed_rtl_phase_costs(self):
        self.assertEqual(LOAD_BEATS_PER_STREAM, 16)
        self.assertEqual(EXECUTE_CYCLES, 7)
        self.assertEqual(DRAIN_CYCLES, 3)
        self.assertEqual(FIXED_CYCLES_PER_K_PASS, 26)

    def test_ceil_div_and_dimension_validation(self):
        self.assertEqual(ceil_div(4, 4), 1)
        self.assertEqual(ceil_div(5, 4), 2)
        with self.assertRaises(ValueError):
            ceil_div(0, 4)
        with self.assertRaises(ValueError):
            tile_counts(0, 1, 1)

    def test_tile_counts_and_passes(self):
        self.assertEqual(
            tile_counts(5, 5, 5),
            {
                "M_tiles": 2,
                "N_tiles": 2,
                "K_tiles": 2,
                "K_tile_passes": 8,
                "output_tiles": 4,
                "real_outputs": 25,
            },
        )

    def test_output_tiles_emit_only_real_outputs(self):
        rows = output_tile_rows(5, 7)
        self.assertEqual([row["outputs"] for row in rows], [16, 12, 4, 3])
        self.assertEqual(sum(row["outputs"] for row in rows), 35)

    def test_known_no_stall_predictions(self):
        expected = {
            "one_tile_full_4x4x4": 43,
            "one_tile_padded_1x1x1": 28,
            "two_k_tiles_k5": 59,
            "multiple_m_n_8x4x8": 172,
            "combined_edges_5x5x5": 237,
        }
        for case in directed_cases()[:5]:
            self.assertEqual(
                predict_case(case)["predicted_operation_cycles_after_start"],
                expected[case["name"]],
            )

    def test_independent_input_stalls_use_maximum(self):
        rows = {
            case["name"]: predict_case(case)["predicted_operation_cycles_after_start"]
            for case in directed_cases()
        }
        self.assertEqual(rows["a_only_valid_gaps"], 46)
        self.assertEqual(rows["b_only_valid_gaps"], 48)
        self.assertEqual(rows["independent_ab_valid_gaps"], 48)
        self.assertEqual(rows["multi_k_independent_stalls"], 66)

    def test_output_backpressure_and_prevalid_ready(self):
        rows = {
            case["name"]: predict_case(case)["predicted_operation_cycles_after_start"]
            for case in directed_cases()
        }
        self.assertEqual(rows["first_and_last_output_stalls"], 48)
        self.assertEqual(rows["short_long_output_stalls"], 87)
        self.assertEqual(rows["ready_low_before_valid"], 43)

    def test_phase_breakdown_adds_to_exact_total(self):
        for case in all_cases():
            prediction = predict_case(case)
            phase_sum = (
                prediction["load_cycles"]
                + prediction["execute_cycles"]
                + prediction["drain_cycles"]
                + prediction["writeback_cycles"]
            )
            self.assertEqual(phase_sum, prediction["predicted_operation_cycles_after_start"])
            self.assertEqual(
                sum(prediction["output_backpressure_per_tile"]),
                prediction["output_backpressure_cycles"],
            )

    def test_directed_inventory_is_complete(self):
        cases = directed_cases()
        self.assertEqual(len(cases), 12)
        self.assertEqual(len({case["name"] for case in cases}), 12)
        self.assertTrue(all(case["seed"] is not None for case in cases))

    def test_random_inventory_and_seeds_are_deterministic(self):
        first = randomized_cases()
        second = randomized_cases(DEFAULT_RANDOM_SEED, DEFAULT_RANDOM_CASES)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 20)
        for index, case in enumerate(first):
            expected_seed = DEFAULT_RANDOM_SEED + index
            self.assertEqual(case["seed"], expected_seed)
            self.assertEqual(case["stall_seed"], expected_seed ^ 0x6A6A6A6A)
            self.assertTrue(1 <= case["M"] <= 5)
            self.assertTrue(1 <= case["K"] <= 9)
            self.assertTrue(1 <= case["N"] <= 5)
            predict_case(case)
        self.assertEqual(len(all_cases()), 32)

    def test_invalid_input_schedule_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "one input mask per K-tile pass"):
            make_case("bad_mask_count", 4, 4, 4, input_valid_low=[])
        with self.assertRaisesRegex(ValueError, "beyond the final acceptance"):
            make_case(
                "late_mask", 4, 4, 4,
                input_valid_low=[{"a": [16], "b": []}],
            )

    def test_invalid_output_schedule_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "one output stall length"):
            make_case("bad_output_count", 4, 4, 4, output_stall_lengths=[])
        with self.assertRaisesRegex(ValueError, "nonnegative integers"):
            make_case(
                "negative_output_stall", 1, 1, 1,
                output_stall_lengths=[-1],
            )


if __name__ == "__main__":
    unittest.main()
