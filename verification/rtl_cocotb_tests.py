"""Comprehensive Step 5 cocotb checks for the fixed 4x4 Mini-NPU RTL."""

from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import random
import re
import sys

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from golden_model.matmul import matmul  # noqa: E402

R = 4
C = 4
T_K = 4
RESULTS = ROOT / "results"
FAILURES = RESULTS / "step_05_failures"
RESULTS.mkdir(parents=True, exist_ok=True)
FAILURES.mkdir(parents=True, exist_ok=True)

BASE_SEED = int(os.environ.get("MINI_NPU_RANDOM_BASE_SEED", "20261201"))
RANDOM_CASES = int(os.environ.get("MINI_NPU_RANDOM_CASES", "200"))
REPLAY_FILE = os.environ.get("MINI_NPU_REPLAY_FILE")


@dataclass
class MatrixCase:
    name: str
    a: list
    b: list
    seed: int | None = None
    stall_seed: int | None = None
    categories: list = field(default_factory=list)

    def __post_init__(self):
        # Validate every source value before any RTL clock or stream activity.
        for matrix_name, matrix in (("A", self.a), ("B", self.b)):
            for row_index, row in enumerate(matrix):
                for column_index, value in enumerate(row):
                    if not isinstance(value, int) or isinstance(value, bool) or not -128 <= value <= 127:
                        raise ValueError(
                            f"{self.name}: matrix {matrix_name} element "
                            f"[{row_index}][{column_index}] has value {value}; "
                            "allowed signed INT8 range is -128 through 127"
                        )

    @property
    def m(self):
        return len(self.a)

    @property
    def k(self):
        return len(self.b)

    @property
    def n(self):
        return len(self.b[0])


class Coverage:
    def __init__(self):
        self.data = {
            "status": "IN_PROGRESS",
            "configuration": {"R": R, "C": C, "T_K": T_K},
            "directed_arithmetic": [],
            "randomized": {
                "base_seed": BASE_SEED,
                "requested_cases": RANDOM_CASES,
                "passed_cases": 0,
                "first_seed": BASE_SEED,
                "last_seed": BASE_SEED + RANDOM_CASES - 1,
                "status": "NOT_RUN",
            },
            "totals": {
                "directed_arithmetic_cases": 0,
                "randomized_cases": 0,
                "protocol_cases": 0,
                "reset_phase_cases": 0,
                "control_cases": 0,
                "exact_outputs_checked": 0,
            },
            "directed_categories": {},
            "tile_counts": {},
            "padding_types": {},
            "stall_types": {},
            "reset_phases": {},
            "errors": {},
            "protocol_checks": {},
            "failures": [],
        }

    def increment(self, group, key, amount=1):
        target = self.data[group]
        target[key] = target.get(key, 0) + amount

    def save(self):
        if REPLAY_FILE:
            path = RESULTS / "step_05_replay_coverage.json"
        else:
            path = RESULTS / "step_05_coverage.json"
        path.write_text(json.dumps(self.data, indent=2) + "\n", encoding="utf-8")


COVERAGE = Coverage()


def signed32(value):
    value = int(value)
    return value - (1 << 32) if value & (1 << 31) else value


def stable_seed(name):
    return int.from_bytes(hashlib.sha256(name.encode("utf-8")).digest()[:4], "big")


