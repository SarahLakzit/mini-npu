# Project 1 — Step 7 Summary

## Status and scope

**Step 7 complete for the approved small-case timing scope.** The exact cycle model matched the existing RTL on every tested case, with arithmetic and protocol correctness checked independently.

**These are validated simulated cycles for the tested 4×4, T_K=4 baseline only. They are not real-chip seconds, latency, throughput, clock frequency, power, area, or manufactured-silicon measurements.**

The following remain unchanged:

- Qwen/Qwen3.8-Flash-Next and OP1–OP3 workload definitions.
- The golden model, all original vectors, and every arithmetic expected answer.
- The accepted Step 4–5 RTL and signed INT8/INT32 interface.
- All accepted Step 4–6 evidence and comparison results.

No tools or packages were installed. No full OP1–OP3 RTL simulation, synthesis, physical layout, or new RTL configuration was performed.

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

## Implemented model

The standard-library-only model is in `timing/cycle_model.py`. For the fixed `R=4`, `C=4`, `T_K=4` RTL:

```text
M_tiles = ceil(M/4)
N_tiles = ceil(N/4)
K_tiles = ceil(K/4)
P = M_tiles × N_tiles × K_tiles
Q = M_tiles × N_tiles

LOAD minimum       = 16 cycles per K-tile pass
EXECUTE            = 7 cycles per K-tile pass
DRAIN              = 3 cycles per K-tile pass
WRITEBACK copy     = 1 cycle per output tile
Output handshakes  = M×N real outputs
```

For K-tile pass `p`, `s_A,p` and `s_B,p` are the effective valid-low LOAD cycles before that stream's final acceptance. Because A and B load concurrently:

```text
load_cycles_p = 16 + max(s_A,p, s_B,p)
```

For output tile `q`, `b_q` is the number of cycles with `out_valid=1` and `out_ready=0`. Ready-low cycles before output valid do not add time.

The exact prediction is:

```text
predicted = 26×P + Q + M×N
            + sum_p max(s_A,p, s_B,p)
            + sum_q b_q
```

The model also produces per-pass LOAD predictions and per-tile output/backpressure predictions. It validates matrix shapes, signed INT8 values, schedule lengths, mask ordering, and invalid schedule bounds.

## Measurement endpoint

The primary metric is **`operation_cycles_after_start`**:

- The accepted IDLE-to-LOAD start edge is time zero; reset and the accepted-start cycle are excluded.
- Each following rising-edge cycle is counted using its settled pre-edge state and handshakes.
- The interval ends at the rising edge accepting the final real output with `out_valid=1`, `out_ready=1`, and `out_last=1`.
- `done` must be high immediately after that same edge. It is not a later endpoint.
- The next DONE-to-IDLE edge is excluded and used only to prove that done lasted exactly one cycle.

Every one of the 32 full-suite cases recorded:

```text
final_output_handshake_cycle == done_visible_cycle == observed_cycles
done_immediately_after_final_handshake = true
done_exactly_one_cycle = true
```

## Automatic exact-match rule

A case passes only when all three independent categories pass:

1. **Arithmetic:** every real output exactly matches the unchanged Python golden model; no expected answer is altered.
2. **Protocol:** valid/ready stability, output stability under backpressure, exactly-once coordinates, correct final last, no unexpected error, and correct done behavior all hold.
3. **Timing:** observed total and LOAD/EXECUTE/DRAIN/WRITEBACK subtotals equal the predictions exactly, with zero tolerance. Effective A/B stalls and output backpressure must also equal the scheduled counts.

Any mismatch, timeout, empty test run, or cocotb failure is configured to produce a failing process status. The runner reads the cocotb XML report instead of trusting only the simulator's process exit. Failure records contain the complete case, schedules, seeds, predictions, observations, and a replay command.

No prediction differed from observation in the final or intermediate runs. Therefore no mismatch correction, RTL change, arithmetic-expectation change, or endpoint change was needed. No intentional failure was injected.

## Directed validation results

| Case | Purpose | Predicted cycles | Observed cycles | Result |
|---|---|---:|---:|---|
| `one_tile_full_4x4x4` | One output tile and one K tile | 43 | 43 | PASS |
| `one_tile_padded_1x1x1` | Combined M/N/K edge padding | 28 | 28 | PASS |
| `two_k_tiles_k5` | Multiple K tiles | 59 | 59 | PASS |
| `multiple_m_n_8x4x8` | Multiple M and N tiles | 172 | 172 | PASS |
| `combined_edges_5x5x5` | Multiple tiles and combined padding | 237 | 237 | PASS |
| `a_only_valid_gaps` | Three A-only LOAD gaps | 46 | 46 | PASS |
| `b_only_valid_gaps` | Five B-only LOAD gaps | 48 | 48 | PASS |
| `independent_ab_valid_gaps` | Concurrent A3/B5 gaps use maximum, not sum | 48 | 48 | PASS |
| `multi_k_independent_stalls` | Per-pass stall accounting across two K tiles | 66 | 66 | PASS |
| `first_and_last_output_stalls` | Output backpressure at both endpoints | 48 | 48 | PASS |
| `short_long_output_stalls` | Repeated 0/1/3/12-cycle output stalls | 87 | 87 | PASS |
| `ready_low_before_valid` | Ready-low copy cycle adds no backpressure | 43 | 43 | PASS |

All directed arithmetic and protocol checks passed independently of the exact timing match.

## Deterministic randomized validation

