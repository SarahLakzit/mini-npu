# Project 1 — Step 3 External Interface and Control Contract

## 1. Purpose

This document specifies the external behavior needed for a future Step 4 RTL implementation. Signal names and widths are an architectural contract, not existing SystemVerilog.

The proposed engine is an R×C output-stationary systolic array. The first debug parameters are `R=4`, `C=4`, and `T_K=4`. Parameters are documentation values only; parameterized RTL is not yet implemented.

## 2. Arithmetic and dimension contract

- `a_in_data` and `b_in_data` are signed two's-complement INT8 values.
- `out_data` is an exact signed two's-complement INT32 accumulated result.
- No saturation, requantization, bias, activation, softmax, scaling, or rounding is performed.
- M and N are unsigned nonzero 32-bit dimensions.
- K is unsigned, nonzero, and at most 131,071 so the conservative worst-case sum fits signed 32 bits.
- Invalid dimensions produce an error instead of starting the tile schedule.

## 3. Clock and reset

| Signal | Direction | Width | Behavior |
|---|---|---:|---|
| `clk` | Input | 1 | All architectural state advances on the rising edge. |
| `rst_n` | Input | 1 | Active-low synchronous reset, sampled on the rising edge. |

Reset clears the controller to IDLE, deasserts busy/done/output valid, clears error and stream counters, and invalidates buffered data. Accumulators are also cleared for deterministic debugging. Reset during an operation aborts it without done. The host must discard any partially received matrix and restart after reset.

## 4. Top-level control signals

Directions are from the accelerator's perspective.

| Signal | Direction | Width | Meaning |
|---|---|---:|---|
| `start` | Input | 1 | One-cycle pulse requesting a new matrix. Accepted only in IDLE. |
| `M`, `K`, `N` | Input | 32 each | Matrix dimensions, sampled only when start is accepted. |
| `busy` | Output | 1 | High from accepted start until completion or error. |
| `done` | Output | 1 | One-cycle pulse after the final output handshake. Never high with error. |
| `error` | Output | 1 | Sticky error indication in ERROR state; cleared by reset. |
| `error_code` | Output | 4 | Reason for the sticky error; zero when no error. |

Start pulses while busy or in ERROR are ignored. The host must not change M/K/N during an operation; only the latched copies affect execution.

### Error codes

| Code | Name | Cause |
|---:|---|---|
| 0 | `ERR_NONE` | No error. |
| 1 | `ERR_DIMENSION` | Any dimension is zero, or K exceeds 131,071. |
| 2 | `ERR_A_FRAME` | A tile-last marker is early or late. |
| 3 | `ERR_B_FRAME` | B tile-last marker is early or late. |
| 4 | `ERR_INTERNAL` | An illegal controller state or inconsistent internal count is detected. |

An error stops further input acceptance and output generation, sets busy low and done low, and enters sticky ERROR. Recovery is by reset. Any outputs already accepted from the aborted matrix are partial and must be discarded by the host.

## 5. A and B tile input streams

| Signal | Direction | Width | Meaning |
|---|---|---:|---|
| `a_in_valid` | Input | 1 | Host offers one A element. |
| `a_in_ready` | Output | 1 | Accelerator accepts the offered A element in LOAD. |
| `a_in_data` | Input | 8 | Signed INT8 A element. |
| `a_in_last` | Input | 1 | High on the final element of the current full padded A tile. |
| `b_in_valid` | Input | 1 | Host offers one B element. |
| `b_in_ready` | Output | 1 | Accelerator accepts the offered B element in LOAD. |
| `b_in_data` | Input | 8 | Signed INT8 B element. |
| `b_in_last` | Input | 1 | High on the final element of the current full padded B tile. |

A transfer occurs only when valid and ready are both high on a rising edge. The host must hold valid, data, and last stable until ready accepts the beat. The accelerator deasserts ready outside LOAD or after that stream's tile is complete.

### Tile framing

For every K tile, the host sends:

- exactly `R×T_K` A elements in row-major order for the padded A tile;
- exactly `T_K×C` B elements in row-major order for the padded B tile;
- last high only on each tile's final element.

For the debug configuration, each stream carries exactly 16 elements per tile. A and B streams may proceed independently during LOAD. EXECUTE begins only after both full tiles are accepted and framing is correct.

An early last, a missing last on the expected final beat, or a last on an earlier beat enters the corresponding framing error. Valid data offered while ready is low is stalled, not treated as an error.

