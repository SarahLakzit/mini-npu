# Project 1 — Step 6 Summary

## Status and fixed scope

**Step 6 complete: analytical architecture comparisons.** The comparison uses exact OP1–OP3 dimensions and deterministic Python integer arithmetic. It adds analysis only; it does not add RTL or change the accepted implementation.

The following remain unchanged:

- Reference model: **Qwen/Qwen3.8-Flash-Next**.
- OP1–OP3 definitions, dimensions, assumptions, and expected mathematical answers.
- The exact-integer golden model and all original test vectors.
- The accepted Step 4–5 signed INT8 RTL and its fixed, verified `R=4`, `C=4`, `T_K=4` configuration.

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

No full OP1–OP3 matrices or outputs were generated. No full-workload RTL simulation, synthesis, physical layout, model inference, or accuracy evaluation occurred.

## What is being compared?

A **tile** is a small chunk of a matrix calculated at one time. `R` and `C` are the array's row and column counts. `T_K` is the number of inner-dimension values in one K tile.

The four analytical configurations are:

| Configuration label | R | C | T_K | What changed? |
|---|---:|---:|---:|---|
| `baseline_4x4_tk4` | 4 | 4 | 4 | Accepted baseline |
| `larger_8x8_tk4` | 8 | 8 | 4 | Larger array only |
| `larger_16x16_tk4` | 16 | 16 | 4 | Larger array only |
| `deeper_4x4_tk8` | 4 | 4 | 8 | Deeper K tile only |

The fixed workload metadata is loaded from `workload/operator_shapes.csv`:

| Operator | Phase | Logical operation | M | K | N | Real MACs |
|---|---|---|---:|---:|---:|---:|
| OP1 | Prefill | `[128,2560] × [2560,640]` | 128 | 2560 | 640 | 209,715,200 |
| OP2 | Decode | `[1,256] × [256,2048]` | 1 | 256 | 2048 | 524,288 |
| OP3 | Decode | `[1,640] × [640,2560]` | 1 | 640 | 2560 | 1,638,400 |

A **MAC (multiply-accumulate)** is one multiplication followed by adding its product into an accumulator. Real MACs equal `M×K×N`.

## Formulas

`ceil(a/b)` means round `a/b` up to the next whole number. For every configuration and operator:

```text
M_tiles = ceil(M/R)
N_tiles = ceil(N/C)
K_tiles = ceil(K/T_K)

total_K_tile_passes = M_tiles × N_tiles × K_tiles

padded_M = M_tiles × R
padded_K = K_tiles × T_K
padded_N = N_tiles × C
padded_MACs = padded_M × padded_K × padded_N

structural_active_PE_ratio = real_MACs / padded_MACs
```

**Padding** means adding unused rows, columns, or K positions when a dimension does not fill a tile. Padded MACs count those unused positions as well as real work.

The structural active-PE ratio describes only how much of the padded logical array shape corresponds to real MACs. It is **not measured utilization**: it does not include pipeline filling, draining, stalls, control, or clock timing.

### Listed local storage

The accepted Step 3 data-storage formula is:

```text
A buffer bytes          = R × T_K                  (signed INT8)
B buffer bytes          = T_K × C                  (signed INT8)
PE accumulator bytes    = R × C × 4                (signed INT32)
Output tile buffer bytes = R × C × 4               (signed INT32)

listed_storage_bytes = R×T_K + T_K×C + 8×R×C
```

This is a logical capacity subtotal, not physical area. Control registers, pipeline/skew registers, valid bits, wiring, and other implementation state are excluded.

### Current-protocol data-movement estimate

The estimate models the existing single-buffered external tile protocol, including padded A and B elements:

```text
A_input_bytes = total_K_tile_passes × R × T_K
B_input_bytes = total_K_tile_passes × T_K × C
output_bytes = M × N × 4
total_data_movement_bytes = A_input_bytes + B_input_bytes + output_bytes
```

Every reuse assumption is explicit:

1. A values are reused across the PE columns inside the array, but the current protocol resends an A tile for every N tile.
2. B values are reused across the PE rows inside the array, but the current protocol resends a B tile for every M tile.
3. The array is **output-stationary**: partial sums stay in local PE accumulators across K tiles for one output tile. Partial sums are not sent back and forth between K tiles.
4. Each real signed INT32 output is written once. Outputs are not reread, and padded outputs are not emitted.
5. Each A or B element transferred in this estimate occupies one byte; each output occupies four bytes.
6. No extra cache, double buffering, compression, external-memory burst behavior, or overlapping load/compute optimization is assumed.

