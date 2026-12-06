#!/usr/bin/env python3
"""Exact small-case cycle model for the unchanged 4x4, T_K=4 Mini-NPU RTL."""

import hashlib
import json
import random
from pathlib import Path

R = 4
C = 4
T_K = 4
LOAD_BEATS_PER_STREAM = R * T_K
EXECUTE_CYCLES = T_K + max(R, C) - 1
DRAIN_CYCLES = min(R, C) - 1
FIXED_CYCLES_PER_K_PASS = LOAD_BEATS_PER_STREAM + EXECUTE_CYCLES + DRAIN_CYCLES
DEFAULT_RANDOM_SEED = 20261202
DEFAULT_RANDOM_CASES = 20
ROOT = Path(__file__).resolve().parents[1]


def ceil_div(value, divisor):
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("ceil_div values must be integers")
    if not isinstance(divisor, int) or isinstance(divisor, bool):
        raise TypeError("ceil_div values must be integers")
    if value <= 0 or divisor <= 0:
        raise ValueError("ceil_div requires positive values")
    return (value + divisor - 1) // divisor


def tile_counts(m, k, n):
    for name, value in (("M", m), ("K", k), ("N", n)):
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError(f"{name} must be a positive integer")
    m_tiles = ceil_div(m, R)
    n_tiles = ceil_div(n, C)
    k_tiles = ceil_div(k, T_K)
    return {
        "M_tiles": m_tiles,
        "N_tiles": n_tiles,
        "K_tiles": k_tiles,
        "K_tile_passes": m_tiles * n_tiles * k_tiles,
        "output_tiles": m_tiles * n_tiles,
        "real_outputs": m * n,
    }


def output_tile_rows(m, n):
    """Return real output counts in the RTL's M-then-N tile order."""
    rows = []
    for m0 in range(0, m, R):
        for n0 in range(0, n, C):
            valid_rows = min(R, m - m0)
            valid_cols = min(C, n - n0)
            rows.append(
                {
                    "m0": m0,
                    "n0": n0,
                    "valid_rows": valid_rows,
                    "valid_cols": valid_cols,
                    "outputs": valid_rows * valid_cols,
                }
            )
    return rows


def stable_seed(name):
    return int.from_bytes(hashlib.sha256(name.encode("utf-8")).digest()[:4], "big")


def random_value(rng):
    if rng.random() < 0.38:
        return rng.choice([-128, 127, 0, 1, -1])
    return rng.randint(-128, 127)


def generated_matrices(name, m, k, n, seed=None):
    seed = stable_seed(name) if seed is None else seed
    rng = random.Random(seed)
    a = [[random_value(rng) for _ in range(k)] for _ in range(m)]
    b = [[random_value(rng) for _ in range(n)] for _ in range(k)]
    return a, b


def empty_schedule(m, k, n):
    counts = tile_counts(m, k, n)
    return {
        "input_valid_low": [
            {"a": [], "b": []} for _ in range(counts["K_tile_passes"])
        ],
        "output_stall_lengths": [0] * counts["real_outputs"],
        "ready_low_until_first_valid": False,
    }


def make_case(
    name,
    m,
    k,
    n,
    *,
    seed=None,
    matrices=None,
    input_valid_low=None,
    output_stall_lengths=None,
    ready_low_until_first_valid=False,
):
    counts = tile_counts(m, k, n)
    if matrices is None:
        if seed is None:
            seed = stable_seed(name)
        a, b = generated_matrices(name, m, k, n, seed)
    else:
        a, b = matrices
    case = {
        "name": name,
        "M": m,
        "K": k,
        "N": n,
        "seed": seed,
        "stall_seed": None,
        "a": a,
        "b": b,
        "input_valid_low": input_valid_low
        if input_valid_low is not None
        else empty_schedule(m, k, n)["input_valid_low"],
        "output_stall_lengths": output_stall_lengths
        if output_stall_lengths is not None
        else [0] * counts["real_outputs"],
        "ready_low_until_first_valid": ready_low_until_first_valid,
    }
    validate_case(case)
    return case


def _validate_matrix(name, matrix, rows, columns):
    if not isinstance(matrix, list) or len(matrix) != rows:
        raise ValueError(f"{name}: expected {rows} matrix rows")
    for row in matrix:
        if not isinstance(row, list) or len(row) != columns:
            raise ValueError(f"{name}: expected every matrix row to have {columns} values")
        for value in row:
            if not isinstance(value, int) or isinstance(value, bool) or not -128 <= value <= 127:
                raise ValueError(f"{name}: matrix values must be signed INT8 integers")


