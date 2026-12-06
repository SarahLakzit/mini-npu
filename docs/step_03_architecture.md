# Project 1 — Step 3 Architecture Blueprint

## 1. Status and scope

This is a **paper architecture specification** for Step 4 implementation. It is not RTL, a hardware simulation, a measured design, or a claim that parameterization is already implemented.

The fixed reference model remains **Qwen/Qwen3.8-Flash-Next**. OP1–OP3, the Step 2 golden model, and its saved vectors are unchanged.

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

## 2. Baseline decision

The proposed baseline is an **output-stationary systolic array** parameterized by:

- `R`: array rows, mapped to the M dimension;
- `C`: array columns, mapped to the N dimension;
- `T_K`: K elements per loaded tile;
- signed 8-bit A and B inputs;
- signed 32-bit output accumulators.

Output-stationary means each processing element (PE, one multiply-accumulate cell) keeps one partial output sum locally while A and B values move through neighboring PEs.

The first Step 4 debugging configuration is only:

```text
R = 4, C = 4, T_K = 4
```

This small configuration makes pipeline, control, and arithmetic mistakes easier to inspect. It is not a claimed final premium accelerator. Later architecture comparisons may change R, C, and tile sizes; those comparisons are not performed here.

### Why output-stationary?

1. One output accumulator per PE naturally supports splitting K into many tiles without moving partial sums off chip.
2. A regular two-dimensional grid maps directly to M×N output tiles.
3. The same control structure handles prefill OP1 and decode OP2–OP3, even though decode has poor row occupancy.
4. The design exposes dataflow and control errors clearly for a first RTL implementation.

### Conceptual alternatives — no measured comparison

| Alternative | Potential advantage | Cost or complication for this project |
|---|---|---|
| Weight-stationary array | Keeps B/weights local, which can increase weight reuse | Requires a different loading and partial-sum dataflow; retaining all B tiles is impossible for the selected full matrices |
| One or more simple dot-product engines | Simpler control and attractive for short or M=1 operations | Less direct M×N output tiling and fewer simultaneous output accumulators |
| **Chosen output-stationary baseline** | Local partial sums, regular tiling, one consistent OP1–OP3 contract | Pipeline/skew control is more complex, and M=1 leaves most rows idle |

No speed, utilization measurement, power, or area advantage is claimed.

## 3. Arithmetic contract

For each logical matrix multiplication:

```text
A is signed INT8 with shape M×K
B is signed INT8 with shape K×N
C is signed INT32 with shape M×N

C[i][j] = sum over k=0..K-1 of A[i][k] × B[k][j]
```

Each PE performs a signed 8×8 multiplication and adds the signed product into its local signed 32-bit accumulator. Products and partial sums are exact.

The output contains only the accumulated result. There is **no** output requantization, saturation, bias, activation, softmax, scaling, rounding mode, or overflow simulation.

### Worst-case bound for the largest selected K

Signed INT8 values range from −128 through 127. The largest absolute product is:

```text
max |a × b| = (−128) × (−128) = 16,384
```

The largest selected K is OP1's K=2560. A conservative absolute bound for any selected output is therefore:

```text
|C| ≤ K × 16,384
    ≤ 2,560 × 16,384
    = 41,943,040
```

A 27-bit signed two's-complement value covers −67,108,864 through 67,108,863, so 27 bits are sufficient for this conservative selected-workload bound. Signed 32 bits cover −2,147,483,648 through 2,147,483,647 and are therefore more than sufficient.

For the generic interface, exact signed 32-bit accumulation is guaranteed only for `1 ≤ K ≤ 131,071`, because:

```text
floor(2,147,483,647 / 16,384) = 131,071
```

Larger K is rejected rather than silently overflowing. All selected K values—2560, 256, and 640—are within the limit.

Accepting signed INT8 **test matrices does not quantize the original BF16 model** and makes no model-accuracy claim.

## 4. Block diagram and data path