These are analytical byte counts under this protocol, not measured memory traffic or bandwidth.

## Tile-count results

| Configuration | Operator | M tiles | N tiles | K tiles | Total K-tile passes |
|---|---|---:|---:|---:|---:|
| Baseline 4×4, T_K=4 | OP1 | 32 | 160 | 640 | 3,276,800 |
| Baseline 4×4, T_K=4 | OP2 | 1 | 512 | 64 | 32,768 |
| Baseline 4×4, T_K=4 | OP3 | 1 | 640 | 160 | 102,400 |
| Larger 8×8, T_K=4 | OP1 | 16 | 80 | 640 | 819,200 |
| Larger 8×8, T_K=4 | OP2 | 1 | 256 | 64 | 16,384 |
| Larger 8×8, T_K=4 | OP3 | 1 | 320 | 160 | 51,200 |
| Larger 16×16, T_K=4 | OP1 | 8 | 40 | 640 | 204,800 |
| Larger 16×16, T_K=4 | OP2 | 1 | 128 | 64 | 8,192 |
| Larger 16×16, T_K=4 | OP3 | 1 | 160 | 160 | 25,600 |
| Deeper 4×4, T_K=8 | OP1 | 32 | 160 | 320 | 1,638,400 |
| Deeper 4×4, T_K=8 | OP2 | 1 | 512 | 32 | 16,384 |
| Deeper 4×4, T_K=8 | OP3 | 1 | 640 | 80 | 51,200 |

For these particular dimensions, changing `T_K` from 4 to 8 halves `K_tiles` and total K-tile passes. This is a count reduction, not a demonstrated latency reduction.

## Real work, padding, and listed storage

| Configuration | Operator | Real MACs | Padded MACs | Structural active-PE ratio | Listed storage |
|---|---|---:|---:|---:|---:|
| Baseline 4×4, T_K=4 | OP1 | 209,715,200 | 209,715,200 | 100% | 160 B |
| Baseline 4×4, T_K=4 | OP2 | 524,288 | 2,097,152 | 25% | 160 B |
| Baseline 4×4, T_K=4 | OP3 | 1,638,400 | 6,553,600 | 25% | 160 B |
| Larger 8×8, T_K=4 | OP1 | 209,715,200 | 209,715,200 | 100% | 576 B |
| Larger 8×8, T_K=4 | OP2 | 524,288 | 4,194,304 | 12.5% | 576 B |
| Larger 8×8, T_K=4 | OP3 | 1,638,400 | 13,107,200 | 12.5% | 576 B |
| Larger 16×16, T_K=4 | OP1 | 209,715,200 | 209,715,200 | 100% | 2,176 B |
| Larger 16×16, T_K=4 | OP2 | 524,288 | 8,388,608 | 6.25% | 2,176 B |
| Larger 16×16, T_K=4 | OP3 | 1,638,400 | 26,214,400 | 6.25% | 2,176 B |
| Deeper 4×4, T_K=8 | OP1 | 209,715,200 | 209,715,200 | 100% | 192 B |
| Deeper 4×4, T_K=8 | OP2 | 524,288 | 2,097,152 | 25% | 192 B |
| Deeper 4×4, T_K=8 | OP3 | 1,638,400 | 6,553,600 | 25% | 192 B |

OP1 has no padding in any listed configuration because its M, N, and K dimensions divide exactly by the relevant tile sizes. OP2 and OP3 have `M=1`, so extra array rows contain padded work.

## Estimated data movement

