# Project 1 — Step 8 Comparison-Timing Plan

## Status and boundary

**Planning only.** This document does not implement a model, generate comparison results, change RTL, run simulations, or begin physical layout.

Step 8, if approved, will add analytical no-stall cycle estimates to the existing Step 6 architecture comparison. It will preserve every accepted file and result and add new comparison files rather than overwrite the accepted Step 6 CSVs.

The central rule is to keep three evidence categories separate:

| Category | Meaning | What it does **not** mean |
|---|---|---|
| **1. RTL-validated small-case cycles** | The existing 4×4, `T_K=4` controller matched exact observed cocotb cycles for the documented Step 7 small shapes and schedules. | Validation of full OP1–OP3 shapes, other array sizes, real-chip time, or every possible stall sequence. |
| **2. Analytical full-shape baseline cycles** | Exact integer extrapolation of the approved formula to OP1–OP3 using the 4×4 baseline, with no input stalls or output backpressure. | Full-workload RTL simulation or measured full-model latency. |
| **3. Analytical alternative-configuration cycles** | Controller-derived estimates for 8×8, 16×16, and 4×4 with `T_K=8`. | RTL validation of those configurations, synthesis results, or hardware performance. |

Every future result row must carry an explicit evidence label. These categories must not be merged into one unqualified “validated performance” table.

## 1. Fixed inputs and accepted evidence

The following remain unchanged:

- Qwen/Qwen3.8-Flash-Next and all OP1–OP3 definitions and assumptions.
- OP1 dimensions `M=128, K=2560, N=640`.
- OP2 dimensions `M=1, K=256, N=2048`.
- OP3 dimensions `M=1, K=640, N=2560`.
- The golden model, test vectors, and arithmetic expected answers.
- Accepted RTL and all Step 4–7 evidence.
- `comparison/architecture_results.csv` and `comparison/dot_product_decode.csv`.
- The Step 7 measurement endpoint and exact-match conventions.

Step 8 will read OP1–OP3 metadata from `workload/operator_shapes.csv`; it will not duplicate or silently edit those dimensions.

## 2. Common measurement convention

All Step 8 estimates will use the Step 7 metric **`operation_cycles_after_start`**:

- The accepted IDLE-to-LOAD start edge is time zero.
- Reset and the accepted-start cycle are excluded.
- The interval ends at the rising edge accepting the final real output with `out_valid && out_ready && out_last`.
- Done appears immediately after that same edge and is not an additional counted cycle.
- The following DONE-to-IDLE cycle is excluded.

Step 8 comparison results are **no-stall estimates**:

- A and B valid are continuously high whenever their stream still owes elements in LOAD.
- `out_ready=1` whenever an output is valid.
- No reset, framing error, or other aborted operation occurs.
- There is no overlapping of LOAD, EXECUTE, DRAIN, or WRITEBACK phases.
- The existing single-buffered, M-then-N-then-K schedule is assumed.

Step 7's directed stall results remain valid only for the tested baseline cases. Step 8 will not extrapolate randomized stalls to full OP1–OP3 or alternative configurations.

## 3. Generalized no-stall formula

### Tile counts

For array rows `R`, array columns `C`, and K-tile depth `T_K`:

```text
T_M = ceil(M/R)
T_N = ceil(N/C)
T_K_tiles = ceil(K/T_K)

P = T_M × T_N × T_K_tiles     # total K-tile passes
Q = T_M × T_N                  # output tiles
O = M × N                      # real output handshakes
```

Ceiling division includes partial edge tiles. Every K-tile pass loads a complete padded A and B tile, even when M, N, or K has an edge remainder.

### A and B loading with unequal tile sizes

The two streams have independently sized tiles:

```text
A_beats = R × T_K
B_beats = T_K × C
```

The assumed host can offer one A element and one B element per cycle on independent channels. Because loading is concurrent, the no-stall LOAD length is the **maximum**, not the sum:

```text
LOAD = max(A_beats, B_beats)
     = max(R×T_K, T_K×C)
     = T_K × max(R,C)
```

For example, an unequal `R=8`, `C=4`, `T_K=4` design would analytically require `A_beats=32`, `B_beats=16`, and `LOAD=32`. This unequal example explains the formula only; it is not a new Step 8 configuration or a validated RTL configuration.

