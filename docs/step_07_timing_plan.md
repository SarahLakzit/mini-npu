# Project 1 — Step 7 Timing-Model Plan

## Status and boundary

**Planning only.** No timing model, testbench, Makefile target, or result file is implemented by this document. No simulation was run while preparing this plan.

Step 7, if approved, will create a small-case **cycle model** for the existing verified RTL. A cycle model predicts how many rising clock edges the current controller needs. It does not predict real-chip seconds.

The following must remain unchanged:

- Qwen/Qwen3.8-Flash-Next and the OP1–OP3 workload definitions.
- The golden model, vectors, expected answers, and original software tests.
- The accepted Step 4–5 RTL and signed INT8/INT32 interface.
- All accepted Step 4–6 results and comparison CSVs.

Only the fixed, verified `R=4`, `C=4`, `T_K=4` baseline is in scope. No new RTL configuration, physical layout, tool installation, or full-workload simulation is proposed.

## 1. Existing implementation inspected

This plan is based on the current contents of:

- `rtl/mini_npu_top.sv` — controller, tile counters, input/output buffers, and handshakes.
- `rtl/systolic_array.sv` — registered A/B movement through the array.
- `rtl/mac_pe.sv` — one registered multiply-accumulate cell.
- `verification/rtl_cocotb_tests.py` — pre-edge handshake sampling, post-edge done sampling, cycle counter, deterministic stalls, and output checks.
- `verification/run_rtl_verify.py` — Verilator/cocotb build, result XML, and nonzero failure status.
- `docs/step_03_interface.md` — external protocol and state contract.
- `results/step_05_coverage.json` — existing no-stall directed-case cycle records.

### Controller behavior relevant to timing

A **state** is the controller's current phase. In the planned measurements, a cycle is assigned to the state visible immediately before its rising edge. This matches the existing cocotb driver's settled pre-edge sampling.

| State or event | Existing behavior | Timing consequence |
|---|---|---|
| IDLE / accepted start | With valid dimensions, `start=1` in IDLE latches M/K/N, clears indices, and enters LOAD at the rising edge. | The accepted-start edge is the time origin; no post-start cycle has elapsed yet. |
| LOAD | Each stream accepts at most one element per cycle when valid and ready are high. Each full padded tile has `4×4=16` A elements and 16 B elements. A and B can transfer independently and concurrently. | Minimum 16 cycles per K-tile pass. Valid gaps extend the slower stream's completion. |
| EXECUTE | `execute_cycle` runs from 0 through `EXECUTE_LAST=6`. The edge observing count 6 enters DRAIN. | Exactly 7 cycles per K-tile pass. |
| DRAIN | `drain_count` runs from 0 through `DRAIN_LAST=2`. The edge observing count 2 enters either the next LOAD or WRITEBACK. | Exactly 3 cycles per K-tile pass. |
| WRITEBACK copy | On entry, `writeback_loaded=0`. The first WRITEBACK edge copies accumulators into the output buffer and sets `writeback_loaded=1`. | Exactly one copy cycle per output tile before the first output can be offered. |
| WRITEBACK output | One real output is accepted when `out_valid && out_ready`. Only real rows and columns are emitted. Backpressure holds all output state stable. | One cycle per accepted output, plus one added cycle for each valid-but-not-ready output cycle. |
| DONE | The final output handshake edge changes state to DONE. Post-edge, `done=1` and `busy=0`. At the next rising edge, DONE returns to IDLE. | Done becomes visible after the same edge as the final output handshake. DONE→IDLE is outside the operation interval. |
| ERROR / reset | Errors abort normal completion; reset aborts the operation. | Excluded from the successful-operation timing formula. Existing directed error/reset tests remain separate. |

The RTL constants explain the fixed execute and drain lengths:

```text
EXECUTE_LAST = T_K + max(R,C) - 2 = 4 + 4 - 2 = 6
EXECUTE cycles = EXECUTE_LAST + 1 = 7

DRAIN_LAST = min(R,C) - 2 = 4 - 2 = 2
DRAIN cycles = DRAIN_LAST + 1 = 3

EXECUTE + DRAIN = 10 cycles per K-tile pass
```

## 2. Exact measured interval

The primary measurement will be called **`operation_cycles_after_start`**.

### Start event

Let **E0** be the rising edge that accepts a valid start:

```text
pre-edge:  state == IDLE && start == 1 && dimensions_valid
post-edge: state == LOAD && busy == 1
```

E0 is cycle index zero. Reset cycles and the accepted-start cycle itself are not included. The first subsequent LOAD cycle is counted as cycle 1.

### End event

