# Project 1 — Step 5 Summary

## Status

**Step 5 complete for the approved verification scope.** The fixed 4×4 RTL passed the directed, randomized, protocol, reset, and control regression against the unchanged Python golden model.

This is substantial simulation evidence, not exhaustive correctness, formal proof, synthesis, or hardware performance evidence. Only `R=4`, `C=4`, and `T_K=4` are tested.

Qwen/Qwen3.8-Flash-Next, OP1–OP3, the signed INT8 interface, the RTL architecture, the golden model, and every original vector remain unchanged. No RTL files required changes in Step 5.

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

## Tool choice and installation

- Existing simulator: **Verilator 5.054**.
- Selected framework: **cocotb 2.0.1**, compatible with the documented Verilator 5.036+ requirement.
- Environment-creation interpreter: `python3`, reporting **Python 3.12.16**.
- Local environment: `mini-npu/.venv`, not a global installation.
- `.venv/bin/cocotb-config --version`: **2.0.1**.
- Actual `.venv` disk usage: **10 MB**.
- Requested installation added only `cocotb==2.0.1` and `find_libpython==0.5.1`.
- `pip==26.3` came with the new virtual environment.
- No optional `pytest` package was installed; cocotb reported that it was absent and continued normally.
- No model weights, datasets, cloud resources, simulators, or physical-design tools were added.

Recreation:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-verification.txt
```

`.venv/`, `build/`, caches, and `.DS_Store` are excluded by `.gitignore` and from the review ZIP.

## Final command results

| Command | Final result |
|---|---|
| `make lint` | **PASS**; zero Verilator lint errors and zero lint warnings |
| `make rtl-smoke` | **PASS**; original 2 vectors and 10 exact outputs |
| `make test` | **PASS**; original 18 software tests, zero failures/errors |
| `make rtl-verify` | **PASS**; full Step 5 regression, zero failures |

The cocotb report contains one passing full-suite test and one intentionally skipped replay-only test. The counts below are internal matrix/protocol cases, not the number of cocotb-decorated tests.

Apple Clang continued to emit the known warning about Verilator's unsupported `-Wno-unnecessary-virtual-specifier` option during clean C++ builds. This is a compiler-option compatibility warning, not an RTL lint warning.

## Directed arithmetic evidence

**20 hardware-compatible directed RTL matrices passed.** They comprise:

- Four INT8-compatible original Step 2 vectors.
- The Step 4 K=5 vector.
- The new INT8-compatible full-accumulation vector.
- Fourteen additional directed matrices for dimensions, tiling, signs, extremes, decode-like shapes, and the selected K bound.

Coverage includes:

- M, N, and K below, equal to, and above the tile dimensions.
- Multiple M, N, and K tiles.
- Combined M/N/K edge padding and a no-padding multi-tile case.
- M=1, N=1, and M=N=1 decode-like shapes.
- Negative, zero, mixed-sign, -128, and 127 values.
- A `1×2560 by 2560×1` case producing the exact selected bound **41,943,040**.
- Full K accumulation using the new compatible example: `1+20+300+400=721`; stopping early would produce 321.

**Software-only original vector count: 1.** `full_k_accumulation.json` retains its exact mathematical answer **4321** and remains in the original 18-test software suite. It is not presented as an RTL pass.

Every accepted RTL output was compared exactly with `golden_model.matmul`. No expected answer was modified to make a test pass.

## Deterministic randomized evidence

- **200/200 randomized matrices passed**.
- Base seed: **20261201**.
- Case seeds: **20261201 through 20261400**.
- Every case has a separately recorded stall seed.
- Random dimensions were bounded to M=1–9, N=1–9, and K=1–17.
- Values included positive, negative, zero, and extreme INT8 choices.
- A-valid gaps, B-valid gaps, and output backpressure varied independently.
- Watchdogs were enabled for every matrix.

The complete seed/dimension inventory is in `results/step_05_random_seeds.json`.

Default reproduction:

```bash
make rtl-verify
```

Explicit equivalent configuration:

```bash
.venv/bin/python verification/run_rtl_verify.py \
  --random-seed 20261201 --random-cases 200
```

A saved arithmetic failure can be replayed with:

```bash
.venv/bin/python verification/run_rtl_verify.py \
  --replay-file results/step_05_failures/<case>.json