| Configuration | Operator | A input bytes | B input bytes | Output bytes | Total bytes |
|---|---|---:|---:|---:|---:|
| Baseline 4×4, T_K=4 | OP1 | 52,428,800 | 52,428,800 | 327,680 | 105,185,280 |
| Baseline 4×4, T_K=4 | OP2 | 524,288 | 524,288 | 8,192 | 1,056,768 |
| Baseline 4×4, T_K=4 | OP3 | 1,638,400 | 1,638,400 | 10,240 | 3,287,040 |
| Larger 8×8, T_K=4 | OP1 | 26,214,400 | 26,214,400 | 327,680 | 52,756,480 |
| Larger 8×8, T_K=4 | OP2 | 524,288 | 524,288 | 8,192 | 1,056,768 |
| Larger 8×8, T_K=4 | OP3 | 1,638,400 | 1,638,400 | 10,240 | 3,287,040 |
| Larger 16×16, T_K=4 | OP1 | 13,107,200 | 13,107,200 | 327,680 | 26,542,080 |
| Larger 16×16, T_K=4 | OP2 | 524,288 | 524,288 | 8,192 | 1,056,768 |
| Larger 16×16, T_K=4 | OP3 | 1,638,400 | 1,638,400 | 10,240 | 3,287,040 |
| Deeper 4×4, T_K=8 | OP1 | 52,428,800 | 52,428,800 | 327,680 | 105,185,280 |
| Deeper 4×4, T_K=8 | OP2 | 524,288 | 524,288 | 8,192 | 1,056,768 |
| Deeper 4×4, T_K=8 | OP3 | 1,638,400 | 1,638,400 | 10,240 | 3,287,040 |

For OP1, larger square arrays reduce A and B retransmission because more output columns or rows are covered per tile pass. For OP2 and OP3, the current padded protocol gives the same estimated total traffic for all four configurations. Increasing `T_K` reduces pass count but increases bytes per pass by the same factor, so total A and B bytes do not change for these divisible shapes.

## M=1 decode limitation

During **decode**, the selected OP2 and OP3 operations produce one token's result at a time, so `M=1`. The systolic array has only one real input row:

- Four rows: one real row out of four gives a 25% structural ratio.
- Eight rows: one real row out of eight gives 12.5%.
- Sixteen rows: one real row out of sixteen gives 6.25%.

Making the array taller therefore adds padded rows without adding real OP2/OP3 MACs. In this analytical protocol, larger arrays also fail to reduce total decode traffic. These observations do not establish measured utilization or real-chip throughput.

## Analytical decode dot-product comparison

A **dot-product engine** multiplies pairs of vector elements and adds the products to make one output value. This comparison assumes **16 lanes**, meaning 16 products are grouped per K chunk. It calculates one output at a time. The engine is an analytical alternative only; no new RTL was written.

For OP2 and OP3:

```text
K_chunks_per_output = ceil(K/16)
padded_lane_MACs = K_chunks_per_output × 16 × N
structural_active_lane_ratio = real_MACs / padded_lane_MACs

chunk_storage_bytes = 16 A bytes + 16 B bytes + 4 accumulator bytes
                      + 4 output-register bytes = 40 bytes
```

Two data-movement options are separated:

- **Streaming A:** reread the real A vector for every output column; read each real B element once; write each output once.
- **Retained A:** read the one real A vector once and retain it locally across all N outputs; read each real B element once; write each output once. Retained-A listed storage adds K bytes for that vector.

```text
Streaming total = K×N A bytes + K×N B bytes + N×4 output bytes
Retained-A total = K A bytes + K×N B bytes + N×4 output bytes
Retained-A listed storage = 40 + K bytes
```

| Operator | K chunks per output | Real / padded lane MACs | Structural active-lane ratio | Chunk storage | Streaming total | Retained-A total | Retained-A listed storage |
|---|---:|---:|---:|---:|---:|---:|---:|
| OP2 | 16 | 524,288 / 524,288 | 100% | 40 B | 1,056,768 B | 532,736 B | 296 B |
| OP3 | 40 | 1,638,400 / 1,638,400 | 100% | 40 B | 3,287,040 B | 1,649,280 B | 680 B |

For retained A, OP2 moves `256 A + 524,288 B + 8,192 output = 532,736` bytes. OP3 moves `640 A + 1,638,400 B + 10,240 output = 1,649,280` bytes.

Both K dimensions divide exactly by 16, so there is no K-chunk padding in this comparison. Streaming A has the same selected total as the current baseline protocol for OP2 and OP3. Retained A reduces the analytical total by avoiding repeated A reads, at the cost of the listed vector storage. This does not prove that a dot-product engine is faster or better in physical hardware.

## Separate recommendations

### OP1 prefill direction

Evaluate **8×8, T_K=4** as a middle candidate for future work:

- Total K-tile passes fall from 3,276,800 to 819,200.
- Estimated total data movement falls from 105,185,280 to 52,756,480 bytes.
- Listed data storage rises from 160 to 576 bytes.
- Structural active-PE ratio remains 100% for this shape.

The 16×16 option further reduces passes to 204,800 and estimated movement to 26,542,080 bytes, but its listed storage rises to 2,176 bytes. It remains a valid more aggressive candidate. These capacity and traffic trade-offs do not establish physical area or speed.

### OP2–OP3 decode direction

Do **not** prefer larger systolic arrays for these M=1 shapes based on this model. They lower the structural active-PE ratio and do not reduce estimated total traffic.

A **16-lane dot-product engine with retained A** is a promising analytical direction for future decode study. It avoids the systolic row-padding problem and reduces the modeled traffic, but it remains unimplemented and unmeasured. Control, scheduling, memory organization, and verification would need future design work.

### Deeper K tiles

`T_K=8` halves K-tile passes for all three fixed shapes, leaves real and padded MACs unchanged, and leaves estimated traffic unchanged. Listed storage increases from 160 to 192 bytes. Without a validated timing model, this is not enough evidence to call it a universal improvement.

**There is no universal winner.** OP1 benefits from the larger-array mapping in this analytical protocol; OP2 and OP3 expose the M=1 row-padding limitation and motivate a different decode mapping.

## Cycle estimates deliberately omitted

No cycle estimates are included. Step 6 did not define and validate a complete timing formula against existing RTL behavior. Therefore the tables must not be interpreted as real-chip latency, throughput, clock frequency, or benchmark results.

## Automatic checks and reproduction

The 12 standard-library tests check:

- Fixed OP1–OP3 dimensions and real MAC metadata.
- Twelve unique configuration/operator combinations.
- Known tile counts, passes, storage, padded MACs, and structural ratios.
- Data-movement formulas and independently calculated known values.
- Decode dot-product chunks, traffic, and listed storage.
- Deterministic, complete CSV output and ceiling-division validation.

Final results:

| Command | Actual result |
|---|---|
| `make compare-test` | **12 tests passed**, zero failures/errors; saved output reports 0.005 s |
| `make compare` | **12 tests passed**, then 12 systolic rows and 2 dot-product rows generated; tests report 0.004 s |
| `make test` | **Original 18 software tests passed**, zero failures/errors |
| `make lint` | **PASS**; zero Verilator lint errors/warnings |

The preservation checks reran the original software suite and linted the unchanged RTL. No full-workload RTL simulation was run.

From the `mini-npu` directory, reproduce with:

```bash
make compare-test
make compare
```

Equivalent direct Python commands:

```bash
python3 -m unittest discover -s comparison -p "test_*.py" -v
python3 comparison/architecture_model.py
```

The original Step 2 software suite remains separate:

```bash
make test
```

Future synthesis, RTL implementation of alternative architectures, physical layout, and performance targets remain unimplemented.

## Files and saved evidence

New comparison files:

- `comparison/architecture_model.py` — deterministic formulas and CSV generator.
- `comparison/test_architecture_model.py` — 12 automatic tests.
- `comparison/architecture_results.csv` — 12 systolic configuration/operator rows.
- `comparison/dot_product_decode.csv` — two analytical decode dot-product rows.
- `results/step_06_comparison_tests.txt` — standalone comparison-test output.
- `results/step_06_comparison_generation.txt` — complete `make compare` output.
- `docs/step_06_summary.md` — this summary.

Updated existing files:

- `Makefile` — added `compare-test` and `compare`; preserved existing targets.
- `README.md` — added Step 6 commands, evidence, results, and limitations.

During test development, one manually typed independent expected constant for 16×16 OP1 traffic was corrected from 26,541,120 to the independently summed value 26,542,080. The analytical model and all workload/golden-model expected answers were not changed.

## Remaining limitations

- The 8×8, 16×16, T_K=8, and dot-product configurations are analytical only and have not been implemented or verified in RTL.
- The traffic model describes the documented protocol and reuse assumptions, not a particular memory chip or cache implementation.
- Listed storage excludes control, pipeline, wiring, and other physical implementation state.
- Structural ratios are not measured utilization.
- No cycle model, synthesis, timing closure, physical area, power, frequency, or manufactured-silicon result exists.
- No model quantization, model accuracy, or complete-model performance claim is made.
- Full OP1–OP3 matrices and outputs were not generated.
