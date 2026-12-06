#!/usr/bin/env python3
"""Generate analytical no-stall cycle estimates for the fixed OP1-OP3 shapes.

A and B load concurrently on independent streams during each LOAD phase.
The existing single-buffered schedule does not overlap LOAD, EXECUTE, DRAIN,
or WRITEBACK. No full matrices, RTL simulations, or dot-product cycle estimates
are generated.
"""

import argparse
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from comparison.architecture_model import (  # noqa: E402
    CONFIGURATIONS,
    ceil_div,
    load_operators,
)

BASELINE_CONFIGURATION = "baseline_4x4_tk4"
FULL_SHAPE_BASELINE = "ANALYTICAL_FULL_SHAPE_BASELINE"
RTL_UNVALIDATED_CONFIG = "ANALYTICAL_RTL_UNVALIDATED_CONFIG"

CSV_FIELDS = (
    "operator",
    "phase",
    "configuration",
    "evidence_category",
    "M",
    "K",
    "N",
    "R",
    "C",
    "T_K",
    "M_tiles",
    "N_tiles",
    "K_tiles",
    "total_K_tile_passes",
    "output_tiles",
    "A_beats",
    "B_beats",
    "concurrent_load_cycles",
    "execute_cycles_per_pass",
    "drain_cycles_per_pass",
    "output_copy_cycles",
    "real_output_handshakes",
    "estimated_no_stall_cycles",
    "observed_cycles",
    "RTL_validated",
    "stall_assumption",
    "output_backpressure",
    "full_workload_RTL_simulation",
    "limitations",
)


def _require_positive_integer(name, value):
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")


def estimate(m, k, n, r, c, t_k):
    """Return exact-integer, no-stall analytical cycle counts for one shape."""
    for name, value in (("M", m), ("K", k), ("N", n), ("R", r), ("C", c), ("T_K", t_k)):
        _require_positive_integer(name, value)

    m_tiles = ceil_div(m, r)
    n_tiles = ceil_div(n, c)
    k_tiles = ceil_div(k, t_k)
    passes = m_tiles * n_tiles * k_tiles
    output_tiles = m_tiles * n_tiles
    real_outputs = m * n

    # Independent A/B streams load at the same time within this phase only.
    a_beats = r * t_k
    b_beats = t_k * c
    load = max(a_beats, b_beats)
    execute = t_k + max(r, c) - 1
    drain = min(r, c) - 1
    per_pass = load + execute + drain

    # Single-buffered phases are additive: no next-tile load/compute overlap.
    expanded = passes * load + passes * execute + passes * drain + output_tiles + real_outputs
    compact = passes * per_pass + output_tiles + real_outputs
    if expanded != compact:
        raise AssertionError("Internal cycle-formula disagreement")

    return {
        "M_tiles": m_tiles,
        "N_tiles": n_tiles,
        "K_tiles": k_tiles,
        "total_K_tile_passes": passes,
        "output_tiles": output_tiles,
        "A_beats": a_beats,
        "B_beats": b_beats,
        "concurrent_load_cycles": load,
        "execute_cycles_per_pass": execute,
        "drain_cycles_per_pass": drain,
        "cycles_per_K_pass": per_pass,
        "output_copy_cycles": output_tiles,
        "real_output_handshakes": real_outputs,
        "estimated_no_stall_cycles": compact,
    }


def estimate_operator(operator, config):
    """Add fixed workload metadata and an explicit evidence category."""
    row = {
        "operator": operator.name,
        "phase": operator.phase,
        "configuration": config.name,
        "evidence_category": (
            FULL_SHAPE_BASELINE
            if config.name == BASELINE_CONFIGURATION
            else RTL_UNVALIDATED_CONFIG
        ),
        "M": operator.m,
        "K": operator.k,
        "N": operator.n,
        "R": config.r,
        "C": config.c,
        "T_K": config.t_k,
    }
    row.update(estimate(operator.m, operator.k, operator.n, config.r, config.c, config.t_k))
    is_baseline = config.name == BASELINE_CONFIGURATION
    row.update(
        {
            "observed_cycles": "not_observed",
            "RTL_validated": "small_cases_only" if is_baseline else "false",
            "stall_assumption": "no_stalls",
            "output_backpressure": "none",
            "full_workload_RTL_simulation": "false",
            "limitations": (
                "Full-shape analytical extrapolation; only documented Step 7 small cases "
                "are RTL-validated; no full-workload RTL simulation; no real-chip performance claim."
                if is_baseline
                else f"Analytical estimate for unverified configuration {config.name}; "
                "not implemented or validated in RTL; no full-workload RTL simulation; "
                "no real-chip performance claim."
            ),
        }
    )
    return {field: row[field] for field in CSV_FIELDS if field in row}


def all_rows():
    """Return 12 new analytical rows; accepted Step 6 CSVs are not rewritten."""
    operators = load_operators()
    return [
        estimate_operator(operator, config)
        for config in CONFIGURATIONS
        for operator in operators
    ]


def write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "comparison/cycle_estimates.csv",
    )
    args = parser.parse_args()

    rows = all_rows()
    write_csv(args.output, rows)
    baseline_count = sum(row["evidence_category"] == FULL_SHAPE_BASELINE for row in rows)
    alternative_count = sum(row["evidence_category"] == RTL_UNVALIDATED_CONFIG for row in rows)
    print(f"Wrote {len(rows)} analytical cycle-estimate rows to {args.output}")
    print(f"Evidence: {baseline_count} full-shape baseline extrapolations; {alternative_count} RTL-unvalidated alternatives")
    print("Observed full-workload cycles: not_observed; dot-product cycle estimates: not generated")


if __name__ == "__main__":
    main()