```mermaid
flowchart LR
    Host[Host or testbench] -->|A and B tile streams| InCtrl[Input valid/ready control]
    InCtrl --> ABuf[A tile buffer<br/>R × T_K signed INT8]
    InCtrl --> BBuf[B tile buffer<br/>T_K × C signed INT8]
    ABuf --> ASkew[A row feeders and skew registers]
    BBuf --> BSkew[B column feeders and skew registers]
    ASkew --> Array[R × C output-stationary<br/>signed MAC PE array]
    BSkew --> Array
    Array -->|32-bit accumulators after final K tile| OutBuf[Output tile buffer<br/>R × C signed INT32]
    OutBuf -->|Tagged output stream with backpressure| Host
    Ctrl[Controller<br/>dimensions, tile counters, states] --> InCtrl
    Ctrl --> ASkew
    Ctrl --> BSkew
    Ctrl --> Array
    Ctrl --> OutBuf
```

The required path is:

```text
host/testbench → input buffers → systolic array → output buffer → host/testbench
```

Complete OP1–OP3 matrices never need to fit on chip. The host/testbench supplies one padded A tile and one padded B tile at a time.

## 5. PE array and movement rules

For PE `(r,c)`:

- Its logical output coordinate within the current tile is `(m0+r, n0+c)`.
- A values enter the left side of a row and move right through pipeline registers.
- B values enter the top of a column and move down through pipeline registers.
- On a valid arithmetic step, the PE multiplies its arriving A and B values and adds the product to its local accumulator.
- Input feeders apply row/column skew (small deliberate delays) so values belonging to the same logical k meet at the correct PE.
- Pipeline-valid bits, not data values alone, determine when a PE accumulates. Zero data and an invalid bubble are different.
- Accumulators are cleared only when starting a new M×N output tile. They are preserved across all K tiles for that output tile.

The baseline drains the array between K tiles before loading the next tile. This simplifies control; back-to-back K-tile streaming is a later optimization, not an implemented feature.

## 6. Tiling contract

For R×C output tiles and K tiles of depth T_K:

```text
M tile count = ceil(M/R)
N tile count = ceil(N/C)
K tile count = ceil(K/T_K)
```

### Loop order

```text
for each m_tile from top to bottom:
    for each n_tile from left to right:
        clear all R×C accumulators
        for each k_tile from left to right:
            load one full padded A[R,T_K] tile
            load one full padded B[T_K,C] tile
            execute and drain the array
            preserve the accumulators
        copy accumulators to the output buffer
        write all valid, non-padding outputs
```

N tiles are completed before moving to the next M tile. K tiles for one output tile are completed before any output in that tile is exposed.

### Which values remain local?

- Each PE keeps exactly one signed 32-bit partial output for the current M×N tile.
- The A buffer holds only the current padded `R×T_K` tile.
- The B buffer holds only the current padded `T_K×C` tile.
- The output buffer holds the completed padded `R×C` tile until all valid elements are accepted by the host.
- No complete model matrix or KV/QSA/GDN state is stored by this matrix engine.

### Edge handling

The host pads every input tile to its full physical shape:

- A row padding when M is not divisible by R: add zero A rows.
- B column padding when N is not divisible by C: add zero B columns.
- K padding when K is not divisible by T_K: add zero A columns and zero B rows.

Zero padding contributes zero to the accumulators. The controller suppresses writes for coordinates outside the original M×N matrix, so padded outputs never become visible results.

## 7. OP1–OP3 mapping for the 4×4 debug configuration

The following are deterministic shape calculations, not cycle or utilization measurements.

| Operator | Unchanged M×K by K×N | M tiles | N tiles | K tiles per output tile | Total K-tile passes | Padding and write masking |
|---|---|---:|---:|---:|---:|---|
| OP1 | `[128,2560] × [2560,640]` | 32 | 160 | 640 | 3,276,800 | None; all dimensions divisible by 4 |
| OP2 | `[1,256] × [256,2048]` | 1 | 512 | 64 | 32,768 | Three padded A rows; only row 0 is written |
| OP3 | `[1,640] × [640,2560]` | 1 | 640 | 160 | 102,400 | Three padded A rows; only row 0 is written |

### OP1

Each of the 32×160 output tiles keeps its 16 partial sums inside the PEs across 640 K-tile loads. The host supplies A tiles of 4×4 and B tiles of 4×4. No edge masking is needed.

### OP2

For each of the 512 output tiles, one real query row and three zero rows enter the array. Sixty-four K tiles cover K=256. Only four real output columns per tile are written for the single real row. QSA indexing, top-k selection, softmax, and value weighting are outside this engine.

### OP3