def record_failure(case, expected, actual, error):
    safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", case.name)
    path = FAILURES / f"{safe_name}.json"
    replay_command = (
        ".venv/bin/python verification/run_rtl_verify.py "
        f"--replay-file {path.relative_to(ROOT)}"
    )
    payload = {
        "kind": "arithmetic_matrix",
        "name": case.name,
        "dimensions": {"M": case.m, "K": case.k, "N": case.n},
        "seed": case.seed,
        "stall_seed": case.stall_seed,
        "a": case.a,
        "b": case.b,
        "expected": expected,
        "accepted_actual_row_major": actual,
        "error": str(error),
        "reproduction_command": replay_command,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    relative = str(path.relative_to(ROOT))
    if relative not in COVERAGE.data["failures"]:
        COVERAGE.data["failures"].append(relative)
    COVERAGE.data["status"] = "FAIL"
    COVERAGE.save()


def record_nonmatrix_failure(name, error, details=None):
    safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", name)
    path = FAILURES / f"{safe_name}.json"
    payload = {
        "kind": "protocol_or_control",
        "name": name,
        "error": str(error),
        "details": details or {},
        "reproduction_command": "make rtl-verify",
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    relative = str(path.relative_to(ROOT))
    if relative not in COVERAGE.data["failures"]:
        COVERAGE.data["failures"].append(relative)
    COVERAGE.data["status"] = "FAIL"
    COVERAGE.save()


class DutDriver:
    def __init__(self, dut):
        self.dut = dut

    def snapshot(self):
        dut = self.dut
        return {
            "busy": int(dut.busy.value),
            "done": int(dut.done.value),
            "error": int(dut.error.value),
            "error_code": int(dut.error_code.value),
            "a_ready": int(dut.a_in_ready.value),
            "b_ready": int(dut.b_in_ready.value),
            "a_valid": int(dut.a_in_valid.value),
            "a_data": int(dut.a_in_data.value),
            "a_last": int(dut.a_in_last.value),
            "b_valid": int(dut.b_in_valid.value),
            "b_data": int(dut.b_in_data.value),
            "b_last": int(dut.b_in_last.value),
            "out_valid": int(dut.out_valid.value),
            "out_ready": int(dut.out_ready.value),
            "out_data": signed32(dut.out_data.value),
            "out_m0": int(dut.out_m0.value),
            "out_n0": int(dut.out_n0.value),
            "out_row": int(dut.out_row.value),
            "out_col": int(dut.out_col.value),
            "out_last": int(dut.out_last.value),
        }

    async def cycle(
        self,
        rst_n=1,
        start=0,
        m=0,
        k=0,
        n=0,
        a_valid=0,
        a_data=0,
        a_last=0,
        b_valid=0,
        b_data=0,
        b_last=0,
        out_ready=1,
    ):
        # Drive after the falling edge, sample settled pre-edge values, then
        # cross the rising edge. Handshake accounting uses the pre-edge values.
        await FallingEdge(self.dut.clk)
        self.dut.rst_n.value = rst_n
        self.dut.start.value = start
        self.dut.M.value = m
        self.dut.K.value = k
        self.dut.N.value = n
        self.dut.a_in_valid.value = a_valid
        self.dut.a_in_data.value = a_data & 0xFF
        self.dut.a_in_last.value = a_last
        self.dut.b_in_valid.value = b_valid
        self.dut.b_in_data.value = b_data & 0xFF
        self.dut.b_in_last.value = b_last
        self.dut.out_ready.value = out_ready
        await ReadOnly()
        pre = self.snapshot()
        await RisingEdge(self.dut.clk)
        await ReadOnly()
        post = self.snapshot()
        return pre, post

    async def reset(self):
        for _ in range(2):
            _, post = await self.cycle(rst_n=0, out_ready=0)
            assert post["done"] == 0
        _, post = await self.cycle(out_ready=0)
        assert post["busy"] == 0
        assert post["done"] == 0
        assert post["error"] == 0
        assert post["error_code"] == 0
        assert post["out_valid"] == 0
        assert post["a_ready"] == 0
        assert post["b_ready"] == 0

    async def start(self, m, k, n):
        _, post = await self.cycle(start=1, m=m, k=k, n=n)
        return post


def make_a_stream(case):
    stream = []
    for m0 in range(0, case.m, R):
        for n0 in range(0, case.n, C):
            del n0  # A intentionally repeats for every N tile.
            for k0 in range(0, case.k, T_K):
                for r in range(R):
                    for t in range(T_K):
                        row = m0 + r
                        column = k0 + t
                        real = row < case.m and column < case.k
                        stream.append(
                            (case.a[row][column] if real else 0, int(r == R - 1 and t == T_K - 1))
                        )
    return stream


def make_b_stream(case):
    stream = []
    for m0 in range(0, case.m, R):
        del m0  # B intentionally repeats for every M tile.
        for n0 in range(0, case.n, C):
            for k0 in range(0, case.k, T_K):
                for t in range(T_K):
                    for c in range(C):
                        row = k0 + t
                        column = n0 + c
                        real = row < case.k and column < case.n
                        stream.append(
                            (case.b[row][column] if real else 0, int(t == T_K - 1 and c == C - 1))
                        )
    return stream


def record_shape_coverage(case):
    m_tiles = (case.m + R - 1) // R
    n_tiles = (case.n + C - 1) // C
    k_tiles = (case.k + T_K - 1) // T_K
    COVERAGE.increment("tile_counts", "single_m_tile" if m_tiles == 1 else "multiple_m_tiles")
    COVERAGE.increment("tile_counts", "single_n_tile" if n_tiles == 1 else "multiple_n_tiles")
    COVERAGE.increment("tile_counts", "single_k_tile" if k_tiles == 1 else "multiple_k_tiles")
    if case.m % R:
        COVERAGE.increment("padding_types", "M_edge")
    if case.n % C:
        COVERAGE.increment("padding_types", "N_edge")
    if case.k % T_K:
        COVERAGE.increment("padding_types", "K_edge")
    if case.m % R and case.n % C and case.k % T_K:
        COVERAGE.increment("padding_types", "combined_M_N_K")


async def run_matrix(
    driver,
    case,
    count_kind="other",
    random_stalls=False,
    output_stall_pattern=None,
    a_delay=0,
    b_delay=0,
    busy_start=False,
):
    expected = matmul(case.a, case.b)
    actual = [None] * (case.m * case.n)
    a_stream = make_a_stream(case)
    b_stream = make_b_stream(case)
    a_position = 0
    b_position = 0
    seen = set()
    cycles = 0
    done_seen = False
    previous_a_stall = False
    previous_b_stall = False
    previous_a_offer = None
    previous_b_offer = None
    previous_output_stall = False
    previous_output = None
    output_offer_active = False
    output_stalls_left = 0
    a_completed_first = False
    b_completed_first = False

    if random_stalls:
        assert case.stall_seed is not None
        a_rng = random.Random(case.stall_seed ^ 0x11111111)
        b_rng = random.Random(case.stall_seed ^ 0x22222222)
        out_rng = random.Random(case.stall_seed ^ 0x33333333)
    else:
        a_rng = b_rng = out_rng = None

    tile_passes = ((case.m + 3) // 4) * ((case.n + 3) // 4) * ((case.k + 3) // 4)
    watchdog = 2000 + 300 * tile_passes + 60 * case.m * case.n

    try:
        await driver.reset()
        post = await driver.start(case.m, case.k, case.n)
        assert post["busy"] == 1 and post["done"] == 0 and post["error"] == 0

        while not done_seen:
            if cycles >= watchdog:
                raise AssertionError(f"watchdog expired after {cycles} cycles")

            a_pending = a_position < len(a_stream)
            b_pending = b_position < len(b_stream)
            a_data, a_last = a_stream[a_position] if a_pending else (0, 0)
            b_data, b_last = b_stream[b_position] if b_pending else (0, 0)

            if previous_a_stall:
                a_valid = 1
            elif not a_pending or cycles < a_delay:
                a_valid = 0
            elif a_rng is not None:
                a_valid = int(a_rng.random() >= 0.28)
            else:
                a_valid = 1

            if previous_b_stall:
                b_valid = 1
            elif not b_pending or cycles < b_delay:
                b_valid = 0
            elif b_rng is not None:
                b_valid = int(b_rng.random() >= 0.28)
            else:
                b_valid = 1

            if previous_a_stall:
                assert (a_data, a_last) == previous_a_offer
            if previous_b_stall:
                assert (b_data, b_last) == previous_b_offer

            if output_stall_pattern is not None:
                out_ready = 1
                if int(driver.dut.out_valid.value):
                    if not output_offer_active:
                        output_stalls_left = output_stall_pattern[len(seen) % len(output_stall_pattern)]
                        output_offer_active = True
                    if output_stalls_left > 0:
                        out_ready = 0
                        output_stalls_left -= 1
            elif out_rng is not None:
                out_ready = int(out_rng.random() >= 0.38)
            else:
                out_ready = 1

            start_pulse = 0
            drive_m, drive_k, drive_n = case.m, case.k, case.n
            if busy_start and cycles == 2:
                start_pulse = 1
                drive_m, drive_k, drive_n = 1, 1, 1

            pre, post = await driver.cycle(
                start=start_pulse,
                m=drive_m,
                k=drive_k,
                n=drive_n,
                a_valid=a_valid,
                a_data=a_data,
                a_last=a_last,
                b_valid=b_valid,
                b_data=b_data,
                b_last=b_last,
                out_ready=out_ready,
            )
            cycles += 1

            if start_pulse:
                assert pre["busy"] == 1, "busy-time start was not issued while busy"

            if previous_output_stall:
                current_output = tuple(
                    pre[key]
                    for key in ("out_valid", "out_data", "out_m0", "out_n0", "out_row", "out_col", "out_last")
                )
                assert current_output == previous_output, "output changed while stalled"

            a_fire = pre["a_valid"] and pre["a_ready"]
            b_fire = pre["b_valid"] and pre["b_ready"]
            out_fire = pre["out_valid"] and pre["out_ready"]

            if out_fire:
                row = pre["out_m0"] + pre["out_row"]
                column = pre["out_n0"] + pre["out_col"]
                assert row < case.m and column < case.n, "padded coordinate emitted"
                index = row * case.n + column
                assert index not in seen, "duplicate logical coordinate"
                assert pre["out_last"] == int(len(seen) == case.m * case.n - 1), "bad out_last"
                actual[index] = pre["out_data"]
                assert pre["out_data"] == expected[row][column], (
                    f"mismatch at C[{row}][{column}]: expected {expected[row][column]}, "
                    f"actual {pre['out_data']}"
                )
                seen.add(index)
                output_offer_active = False

            if a_fire:
                a_position += 1
            if b_fire:
                b_position += 1

            if a_position == len(a_stream) and b_position < len(b_stream) and not a_completed_first:
                a_completed_first = True
                assert post["a_ready"] == 0 and post["b_ready"] == 1
                COVERAGE.increment("stall_types", "A_completes_before_B")
            if b_position == len(b_stream) and a_position < len(a_stream) and not b_completed_first:
                b_completed_first = True
                assert post["b_ready"] == 0 and post["a_ready"] == 1
                COVERAGE.increment("stall_types", "B_completes_before_A")

            assert post["error"] == 0, f"unexpected RTL error code {post['error_code']}"
            if post["done"]:
                assert out_fire, "done did not follow a final output handshake"
                assert len(seen) == case.m * case.n, "done before all outputs"
                assert post["busy"] == 0, "busy remained high with done"
                done_seen = True

            previous_a_stall = bool(pre["a_valid"] and not pre["a_ready"])
            previous_b_stall = bool(pre["b_valid"] and not pre["b_ready"])
            previous_a_offer = (a_data, a_last)
            previous_b_offer = (b_data, b_last)
            previous_output_stall = bool(pre["out_valid"] and not pre["out_ready"])
            previous_output = tuple(
                pre[key]
                for key in ("out_valid", "out_data", "out_m0", "out_n0", "out_row", "out_col", "out_last")
            )

        assert a_position == len(a_stream) and b_position == len(b_stream)
        assert len(seen) == case.m * case.n
        assert all(value is not None for value in actual)

        _, post = await driver.cycle(m=case.m, k=case.k, n=case.n)
        assert post["done"] == 0, "done lasted longer than one cycle"
        assert post["error"] == 0

        record_shape_coverage(case)
        COVERAGE.data["totals"]["exact_outputs_checked"] += len(seen)
        if random_stalls:
            COVERAGE.increment("stall_types", "random_A_valid_gaps")
            COVERAGE.increment("stall_types", "random_B_valid_gaps")
            COVERAGE.increment("stall_types", "random_output_backpressure")
        if output_stall_pattern is not None:
            COVERAGE.increment("stall_types", "every_output_position")
            COVERAGE.increment("stall_types", "short_and_long_output_stalls")
        if a_delay:
            COVERAGE.increment("stall_types", "A_initial_delay")
        if b_delay:
            COVERAGE.increment("stall_types", "B_initial_delay")
        COVERAGE.increment("protocol_checks", "host_valid_data_last_stable_while_stalled")
        COVERAGE.increment("protocol_checks", "output_stable_while_stalled")
        COVERAGE.increment("protocol_checks", "exactly_once_no_padding_and_final_last")
        COVERAGE.increment("protocol_checks", "done_after_final_handshake_one_cycle")

        if count_kind == "directed":
            COVERAGE.data["totals"]["directed_arithmetic_cases"] += 1
            COVERAGE.data["directed_arithmetic"].append(
                {
                    "name": case.name,
                    "M": case.m,
                    "K": case.k,
                    "N": case.n,
                    "outputs": len(seen),
                    "cycles": cycles,
                    "seed": case.seed,
                    "categories": case.categories,
                    "status": "PASS",
                }
            )
            for category in case.categories:
                COVERAGE.increment("directed_categories", category)
        elif count_kind == "random":
            COVERAGE.data["totals"]["randomized_cases"] += 1
            COVERAGE.data["randomized"]["passed_cases"] += 1

    except Exception as error:
        row_major_actual = [
            actual[row * case.n : (row + 1) * case.n] for row in range(case.m)
        ]
        record_failure(case, expected, row_major_actual, error)
        raise


def random_value(rng):
    if rng.random() < 0.38:
        return rng.choice([-128, 127, 0, 1, -1])
    return rng.randint(-128, 127)


def generated_case(name, m, k, n, categories):
    seed = stable_seed(name)
    rng = random.Random(seed)
    a = [[random_value(rng) for _ in range(k)] for _ in range(m)]
    b = [[random_value(rng) for _ in range(n)] for _ in range(k)]
    return MatrixCase(name, a, b, seed=seed, categories=categories)


def load_json_case(path, categories):
    payload = json.loads(path.read_text(encoding="utf-8"))
    expected = matmul(payload["a"], payload["b"])
    assert expected == payload["expected_output"], f"saved expectation changed in {path}"
    return MatrixCase(payload["name"], payload["a"], payload["b"], categories=categories)


def directed_cases():
    cases = []
    for path in sorted((ROOT / "golden_model/vectors").glob("*.json")):
        if path.name == "full_k_accumulation.json":
            # Approved Step 5 exception: B contains 1000, outside signed INT8.
            # It remains an exact software-only test with expected answer 4321.
            continue
        cases.append(load_json_case(path, ["original_step2_vector_INT8_compatible"]))
    cases.append(
        load_json_case(
            ROOT / "verification/rtl_vectors/k5_two_tiles.json",
            ["step4_K5_two_tiles", "multiple_K_tiles"],
        )
    )
    cases.append(
        load_json_case(
            ROOT / "verification/rtl_vectors/full_k_accumulation_int8.json",
            ["INT8_compatible_full_accumulation"],
        )
    )
    cases.extend(
        [
            generated_case("all_dims_smaller", 2, 2, 2, ["M_N_K_smaller_than_tile"]),
            generated_case("all_dims_equal", 4, 4, 4, ["M_N_K_equal_to_tile"]),
            generated_case(
                "all_dims_larger", 5, 5, 5,
                ["M_N_K_larger_than_tile", "combined_M_N_K_padding"],
            ),
            generated_case("multiple_m_tiles", 9, 3, 2, ["multiple_M_tiles"]),
            generated_case("multiple_n_tiles", 2, 3, 11, ["multiple_N_tiles"]),
            generated_case("multiple_k_tiles", 2, 13, 3, ["multiple_K_tiles"]),
            generated_case("combined_edges", 5, 9, 7, ["combined_M_N_K_padding"]),
            generated_case("decode_m1", 1, 7, 5, ["M1_decode_like"]),
            generated_case("decode_n1", 5, 7, 1, ["N1_decode_like"]),
            generated_case("decode_m1_n1", 1, 9, 1, ["M1_decode_like", "N1_decode_like"]),
            MatrixCase(
                "int8_extremes",
                [
                    [-128, 127, -128, 127],
                    [127, -128, 127, -128],
                    [-128, -128, 127, 127],
                    [127, 127, -128, -128],
                ],
                [
                    [-128, 127, 127, -128],
                    [127, -128, -128, 127],
                    [-128, -128, 127, 127],
                    [127, 127, -128, -128],
                ],
                categories=["INT8_extremes_minus128_127", "mixed_signs"],
            ),
            generated_case("mixed_signs", 3, 5, 6, ["negative_products", "mixed_signs"]),
            MatrixCase(
                "max_selected_k_bound",
                [[-128] * 2560],
                [[-128] for _ in range(2560)],
                categories=["K2560_selected_accumulation_bound", "M1_N1_decode_like"],
            ),
            generated_case(
                "rectangular_no_padding", 8, 4, 8,
                ["multiple_M_tiles", "multiple_N_tiles", "no_padding"],
            ),
        ]
    )
    assert len(cases) == 20
    return cases


async def directed_arithmetic(driver):
    cases = directed_cases()
    manifest = [
        {
            "name": case.name,
            "M": case.m,
            "K": case.k,
            "N": case.n,
            "seed": case.seed,
            "categories": case.categories,
        }
        for case in cases
    ]
    (RESULTS / "step_05_directed_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    for case in cases:
        await run_matrix(driver, case, count_kind="directed")
        if case.name == "max_selected_k_bound":
            assert matmul(case.a, case.b) == [[41943040]]
    print(f"DIRECTED_ARITHMETIC_PASS cases={len(cases)}")
    COVERAGE.save()


async def randomized_regression(driver):
    records = []
    for index in range(RANDOM_CASES):
        seed = BASE_SEED + index
        rng = random.Random(seed)
        m = rng.randint(1, 9)
        k = rng.randint(1, 17)
        n = rng.randint(1, 9)
        a = [[random_value(rng) for _ in range(k)] for _ in range(m)]
        b = [[random_value(rng) for _ in range(n)] for _ in range(k)]
        records.append(
            {
                "case_index": index,
                "seed": seed,
                "stall_seed": seed ^ 0x5A5A5A5A,
                "M": m,
                "K": k,
                "N": n,
                "case": MatrixCase(
                    f"random_{index:03d}_seed_{seed}",
                    a,
                    b,
                    seed=seed,
                    stall_seed=seed ^ 0x5A5A5A5A,
                ),
            }
        )

    seed_path = RESULTS / "step_05_random_seeds.json"
    seed_payload = {
        "base_seed": BASE_SEED,
        "case_count": RANDOM_CASES,
        "status": "IN_PROGRESS",
        "cases": [{key: value for key, value in record.items() if key != "case"} for record in records],
    }
    seed_path.write_text(json.dumps(seed_payload, indent=2) + "\n", encoding="utf-8")
    COVERAGE.data["randomized"]["status"] = "IN_PROGRESS"
    COVERAGE.save()

    try:
        for record in records:
            await run_matrix(
                driver,
                record["case"],
                count_kind="random",
                random_stalls=True,
            )
            if (record["case_index"] + 1) % 25 == 0:
                print(f"RANDOM_PROGRESS passed={record['case_index'] + 1}/{RANDOM_CASES}")
    except Exception:
        seed_payload["status"] = "FAIL"
        seed_payload["failed_case"] = record
        seed_path.write_text(json.dumps(seed_payload, indent=2, default=str) + "\n", encoding="utf-8")
        COVERAGE.data["randomized"]["status"] = "FAIL"
        COVERAGE.save()
        raise

    seed_payload["status"] = "PASS"
    seed_path.write_text(json.dumps(seed_payload, indent=2) + "\n", encoding="utf-8")
    COVERAGE.data["randomized"]["status"] = "PASS"
    print(
        f"RANDOM_REGRESSION_PASS cases={RANDOM_CASES} "
        f"seeds={BASE_SEED}..{BASE_SEED + RANDOM_CASES - 1}"
    )
    COVERAGE.save()


async def check_sticky_error(driver, code):
    for _ in range(2):
        _, post = await driver.cycle(start=1, m=2, k=3, n=4, a_valid=1, b_valid=1)
        assert post["error"] == 1
        assert post["error_code"] == code
        assert post["busy"] == 0 and post["done"] == 0
        assert post["a_ready"] == 0 and post["b_ready"] == 0
        assert post["out_valid"] == 0
    COVERAGE.increment("protocol_checks", "sticky_error_and_start_in_ERROR_ignored")


async def framing_error(driver, stream, early):
    name = f"{stream}_{'early' if early else 'missing_final'}_last"
    try:
        await driver.reset()
        post = await driver.start(1, 1, 1)
        assert post["busy"] == 1
        beats = 1 if early else 16
        for index in range(beats):
            last = int(early and index == 0)
            _, post = await driver.cycle(
                m=1,
                k=1,
                n=1,
                a_valid=int(stream == "A"),
                a_last=last,
                b_valid=int(stream == "B"),
                b_last=last,
            )
        expected_code = 2 if stream == "A" else 3
        assert post["error"] == 1, f"{name}: no error"
        assert post["error_code"] == expected_code, f"{name}: wrong error code"
        assert post["busy"] == 0 and post["done"] == 0
        await check_sticky_error(driver, expected_code)
        COVERAGE.increment("errors", name)
        COVERAGE.data["totals"]["protocol_cases"] += 1
    except Exception as error:
        record_nonmatrix_failure(name, error, {"stream": stream, "early": early})
        raise


async def dimension_error(driver, name, m, k, n):
    try:
        await driver.reset()
        post = await driver.start(m, k, n)
        assert post["error"] == 1 and post["error_code"] == 1
        assert post["busy"] == 0 and post["done"] == 0
        await check_sticky_error(driver, 1)
        COVERAGE.increment("errors", name)
        COVERAGE.data["totals"]["control_cases"] += 1
    except Exception as error:
        record_nonmatrix_failure(name, error, {"M": m, "K": k, "N": n})
        raise


async def protocol_tests(driver):
    conventional = load_json_case(
        ROOT / "golden_model/vectors/conventional_2x3_by_3x2.json", []
    )
    a_first = MatrixCase("protocol_A_completes_first", conventional.a, conventional.b)
    await run_matrix(driver, a_first, b_delay=20)
    COVERAGE.data["totals"]["protocol_cases"] += 1

    b_first = MatrixCase("protocol_B_completes_first", conventional.a, conventional.b)
    await run_matrix(driver, b_first, a_delay=20)
    COVERAGE.data["totals"]["protocol_cases"] += 1

    non_square = load_json_case(
        ROOT / "golden_model/vectors/non_square_3x2_by_2x4.json", []
    )
    every_output = MatrixCase("protocol_every_output_backpressure", non_square.a, non_square.b)
    await run_matrix(driver, every_output, output_stall_pattern=[0, 1, 3, 12])
    COVERAGE.data["totals"]["protocol_cases"] += 1

    for stream in ("A", "B"):
        await framing_error(driver, stream, early=True)
        await framing_error(driver, stream, early=False)

    print("INPUT_OUTPUT_PROTOCOL_PASS cases=7")
    COVERAGE.save()


async def abort_in_phase(driver, phase):
    name = f"reset_during_{phase}"
    base = load_json_case(ROOT / "verification/rtl_vectors/k5_two_tiles.json", [])
    try:
        await driver.reset()
        post = await driver.start(base.m, base.k, base.n)
        assert post["busy"] == 1

        if phase != "LOAD":
            a_stream = make_a_stream(base)
            b_stream = make_b_stream(base)
            a_position = b_position = 0
            execute_cycles_left = None
            targeted = False
            for _ in range(1000):
                a_pending = a_position < len(a_stream)
                b_pending = b_position < len(b_stream)
                a_data, a_last = a_stream[a_position] if a_pending else (0, 0)
                b_data, b_last = b_stream[b_position] if b_pending else (0, 0)
                out_ready = 0 if phase == "WRITEBACK" else 1
                pre, post = await driver.cycle(
                    m=base.m,
                    k=base.k,
                    n=base.n,
                    a_valid=int(a_pending),
                    a_data=a_data,
                    a_last=a_last,
                    b_valid=int(b_pending),
                    b_data=b_data,
                    b_last=b_last,
                    out_ready=out_ready,
                )
                if pre["a_valid"] and pre["a_ready"]:
                    a_position += 1
                if pre["b_valid"] and pre["b_ready"]:
                    b_position += 1
                assert post["error"] == 0 and post["done"] == 0

                loaded = a_position == len(a_stream) and b_position == len(b_stream)
                if phase == "EXECUTE" and loaded:
                    targeted = True
                elif phase == "DRAIN":
                    if execute_cycles_left is None and loaded:
                        execute_cycles_left = 7
                    elif execute_cycles_left is not None:
                        execute_cycles_left -= 1
                        if execute_cycles_left == 0:
                            targeted = True
                elif phase == "WRITEBACK" and pre["out_valid"]:
                    targeted = True

                if targeted:
                    break
            assert targeted, f"could not reach {phase}"

        _, post = await driver.cycle(rst_n=0, out_ready=0)
        assert post["busy"] == 0 and post["done"] == 0 and post["error"] == 0
        assert post["out_valid"] == 0 and post["a_ready"] == 0 and post["b_ready"] == 0
        for _ in range(5):
            _, post = await driver.cycle(out_ready=1)
            assert post["done"] == 0, f"done appeared after aborted {phase} operation"
            assert post["busy"] == 0 and post["error"] == 0

        COVERAGE.increment("reset_phases", phase)
        COVERAGE.data["totals"]["reset_phase_cases"] += 1
        recovery = MatrixCase(f"restart_after_{phase}", base.a, base.b)
        await run_matrix(driver, recovery)
    except Exception as error:
        record_nonmatrix_failure(name, error, {"phase": phase})
        raise


async def reset_and_control(driver):
    for phase in ("LOAD", "EXECUTE", "DRAIN", "WRITEBACK"):
        await abort_in_phase(driver, phase)

    await dimension_error(driver, "zero_M", 0, 1, 1)
    await dimension_error(driver, "zero_K", 1, 0, 1)
    await dimension_error(driver, "zero_N", 1, 1, 0)
    await dimension_error(driver, "K_above_limit", 1, 131072, 1)

    conventional = load_json_case(
        ROOT / "golden_model/vectors/conventional_2x3_by_3x2.json", []
    )
    busy_case = MatrixCase("start_while_busy_ignored", conventional.a, conventional.b)
    await run_matrix(driver, busy_case, busy_start=True)
    COVERAGE.increment("protocol_checks", "start_while_busy_ignored_dimensions_latched")
    COVERAGE.data["totals"]["control_cases"] += 1

    try:
        MatrixCase("range_validation_selftest", [[0]], [[300]])
    except ValueError as error:
        message = str(error)
        for required in (
            "range_validation_selftest",
            "matrix B",
            "[0][0]",
            "300",
            "-128 through 127",
        ):
            assert required in message
    else:
        raise AssertionError("out-of-range INT8 input was not rejected")
    COVERAGE.increment("errors", "out_of_range_input_rejected_before_simulation")
    COVERAGE.data["totals"]["control_cases"] += 1

    print(
        "RESET_AND_CONTROL_PASS reset_phases=4 invalid_dimensions=4 "
        "busy_start=1 range_validation=1"
    )
    COVERAGE.save()


async def clocked_test(dut, body):
    clock_task = cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    try:
        driver = DutDriver(dut)
        await body(driver)
    finally:
        clock_task.cancel()


@cocotb.test(skip=REPLAY_FILE is not None)
async def full_regression(dut):
    async def body(driver):
        try:
            await directed_arithmetic(driver)
            await randomized_regression(driver)
            await protocol_tests(driver)
            await reset_and_control(driver)
            COVERAGE.data["status"] = "PASS"
            COVERAGE.save()
            totals = COVERAGE.data["totals"]
            print(
                "STEP05_REGRESSION_PASS "
                f"directed={totals['directed_arithmetic_cases']} "
                f"randomized={totals['randomized_cases']} "
                f"protocol={totals['protocol_cases']} "
                f"reset_phases={totals['reset_phase_cases']} "
                f"control={totals['control_cases']} "
                f"exact_outputs={totals['exact_outputs_checked']} failures=0"
            )
        except Exception:
            COVERAGE.data["status"] = "FAIL"
            COVERAGE.save()
            raise

    await clocked_test(dut, body)


@cocotb.test(skip=REPLAY_FILE is None)
async def failure_replay(dut):
    async def body(driver):
        if not REPLAY_FILE:
            raise AssertionError("MINI_NPU_REPLAY_FILE is required for failure_replay")
        payload = json.loads(Path(REPLAY_FILE).read_text(encoding="utf-8"))
        if payload.get("kind") != "arithmetic_matrix":
            raise ValueError("Only arithmetic_matrix records support single-case replay")
        case = MatrixCase(
            payload["name"] + "_replay",
            payload["a"],
            payload["b"],
            seed=payload.get("seed"),
            stall_seed=payload.get("stall_seed"),
        )
        await run_matrix(
            driver,
            case,
            random_stalls=payload.get("stall_seed") is not None,
        )
        print(f"REPLAY_PASS seed={case.seed} stall_seed={case.stall_seed}")

    await clocked_test(dut, body)