def _validate_mask(case_name, pass_index, stream, mask):
    if not isinstance(mask, list) or any(
        not isinstance(value, int) or isinstance(value, bool) or value < 0
        for value in mask
    ):
        raise ValueError(f"{case_name}: pass {pass_index} {stream} mask must contain nonnegative integers")
    if mask != sorted(set(mask)):
        raise ValueError(f"{case_name}: pass {pass_index} {stream} mask must be sorted and unique")
    # With s valid-low cycles, the sixteenth acceptance is at zero-based cycle 15+s.
    # Every scheduled low cycle must occur before that final acceptance.
    if mask and mask[-1] > 14 + len(mask):
        raise ValueError(
            f"{case_name}: pass {pass_index} {stream} mask extends beyond the final acceptance"
        )


def validate_case(case):
    name = case.get("name", "unnamed")
    counts = tile_counts(case["M"], case["K"], case["N"])
    _validate_matrix(name, case["a"], case["M"], case["K"])
    _validate_matrix(name, case["b"], case["K"], case["N"])
    masks = case["input_valid_low"]
    if not isinstance(masks, list) or len(masks) != counts["K_tile_passes"]:
        raise ValueError(f"{name}: expected one input mask per K-tile pass")
    for pass_index, pair in enumerate(masks):
        if set(pair) != {"a", "b"}:
            raise ValueError(f"{name}: pass {pass_index} must contain exactly a and b masks")
        _validate_mask(name, pass_index, "a", pair["a"])
        _validate_mask(name, pass_index, "b", pair["b"])
    stalls = case["output_stall_lengths"]
    if not isinstance(stalls, list) or len(stalls) != counts["real_outputs"]:
        raise ValueError(f"{name}: expected one output stall length per real output")
    if any(
        not isinstance(value, int) or isinstance(value, bool) or value < 0
        for value in stalls
    ):
        raise ValueError(f"{name}: output stall lengths must be nonnegative integers")
    if not isinstance(case["ready_low_until_first_valid"], bool):
        raise ValueError(f"{name}: ready_low_until_first_valid must be Boolean")
    return counts


def predict_case(case):
    counts = validate_case(case)
    input_stalls = []
    load_cycles = []
    for pair in case["input_valid_low"]:
        s_a = len(pair["a"])
        s_b = len(pair["b"])
        effective = max(s_a, s_b)
        input_stalls.append({"s_A": s_a, "s_B": s_b, "added_cycles": effective})
        load_cycles.append(LOAD_BEATS_PER_STREAM + effective)

    output_tiles = output_tile_rows(case["M"], case["N"])
    output_stalls = []
    output_index = 0
    for tile in output_tiles:
        tile_stalls = case["output_stall_lengths"][output_index : output_index + tile["outputs"]]
        output_index += tile["outputs"]
        backpressure = sum(tile_stalls)
        output_stalls.append(backpressure)
        tile["backpressure_cycles"] = backpressure
        tile["writeback_cycles"] = 1 + tile["outputs"] + backpressure

    load_total = sum(load_cycles)
    execute_total = EXECUTE_CYCLES * counts["K_tile_passes"]
    drain_total = DRAIN_CYCLES * counts["K_tile_passes"]
    copy_total = counts["output_tiles"]
    handshake_total = counts["real_outputs"]
    backpressure_total = sum(output_stalls)
    writeback_total = copy_total + handshake_total + backpressure_total
    total = load_total + execute_total + drain_total + writeback_total

    # Equivalent compact formula from the approved plan.
    compact = (
        FIXED_CYCLES_PER_K_PASS * counts["K_tile_passes"]
        + counts["output_tiles"]
        + counts["real_outputs"]
        + sum(item["added_cycles"] for item in input_stalls)
        + backpressure_total
    )
    if total != compact:
        raise AssertionError("Internal timing-formula disagreement")

    return {
        **counts,
        "load_cycles_per_pass": load_cycles,
        "input_stalls": input_stalls,
        "output_tile_details": output_tiles,
        "output_backpressure_per_tile": output_stalls,
        "load_cycles": load_total,
        "execute_cycles": execute_total,
        "drain_cycles": drain_total,
        "writeback_copy_cycles": copy_total,
        "output_handshake_cycles": handshake_total,
        "output_backpressure_cycles": backpressure_total,
        "writeback_cycles": writeback_total,
        "predicted_operation_cycles_after_start": total,
    }