Let **Ef** be the rising edge whose settled pre-edge signals satisfy all of the following:

```text
out_valid == 1
out_ready == 1
out_last == 1
this is the final real output coordinate
```

The measured value is:

```text
operation_cycles_after_start = Ef - E0
```

This matches the existing `run_matrix` counter: its start call occurs before `cycles=0` is used by the main loop, and the final loop iteration includes the final output handshake.

### Final handshake versus done

The **final output handshake** is a pre-edge event: the host accepts the last `out_data` at Ef. The **done pulse** is a post-edge indication: immediately after Ef, the controller is in DONE and `done=1`.

Therefore:

- The final output handshake ends the measured interval.
- Done must become visible after that same Ef, with no additional cycle between them.
- The following DONE→IDLE edge and the existing testbench's done-deassertion check are not counted.
- A secondary event record will confirm `done_edge == final_output_handshake_edge`; done will not be used as a later, separate endpoint.

If an inclusive count that also counts the accepted-start cycle is ever reported, it must be labeled separately as `operation_cycles_including_start = operation_cycles_after_start + 1`. It will not be mixed with the primary metric.

## 3. Proposed baseline cycle formula

### Tile counts

`ceil(a/b)` means round up to a whole number:

```text
T_M = ceil(M/4)
T_N = ceil(N/4)
T_K_tiles = ceil(K/4)

P = T_M × T_N × T_K_tiles     # total K-tile passes
Q = T_M × T_N                  # output tiles
O = M × N                      # total real output handshakes
```

For output tile `q`, with zero-based tile coordinates `m_q` and `n_q`:

```text
valid_rows_q = min(4, M - 4×m_q)
valid_cols_q = min(4, N - 4×n_q)
output_handshakes_q = valid_rows_q × valid_cols_q
```

The sum of `output_handshakes_q` over all Q tiles is exactly `M×N`; padded outputs are not emitted.

### A and B loading

Define, separately for every K-tile pass `p`:

- `s_A,p`: LOAD cycles before A's final acceptance in that pass where A still needs elements and `a_in_valid=0`.
- `s_B,p`: the equivalent valid-low count for B.

Within LOAD, a stream that still needs elements has ready high. Its sixteenth acceptance therefore occurs after `16 + s` cycles. Since A and B proceed concurrently:

```text
load_cycles_p = max(16 + s_A,p, 16 + s_B,p)
              = 16 + max(s_A,p, s_B,p)
```

This is deliberately a **maximum**, not a sum: an A-only gap need not add to a B-only gap if they occur during the same LOAD phase. Once one stream finishes its tile, its ready goes low while the other stream continues.

Valid-low cycles outside LOAD, or after that stream has completed its current tile, do not add operation cycles. Framing errors and reset-aborted runs are outside this formula.

### EXECUTE and DRAIN

For every K-tile pass, including a padded K edge:

```text
execute_cycles_p = 7
drain_cycles_p = 3
```

Partial sums remain in the accumulators between K tiles. There is no WRITEBACK copy between K tiles of the same output tile.

### Output writeback and backpressure

For output tile `q`, define `b_q` as the number of settled pre-edge cycles in that tile with:

```text
out_valid == 1 && out_ready == 0
```

Then:

```text
writeback_cycles_q = 1 copy cycle + output_handshakes_q + b_q
```

`out_ready=0` while `out_valid=0`, including the copy cycle, adds no backpressure cycle. A stalled output remains offered until accepted, so every valid/not-ready cycle adds exactly one cycle.

### Total prediction

The per-phase formula is:

```text
predicted_operation_cycles_after_start =
    sum over P K-tile passes of (load_cycles_p + 7 + 3)
  + sum over Q output tiles of (1 + output_handshakes_q + b_q)
```

For the fixed baseline, the equivalent compact formula is:

```text
predicted = 26×P + Q + M×N
            + sum_p max(s_A,p, s_B,p)
            + sum_q b_q
```

Here, `26 = 16 LOAD + 7 EXECUTE + 3 DRAIN`. The formula is exact only for successful runs on the current RTL with the stated cycle convention.

## 4. Preliminary desk checks against existing records

No new simulation was run. The no-stall formula `26×P + Q + M×N` can already be hand-checked against these accepted Step 5 records:

| Existing case | M | K | N | P | Q | Predicted | Saved observed |
|---|---:|---:|---:|---:|---:|---:|---:|
| `all_dims_equal` | 4 | 4 | 4 | 1 | 1 | `26+1+16=43` | 43 |
| `k5_two_tiles` | 2 | 5 | 3 | 2 | 1 | `52+1+6=59` | 59 |
| `multiple_m_tiles` | 9 | 3 | 2 | 3 | 3 | `78+3+18=99` | 99 |
| `multiple_n_tiles` | 2 | 3 | 11 | 3 | 3 | `78+3+22=103` | 103 |
| `all_dims_larger` | 5 | 5 | 5 | 8 | 4 | `208+4+25=237` | 237 |

These checks support the derivation but do **not** make the future model validated. Automated checks must still cover every phase, input stalls, output backpressure, and exact done timing.

## 5. Small validation-case plan

All arithmetic results will continue to be checked against the unchanged golden model. Timing validation adds a second, independent exact-cycle comparison; it must never replace an arithmetic expectation to make timing pass.

### Directed shapes

| Planned case | M | K | N | Purpose | No-stall prediction |
|---|---:|---:|---:|---|---:|
| `one_tile_full_4x4x4` | 4 | 4 | 4 | One output tile and one K tile | 43 |
| `one_tile_padded_1x1x1` | 1 | 1 | 1 | Smallest operation; combined M/N/K padding | 28 |
| `two_k_tiles_k5` | 2 | 5 | 3 | Multiple K tiles and K-edge padding | 59 |
| `multiple_m_n_8x4x8` | 8 | 4 | 8 | Multiple M and N tiles without padding | 172 |
| `combined_edges_5x5x5` | 5 | 5 | 5 | Multiple tiles in every dimension plus combined padding | 237 |

### Deterministic input-stall schedules

For reproducibility, a schedule will list zero-based **LOAD-relative** cycle positions where each stream's valid is low. The schedule is applied independently for each named K-tile pass. All other required beats use valid high and obey the existing hold-until-ready rule.

Use these masks:

```text
A3: a_in_valid=0 at LOAD cycles {2, 5, 9}       -> s_A=3
B5: b_in_valid=0 at LOAD cycles {1, 4, 8, 11, 14} -> s_B=5
A2: a_in_valid=0 at LOAD cycles {3, 7}          -> s_A=2
```

| Planned case | Base shape | Stall schedule | Prediction |
|---|---|---|---:|
| `a_only_valid_gaps` | 4×4×4 | A3, B continuous | `43+3=46` |
| `b_only_valid_gaps` | 4×4×4 | A continuous, B5 | `43+5=48` |
| `independent_ab_valid_gaps` | 4×4×4 | A3 and B5 concurrently | `43+max(3,5)=48`, not 51 |
| `multi_k_independent_stalls` | 2×5×3 | K pass 0: A3+B5; K pass 1: A2+B continuous | `59+5+2=66` |

These cases distinguish concurrent stalls from additive stalls and verify that per-tile LOAD accounting resets correctly.

### Deterministic output-backpressure schedules

Backpressure means the host deliberately holds `out_ready=0` while an output is valid.

| Planned case | Base shape | Output schedule | Prediction |
|---|---|---|---:|
| `first_and_last_output_stalls` | 4×4×4 | Hold first output for 3 stalled cycles and final output for 2 | `43+3+2=48` |
| `short_long_output_stalls` | M=3, K=2, N=4 | Repeat per-output stall lengths `[0,1,3,12]` for 12 outputs | Base 39 plus `3×(0+1+3+12)=48`; total 87 |
| `ready_low_before_valid` | 4×4×4 | Hold ready low during the copy cycle, then no valid-output stalls | 43; pre-valid ready low must add zero |

The output tests must also confirm stable data/coordinates/last, exactly-once acceptance, final `out_last`, and done after the same final handshake edge.

### Small deterministic randomized set

After directed cases pass, run **20** additional small cases:

- Proposed base seed: **20261202**.
- Case seeds: `20261202 + case_index`, for indices 0–19.
- Proposed stall seed: `case_seed XOR 0x6A6A6A6A`.
- Bounds: `M=1–5`, `K=1–9`, `N=1–5`.
- Generate independent A-valid, B-valid, and output-ready decisions from separately recorded substreams of the stall seed.
- Keep all values within signed INT8 and continue exact golden-model output checks.
- Save the generated dimensions, seeds, and effective per-tile `s_A`, `s_B`, and per-output-tile `b` counts, not merely the random seed.

This is a small timing-validation set, not a full-workload performance benchmark.

## 6. Observation and automatic comparison

### Sampling method

Reuse the existing cocotb timing convention without changing accepted Step 5 files:

1. Drive inputs after a falling edge.
2. Read settled pre-edge signals in ReadOnly.
3. Count A, B, and output handshakes from those pre-edge valid/ready values.
4. Cross the rising edge.
5. Read post-edge state, busy, done, and error.
6. Attribute the elapsed cycle to the pre-edge controller state.