If a future interface serialized A and B on one shared channel, its formula would instead include `A_beats+B_beats`. That is not the current independent-stream protocol and is outside Step 8.

### EXECUTE and DRAIN

The existing controller defines its counters from `R`, `C`, and `T_K`. The generalized controller-derived lengths are:

```text
EXECUTE = T_K + max(R,C) - 1
DRAIN   = min(R,C) - 1
```

For the current 4×4 baseline, these give the validated 7 EXECUTE and 3 DRAIN cycles. For alternative configurations, the same expressions are **analytical assumptions only**: the corresponding parameterized RTL has not been implemented or verified.

### Output-tile copies and real output handshakes

After the final K tile of an output tile:

```text
WRITEBACK copy = 1 cycle per output tile
Output handshakes = valid_rows × valid_cols for that tile
```

The copy is one cycle because the existing RTL copies the accumulator tile into the output buffer in parallel. This remains an assumption for alternative sizes.

Only real outputs are emitted. Across all output tiles:

```text
sum of output handshakes = M × N
```

Padded outputs cost no external output handshake. Each real output needs one no-backpressure cycle.

### Total cycles

For one K-tile pass:

```text
cycles_per_K_pass = LOAD + EXECUTE + DRAIN
```

The complete no-stall operation is:

```text
estimated_cycles = P × (LOAD + EXECUTE + DRAIN) + Q + M×N
```

Equivalently:

```text
estimated_cycles =
    P × [T_K×max(R,C) + T_K + max(R,C) - 1 + min(R,C) - 1]
    + Q + M×N
```

No accepted-start, DONE, reset, input-stall, or output-backpressure cycles are added.

## 4. Per-pass formulas for the four configurations

The following are arithmetic derivations for plan review, not newly generated benchmark results.

| Configuration | A beats | B beats | Concurrent LOAD | EXECUTE | DRAIN | No-stall cycles per K pass | Total formula |
|---|---:|---:|---:|---:|---:|---:|---|
| 4×4, `T_K=4` baseline | `4×4=16` | `4×4=16` | 16 | `4+4-1=7` | `4-1=3` | **26** | `26P+Q+MN` |
| 8×8, `T_K=4` | `8×4=32` | `4×8=32` | 32 | `4+8-1=11` | `8-1=7` | **50** | `50P+Q+MN` |
| 16×16, `T_K=4` | `16×4=64` | `4×16=64` | 64 | `4+16-1=19` | `16-1=15` | **98** | `98P+Q+MN` |
| 4×4, `T_K=8` | `4×8=32` | `8×4=32` | 32 | `8+4-1=11` | `4-1=3` | **46** | `46P+Q+MN` |

Although the four listed configurations have equal A and B tile sizes, the general `max(R×T_K,T_K×C)` formula must be implemented and unit-tested so the loading assumption is explicit and reusable.

The larger arrays have more per-pass cycles but fewer passes. A lower analytical total must be described only as fewer **modelled cycles**, never as measured speedup.

## 5. How the three evidence categories will be produced

### Category 1: small-case validated reference

Step 8 will not re-label analytical results as RTL-validated. Instead, its tests will compare the generalized formula's baseline output with already accepted Step 7 no-stall observations, including:

- 4×4×4: 43 cycles.
- 1×1×1: 28 cycles.
- 2×5×3: 59 cycles.
- 8×4×8: 172 cycles.
- 5×5×5: 237 cycles.

The existing Step 7 CSV and detail JSON remain the source of observed values. Any disagreement is a test failure requiring explanation; neither the saved observation nor the arithmetic expectation may be edited to make the comparison pass.

### Category 2: full OP1–OP3 baseline extrapolation

For each OP1–OP3 row, Step 8 will:

1. Load exact M/K/N metadata.
2. Calculate `P` and `Q` using the 4×4 baseline tiles.
3. Apply `26P+Q+MN` using exact Python integers.
4. Label the row `ANALYTICAL_FULL_SHAPE_BASELINE`.
5. State `no_stalls`, `no_backpressure`, and `no_full_workload_RTL_simulation` explicitly.

These will be full-shape analytical cycle counts, not Step 7-style observed cycles. No full matrices, weights, or outputs will be allocated or simulated.

### Category 3: alternative-configuration estimates

