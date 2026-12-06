# Demonstration and reproduction

This guide reproduces the accepted software and RTL checks. Final packaging did **not** rerun the design comparisons or physical flow. Read the evidence labels in `docs/final_report.md` before interpreting any result.

## 1. Scope reminder

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

The original model is BF16. The signed INT8 hardware interface is a separate design choice; these tests do not quantize the model or evaluate model accuracy.

## 2. Lightweight software demonstration

Prerequisite: Python 3. The original golden-model and analytical-model tests use only the Python standard library.

From the repository root:

```bash
make test
make compare-test
make timing-test
```

Equivalent direct commands:

```bash
python3 -m unittest discover -s verification -p "test_*.py" -v
python3 -m unittest discover -s comparison -p "test_architecture_model.py" -v
python3 -m unittest discover -s timing -p "test_*.py" -v
```

Accepted historical results are 18/18 original software tests, 12/12 Step 6 comparison tests, and 12/12 Step 7 timing-model tests. Reproduction on another machine should be reported as a new run, not silently substituted for the saved evidence.

## 3. Regenerate analytical CSVs

These commands recalculate accepted analytical outputs; they do not run full workloads or RTL:

```bash
make compare
make compare-cycles
```

Equivalent direct commands:

```bash
python3 comparison/architecture_model.py
python3 -m unittest discover -s comparison -p "test_architecture_model.py" -v
python3 comparison/cycle_estimates.py
python3 -m unittest discover -s comparison -p "test_cycle_estimates.py" -v
```

`comparison/architecture_results.csv` and `comparison/dot_product_decode.csv` are Step 6 analytical results. `comparison/cycle_estimates.csv` contains Step 8 no-stall estimates. Alternative array sizes remain RTL-unvalidated, and no dot-product cycle model exists.

## 4. RTL lint and smoke test

External prerequisites: Verilator and a C++17 compiler. They are not installed by this repository.

```bash
make lint
make rtl-smoke
```

The accepted local setup used Verilator 5.054 and Apple Clang 17.0.0. The physical run separately used remote Verilator 5.044. A version difference must be recorded when reproducing results.

## 5. Full cocotb regression

Create an isolated environment only if you approve installing the pinned verification dependency:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-verification.txt
make rtl-verify
```

The direct dependency is `cocotb==2.0.1`. The verified local environment used Python 3.12.16; pip also installed `find_libpython==0.5.1`. Nothing is installed globally by these commands.

Run a different deterministic seed/count explicitly:

```bash
.venv/bin/python verification/run_rtl_verify.py \
  --random-seed 20261201 --random-cases 200
```

Replay a saved arithmetic failure record:

```bash
.venv/bin/python verification/run_rtl_verify.py \
  --replay-file results/step_05_failures/full_k_accumulation.json
```

That historical record is an intentional out-of-range rejection demonstration, not a corrected expected answer. The original exact answer remains 4321; the INT8-compatible full-accumulation vector expects 721.

## 6. Exact-cycle RTL verification

```bash
make timing-test
make timing-verify
```

Equivalent direct commands:

```bash
python3 -m unittest discover -s timing -p "test_*.py" -v
.venv/bin/python verification/run_timing_verify.py \
  --seed 20261202 --random-cases 20
```

Run one directed case:

```bash
.venv/bin/python verification/run_timing_verify.py \
  --case one_tile_full_4x4x4
```

Replay the saved positive smoke case:

```bash
.venv/bin/python verification/run_timing_verify.py \
  --replay-file results/step_07_replay_smoke.json
```

Accepted result: 32/32 cases matched exactly, including phase subtotals, arithmetic, protocol, and done behavior. These are simulated cycles for documented small 4×4 cases only, not real-chip time or throughput.

## 7. Preservation checks used before finalization

The following commands were part of earlier accepted checkpoints:

```bash
make test
make compare-test
make timing-test
make lint
```

Finalization adds documentation and packaging only. The final preservation audit compares protected source and accepted evidence byte-for-byte with `mini-npu-step-08.zip`; it does not infer preservation from test counts.

## 8. Physical-layout reproduction — separate approval required

This is **not** a lightweight demonstration. Do not run it as part of `make test`, and do not assume the archive contains tools or a PDK.

Recorded successful run:

```bash
librelane -j 1 --run-tag baseline_4x4_tk4_slang --condensed physical/config.json
```

Recorded environment:

- Ubuntu 22.04.5 LTS x86-64.
- LibreLane 3.0.17 AppImage; Ciel 2.4.0; Yosys 0.62; Verilator 5.044; KLayout 0.30.7.
- OpenROAD revision `dcf36133a369abc8f3c5e5738cd4d82e4903c0e0`.
- `sky130A`, `sky130_fd_sc_hd`, Open PDKs revision `8afc8346a57fe1ab7934ba5a6056ea8b43078e71`.
- LibreLane AppImage SHA-256 `c8ef5ae26b1fc53dd1dd30fe2f1a1da6ab0fdf471dd5a94c2b85d2b3db36833c`.

The observed installed PDK used about 2.2 GiB and the AppImage about 1.4 GiB, before working-run outputs and temporary space. A new reproduction requires a separate resource review and explicit approval for downloads or cloud resources.

`physical/config.json` uses paths relative to that configuration file, so it has no user-specific home-directory dependency. It deliberately sets `USE_SLANG=true`, fixes `R=4`, `C=4`, `T_K=4`, and applies a relaxed **100 ns** clock constraint. The result is not timing closure or production signoff; 5,073 slew, 14 capacitance, and 30 fanout violations remain.

`-j 1` serializes flow steps only. Detailed routing and KLayout DRC used four internal threads in the observed run.

## 9. Final PDF regeneration — optional

The PDF is already supplied. Regenerating documentation is optional and requires ReportLab plus a Unicode font; neither is needed for the golden model or RTL. The local finalization environment used ReportLab 4.4.10:

```bash
python3 scripts/build_final_report.py
```

The script reads `docs/final_report.md` and writes `docs/final_report.pdf`. It does not run simulations, synthesis, layout, network access, or package installation.

## 10. Cloud cleanup reconciliation

No cloud resource is needed to inspect the supplied results. When DigitalOcean posts the December 2026 invoice, compare the Droplet line item with the recorded lifetime and $0.071/hour plan price. Check for post-deletion or add-on charges and distinguish taxes, credits, currency conversion, and provider rounding from the resource subtotal.

The server and uploaded public key are already deleted. See `docs/cloud_cleanup.md`.
