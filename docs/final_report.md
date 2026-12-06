# Mini-NPU
## Project 1 Final Report

**A learning-scale, selected-calculation matrix accelerator: from workload shapes to verified RTL and an experimental physical layout**

**Project status:** Complete  
**Report date:** 2026-12-04  
**Fixed reference model:** `Qwen/Qwen3.8-Flash-Next`  
**Implemented baseline:** `R=4`, `C=4`, `T_K=4`

> **Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

## Executive summary

Mini-NPU is an educational hardware project that follows three representative language-model matrix calculations from mathematical definition to a small, verified hardware baseline and an experimental open-source physical-layout flow.

The project produced:

- An exact-integer Python golden model (a software answer key) with human-auditable vectors and automatic tests.
- A signed INT8-input, exact signed INT32-accumulation, output-stationary systolic array in SystemVerilog.
- Directed and deterministic randomized RTL verification, including arithmetic, protocol, reset, range-checking, backpressure, and exact-cycle checks.
- Analytical comparisons of 4×4, 8×8, 16×16, and deeper-K-tile configurations, without claiming that unimplemented alternatives were validated.
- A small-case cycle model that matched the tested 4×4 RTL exactly in 32/32 cases.
- Analytical full-shape cycle estimates for OP1–OP3, clearly separated from observed small-case simulations.
- A completed LibreLane physical-design run for the unchanged 4×4 baseline using SKY130, with selected layout and reports preserved locally.
- Permanent deletion of the cloud server and uploaded SSH public key after evidence retrieval and checksum verification.

The physical flow completed and reported zero errors in several geometry and connectivity checks. It did **not** establish timing closure: 5,073 maximum-slew violations, 14 maximum-capacitance violations, and 30 maximum-fanout violations remain in the reported metrics. The deliberately relaxed 100 ns clock constraint is a learning assumption, not a target frequency or a measured silicon result.

No manufactured chip was produced or measured. No complete-model inference, model-weight download, quantization, accuracy evaluation, or real-chip performance measurement was performed.

## 1. Scope and evidence discipline

### 1.1 What was built

The implemented design is a small matrix-multiplication accelerator. It accepts rectangular matrices through an external tile protocol, computes selected products with signed 8-bit inputs, accumulates exactly in signed 32-bit integers, and emits real outputs with coordinates and backpressure support.

The design is not a complete neural-network processor. It does not implement the Qwen architecture, a runtime, a tokenizer, a memory hierarchy for full model weights, or the complete OP1–OP3 workloads in one simulation.

### 1.2 Evidence categories

| Category | What exists in this project | What it does not establish |
|---|---|---|
| RTL simulation | Arithmetic, protocol, reset, lint, and small-case cycle observations from Verilator/cocotb | Real-chip seconds, frequency, power, area, or manufactured-chip behavior |
| Analytical estimates | Tile counts, real/padded MACs, structural ratios, storage formulas, protocol data movement, and full-shape cycle estimates | RTL validation of alternative configurations or observed full-workload execution |
| Physical-tool reports | LibreLane/OpenROAD/Magic/KLayout/Netgen metrics for one 4×4 SKY130 run | Production signoff, timing closure, fabrication quality, or silicon measurements |
| Real hardware measurements | **None** | No claim of this type is made |

Throughout this report, “observed” means observed in the named software or physical tool. It never means measured on fabricated silicon.

## 2. Fixed reference model and representative calculations

### 2.1 Reference-model boundary