```

## Protocol, reset, and control evidence

- **7 input/output protocol cases** passed:
  - A completing before B and B completing before A.
  - Backpressure on every output position of a 12-output matrix.
  - Short and long output stalls.
  - Independent early and missing-final-last errors for A and B.
- **4 reset-phase cases** passed: LOAD, EXECUTE, DRAIN, and WRITEBACK.
  - No done pulse occurred after an aborted operation.
  - A known vector passed after each reset.
- **6 control/validation cases** passed:
  - Zero M, zero K, zero N, and K=131072.
  - Start while busy ignored without changing latched dimensions.
  - Out-of-range input rejected before simulation with a detailed error.

Automatic checks also covered sticky errors, ignored start in ERROR, host stability while stalled, output stability, exactly-once coordinates, no padded outputs, correct final last, and done only after the final handshake for exactly one cycle.

Across directed, randomized, protocol, recovery, and control matrix runs, **5,312 accepted outputs** matched exactly.

## Interface-validation incident and fixes

### 1. Original vector outside the INT8 interface

The first regression attempted the original `full_k_accumulation` vector and observed expected 4321 versus actual 225. Investigation found that B[3][0] is **1000**, outside signed INT8.

The received 8-bit value is −24, which explains the observed result:

```text
1×1 + 2×10 + 3×100 + 4×(−24) = 225
```

This was an **interface-validation issue**, not evidence of an RTL arithmetic bug. The value 225 is only the historical truncated-input observation; it is **not** a corrected expected answer. The original exact answer remains 4321.

With user approval:

- The signed INT8 interface and RTL were preserved.
- The original vector and golden model were preserved.
- That vector became an explicitly documented software-only RTL exception.
- Four compatible original vectors continued through RTL.
- `full_k_accumulation_int8.json` was added with expected answer 721.
- Every A and B element now receives range validation before simulation.
- Validation errors include vector name, matrix, row/column index, value, and allowed range.

The historical failing case is preserved at `results/step_05_failures/full_k_accumulation.json`.

### 2. Replay-only test selection

The initial harness incorrectly ran `failure_replay` during the ordinary suite. Test skip conditions now ensure that replay runs only when a replay file is supplied and is skipped during the full suite. The final cocotb log confirms this behavior.

### 3. Failed-test process status

cocotb's runner returned a process status of zero after the initial failed report. The wrapper now reads the XML report with `get_results` and returns nonzero for any failure or empty test run.

This path was tested by replaying the saved out-of-range case. The command returned **status 1**, and `results/step_05_range_rejection.txt` contains the required detailed error:

```text
full_k_accumulation_replay: matrix B element [3][0] has value 1000; allowed signed INT8 range is -128 through 127
```

The final full regression was rerun afterward and restored the passing XML and coverage records.

## Saved evidence

- `results/step_05_lint.txt`
- `results/step_05_smoke.txt`
- `results/step_05_software_tests.txt`
- `results/step_05_regression.txt`
- `results/step_05_results.xml`
- `results/step_05_coverage.json`
- `results/step_05_random_seeds.json`
- `results/step_05_directed_manifest.json`
- `results/step_05_range_rejection.txt`
- `results/step_05_failures/full_k_accumulation.json`

The coverage JSON records actual categories and counts, not a coverage percentage. Its final status is PASS and its unresolved failure list is empty. The historical incident record is retained separately for audit.

## Remaining untested behaviors and limits

- Only the fixed 4×4, T_K=4 configuration is verified by this regression.
- Random dimensions cover only the documented small ranges; large M/N and generic K near 131071 were not simulated.
- The selected K=2560 bound was tested, but full OP1–OP3 matrices were not generated or run.
- Resets and errors were directed, not randomly injected throughout the randomized regression.
- Internal error code 4 was not artificially injected.
- Combined reset/error/backpressure corner cases beyond the documented directed checks remain untested.
- No assertion or code-coverage percentage, exhaustive proof, or formal verification is claimed.
- No synthesis, timing closure, physical layout, power, area, performance, quantization, or model-accuracy evaluation occurred.
- The engine still accelerates selected calculations, not the complete model.

## Files created or modified

Created:

1. `.gitignore`
2. `requirements-verification.txt`
3. `docs/step_05_verification_plan.md`
4. `docs/step_05_summary.md`
5. `verification/run_rtl_verify.py`
6. `verification/rtl_cocotb_tests.py`
7. `verification/rtl_vectors/full_k_accumulation_int8.json`
8. Step 5 result, coverage, seed, manifest, validation, and historical failure records listed above.

Modified:

9. `Makefile`
10. `README.md`

No file under `rtl/`, no original golden-model file, no original Step 2 vector, no OP1–OP3 metadata, and no supplied reference PDF was modified.