def directed_cases():
    cases = [
        make_case("one_tile_full_4x4x4", 4, 4, 4),
        make_case("one_tile_padded_1x1x1", 1, 1, 1),
        make_case("two_k_tiles_k5", 2, 5, 3),
        make_case("multiple_m_n_8x4x8", 8, 4, 8),
        make_case("combined_edges_5x5x5", 5, 5, 5),
    ]
    a3 = [2, 5, 9]
    b5 = [1, 4, 8, 11, 14]
    a2 = [3, 7]
    cases.extend(
        [
            make_case(
                "a_only_valid_gaps", 4, 4, 4,
                input_valid_low=[{"a": a3, "b": []}],
            ),
            make_case(
                "b_only_valid_gaps", 4, 4, 4,
                input_valid_low=[{"a": [], "b": b5}],
            ),
            make_case(
                "independent_ab_valid_gaps", 4, 4, 4,
                input_valid_low=[{"a": a3, "b": b5}],
            ),
            make_case(
                "multi_k_independent_stalls", 2, 5, 3,
                input_valid_low=[{"a": a3, "b": b5}, {"a": a2, "b": []}],
            ),
            make_case(
                "first_and_last_output_stalls", 4, 4, 4,
                output_stall_lengths=[3] + [0] * 14 + [2],
            ),
            make_case(
                "short_long_output_stalls", 3, 2, 4,
                output_stall_lengths=[0, 1, 3, 12] * 3,
            ),
            make_case(
                "ready_low_before_valid", 4, 4, 4,
                ready_low_until_first_valid=True,
            ),
        ]
    )
    return cases


def _random_input_mask(rng):
    accepted = 0
    cycle = 0
    low_cycles = []
    while accepted < LOAD_BEATS_PER_STREAM:
        if rng.random() < 0.24:
            low_cycles.append(cycle)
        else:
            accepted += 1
        cycle += 1
    return low_cycles


def randomized_cases(base_seed=DEFAULT_RANDOM_SEED, count=DEFAULT_RANDOM_CASES):
    if count < 1:
        raise ValueError("random case count must be positive")
    cases = []
    for index in range(count):
        seed = base_seed + index
        stall_seed = seed ^ 0x6A6A6A6A
        rng = random.Random(seed)
        m = rng.randint(1, 5)
        k = rng.randint(1, 9)
        n = rng.randint(1, 5)
        a = [[random_value(rng) for _ in range(k)] for _ in range(m)]
        b = [[random_value(rng) for _ in range(n)] for _ in range(k)]
        counts = tile_counts(m, k, n)

        a_rng = random.Random(stall_seed ^ 0x11111111)
        b_rng = random.Random(stall_seed ^ 0x22222222)
        out_rng = random.Random(stall_seed ^ 0x33333333)
        masks = [
            {"a": _random_input_mask(a_rng), "b": _random_input_mask(b_rng)}
            for _ in range(counts["K_tile_passes"])
        ]
        output_stalls = []
        for _ in range(counts["real_outputs"]):
            draw = out_rng.random()
            if draw < 0.62:
                output_stalls.append(0)
            elif draw < 0.95:
                output_stalls.append(out_rng.randint(1, 4))
            else:
                output_stalls.append(12)
        case = make_case(
            f"random_{index:02d}_seed_{seed}", m, k, n,
            seed=seed, matrices=(a, b), input_valid_low=masks,
            output_stall_lengths=output_stalls,
        )
        case["stall_seed"] = stall_seed
        cases.append(case)
    return cases


def all_cases(base_seed=DEFAULT_RANDOM_SEED, count=DEFAULT_RANDOM_CASES):
    return directed_cases() + randomized_cases(base_seed, count)


def save_case_inventory(path, cases):
    payload = []
    for case in cases:
        prediction = predict_case(case)
        payload.append(
            {
                **case,
                "predicted_operation_cycles_after_start": prediction[
                    "predicted_operation_cycles_after_start"
                ],
                "effective_input_stalls": prediction["input_stalls"],
                "output_backpressure_per_tile": prediction[
                    "output_backpressure_per_tile"
                ],
            }
        )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
