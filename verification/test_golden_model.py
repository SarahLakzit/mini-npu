"""Standard-library tests for the Step 2 golden model."""

import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from golden_model.matmul import matmul
from golden_model.qsa import selected_tokens

VECTOR_DIR = ROOT / "golden_model" / "vectors"
OPERATOR_CSV = ROOT / "workload" / "operator_shapes.csv"


class GoldenModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vector_paths = sorted(VECTOR_DIR.glob("*.json"))
        cls.vectors = {
            path.name: json.loads(path.read_text(encoding="utf-8"))
            for path in cls.vector_paths
        }
        with OPERATOR_CSV.open(newline="", encoding="utf-8") as csv_file:
            cls.operator_rows = list(csv.DictReader(csv_file))

    def test_vector_inventory(self):
        self.assertEqual(
            set(self.vectors),
            {
                "conventional_2x3_by_3x2.json",
                "zero_and_negative_values.json",
                "k_equals_one.json",
                "non_square_3x2_by_2x4.json",
                "full_k_accumulation.json",
            },
        )

    def test_every_saved_vector(self):
        for filename, vector in self.vectors.items():
            with self.subTest(vector=filename):
                actual = matmul(vector["a"], vector["b"])
                self.assertEqual(actual, vector["expected_output"])
                self.assertTrue(vector["expected_calculations"])

    def test_matrix_orientation(self):
        a = [[1, 2, 3], [4, 5, 6]]
        b = [[7, 8], [9, 10], [11, 12]]
        forward = matmul(a, b)
        reverse = matmul(b, a)
        self.assertEqual(forward, [[58, 64], [139, 154]])
        self.assertEqual(reverse, [[39, 54, 69], [49, 68, 87], [59, 82, 105]])
        self.assertEqual((len(forward), len(forward[0])), (2, 2))
        self.assertEqual((len(reverse), len(reverse[0])), (3, 3))

    def test_incompatible_dimensions(self):
        with self.assertRaisesRegex(ValueError, "Inner dimensions"):
            matmul([[1, 2]], [[1, 2]])

    def test_ragged_matrices(self):
        with self.assertRaisesRegex(ValueError, "A is ragged"):
            matmul([[1, 2], [3]], [[1], [2]])
        with self.assertRaisesRegex(ValueError, "B is ragged"):
            matmul([[1, 2]], [[1], [2, 3]])

    def test_empty_matrices(self):
        invalid_matrices = ([], [[]], [[], []])
        for invalid in invalid_matrices:
            with self.subTest(matrix=invalid):
                with self.assertRaises(ValueError):
                    matmul(invalid, [[1]])
        with self.assertRaises(ValueError):
            matmul([[1]], [])

    def test_full_accumulation_across_k(self):
        actual = matmul([[1, 2, 3, 4]], [[1], [10], [100], [1000]])
        self.assertEqual(actual, [[4321]])
        self.assertNotEqual(actual, [[321]])

    def test_exact_large_integer_arithmetic(self):
        big = 2**100
        self.assertEqual(matmul([[big, 2]], [[3], [4]]), [[3 * big + 8]])

    def test_non_integer_values_are_rejected(self):
        for value in (True, 1.5, "2"):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    matmul([[value]], [[1]])

    def test_fixed_operator_metadata(self):
        expected = {
            "OP1": ("prefill", 128, 2560, 640, 1),
            "OP2": ("decode", 1, 256, 2048, 1),
            "OP3": ("decode", 1, 640, 2560, 1),
        }
        self.assertEqual({row["operator_id"] for row in self.operator_rows}, set(expected))
        for row in self.operator_rows:
            with self.subTest(operator=row["operator_id"]):
                actual = (
                    row["phase"],
                    int(row["M"]),
                    int(row["K"]),
                    int(row["N"]),
                    int(row["batch_size"]),
                )
                self.assertEqual(actual, expected[row["operator_id"]])

    def test_operator_macs_equal_m_times_k_times_n(self):
        for row in self.operator_rows:
            with self.subTest(operator=row["operator_id"]):
                product = int(row["M"]) * int(row["K"]) * int(row["N"])
                self.assertEqual(int(row["macs"]), product)

    def test_full_operator_shape_checks_without_materialization(self):
        expected_outputs = {"OP1": (128, 640), "OP2": (1, 2048), "OP3": (1, 2560)}
        for row in self.operator_rows:
            with self.subTest(operator=row["operator_id"]):
                m, k, n = int(row["M"]), int(row["K"]), int(row["N"])
                a_shape = (m, k)
                b_shape = (k, n)
                self.assertEqual(a_shape[1], b_shape[0])
                self.assertEqual(
                    (a_shape[0], b_shape[1]),
                    expected_outputs[row["operator_id"]],
                )

    def test_qsa_full_budget_without_tail(self):
        self.assertEqual(selected_tokens(512, 0), 2048)

    def test_qsa_fewer_complete_blocks(self):
        self.assertEqual(selected_tokens(17, 0), 68)

    def test_qsa_tail_lengths(self):
        expected = {1: 29, 2: 30, 3: 31}
        for tail, token_count in expected.items():
            with self.subTest(tail=tail):
                self.assertEqual(selected_tokens(7, tail), token_count)

    def test_qsa_zero_boundary(self):
        self.assertEqual(selected_tokens(0, 0), 0)

    def test_qsa_invalid_bounds(self):
        invalid = ((-1, 0), (513, 0), (0, -1), (0, 4))
        for blocks, tail in invalid:
            with self.subTest(blocks=blocks, tail=tail):
                with self.assertRaises(ValueError):
                    selected_tokens(blocks, tail)

    def test_qsa_non_integer_bounds(self):
        for blocks, tail in ((1.0, 0), (True, 0), (1, 1.5), (1, False)):
            with self.subTest(blocks=blocks, tail=tail):
                with self.assertRaises(TypeError):
                    selected_tokens(blocks, tail)


if __name__ == "__main__":
    unittest.main()
