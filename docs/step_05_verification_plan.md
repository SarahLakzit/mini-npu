# Project 1 — Step 5 Verification Plan

## Objective

Verify the fixed Step 4 RTL against the unchanged exact Python-integer golden model. Preserve Qwen/Qwen3.8-Flash-Next, OP1–OP3, the original golden model and vectors, and the Step 3 external contract.

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

## Tool choice and isolated dependency

- Simulator: existing **Verilator 5.054**.
- Test framework: **cocotb 2.0.1**, because its official documentation supports Verilator 5.036+ and the installed package provides a Python 3.12 macOS ARM64 wheel.
- Interpreter: Python **3.12.16**.
- Local environment: `.venv`; never a global cocotb installation.
- Pinned direct dependency: `cocotb==2.0.1` in `requirements-verification.txt`.
- Dependency installed automatically by pip: `find_libpython==0.5.1`.
- Existing Step 4 C++/Python smoke harness remains available and unchanged in purpose.

Reproduction setup:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-verification.txt
```

The `.venv` directory is excluded from version control and project archives.

## Verification architecture

`verification/run_rtl_verify.py` uses cocotb's Python runner to build `mini_npu_top` with Verilator and run `verification/rtl_cocotb_tests.py`.

The cocotb harness drives the documented external interface. It does not depend on internal RTL state. It:

- Sends full padded 4×4 A and B tiles with independent valid/ready streams.
- Holds host valid/data/last stable whenever a offered beat is stalled.
- Reconstructs outputs using the supplied coordinates.
- Checks exact signed INT32 values against `golden_model.matmul`.
- Checks duplicate, missing, padded, and out-of-order coordinate acceptance by coordinate rather than assuming flat row-major output.
- Checks output stability during stalls, final-last behavior, and done timing.
- Uses watchdogs so a deadlock produces a failure record instead of hanging indefinitely.

## Directed arithmetic plan

Twenty directed matrices are planned:

1. Four INT8-compatible original Step 2 JSON vectors run through RTL.
2. `full_k_accumulation.json` remains software-only because its B value 1000 is outside signed INT8; its unchanged exact answer is 4321.
3. The Step 4 K=5 vector runs through RTL.
4. A new INT8-compatible full-accumulation vector runs through RTL with expected answer 721.
5. M, N, and K all smaller than four.
6. M, N, and K all equal to four.
7. M, N, and K all larger than four.
8. Multiple M output tiles.
9. Multiple N output tiles.
10. Multiple K tiles.
11. Combined M/N/K edge padding.
12. M=1 decode-like shape.
13. N=1 decode-like shape.
14. M=1 and N=1 together.
15. Exact -128 and 127 INT8 extremes.
16. Negative products and mixed signs.
17. A `1×2560 by 2560×1` accumulation case whose expected output is `2560×16384=41,943,040`.
18. Additional rectangular no-padding coverage with multiple M and N tiles.

The list groups related inventory items; the executed total is twenty individual RTL matrices. One original exact-integer vector remains software-only. Full OP1–OP3 matrices are not generated.

## Deterministic randomized plan

- Default random-case count: **200**.
- Base seed: **20261201**.
- Case seeds: `base_seed + case_index`, therefore **20261201–20261400** for the default run.
- Separate deterministic stall seeds derived from each case seed.
- Dimensions vary within small bounded shapes to keep simulation lightweight.
- Values include positive, negative, zero, -128, and 127.
- A/B valid gaps and output ready stalls vary independently.
- Every accepted output is compared exactly with the golden model.
- `results/step_05_random_seeds.json` records every case and stall seed.

A failing matrix saves its complete A/B inputs, dimensions, seeds, expected outputs, accepted partial outputs, and error text under `results/step_05_failures/`. A saved arithmetic failure can be replayed with:

```bash
.venv/bin/python verification/run_rtl_verify.py \
  --replay-file results/step_05_failures/<case>.json
```

## Input and output protocol plan

Directed checks cover:

- A completing before B and B completing before A.
- Independent A/B stalls and host stability while stalled.
- Early and missing final last markers independently on A and B.
- Error codes 2 and 3, sticky errors, and ignored start while in ERROR.
- Backpressure at every output position of a multi-element matrix.
- Short and long output stalls.
- Stable valid/data/coordinates/last during stalls.
- Exactly-once coordinates, no padded coordinates, correct final last, and one-cycle done after the final handshake.

These are automatic harness checks equivalent to protocol assertions for the exercised behavior.

## Reset and control plan

- Synchronous reset during LOAD, EXECUTE, DRAIN, and WRITEBACK.
- No done from an aborted operation.
- Restart and exact arithmetic after each reset-phase test.
- Zero M, zero K, zero N, and K=131072; all must produce error code 1.
- Start while busy is ignored and cannot change latched dimensions.
- Start while ERROR is ignored; recovery requires reset.

## Coverage and result records

The run saves factual, non-percentage coverage in `results/step_05_coverage.json`, including:

- Executed directed categories and matrix names.
- Random-case count and seed range.
- Single/multiple M, N, and K tile observations.
- M, N, K, and combined padding observations.
- Input/output stall types and reset phases.
- Error types and protocol checks.
- Actual output and failure counts.

The concise console regression is saved as `results/step_05_regression.txt`. No coverage percentage, exhaustive correctness, or formal proof is claimed.

## Commands kept separate

```bash
make test        # original software-only tests
make lint        # RTL static checks
make rtl-smoke   # original two Step 4 smoke vectors
make rtl-verify  # Step 5 comprehensive directed/randomized regression
```

## Bug handling and limits

A mismatch is classified as RTL, harness, or vector-generation behavior based on evidence. The actual cause is fixed; golden answers are never edited to hide an RTL defect. Every fix requires rerunning lint, smoke, software tests, and the full regression.

If the Step 3 contract itself is wrong, work must stop and request approval for a contract change. No synthesis, physical design, performance, power, area, quantization, model-accuracy, or complete-model claim belongs to this step.