For each small case, record:

- Accepted-start edge and final-output-handshake edge.
- Done-visible edge and done pulse length.
- Total observed `operation_cycles_after_start`.
- LOAD, EXECUTE, DRAIN, and WRITEBACK cycle subtotals.
- Per-pass A/B acceptance counts and effective `s_A/s_B` counts.
- Per-tile real output handshakes and `b_q` backpressure counts.
- Predicted total, observed total, and their signed difference.
- Arithmetic and protocol status independently of timing status.

Internal `state`, `execute_cycle`, and `drain_count` may be sampled for diagnostics. If a simulator does not expose an internal field, the runner must report that observability limitation rather than silently inventing a state subtotal. Total-cycle checking still uses public handshake and done signals.

### Exact-match pass rule

A case passes only when **all** conditions hold:

1. Every real output matches the unchanged golden model exactly; no padded, missing, or duplicate output is accepted.
2. `error=0`, and all existing stream/output stability rules hold.
3. The intended input and output stalls actually occur with their scheduled counts.
4. `observed_operation_cycles_after_start == predicted_operation_cycles_after_start` exactly. There is no tolerance, rounding, or percentage-error allowance.
5. Observed LOAD/EXECUTE/DRAIN/WRITEBACK subtotals agree with the per-phase prediction where those internal observations are available.
6. The final output handshake occurs at the predicted end edge, done appears immediately after that same edge, and done lasts exactly one cycle.
7. The process returns a failing, nonzero status for any mismatch, timeout, empty test run, or cocotb-reported failure.

A mismatch record will include the case, dimensions, schedules, seeds, predicted/observed totals, state subtotals, and first differing event. Neither RTL nor the formula may be changed silently to hide a mismatch; any correction requires an explanation and a rerun.

## 7. Proposed future files and saved evidence

These names are proposals for an approved implementation step, not files created now:

- `timing/cycle_model.py` — standard-library-only baseline formula and schedule accounting.
- `timing/test_cycle_model.py` — formula unit tests and hand-calculated directed expectations.
- `verification/rtl_timing_tests.py` — new small-case cocotb timing checks.
- `verification/run_timing_verify.py` — separate runner with XML failure-status checking.
- `results/step_07_timing_cases.json` — directed schedules and complete case inventory.
- `results/step_07_timing_seeds.json` — base/case/stall seeds and generated dimensions.
- `results/step_07_timing_results.csv` — one predicted/observed row per case.
- `results/step_07_timing_details.json` — per-pass and per-tile event accounting.
- `results/step_07_results.xml` — separate cocotb report.
- `results/step_07_failures/` — replayable mismatch records, if any.

Existing `results/step_04_*`, `results/step_05_*`, and `results/step_06_*` files must not be overwritten.

### Proposed reproduction commands

The following commands will exist only if Step 7 implementation is approved:

```bash
make timing-test
make timing-verify
```

Planned direct equivalents:

```bash
python3 -m unittest discover -s timing -p "test_*.py" -v
.venv/bin/python verification/run_timing_verify.py \
  --seed 20261202 --random-cases 20
```

Planned single-case and failure replay forms:

```bash
.venv/bin/python verification/run_timing_verify.py \
  --case one_tile_full_4x4x4
.venv/bin/python verification/run_timing_verify.py \
  --replay-file results/step_07_failures/<case>.json
```

The result manifest will also record the Python, Verilator, and cocotb versions and the exact command line. The existing 10 ns cocotb clock period is only a simulation time unit; it must not be converted into a frequency claim.

## 8. Completion criteria and unsupported claims

Step 7 may be called validated for the stated small-case scope only after:

- Every directed shape, input-stall, output-backpressure, and randomized case satisfies the exact-match rule.
- Arithmetic and protocol checks remain passing.
- All seeds, schedules, predictions, observations, and reproduction commands are saved.
- The original 18 software tests and existing RTL lint still pass.
- No accepted baseline file or expected answer was changed.

Even after those checks, the results will support only the **current 4×4, T_K=4 RTL under the tested small-case schedules**. They will not provide or imply:

- Real-chip seconds, latency, or throughput.
- Clock frequency or timing closure.
- Power or physical area.
- Model accuracy or complete-model performance.
- Validated behavior for 8×8, 16×16, `T_K=8`, the analytical dot-product engine, or any other unverified configuration.
- Full OP1–OP3 RTL execution or benchmark results.
- Exhaustive proof for all possible stall sequences or matrix dimensions.