## 6. Host tile sequence

The host and accelerator use the same documented compile-time R, C, and T_K values. On accepted start, the host initializes this schedule:

```text
for m0 in 0, R, 2R, ... while m0 < M:
    for n0 in 0, C, 2C, ... while n0 < N:
        for k0 in 0, T_K, 2T_K, ... while k0 < K:
            send A[m0:m0+R, k0:k0+T_K], zero-padded to R×T_K
            send B[k0:k0+T_K, n0:n0+C], zero-padded to T_K×C
        receive all valid outputs for tile (m0,n0)
```

A tiles are therefore repeated for different N tiles, and B tiles are repeated for different M tiles. The small on-chip buffers store only the current tiles. No host-request address channel is needed because the nested schedule and accepted handshakes determine the next tile.

The host restarts its schedule only on a newly accepted start. It must not infer completion from input transmission; completion is done after output acceptance.

## 7. Output stream and reconstruction

| Signal | Direction | Width | Meaning |
|---|---|---:|---|
| `out_valid` | Output | 1 | One signed accumulated output element is offered. |
| `out_ready` | Input | 1 | Host accepts the offered element. |
| `out_data` | Output | 32 | Exact signed INT32 output. |
| `out_m0`, `out_n0` | Output | 32 each | Top-left coordinate of the current output tile. |
| `out_row`, `out_col` | Output | 32 each | Valid element coordinate within the current tile. |
| `out_last` | Output | 1 | High only on the final valid element of the entire matrix. |

The logical matrix coordinate is:

```text
row = out_m0 + out_row
column = out_n0 + out_col
C_logical[row][column] = signed(out_data)
```

Only real, non-padding rows and columns are emitted. Within each output tile, emission is row-major. Tiles follow the M-then-N nested schedule, so output is **tile-row-major**, not ordinary whole-matrix row-major. The host must use the supplied coordinates rather than assuming a flat row-major stream.

### Backpressure and exactly-once rules

When `out_valid=1` and `out_ready=0`:

- out_valid remains high;
- data, all coordinates, and last remain stable;
- accumulators, output-buffer read position, and tile counters do not advance;
- no input stream is accepted for another tile.

State advances only on an output valid/ready handshake. Each valid element is therefore presented until accepted exactly once. Done is asserted only after the final element's handshake, preventing early completion or dropped trailing results.

Reset or error can abort a matrix after partial host output. Such a matrix is invalid as a whole and must be discarded; the protocol does not provide transaction rollback.

## 8. Controller states

| State | Required behavior |
|---|---|
| IDLE | Wait for start; sample and validate M/K/N. Clear tile indices on a valid request. |
| LOAD | Clear accumulators only if this is the first K tile of a new output tile. Accept exactly one full padded A and B tile with framing checks. |
| EXECUTE | Deassert input ready. Feed skewed A/B values and pipeline-valid bits through the array. |
| DRAIN | Stop new input values and wait until all in-flight products have accumulated. Preserve partial sums. Return to LOAD for another K tile, or enter WRITEBACK after the final K tile. |
| WRITEBACK | Copy completed accumulators to the output tile buffer, then emit valid elements with backpressure. Advance to another output tile or DONE only after all are accepted. |
| DONE | Pulse done for one cycle with busy low, then return to IDLE. |
| ERROR | Latch error/code, keep busy and done low, and wait for reset. |

The EXECUTE/DRAIN cycle count is intentionally unspecified until RTL pipeline registers are implemented. No cycle-accurate performance claim is made.

## 9. Stall rules summary

- A/B valid without ready: host holds the beat; no counters change.
- One input tile finishes before the other: its ready stays low while the other completes.
- EXECUTE/DRAIN: both input ready signals remain low.
- Output valid without ready: all output and tile state remains stable.
- Start while busy: ignored.
- Reset: aborts immediately at the sampled edge and invalidates the current matrix.

These rules prevent duplicate input consumption, dropped output elements, multiple done pulses, and partially advanced tiles during stalls.

## 10. Step 4 verification hooks

A future testbench should observe every input and output handshake, reconstruct outputs by coordinates, and compare exact signed integer results with `golden_model/matmul.py`. Directed tests should include all five Step 2 JSON vectors, multiple K tiles, padded M/N/K edges, stalls on each stream, long output backpressure, reset during every state, invalid dimensions, and malformed last markers.

No RTL, testbench implementation, cycle simulation, or hardware verification exists yet. The original 18 software tests remain software-only evidence.