For 8×8, 16×16, and `T_K=8`, Step 8 will use each configuration's formula and exact OP1–OP3 tile counts. Every row will be labeled:

```text
ANALYTICAL_RTL_UNVALIDATED_CONFIG
```

The output must also include `RTL_validated=false` and a text limitation naming the unverified configuration. No alternative RTL will be compiled or run.

## 6. Dot-product exclusion

**Step 8 will not invent or report a dot-product cycle estimate.**

The existing 16-lane dot-product comparison remains analytical for MACs, structural lane ratio, storage, and data movement only. Its detailed schedule, pipeline behavior, accumulation timing, output organization, and control costs have not been implemented or validated.

Therefore:

- No dot-product cycle column will be populated with a guessed number.
- No dot-product latency, throughput, or speedup ratio will be reported.
- The existing `comparison/dot_product_decode.csv` remains unchanged.
- A future dot-product timing comparison would require a separately reviewed scheduling plan and validation strategy.

## 7. Proposed implementation files and outputs

If approved, Step 8 will add new files rather than rewrite accepted models:

- `comparison/cycle_estimates.py` — generalized no-stall formula and CSV generation.
- `comparison/test_cycle_estimates.py` — standard-library unit tests.
- `comparison/cycle_estimates.csv` — 12 new OP/configuration analytical rows.
- `docs/step_08_summary.md` — actual generated values, checks, commands, and limitations.
- `results/step_08_cycle_tests.txt` — unit-test output.
- `results/step_08_cycle_generation.txt` — deterministic generation output.

A new `make compare-cycles` command may be added without changing the behavior of `make compare`, `make timing-test`, `make timing-verify`, or other accepted targets.

Proposed CSV fields include:

```text
operator, phase, configuration, evidence_category,
M, K, N, R, C, T_K,
M_tiles, N_tiles, K_tiles, total_K_tile_passes, output_tiles,
A_beats, B_beats, concurrent_load_cycles,
execute_cycles_per_pass, drain_cycles_per_pass,
output_copy_cycles, real_output_handshakes,
estimated_no_stall_cycles, RTL_validated, limitations
```

The CSV must use a blank or explicit `not_observed` field for observation-only data rather than presenting an analytical estimate as an observed value.

## 8. Automatic checks and reproduction

Planned unit tests will verify:

1. Baseline per-pass cost remains 26 and alternative per-pass costs are 50, 98, and 46.
2. Unequal A/B loading uses the concurrent maximum, with an independently calculated example.
3. The generalized baseline formula reproduces the accepted Step 7 no-stall examples exactly.
4. All 12 OP/configuration rows have correct tile counts, output copies, and real output handshakes.
5. Every row satisfies the independent expanded formula and the compact formula.
6. OP1–OP3 metadata and real MAC metadata remain unchanged.
7. Exactly three rows are full-shape baseline extrapolations and nine rows are explicitly RTL-unvalidated alternatives.
8. No row claims observed full-workload cycles, real-chip time, frequency, throughput, power, or area.
9. Repeated generation produces byte-identical CSV output.
10. No dot-product cycle estimate is emitted.

Planned reproduction commands, available only after implementation:

```bash
python3 -m unittest discover -s comparison -p "test_cycle_estimates.py" -v
python3 comparison/cycle_estimates.py
```

or:

```bash
make compare-cycles
```

Preservation checks will rerun the original 18 software tests, Step 6 comparison tests, Step 7 timing-model unit tests, and Verilator lint. No full-workload RTL run is planned.

## 9. Interpretation and unsupported claims

Step 8 may compare analytical cycle totals and tile/storage/data-movement trade-offs, but it must preserve the evidence labels in every table and recommendation.

Even after successful generation and tests:

- Only the documented Step 7 small cases have exact RTL cycle validation.
- Full OP1–OP3 baseline totals are analytical extrapolations without full-workload RTL simulation.
- 8×8, 16×16, and `T_K=8` totals are analytical and RTL-unvalidated.
- Modelled cycle ratios are not measured speedup or throughput.
- The 10 ns cocotb clock period is not a hardware frequency claim.
- No real-chip seconds, clock frequency, timing closure, power, physical area, model accuracy, or complete-model performance is established.
- No physical layout or new RTL implementation is authorized by this plan.
