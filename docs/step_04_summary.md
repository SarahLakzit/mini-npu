# Project 1 — Step 4 Summary

## Status and scope

**Step 4 complete: the fixed 4×4 debugging RTL passed Verilator lint and two small, deterministic RTL smoke simulations.**

Only `R=4`, `C=4`, and `T_K=4` are implemented and smoke-tested. Other parameter sizes remain unverified. This is cycle-based software simulation of SystemVerilog, not synthesis, physical hardware, or comprehensive verification.

Qwen/Qwen3.8-Flash-Next remains the fixed reference model. OP1–OP3, the Step 2 golden model, and the original five Step 2 JSON vectors are unchanged.

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

## Tool status

| Tool | Observed status |
|---|---|
| Verilator | Initially absent; installed with user approval using `brew install verilator`; version **5.054 2026-11-01** |
| Homebrew | **4.6.20**; performed its normal auto-update and package metadata download |
| Verilator package disk usage | **26 MB** for `/opt/homebrew/Cellar/verilator/5.054`; this excludes Homebrew metadata and shared files |
| C/C++ compiler | `/usr/bin/c++`, Apple Clang **17.0.0**, target `arm64-apple-darwin25.5.0` |
| Make | `/usr/bin/make`, GNU Make **3.81** |
| Python | Existing `python3`; standard library only for project scripts and tests |

No Python packages, model weights, datasets, cloud resources, cocotb, OpenLane, or OpenROAD were installed or downloaded. Homebrew reported fetching and pouring only the `verilator` formula in the installation section, in addition to its own auto-update/portable-Ruby activity.

## RTL files

1. `rtl/mac_pe.sv`
   - Signed INT8 A and B inputs.
   - Signed 16-bit product and exact signed INT32 accumulator.
   - A/B pipeline registers and explicit valid-bit propagation.
   - No saturation, rounding, scaling, bias, activation, softmax, or requantization.

2. `rtl/systolic_array.sv`
   - Output-stationary PE grid.
   - A moves left-to-right and B moves top-to-bottom.
   - Exposes each PE accumulator to the controller.

3. `rtl/mini_npu_top.sv`
   - Fixed tested debug configuration: 4×4 PEs and four K elements per tile.
   - Independent A/B valid-ready input streams with per-tile last checks.
   - Sixteen elements per input stream per padded tile.
   - Feeder skew, EXECUTE/DRAIN control, and partial-sum preservation across K tiles.
   - M-then-N-then-K tile schedule, zero-padding support, and padded-output suppression.
   - Tagged output coordinates, output backpressure, one-cycle done, sticky errors, and synchronous active-low reset.
   - Accumulators are cleared on the transition into each new output tile, never between that tile's K tiles.

For the fixed configuration, each K tile uses seven EXECUTE cycles and three DRAIN cycles. This resolves the timing choice left open in Step 3; it is an implementation description, not a performance claim.

## Simulation harness and vectors

- `verification/rtl_smoke.cpp` drives the external tile protocol, including zero padding, coordinates, output reconstruction, duplicate-output checks, final-last checks, and done behavior.
- `verification/run_rtl_smoke.py` loads the JSON inputs, calls `golden_model.matmul` for exact Python-integer expectations, writes a small runtime vector file, and launches the Verilated executable.
- `golden_model/vectors/conventional_2x3_by_3x2.json` is the unchanged Step 2 input vector used by the first RTL test.
- `verification/rtl_vectors/k5_two_tiles.json` is a separate new vector. Its K=5 shape requires two K tiles and has human-readable partial-sum calculations.
- `build/rtl-smoke/rtl_vectors.txt` is generated at runtime and excluded from the review ZIP.

The first vector holds its first output under backpressure for three cycles. The harness checks that valid, data, all coordinates, and last remain stable and that every output is accepted exactly once. This is one basic directed backpressure check, not comprehensive interface verification.

## Exact reproduction commands

From the `mini-npu` directory:

```bash
make lint
make rtl-smoke
make test
```

Equivalent direct software-test command:

```bash
python3 -m unittest discover -s verification -p "test_*.py" -v
```

Direct RTL lint command:

```bash
verilator --lint-only -Wall --top-module mini_npu_top \
  rtl/mac_pe.sv rtl/systolic_array.sv rtl/mini_npu_top.sv
```

`make rtl-smoke` creates the build directory, invokes Verilator with the three RTL files and `verification/rtl_smoke.cpp`, builds with C++17, and then runs:

```bash
python3 verification/run_rtl_smoke.py --binary build/rtl-smoke/Vmini_npu_top
```

Final outputs were saved with `tee` and shell `pipefail` enabled:

- `results/step_04_lint.txt`
- `results/step_04_rtl_smoke.txt`
- `results/step_04_software_tests.txt`

## Results

### Lint

