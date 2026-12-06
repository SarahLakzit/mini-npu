#!/usr/bin/env python3
"""Deterministic analytical architecture comparison for the fixed OP1-OP3 shapes."""

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Operator:
    name: str
    phase: str
    m: int
    k: int
    n: int
    real_macs: int


@dataclass(frozen=True)
class Configuration:
    name: str
    r: int
    c: int
    t_k: int


CONFIGURATIONS = (
    Configuration("baseline_4x4_tk4", 4, 4, 4),
    Configuration("larger_8x8_tk4", 8, 8, 4),
    Configuration("larger_16x16_tk4", 16, 16, 4),
    Configuration("deeper_4x4_tk8", 4, 4, 8),
)
DOT_PRODUCT_LANES = 16


def ceil_div(value, divisor):
    if not isinstance(value, int) or not isinstance(divisor, int):
        raise TypeError("ceil_div accepts integers")
    if value <= 0 or divisor <= 0:
        raise ValueError("ceil_div requires positive values")
    return (value + divisor - 1) // divisor


def load_operators():
    path = ROOT / "workload/operator_shapes.csv"
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    operators = []
    for name in ("OP1", "OP2", "OP3"):
        matches = [row for row in rows if row["operator_id"] == name]
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one {name} row, found {len(matches)}")
        row = matches[0]
        operator = Operator(
            name=name,
            phase=row["phase"],
            m=int(row["M"]),
            k=int(row["K"]),
            n=int(row["N"]),
            real_macs=int(row["macs"]),
        )
        if operator.real_macs != operator.m * operator.k * operator.n:
            raise ValueError(f"{name}: workload MAC metadata is inconsistent")
        operators.append(operator)
    return tuple(operators)


def compare(operator, config):
    """Return analytical counts; no cycles or physical measurements."""
    m_tiles = ceil_div(operator.m, config.r)
    n_tiles = ceil_div(operator.n, config.c)
    k_tiles = ceil_div(operator.k, config.t_k)
    total_k_tile_passes = m_tiles * n_tiles * k_tiles

    padded_m = m_tiles * config.r
    padded_n = n_tiles * config.c
    padded_k = k_tiles * config.t_k
    padded_macs = padded_m * padded_k * padded_n

    # Existing single-buffered external tile protocol, including zero padding.
    # A is resent for every N tile; B is resent for every M tile.
    a_input_bytes = total_k_tile_passes * config.r * config.t_k
    b_input_bytes = total_k_tile_passes * config.t_k * config.c
    output_bytes = operator.m * operator.n * 4  # Real accepted INT32 outputs only.
    listed_storage_bytes = (
        config.r * config.t_k
        + config.t_k * config.c
        + 8 * config.r * config.c
    )

    return {
        "operator": operator.name,
        "phase": operator.phase,
        "configuration": config.name,
        "M": operator.m,
        "K": operator.k,
        "N": operator.n,
        "R": config.r,
        "C": config.c,
        "T_K": config.t_k,
        "M_tiles": m_tiles,
        "N_tiles": n_tiles,
        "K_tiles": k_tiles,
        "total_K_tile_passes": total_k_tile_passes,
        "real_MACs": operator.real_macs,
        "padded_MACs": padded_macs,
        "structural_active_PE_ratio": padded_macs and operator.real_macs / padded_macs,
        "listed_storage_bytes": listed_storage_bytes,
        "A_input_bytes": a_input_bytes,
        "B_input_bytes": b_input_bytes,
        "output_bytes": output_bytes,
        "total_data_movement_bytes": a_input_bytes + b_input_bytes + output_bytes,
    }


def dot_product_decode(operator, lanes=DOT_PRODUCT_LANES):
    """Analytical M=1 dot-product engine comparison, with no cycle model."""
    if operator.m != 1 or operator.phase != "decode":
        raise ValueError("The dot-product comparison is defined only for M=1 decode operators")
    if lanes <= 0:
        raise ValueError("lanes must be positive")

    chunks = ceil_div(operator.k, lanes)
    real_macs = operator.real_macs
    padded_lane_macs = chunks * lanes * operator.n
    output_bytes = operator.n * 4

    # Streaming option: reread the A vector for every output column.
    streaming_a_bytes = operator.k * operator.n
    streaming_b_bytes = operator.k * operator.n
    streaming_total = streaming_a_bytes + streaming_b_bytes + output_bytes

    # Retained-A option: keep the one A vector local, read each B element once.
    retained_a_bytes = operator.k
    retained_b_bytes = operator.k * operator.n
    retained_total = retained_a_bytes + retained_b_bytes + output_bytes

    # Two INT8 chunk buffers, one INT32 accumulator, and one INT32 output register.
    chunk_storage_bytes = 2 * lanes + 8
    return {
        "operator": operator.name,
        "M": operator.m,
        "K": operator.k,
        "N": operator.n,
        "lanes": lanes,
        "K_chunks_per_output": chunks,
        "real_MACs": real_macs,
        "padded_lane_MACs": padded_lane_macs,
        "structural_active_lane_ratio": real_macs / padded_lane_macs,
        "chunk_storage_bytes": chunk_storage_bytes,
        "streaming_A_bytes": streaming_a_bytes,
        "streaming_B_bytes": streaming_b_bytes,
        "output_bytes": output_bytes,
        "streaming_total_bytes": streaming_total,
        "retained_A_input_bytes": retained_a_bytes,
        "retained_B_input_bytes": retained_b_bytes,
        "retained_total_bytes": retained_total,
        "retained_A_vector_storage_bytes": operator.k,
        "retained_total_listed_storage_bytes": chunk_storage_bytes + operator.k,
    }


def all_systolic_rows():
    return [compare(operator, config) for config in CONFIGURATIONS for operator in load_operators()]


def all_dot_product_rows():
    return [dot_product_decode(operator) for operator in load_operators() if operator.name in ("OP2", "OP3")]


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            formatted = {
                key: f"{value:.6f}" if isinstance(value, float) else value
                for key, value in row.items()
            }
            writer.writerow(formatted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "comparison/architecture_results.csv",
    )
    parser.add_argument(
        "--dot-output",
        type=Path,
        default=ROOT / "comparison/dot_product_decode.csv",
    )
    args = parser.parse_args()

    systolic_rows = all_systolic_rows()
    dot_rows = all_dot_product_rows()
    write_csv(args.output, systolic_rows)
    write_csv(args.dot_output, dot_rows)
    print(f"Wrote {len(systolic_rows)} systolic comparison rows to {args.output}")
    print(f"Wrote {len(dot_rows)} analytical decode dot-product rows to {args.dot_output}")


if __name__ == "__main__":
    main()