For each of the 640 output tiles, one real expert-activation row and three zero rows enter the array. One hundred sixty K tiles cover K=640. Router decisions, other experts, and shared-expert work are outside this engine.

### M=1 limitation

With R=4 and M=1, only one of four rows contains real data. Structurally, at most 4 of 16 PEs correspond to real output rows, a **25% row-occupancy ratio**. This is a mapping observation, not a measured utilization or throughput result. Cycle simulation is required before making performance claims. A dot-product engine or a different decode mapping may be compared later.

## 8. Local storage budget

The debug configuration deliberately uses single-buffered tiles for simplicity; no overlapping load/compute is claimed.

| Storage | Logical organization | Capacity calculation | Bytes |
|---|---|---:|---:|
| A input buffer | `4×4` signed INT8 | `4×4×1` | 16 B |
| B input buffer | `4×4` signed INT8 | `4×4×1` | 16 B |
| PE accumulators | 16 signed INT32 registers | `4×4×4` | 64 B |
| Output tile buffer | `4×4` signed INT32 | `4×4×4` | 64 B |
| **Total listed storage** | Above items only | `16+16+64+64` | **160 B** |

General formulas are:

```text
A bytes          = R × T_K
B bytes          = T_K × C
Accumulator bytes = R × C × 4
Output bytes     = R × C × 4
Total listed bytes = R×T_K + T_K×C + 8×R×C
```

Control registers, tile counters, pipeline/skew registers, valid bits, and wiring are additional implementation state. They are not included in the 160-byte data-storage subtotal.

These are **architectural capacity estimates only**. No SRAM compiler, physical memory macro, HBM implementation, manufacturing technology, or physical area is selected or claimed.

## 9. Control and external interface summary

The controller latches M, K, and N when start is accepted, then uses:

```text
IDLE → LOAD → EXECUTE → DRAIN → (LOAD for another K tile
                                or WRITEBACK after the final K tile)
WRITEBACK → LOAD for another output tile, or DONE after the final one
```

A and B inputs use valid/ready streams with per-tile last markers. Outputs use valid/ready with tile coordinates so the host can reconstruct the matrix in tile order. Output state advances only on a valid/ready handshake, preventing duplicates or drops under backpressure.

The complete signal and state contract is in [step_03_interface.md](step_03_interface.md).

## 10. Dataflow/control timing diagram

This is a state-sequence diagram, not a cycle-count prediction.

```mermaid
sequenceDiagram
    participant H as Host/testbench
    participant C as Controller
    participant I as A/B input buffers
    participant P as PE array and accumulators
    participant O as Output buffer

    H->>C: Pulse start with M, K, N
    C->>C: Latch and validate dimensions
    loop Every M,N output tile
        C->>P: Clear 16 accumulators once
        loop Every K tile
            C->>I: Enter LOAD
            H->>I: Stream full padded A and B tiles (valid/ready)
            C->>P: EXECUTE with skewed A/B values
            C->>P: DRAIN; preserve partial sums
        end
        C->>O: Copy completed INT32 tile
        C->>H: Stream valid tagged outputs
        Note over C,H: If out_ready=0, hold data and coordinates stable
    end
    C->>H: Pulse done after final output handshake
```

## 11. Future comparison with the Step 2 golden model

No hardware verification has occurred. Step 4 should:

1. Drive the four original hardware-compatible JSON vectors through the external INT8 tile protocol using the 4×4 configuration and zero padding. Keep `full_k_accumulation.json` as a software-only golden-model vector because its B value 1000 is outside the signed INT8 range of −128 through 127. Use the compatible `full_k_accumulation_int8.json` vector for RTL accumulation testing. See `docs/step_05_verification_plan.md` for the corrected inventory.
2. Compare every accepted signed INT32 output with `golden_model/matmul.py` exactly.
3. Include K-tile cases larger than one tile to prove accumulators persist across LOAD/EXECUTE/DRAIN loops.
4. Test M, N, and K edges that are not divisible by the tile dimensions.
5. Insert A/B stalls and output backpressure; verify stable signals and exactly-once output handshakes.
6. Test reset, invalid dimensions, early/late tile-last markers, and done/error behavior.
7. Treat OP1–OP3 full dimensions as shape/metadata tests unless a later explicitly resourced test generates their full vectors.

The existing 18 Python tests validate only software behavior. Passing them is not an RTL or hardware-verification claim.