- **20/20 randomized cases passed** with exact predicted/observed cycle equality.
- Base seed: **20261202**.
- Case seeds: **20261202 through 20261221**.
- Stall seed rule: `case_seed XOR 0x6A6A6A6A`.
- Dimensions: `M=1–5`, `K=1–9`, `N=1–5`.
- A-valid gaps, B-valid gaps, and output stall lengths use separately recorded random substreams.
- Every generated matrix value remains within signed INT8.
- The complete matrices, input-valid masks, output stall lengths, effective per-pass stalls, and per-tile backpressure totals are saved in `results/step_07_timing_cases.json`.

Across the 12 directed and 20 randomized cases:

- **32/32 exact total-cycle matches**.
- **32/32 exact LOAD/EXECUTE/DRAIN/WRITEBACK subtotal matches**.
- **406 real outputs matched the golden model exactly**.
- **0 arithmetic failures, 0 protocol failures, 0 timing failures**.

The cocotb XML summary reports two discovered tests: one passing full-suite test and one intentionally skipped replay-only test. The 32 count above is the internal case count, not the number of cocotb-decorated tests.

## Replay check

A positive replay smoke record for `one_tile_full_4x4x4` was run through the actual `--replay-file` path. It passed with 43 predicted and 43 observed cycles, with arithmetic, protocol, and done checks passing.

Replay uses separate `step_07_replay_*` artifacts and does not overwrite the full-suite results. The smoke record is a known passing case, not a fabricated mismatch.

## Actual command results

| Command | Actual result | Saved output |
|---|---|---|
| `make timing-test` | **12/12 unit tests passed**, zero failures/errors | `results/step_07_timing_model_tests.txt` |
| `make timing-verify` | **32/32 cases passed**, 12 directed + 20 random, all exact cycles | `results/step_07_rtl_timing.txt` |
| `make test` | **Original 18/18 software tests passed** | `results/step_07_software_tests.txt` |
| `make compare-test` | **Step 6 12/12 comparison tests passed** | `results/step_07_comparison_tests.txt` |
| `make lint` | **PASS**, zero Verilator lint errors/warnings | `results/step_07_lint.txt` |
| Replay command below | **1/1 replay case passed**, 43 = 43 cycles | `results/step_07_replay_smoke.txt` |

The existing Verilator 5.054 and project-local cocotb 2.0.1 were used. Apple Clang repeated the known warning about Verilator's unsupported `-Wno-unnecessary-virtual-specifier` C++ option during builds. This is a compiler-option compatibility warning, not an RTL lint warning or test failure.

## Reproduction

From the `mini-npu` directory:

```bash
make timing-test
make timing-verify
make test
make compare-test
make lint
```

Equivalent direct timing commands:

```bash
python3 -m unittest discover -s timing -p "test_*.py" -v
.venv/bin/python verification/run_timing_verify.py \
  --seed 20261202 --random-cases 20
```

Run one named case:

```bash
.venv/bin/python verification/run_timing_verify.py \
  --case one_tile_full_4x4x4
```

Replay the saved positive smoke case:

```bash
.venv/bin/python verification/run_timing_verify.py \
  --replay-file results/step_07_replay_smoke.json
```

Replay a future failure record:

```bash
.venv/bin/python verification/run_timing_verify.py \
  --replay-file results/step_07_failures/<case>.json
```

Full-run, selected-case, and replay artifacts use separate prefixes: `step_07`, `step_07_selected`, and `step_07_replay`.

## Saved schedules, seeds, and results

Primary evidence:

- `results/step_07_timing_cases.json` — complete directed/random matrices and deterministic schedules.
- `results/step_07_timing_seeds.json` — all case seeds, stall seeds, dimensions, and generation rules.
- `results/step_07_timing_results.csv` — predicted/observed totals and independent status columns.
- `results/step_07_timing_details.json` — per-case phase, stall, output, and done details.
- `results/step_07_results.xml` — cocotb result report.
- `results/step_07_rtl_timing.txt` — complete RTL timing run output.
- `results/step_07_timing_model_tests.txt`
- `results/step_07_software_tests.txt`
- `results/step_07_comparison_tests.txt`
- `results/step_07_lint.txt`
- `results/step_07_replay_smoke.json` and `step_07_replay_smoke.txt`
- `results/step_07_replay_results.xml` and separate replay detail files.

`results/step_07_failures/` is reserved for mismatch records. It is empty because no mismatch occurred.

## Files created or modified

Created implementation files:

1. `timing/cycle_model.py`
2. `timing/test_cycle_model.py`
3. `verification/rtl_timing_tests.py`
4. `verification/run_timing_verify.py`
5. `docs/step_07_summary.md`
6. Step 7 schedules, seeds, results, logs, and replay evidence listed above.

Modified existing files:

7. `Makefile` — added `timing-test` and `timing-verify` without changing existing targets.
8. `README.md` — added Step 7 commands, evidence, and limitations.

The approved `docs/step_07_timing_plan.md` remains as the historical plan. No file under `rtl/`, `workload/`, or `golden_model/`, no original verification vector, and no Step 4–6 result was modified.

A final byte-for-byte comparison against `mini-npu-step-06.zip` passed for the RTL, workloads, golden-model files, original verification code and vectors, Steps 1–6 documents, and Steps 4–6 evidence. Only the intentional Makefile/README updates and new Step 7 files differ.

## Remaining limitations

- Validation applies only to the current 4×4, T_K=4 RTL and the documented small dimensions and schedules.
- The 20 randomized cases are deterministic but not exhaustive proof of all dimensions or stall sequences.
- No full OP1–OP3 matrices or outputs were generated or simulated.
- Other array sizes, `T_K=8`, and the analytical dot-product engine remain unimplemented and unverified.
- The 10 ns cocotb clock period is a simulation time unit, not a claimed hardware clock frequency.
- No real-chip seconds, throughput, timing closure, power, physical area, model accuracy, or complete-model performance is claimed.
