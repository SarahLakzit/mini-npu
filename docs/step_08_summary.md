# Project 1 — Step 8 Summary

## Status and scope

**Step 8 complete: analytical cycle estimates added to the architecture comparison.** The new standard-library Python model generates 12 deterministic OP/configuration rows and keeps the three evidence categories separate.

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

The following remain unchanged:

- Qwen/Qwen3.8-Flash-Next and all OP1–OP3 definitions and assumptions.
- The golden model, original vectors, and arithmetic expected answers.
- The accepted signed INT8/INT32 RTL and its fixed 4×4, `T_K=4` implementation.
- `comparison/architecture_results.csv` and `comparison/dot_product_decode.csv`.
- All accepted Step 4–7 evidence and the Step 7 measurement endpoint.

No full matrices or outputs were allocated. No full-workload RTL simulation, alternative-configuration RTL, dot-product timing model, tool installation, synthesis, or physical layout occurred.

## Scheduling clarification and correction

The existing RTL is **single-buffered**: it has one A tile buffer and one B tile buffer. It does **not** load the next K tile while the current K tile executes.

A and B can load concurrently on their independent input streams **within one LOAD phase**. However, LOAD, EXECUTE, DRAIN, and WRITEBACK do not overlap. Their cycle counts are therefore added.

An earlier Step 8 cover message incorrectly suggested next-K-tile load/compute overlap. That sentence was wrong. The approved plan already contained the correct additive rule, and the implementation follows that plan. No RTL, arithmetic expectation, timing endpoint, workload, or accepted result was changed.

## Three evidence categories

| Category | Step 8 meaning | Evidence label |
|---|---|---|
| 1. RTL-validated small cases | Existing Step 7 4×4, `T_K=4` observations are reference checks only. | Existing Step 7 evidence; no new full-shape row is placed in this category. |
| 2. Full-shape baseline extrapolation | The validated baseline formula is extended analytically to OP1–OP3, without full-workload RTL. | `ANALYTICAL_FULL_SHAPE_BASELINE` |
| 3. Alternative-configuration estimate | The controller-derived formula is applied to 8×8, 16×16, or `T_K=8`, none of which has been implemented or validated in RTL. | `ANALYTICAL_RTL_UNVALIDATED_CONFIG` |

All 12 CSV rows contain `observed_cycles=not_observed` and `full_workload_RTL_simulation=false`. Baseline rows say `RTL_validated=small_cases_only`; alternative rows say `RTL_validated=false`.

## Additive no-stall formula

For matrix dimensions `M×K` times `K×N`, array rows `R`, array columns `C`, and K-tile depth `T_K`:

```text
M_tiles = ceil(M/R)
N_tiles = ceil(N/C)
K_tiles = ceil(K/T_K)

P = M_tiles × N_tiles × K_tiles     # total K-tile passes
Q = M_tiles × N_tiles               # output tiles
O = M × N                           # real output handshakes

A_beats = R × T_K
B_beats = T_K × C
LOAD = max(A_beats, B_beats)         # concurrent A/B streams within LOAD
EXECUTE = T_K + max(R,C) - 1
DRAIN = min(R,C) - 1

estimated_cycles = P × (LOAD + EXECUTE + DRAIN) + Q + O
```

There is one output-buffer copy cycle per output tile and one cycle per real output handshake with no backpressure. Padded outputs are not emitted. Reset, the accepted-start cycle, DONE, input stalls, and output backpressure are excluded.

The general unequal-stream case is tested explicitly: `R=8`, `C=4`, `T_K=4` gives `A_beats=32`, `B_beats=16`, and `LOAD=max(32,16)=32`, not 48. This is a formula test, not a new compared hardware configuration.

### Configuration phase costs