`make lint` completed successfully with **zero Verilator lint errors and zero lint warnings**.

During the earlier clean C++ build, Apple Clang emitted four identical warnings that Verilator's supplied `-Wno-unnecessary-virtual-specifier` option is unknown. The build still succeeded. This is a Verilator/Apple-Clang option-compatibility warning, not an RTL lint warning, and it has not been hidden by disabling diagnostics.

### RTL smoke tests

All expected values below came from the unchanged Step 2 `golden_model.matmul` function.

| Vector | Shape | Output | Expected | Actual |
|---|---|---|---:|---:|
| conventional_2x3_by_3x2 | M=2, K=3, N=2 | C[0][0] | 58 | 58 |
| conventional_2x3_by_3x2 | M=2, K=3, N=2 | C[0][1] | 64 | 64 |
| conventional_2x3_by_3x2 | M=2, K=3, N=2 | C[1][0] | 139 | 139 |
| conventional_2x3_by_3x2 | M=2, K=3, N=2 | C[1][1] | 154 | 154 |
| k5_two_tiles | M=2, K=5, N=3 | C[0][0] | 4 | 4 |
| k5_two_tiles | M=2, K=5, N=3 | C[0][1] | 10 | 10 |
| k5_two_tiles | M=2, K=5, N=3 | C[0][2] | 6 | 6 |
| k5_two_tiles | M=2, K=5, N=3 | C[1][0] | -5 | -5 |
| k5_two_tiles | M=2, K=5, N=3 | C[1][1] | 0 | 0 |
| k5_two_tiles | M=2, K=5, N=3 | C[1][2] | 0 | 0 |

Final simulation marker:

```text
RTL_SMOKE_PASS vectors=2 exact_outputs=10
```

The conventional vector passed with its first output held stable for three stalled cycles. The K=5 vector passed all six outputs after two K-tile passes.

### Original software tests

`make test` ran the original Step 2 suite:

```text
Ran 18 tests in 6.695s

OK
```

Zero failures and zero errors. These remain software-only tests and are separate from RTL evidence.

## Development issues found and fixed

1. The first Verilator build could not create its nested output directory. The Makefile now runs `mkdir -p build/rtl-smoke` before compilation.
2. The first executed simulation returned `23` instead of `58` for C[0][0]. The B buffer was being read with a column-major index although the stream stores row-major tiles. The index was corrected to `((execute_cycle-c)*C)+c`; both tests then matched exactly.

No golden-model expectation was changed to make the RTL pass.

## Contract clarification and disagreement

No contradiction with the Step 3 external contract was found. Accumulator clear is pulsed on accepted start or when the last output handshake advances into a new output tile; this is equivalent to clearing on entry to the first LOAD of that tile.

Step 3 listed a broad future verification checklist, including all five old vectors, resets, and framing errors. The governing Step 4 request deliberately narrowed this step to the conventional vector, one K=5 vector, and one basic output-backpressure check. The unrun items remain Step 5 work rather than being claimed here.

## Known limitations and Step 5 issues

- Only two small matrices and ten outputs were exercised.
- Only the default 4×4, T_K=4 configuration is smoke-tested; other parameter sizes are unverified.
- No full OP1–OP3 matrices or outputs were allocated, generated, or simulated.
- Multi-output-tile sequencing and clearing between different M/N tiles were not exercised.
- Deliberate independent A/B input stalls were not tested.
- Reset during each state, invalid dimensions, early/late last markers, ignored busy-time start, and sticky-error recovery were not tested.
- Backpressure was tested only on the first output for three cycles; random/long stalls and every output position remain untested.
- No randomized regression, cocotb, assertions, coverage collection, or comprehensive interface verification is claimed.
- No synthesis, timing closure, physical layout, power, area, performance, quantization, or model-accuracy evaluation occurred.
- The project remains a selected-calculation engine, not a complete Qwen model implementation.

Step 5 should add comprehensive directed and randomized verification, including all five original vectors, varied tile counts and edges, independent input stalls, broad output backpressure, reset/error injection, protocol assertions, and repeated golden-model comparisons.

## Files created or modified

Created:

1. `rtl/mac_pe.sv`
2. `rtl/systolic_array.sv`
3. `rtl/mini_npu_top.sv`
4. `verification/rtl_smoke.cpp`
5. `verification/run_rtl_smoke.py`
6. `verification/rtl_vectors/k5_two_tiles.json`
7. `results/step_04_lint.txt`
8. `results/step_04_rtl_smoke.txt`
9. `results/step_04_software_tests.txt`
10. `docs/step_04_summary.md`

Modified:

11. `Makefile`
12. `README.md`

The Step 1 workload files, Step 2 golden-model implementation, original five Step 2 vectors, Step 3 specifications, and supplied reference PDFs were not modified.