The fixed reference model is [`Qwen/Qwen3.8-Flash-Next`](https://huggingface.co/Qwen/Qwen3.8-Flash-Next). Its documented native number format is **BF16**. Mini-NPU’s signed INT8 input interface is a separate hardware design choice; the original model is not claimed to be INT8, and INT8 accuracy preservation is not claimed.

The workload study covers language-model inference only. Training and the vision encoder are excluded. No model weights or large datasets were downloaded, and no paid model API was used.

Architectural facts and configuration fields are recorded with official sources in:

- [`workload/model_selection.md`](../workload/model_selection.md)
- [`workload/operator_shapes.csv`](../workload/operator_shapes.csv)
- [`workload/qwen3_8_flash_next_config.json`](../workload/qwen3_8_flash_next_config.json)

### 2.2 Matrix-dimension notation

For `A[M,K] × B[K,N] = C[M,N]`:

- `M` is the number of output rows.
- `K` is the shared reduction dimension.
- `N` is the number of output columns.
- One multiply-accumulate (MAC) is one product added into an accumulator.
- Real MACs equal `M × K × N`; padded MACs also include unused array positions added by tiling.

### 2.3 Selected operations

| ID | Phase and operation | M | K | N | Real MACs | Explicit workload assumption |
|---|---|---:|---:|---:|---:|---|
| OP1 | Prefill shared-expert up projection | 128 | 2560 | 640 | 209,715,200 | Batch 1; example 128-token text prompt |
| OP2 | Decode QSA query–key scores for one query head | 1 | 256 | 2048 | 524,288 | 512 complete four-token blocks; no incomplete tail |
| OP3 | Decode down projection for one selected routed expert | 1 | 640 | 2560 | 1,638,400 | One token; one of 10 selected routed experts |

OP1 uses `hidden_size=2560` and `shared_expert_intermediate_size=640`. OP2 uses `head_dim=256`, `indexer_budget=2048`, and `indexer_compress_ratio=4`. OP3 uses `moe_intermediate_size=640`, `hidden_size=2560`, and `num_experts_per_tok=10`.

These are representative logical matrix shapes, not complete kernels. Softmax, routing, other experts and projections, data layout, and input-dependent selection are not implemented. Full OP1–OP3 input matrices, weights, and outputs were not allocated or generated.

Official sources:

- Model card: https://huggingface.co/Qwen/Qwen3.8-Flash-Next
- Configuration: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json
- Qwen technical report: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf

## 3. Accepted hardware architecture

### 3.1 Processing array

The verified baseline is an **output-stationary systolic array**: each processing element (PE) keeps its own accumulator while input values move through the array.

Implemented parameters and formats:

- `R=4` rows, `C=4` columns, and `T_K=4` reduction values per K tile.
- Signed INT8 A and B inputs.
- Exact signed INT32 accumulators, without saturation, overflow simulation, rounding, or quantization in the golden model.
- A values move across rows; B values move down columns, with feeder skew and valid bits.
- Accumulators persist across K tiles for one M×N output tile.
- Padded outputs are suppressed; only real result elements are emitted.

### 3.2 Buffers and external protocol

The design contains single A, B, and output-tile buffers. Complete matrices remain outside the accelerator. The selected debug data-storage subtotal is **160 bytes**, excluding control and pipeline state.

A and B use independent valid/ready streams and can load concurrently **within** a LOAD phase. LOAD, EXECUTE, DRAIN, and WRITEBACK do not overlap. In particular, the RTL does not load the next K tile while the current K tile executes.

Output coordinates are tagged, output valid/ready backpressure is supported, errors are sticky, and reset is synchronous. Tile order is M, then N, then K.

### 3.3 Decode limitation

OP2 and OP3 have `M=1`. On the 4×4 array, only one of four rows contains real work, giving **25% structural row occupancy** for this dimension mapping. This is a structural observation, not measured utilization or a throughput result.

## 4. Exact software golden model

The golden model in `golden_model/matmul.py` uses only Python integers and rectangular two-dimensional lists. It validates empty, ragged, and dimension-incompatible inputs and computes every output as the sum of all K products.

Small JSON vectors under `golden_model/vectors/` cover ordinary rectangular multiplication, zero and negative values, `K=1`, non-square shapes, and full accumulation. The original software suite passed **18/18 tests**.

The full OP1–OP3 dimensions are represented through metadata and shape checks. Full-size matrices and outputs were deliberately not materialized, saving memory without changing the mathematical definitions.

### 4.1 INT8 interface-validation incident

The original `full_k_accumulation.json` contains a B value of 1000, outside the signed INT8 range −128 through 127. Its exact mathematical answer remains **4321**, and it remains a software-only golden-model vector. A historical truncated RTL result of 225 is not a corrected expected answer.

A separate hardware-compatible vector, `full_k_accumulation_int8.json`, checks full accumulation with expected answer **721**. Every RTL input now receives descriptive range validation before simulation. This incident is retained as an example of verification catching an interface mistake rather than changing mathematics to fit hardware.

## 5. RTL implementation and verification

### 5.1 Implementation

The accepted RTL consists of:

- `rtl/mac_pe.sv` — one processing element.
- `rtl/systolic_array.sv` — the 4×4 array and feeder movement.
- `rtl/mini_npu_top.sv` — tile buffers, controller, streams, output handling, and status.

Step 4 smoke simulation found a row-major B-buffer indexing error. The RTL indexing was corrected; no expected answer was changed.

### 5.2 Accepted verification results

| Evidence | Actual result |
|---|---|
| Original software tests | **18/18 passed** |
| Local Verilator lint | **Zero errors and warnings** |
| Step 4 smoke | **2 vectors; 10 exact outputs** |
| Step 5 directed RTL arithmetic | **20/20 matrices passed** |
| Step 5 deterministic randomized RTL | **200/200 matrices passed** |
| Step 5 protocol cases | **7 passed** |
| Step 5 reset phases | **4 passed: LOAD, EXECUTE, DRAIN, WRITEBACK** |
| Step 5 control/range cases | **6 passed** |
| Step 5 exact outputs | **5,312 matched** |
| Step 6 comparison tests | **12/12 passed** |
| Step 7 timing-model tests | **12/12 passed** |
| Step 7 RTL timing cases | **32/32 passed: 12 directed + 20 randomized** |
| Step 7 exact arithmetic outputs | **406 matched** |
| Step 7 done behavior | **32/32 immediate after final handshake; one-cycle pulse** |
| Step 7 replay smoke | **43 predicted = 43 observed cycles** |
| Step 8 cycle-estimate tests | **12/12 passed** |

Step 5 random seeds are 20261201–20261400, with separately recorded stall seeds. Dimensions are bounded to small documented ranges. Step 7 uses case seeds 20261202–20261221 and records complete matrices, valid gaps, output stalls, and predictions.

Verification also fixed two harness issues: replay-only tests no longer run in the ordinary suite, and cocotb XML failures force a nonzero command status. These are test-infrastructure corrections, not changes to arithmetic answers.

The regressions are directed and deterministic-random tests, not exhaustive verification or formal proof. Internal error code 4 and every possible combined reset/error/stall corner were not tested.

## 6. Architecture comparison

Step 6 evaluated four configurations using the exact OP1–OP3 dimensions:

1. 4×4, `T_K=4` — accepted baseline.
2. 8×8, `T_K=4` — larger array only.
3. 16×16, `T_K=4` — larger array only.
4. 4×4, `T_K=8` — deeper K tile only.

The comparison computes M/N/K tile counts, K-tile passes, real and padded MACs, structural active-PE ratios, listed local storage, and protocol-specific data movement with explicit reuse assumptions. Structural ratios are not measured utilization.

Listed data-storage subtotals are 160 bytes for the 4×4 baseline, 576 bytes for 8×8, 2,176 bytes for 16×16, and 192 bytes for 4×4 with `T_K=8`. These formula outputs are not physical area measurements.

The analytical direction is different by workload:

- **OP1 prefill:** 8×8 is a reasonable middle candidate for future study because it reduces tile-pass counts without the storage increase of 16×16. It is not an implemented or physically evaluated choice.
- **OP2–OP3 decode:** larger systolic arrays worsen the M=1 row-padding limitation and do not reduce the modeled protocol traffic. A 16-lane retained-A dot-product engine is an analytical direction only; no RTL or cycle model exists for it.

There is no universal winner and no new alternative-configuration RTL.

## 7. Timing evidence

### 7.1 Small-case RTL-validated model

For the tested 4×4, `T_K=4` baseline, the no-stall timing model is:

```text
M_tiles = ceil(M/4)
N_tiles = ceil(N/4)
K_tiles = ceil(K/4)
P = M_tiles × N_tiles × K_tiles
Q = M_tiles × N_tiles

predicted = 26×P + Q + M×N
            + sum over passes of max(A stalls, B stalls)
            + sum over output tiles of backpressure cycles
```

The 26 cycles per K-tile pass comprise LOAD 16, EXECUTE 7, and DRAIN 3. Each output tile adds one output-buffer copy cycle; each real output adds one handshake cycle when no backpressure is present.

The measured interval starts after the accepted IDLE-to-LOAD start edge and ends at the rising edge accepting the final real output handshake. `done` is visible immediately after that same edge and lasts exactly one cycle. DONE is not a later timing endpoint.

All **32/32** tested cases matched predicted and observed totals and phase subtotals exactly. Arithmetic and protocol correctness passed independently of timing. These are validated **simulated cycles for the tested small cases only**.

### 7.2 Full-shape analytical estimates

Step 8 generalized the additive formula for unequal A/B tile sizes:

```text
LOAD = max(R×T_K, T_K×C)
EXECUTE = T_K + max(R,C) - 1
DRAIN = min(R,C) - 1
estimated_cycles = P×(LOAD + EXECUTE + DRAIN) + Q + M×N
```

The following are no-stall analytical estimates, not observed full-workload simulations:

| Configuration | Evidence category | OP1 cycles | OP2 cycles | OP3 cycles |
|---|---|---:|---:|---:|
| 4×4, `T_K=4` | Full-shape extrapolation; small-case RTL validation only | 85,283,840 | 854,528 | 2,665,600 |
| 8×8, `T_K=4` | Analytical; RTL-unvalidated | 41,043,200 | 821,504 | 2,562,880 |
| 16×16, `T_K=4` | Analytical; RTL-unvalidated | 20,152,640 | 804,992 | 2,511,520 |
| 4×4, `T_K=8` | Analytical; RTL-unvalidated | 75,453,440 | 756,224 | 2,358,400 |

No input stalls or output backpressure are included in these full-shape estimates. They are not real-chip latency, throughput, frequency, power, area, or speedup measurements. No dot-product cycle estimate was generated.

## 8. Physical-layout execution

### 8.1 Remote execution and pinned environment

The accepted RTL was uploaded to a temporary Ubuntu 22.04.5 LTS x86-64 cloud server with 4 vCPUs, 7.8 GiB RAM, and a 160 GiB SSD plan. The uploaded RTL SHA-256 hashes matched the accepted local files before execution.

Pinned or recorded tool versions:

| Component | Version or revision |
|---|---|
| LibreLane | 3.0.17 |
| Ciel | 2.4.0 |
| Yosys | 0.62 |
| Remote Verilator | 5.044 |
| OpenROAD | `dcf36133a369abc8f3c5e5738cd4d82e4903c0e0` |
| KLayout | 0.30.7 |
| PDK | `sky130A` |
| Standard-cell library | `sky130_fd_sc_hd` |
| Open PDKs | `8afc8346a57fe1ab7934ba5a6056ea8b43078e71` |

LibreLane AppImage SHA-256:

```text
c8ef5ae26b1fc53dd1dd30fe2f1a1da6ab0fdf471dd5a94c2b85d2b3db36833c
```

The successful command was:

```bash
librelane -j 1 --run-tag baseline_4x4_tk4_slang --condensed physical/config.json
```

Observed wall time was **43:48.81**, maximum resident set size was **1,756,944 KiB**, whole-run average CPU utilization was **225%**, and the exit status was **0**.

`-j 1` serialized LibreLane flow steps. It did not force all subprocesses to use one thread: detailed routing and KLayout DRC each reported four threads. The run is therefore **flow-step-serial with multithreaded internal tools**, not strictly single-threaded.

### 8.2 Frontend failure and configuration-only correction

The initial run tag, `baseline_4x4_tk4`, failed during Yosys JSON-header generation. The default Yosys frontend rejected the accepted unpacked-array port syntax at `systolic_array.sv:13`, although Verilator had accepted the same RTL.

After confirming the bundled Slang plugin was available, only the physical configuration was changed: `USE_SLANG=true` and explicit `R=4`, `C=4`, `T_K=4` synthesis parameters. The successful run used a separate tag, `baseline_4x4_tk4_slang`, preserving the failed attempt. No RTL or expected answer was rewritten.

### 8.3 Physical-only assumptions

- A deliberately relaxed **100 ns** clock constraint was used so the learning flow had a complete timing constraint. It is not the 10 ns simulation clock, a target frequency, a measured maximum frequency, or timing closure.
- Floorplan dimensions, utilization, and pin placement were left to LibreLane defaults.
- Generic generated PnR/signoff SDC fallbacks were used because separate custom SDC files were not supplied.
- No workload-derived switching-activity file or `VSRC_LOC_FILES` was supplied. Power and IR-drop reports are assumption-dependent estimates, not measured chip results.
- SKY130/Open PDKs is used as an **experimental open-PDK learning flow**, not foundry or production signoff.

## 9. Physical results and unresolved limitations

### 9.1 Selected reports

| Check or metric | Observed tool result | Interpretation boundary |
|---|---:|---|
| LibreLane flow | Exit 0; completed | Warnings and violations below remain |
| Verilator lint | 0 errors; 0 warnings | Static lint |
| Unmapped instances | 0 | Synthesis mapping check |
| Inferred latches | 0 | Synthesis report observation |
| Detailed-route DRC | 0 | Router report |
| Disconnected pins | 0 | Tool connectivity check |
| Antenna violating nets/pins | 0 / 0 | Tool antenna check |
| Magic DRC | **0** | This Magic deck and run |
| KLayout DRC | **0** | This KLayout deck and run |
| Magic/KLayout XOR differences | **0** | Exported-view comparison |
| Netgen LVS | **“Circuits match uniquely.”** | Layout/netlist connectivity, not functional proof |
| Setup violations | 0; worst setup slack 58.351416 ns | Only under the relaxed 100 ns constraint and modeled corners |
| Hold violations | 0; worst hold slack 0.091598 ns | Same assumptions |
| Maximum-slew violations | **5,073** worst-corner metric | **Unresolved** |
| Maximum-capacitance violations | **14** worst-corner metric | **Unresolved** |
| Maximum-fanout violations | **30** per listed corner metric | **Unresolved** |
| Die area | 371,571 µm² ≈ 0.371571 mm² | Tool-reported layout area |
| Core area | 351,590 µm² ≈ 0.351590 mm² | Tool-reported core area |
| Instance utilization | 0.62301 | Resolved-layout metric, not OP1–OP3 PE utilization |

The zero setup/hold violation counts must not be quoted without the relaxed constraint and unresolved slew, capacitance, and fanout results. **Timing closure is not claimed.**

### 9.2 Layout rendering

![LibreLane rendering of the placed and routed Mini-NPU 4×4 baseline. This is a software-generated layout view, not a photograph of a manufactured chip.](../evidence/physical/mini_npu_top.png)

The dense magenta regions include fill-cell coverage. The image is evidence that the flow produced a placed/routed layout view; it is not evidence of manufacturability, production readiness, or silicon operation.

### 9.3 Retrieved-evidence integrity

The local full evidence bundle contains 898 evidence files including its manifest. All **897/897 manifest entries** reported OK during local SHA-256 verification, with zero mismatches. Large design databases and raw intermediates are intentionally excluded from the lightweight GitHub-ready archive; selected reports and the rendering are retained under `evidence/physical/`.

## 10. Demonstration and reproduction

The smallest software demonstration is:

```bash
make test
```

The original golden-model tests require only Python 3’s standard library. RTL commands require separately installed Verilator and a C++ compiler; cocotb 2.0.1 is pinned for the project-local verification environment.

Common commands:

```bash
make lint
make rtl-smoke
make rtl-verify
make timing-test
make timing-verify
make compare-test
make compare
make compare-cycles
```

The commands above are reproduction instructions, not commands rerun during final packaging. Full commands, prerequisites, direct Python equivalents, seed/replay instructions, and physical-flow cautions are in [`docs/reproduction.md`](reproduction.md).

The physical flow is not a lightweight demo. Reproducing it requires a separately approved large tool/PDK download and working space. The supplied physical configuration uses relative RTL paths and the relaxed 100 ns learning constraint.

## 11. Cloud cleanup and billing status

After the local layout image, reports, metrics, and checksum verification were confirmed, the authorized DigitalOcean Droplet `mini-npu-physical-01`, ID `626440063`, was permanently deleted. The console displayed “Droplet deleted successfully,” and the audit displayed `droplet.destroy` for that ID.

The uploaded Mini-NPU SSH public key was also deleted. No dedicated firewall was present. Post-deletion inventories showed no project resources, active Droplets, snapshots, custom images, volumes, backups, reserved IPs, firewalls, or personal access tokens. Projected monthly spend displayed $0.00.

No local private key, local file, payment setting, or unrelated cloud resource was deleted or changed. The public-safe record is [`docs/cloud_cleanup.md`](cloud_cleanup.md).

**Unresolved billing item:** DigitalOcean stated that billing information updates daily, and Billing History showed no billing history at cleanup time. Final invoice reconciliation is pending provider posting. The server was not retained while waiting.

## 12. Repository and evidence organization

The proposed GitHub project name is `SarahLakzit/mini-npu`. No repository was created or published, and no commit history was invented.

The clean archive contains source code, tests, documentation, selected lightweight results, the final reports, and selected physical evidence. It excludes credentials, personal email addresses, SSH keys, payment details, `.venv`, caches, tools, PDKs, full raw retrieval, large design databases, GDS/DEF/netlists, and unnecessary intermediates.

See:

- [`docs/project_structure.md`](project_structure.md) — directory and evidence map.
- [`evidence/README.md`](../evidence/README.md) — selected physical-evidence provenance.
- [`docs/final_summary_zh.md`](final_summary_zh.md) — concise Chinese summary.
- [`docs/final_file_manifest.md`](final_file_manifest.md) — finalization changes and archive details.

## 13. Documentation corrections and unresolved review items

The following items are disclosed rather than silently erased:

1. `docs/step_09_resource_scope.md` contains a known one-character AppImage-digest transcription error (`a14` instead of `a94`). The execution summary and this report record the official and measured digest. The accepted planning document remains historical.
2. `docs/step_04_summary.md` retains forward-looking wording about running all five original vectors through RTL. It is superseded by the corrected Step 5 inventory: the 1000-valued vector is software-only, and four compatible original vectors run through RTL.
3. An earlier Step 8 cover message incorrectly implied next-K-tile load/compute overlap. The accepted plan, unchanged RTL, and implemented additive model are correct; the cover sentence was wrong.
4. Final DigitalOcean invoice reconciliation is pending provider posting.

The unresolved physical slew/capacitance/fanout violations are design limitations, not documentation defects.

## 14. Conclusion

Project 1 demonstrates a complete educational chain from fixed model-derived operator shapes to exact software arithmetic, verified RTL, analytical architecture and cycle models, and an experimental physical-layout run. Its strongest evidence is the exact small-case arithmetic/protocol/timing verification and the preserved physical-tool reports.

The result is deliberately limited. It accelerates selected calculations only; it does not run the complete model. Alternative architectures remain analytical. Physical checks completed, but unresolved electrical violations prevent timing-closure or production-readiness claims. No manufactured-chip measurements exist.

The preserved source, tests, reports, and reproduction instructions provide an auditable baseline for independent review without requiring another cloud run.

## Appendix A. Primary project artifacts

| Artifact | Purpose |
|---|---|
| `workload/model_selection.md` | Fixed model, architecture explanation, assumptions, and official sources |
| `workload/operator_shapes.csv` | Exact OP1–OP3 M/K/N definitions and MAC metadata |
| `golden_model/` | Exact Python answer key and small vectors |
| `rtl/` | Accepted 4×4 SystemVerilog baseline |
| `verification/` | Software, smoke, cocotb, timing, and replay checks |
| `comparison/` | Step 6 architecture and Step 8 analytical cycle models |
| `timing/` | Step 7 small-case cycle model and tests |
| `physical/` | Relative-path LibreLane configuration and run assumptions |
| `results/` | Selected test logs, seeds, reports, and audits |
| `evidence/physical/` | Selected layout rendering and final physical reports |
| `docs/` | Step summaries, final reports, reproduction, and cleanup record |

## Appendix B. Official and tool references

- Qwen model card: https://huggingface.co/Qwen/Qwen3.8-Flash-Next
- Qwen official configuration: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json
- Qwen technical report: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf
- LibreLane documentation: https://librelane.readthedocs.io/
- OpenROAD documentation: https://openroad.readthedocs.io/
- SKY130/open_pdks project: https://github.com/RTimothyEdwards/open_pdks

Tool versions and exact run provenance are listed in Section 8 and `evidence/physical/run_provenance.md`. External documentation links are references, not claims that later versions reproduce this exact run.