| Configuration | LOAD | EXECUTE | DRAIN | Cycles per K-tile pass | RTL status |
|---|---:|---:|---:|---:|---|
| 4×4, `T_K=4` | 16 | 7 | 3 | 26 | Small cases validated in Step 7 |
| 8×8, `T_K=4` | 32 | 11 | 7 | 50 | Analytical; RTL-unvalidated |
| 16×16, `T_K=4` | 64 | 19 | 15 | 98 | Analytical; RTL-unvalidated |
| 4×4, `T_K=8` | 32 | 11 | 3 | 46 | Analytical; RTL-unvalidated |

## Accepted small-case reference checks

The generalized baseline formula was compared automatically with the unchanged `results/step_07_timing_results.csv`:

| Step 7 case | M | K | N | Accepted observed cycles | Generalized formula | Result |
|---|---:|---:|---:|---:|---:|---|
| `one_tile_full_4x4x4` | 4 | 4 | 4 | 43 | 43 | PASS |
| `one_tile_padded_1x1x1` | 1 | 1 | 1 | 28 | 28 | PASS |
| `two_k_tiles_k5` | 2 | 5 | 3 | 59 | 59 | PASS |
| `multiple_m_n_8x4x8` | 8 | 4 | 8 | 172 | 172 | PASS |
| `combined_edges_5x5x5` | 5 | 5 | 5 | 237 | 237 | PASS |

These are the only Step 8 checks against observed RTL cycles. The full OP1–OP3 rows below are not observed cycles.

## Generated full-shape analytical results

**Every value in this table is an estimated no-stall cycle count, not a measured result.**

| Configuration | Evidence | OP1 prefill | OP2 decode | OP3 decode |
|---|---|---:|---:|---:|
| 4×4, `T_K=4` | Full-shape baseline extrapolation; small-case RTL only | 85,283,840 | 854,528 | 2,665,600 |
| 8×8, `T_K=4` | Analytical; RTL-unvalidated | 41,043,200 | 821,504 | 2,562,880 |
| 16×16, `T_K=4` | Analytical; RTL-unvalidated | 20,152,640 | 804,992 | 2,511,520 |
| 4×4, `T_K=8` | Analytical; RTL-unvalidated | 75,453,440 | 756,224 | 2,358,400 |

Example derivation for baseline OP1:

```text
M_tiles = ceil(128/4) = 32
N_tiles = ceil(640/4) = 160
K_tiles = ceil(2560/4) = 640
P = 32 × 160 × 640 = 3,276,800
Q = 32 × 160 = 5,120
O = 128 × 640 = 81,920

cycles = 3,276,800 × (16 + 7 + 3) + 5,120 + 81,920
       = 85,283,840 modelled cycles
```

The CSV also records all tile counts, per-stream beats, per-pass phase costs, output-copy counts, real output handshakes, assumptions, and limitations.

## Interpretation without performance claims

For OP1, the larger arrays produce fewer modelled cycles under these assumptions because they reduce tile-pass counts. The Step 6 trade-offs still apply: listed data storage rises from 160 bytes at 4×4 to 576 bytes at 8×8 and 2,176 bytes at 16×16. The 8×8 configuration remains a middle candidate for future study; 16×16 has the lowest analytical OP1 cycle total here but is not validated or physically evaluated. `T_K=8` uses 192 listed data-storage bytes and reduces the analytical total without increasing array rows or columns.

For OP2–OP3, `M=1` still leaves only one real array row. Alternative configurations can show fewer modelled cycles because they reduce N-tile passes, but this does not remove the row-padding limitation, reduce the Step 6 estimated protocol traffic, or prove a physical advantage. Larger arrays also increase listed storage. There is no universal winner.

Modelled cycle ratios were not needed and are not reported as speedup. No real-chip latency, throughput, frequency, power, area, accuracy, or complete-model performance is established.

## Dot-product exclusion

No dot-product cycle estimate was generated. The existing 16-lane dot-product comparison remains limited to analytical MACs, structural lane ratios, storage, and data movement. Its schedule, pipeline, accumulation timing, output organization, and control costs remain undefined and unvalidated. `comparison/dot_product_decode.csv` was not rewritten.

