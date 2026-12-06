# Project 1 — Step 3 Summary

## Status

**Step 3 complete: the paper architecture and interface specifications are finished. Step 4 RTL is explicitly unimplemented.**

Qwen/Qwen3.8-Flash-Next remains fixed. OP1–OP3, the Step 2 golden model, and its saved vectors were not modified.

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

## Decisions made

- Proposed baseline: **output-stationary systolic array**.
- Parameterized paper design: `R` rows, `C` columns, and K-tile depth `T_K`.
- First RTL debugging configuration only: `R=4`, `C=4`, `T_K=4`.
- A values flow left-to-right; B values flow top-to-bottom with feeder skew and pipeline-valid bits.
- Each PE holds one signed 32-bit output accumulator across all K tiles for the current M×N output tile.
- Single-buffered A, B, and output tiles; no overlapping load/compute optimization is claimed.
- Deterministic loop order: M tile → N tile → K tile.
- Zero-padded physical input tiles; padded outputs are masked from the output stream.
- Exact signed INT8×INT8 products accumulated into signed INT32; no saturation, scaling, activation, or requantization.
- Valid/ready streams for A, B, and tagged output elements; stalls do not advance state.
- Controller states: IDLE, LOAD, EXECUTE, DRAIN, WRITEBACK, DONE, and ERROR.

The block diagram and control/dataflow sequence diagram are in `docs/step_03_architecture.md`. The detailed signals and handshakes are in `docs/step_03_interface.md`.

## Buffer and accumulator decisions

| Storage | 4×4 debug capacity |
|---|---:|
| A tile buffer | 16 bytes |
| B tile buffer | 16 bytes |
| PE accumulators | 64 bytes |
| Output tile buffer | 64 bytes |
| **Total listed data storage** | **160 bytes** |

Pipeline/skew registers, control registers, counters, valid bits, and wiring are additional implementation state. The 160-byte figure is an architectural data-storage subtotal, not a physical-area estimate.

The largest selected K is 2560. The conservative accumulation bound is:

```text
2560 × 16384 = 41,943,040
```

That fits 27 signed bits, so signed 32 bits are sufficient. The generic interface rejects K above 131,071 to prevent silently exceeding the conservative exact-INT32 bound.

## OP1–OP3 mapping

| Operator | M×K by K×N | M tiles | N tiles | K tiles per output tile | Total K-tile passes |
|---|---|---:|---:|---:|---:|
| OP1 | 128×2560 by 2560×640 | 32 | 160 | 640 | 3,276,800 |
| OP2 | 1×256 by 256×2048 | 1 | 512 | 64 | 32,768 |
| OP3 | 1×640 by 640×2560 | 1 | 640 | 160 | 102,400 |

OP1 needs no padding. OP2 and OP3 each add three zero A rows and emit only real row 0 outputs. Full matrices remain in the host/testbench domain and are not required on chip.

## Main M=1 limitation

OP2 and OP3 place real data in only one of four rows. At most 4 of 16 PEs correspond to real output rows, a structural **25% row-occupancy ratio**. This is not a measured utilization, throughput, or cycle result. A future comparison may consider dot-product engines or alternative decode mappings.

## Expected implementation risks

1. Incorrect feeder skew or pipeline-valid alignment could multiply the wrong A/B pairs.
2. Missing drain cycles or premature accumulator clearing could lose partial K contributions.
3. Signedness mistakes could corrupt negative INT8 products or INT32 partial sums.
4. Output counters advancing without a valid/ready handshake could duplicate or drop results under backpressure.
5. Incorrect zero padding or write masks could expose padded rows/columns.
6. Host and controller tile-schedule disagreement could frame A/B tiles incorrectly.
7. Reset or error after partial output requires the host to discard the aborted matrix.

## Verification status and future plan

`make test` was rerun after the Step 3 documents were created:

```text
Ran 18 tests

OK
```

These are the original **software-only** golden-model tests. No hardware verification has occurred.

Step 4 should drive the existing JSON vectors through the tile interface, compare exact outputs with `golden_model/matmul.py`, and add directed tests for multiple K tiles, padding, stalls, backpressure, reset, framing errors, and done behavior.

## What remains unimplemented

- SystemVerilog RTL and parameterized hardware generate logic.
- RTL testbench, Verilator, cocotb, and cycle simulation.
- Measured utilization, throughput, latency, power, and area.
- Architecture comparisons and physical layout.
- Full-size OP1–OP3 numerical outputs and complete-model inference.
- Quantization, accuracy evaluation, and manufactured-chip claims.

## Exact files created or modified

Created:

1. `docs/step_03_architecture.md`
2. `docs/step_03_interface.md`
3. `docs/step_03_summary.md`

Modified:

4. `README.md`

No RTL, golden-model, vector, operator-metadata, or dependency files were changed.

## Technical disagreement with the Step 3 prompt

None. The requested output-stationary baseline is retained, with the M=1 limitation and all paper-only boundaries stated explicitly.