## Automatic checks and actual results

| Command | Actual result | Saved output |
|---|---|---|
| `python3 -m unittest discover -s comparison -p "test_cycle_estimates.py" -v` | **12/12 tests passed** | `results/step_08_cycle_tests.txt` |
| `make compare-cycles` | **12 rows generated; 12/12 tests passed** | `results/step_08_cycle_generation.txt` |
| `make test` | **Original 18/18 software tests passed** | `results/step_08_software_tests.txt` |
| `make compare-test` | **Original Step 6 12/12 tests passed** | `results/step_08_step_06_comparison_tests.txt` |
| `make timing-test` | **Step 7 12/12 timing-model tests passed** | `results/step_08_timing_model_tests.txt` |
| `make lint` | **PASS; zero Verilator lint errors/warnings** | `results/step_08_lint.txt` |

The 12 Step 8 tests cover:

1. Per-pass costs 26, 50, 98, and 46.
2. Concurrent maximum for unequal A/B tile sizes.
3. Exact agreement with five accepted Step 7 no-stall observations.
4. Independently recorded full-shape expected totals.
5. All 12 tile-count, output-copy, and real-output inventories.
6. Independent expanded and compact formula equality.
7. Fixed OP1–OP3 dimensions and real MAC metadata.
8. Exactly three full-shape baseline and nine RTL-unvalidated alternative rows.
9. No observed full-workload or unsupported physical-result fields.
10. Byte-identical repeated CSV generation and a current committed CSV.
11. No dot-product cycle output.
12. Positive-integer input validation.

No prediction mismatch occurred. No full-workload RTL or Step 7 RTL timing regression was run in Step 8; the planned preservation checks were software tests, analytical-model tests, and lint only.

## Reproduction

From the `mini-npu` directory:

```bash
make compare-cycles
```

Equivalent direct commands:

```bash
python3 comparison/cycle_estimates.py
python3 -m unittest discover -s comparison -p "test_cycle_estimates.py" -v
```

Run the preservation checks:

```bash
make test
make compare-test
make timing-test
make lint
```

`make compare-test` now names `test_architecture_model.py` explicitly so the original Step 6 target remains a 12-test suite after adding the separate Step 8 test file. Its test code and generated Step 6 CSVs are unchanged. Future RTL, comparison, timing, synthesis, and layout targets otherwise retain their existing behavior.

## Files created or modified

Created:

- `comparison/cycle_estimates.py`
- `comparison/test_cycle_estimates.py`
- `comparison/cycle_estimates.csv`
- `docs/step_08_summary.md`
- `results/step_08_cycle_tests.txt`
- `results/step_08_cycle_generation.txt`
- `results/step_08_software_tests.txt`
- `results/step_08_step_06_comparison_tests.txt`
- `results/step_08_timing_model_tests.txt`
- `results/step_08_lint.txt`

Modified only for Step 8 integration:

- `Makefile` — added `compare-cycles` and kept the original Step 6 test target isolated.
- `README.md` — added Step 8 commands, results, evidence categories, correction, and limitations.

The approved `docs/step_08_comparison_timing_plan.md` remains unchanged as the historical plan.

## Remaining limitations

- Only the documented Step 7 small cases have exact RTL cycle validation.
- Full OP1–OP3 baseline totals are analytical extrapolations without full-workload RTL simulation.
- The 8×8, 16×16, and `T_K=8` configurations remain analytical and RTL-unvalidated.
- No-stall estimates do not include input stalls or output backpressure.
- No dot-product cycle schedule or estimate exists.
- The 10 ns cocotb clock period is not a hardware frequency claim.
- No real-chip seconds, throughput, timing closure, power, physical area, model accuracy, or complete-model performance is claimed.
- No synthesis, physical layout, new RTL, model weights, or full-model inference was used.
