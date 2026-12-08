# Mini-NPU

## 🎬 Demo Video

▶ **Watch the 1-minute video intro (Chinese narration):** [YouTube — I built a real AI chip at home | Mini-NPU open-source project](https://youtu.be/kpxOvJ9uibw)


A learning-scale, selected-calculation matrix accelerator: exact Python arithmetic → verified 4×4 SystemVerilog RTL → analytical architecture/timing models → an experimental SKY130 physical layout.

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

## Final status

Project 1 is complete. The accepted baseline is an output-stationary systolic array with `R=4`, `C=4`, and `T_K=4`, signed INT8 inputs, and exact signed INT32 accumulation. The LibreLane flow completed for this unchanged baseline, and selected physical reports and a layout rendering are included.

This is an educational result, not a production chip. Timing closure, manufactured-chip performance, model accuracy, and complete-model acceleration are **not** claimed.

- [English final report](docs/final_report.md) · [PDF](docs/final_report.pdf)
- [中文总结](docs/final_summary_zh.md)
- [Demonstration and reproduction](docs/reproduction.md)
- [Project structure](docs/project_structure.md)
- [Cloud deletion record](docs/cloud_cleanup.md)
- [Selected evidence guide](evidence/README.md)

## Quick demonstration

The original software answer key needs only Python 3’s standard library:

```bash
make test
```

Other lightweight analytical checks:

```bash
make compare-test
make timing-test
```

RTL lint and smoke simulation require separately installed Verilator and a C++ compiler:

```bash
make lint
make rtl-smoke
```

For the cocotb regression, use an isolated environment and the pinned dependency:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-verification.txt
make rtl-verify
make timing-verify
```

Nothing is installed globally by these commands. See [reproduction instructions](docs/reproduction.md) for direct Python equivalents, seeds, replay, and physical-flow cautions.

## Fixed workload

The reference model is [`Qwen/Qwen3.8-Flash-Next`](https://huggingface.co/Qwen/Qwen3.8-Flash-Next). Its documented native format is **BF16**. Mini-NPU’s INT8 interface is a separate hardware choice; no quantization or accuracy-preservation claim is made.

| ID | Representative operation | M | K | N | Real MACs |
|---|---|---:|---:|---:|---:|
| OP1 | Prefill shared-expert up projection | 128 | 2560 | 640 | 209,715,200 |
| OP2 | Decode QSA query–key scores, one query head | 1 | 256 | 2048 | 524,288 |
| OP3 | Decode down projection, one selected routed expert | 1 | 640 | 2560 | 1,638,400 |

The exact derivations, batch/sequence assumptions, unknowns, and official source URLs are in [`workload/operator_shapes.csv`](workload/operator_shapes.csv). Full OP1–OP3 matrices, weights, and outputs were not generated.

## Architecture

- Fixed, tested 4×4 output-stationary systolic array; other array sizes are analytical only.
- Signed INT8 A/B inputs and exact signed INT32 accumulators.
- Single A/B/output-tile buffers; selected data-storage subtotal 160 bytes, excluding control/pipeline state.
- Independent valid/ready input streams, tagged outputs, backpressure, padding suppression, sticky errors, and synchronous reset.
- A and B load concurrently within LOAD; LOAD, EXECUTE, DRAIN, and WRITEBACK do not overlap.
- OP2/OP3 `M=1` uses one of four rows: 25% structural row occupancy, not measured utilization.

## Accepted verification evidence

| Evidence | Actual result |
|---|---|
| Original software tests | **18/18 passed** |
| Local Verilator lint | **Zero errors/warnings** |
| Step 4 smoke | **2 vectors; 10 exact outputs** |
| Step 5 directed / randomized matrices | **20/20 and 200/200 passed** |
| Step 5 protocol / reset / control-range cases | **7 / 4 / 6 passed** |
| Step 5 exact outputs | **5,312 matched** |
| Step 6 comparison tests | **12/12 passed** |
| Step 7 timing-model tests | **12/12 passed** |
| Step 7 RTL timing cases | **32/32 exact matches; 12 directed + 20 random** |
| Step 7 arithmetic outputs | **406 matched** |
| Step 7 done behavior | **32/32 immediate after final output handshake; one cycle** |
| Step 7 replay smoke | **43 predicted = 43 observed cycles** |
| Step 8 cycle-estimate tests | **12/12 passed** |

The original `full_k_accumulation.json` remains software-only because B=1000 is outside signed INT8. Its exact answer remains **4321**; `full_k_accumulation_int8.json` tests hardware-compatible full accumulation with expected answer **721**.

Verification is directed and deterministic-random, not exhaustive proof. Full workload matrices were not simulated. Alternative configurations and the analytical dot-product engine have no new RTL.

## Timing evidence categories

1. **RTL-validated small cases:** Step 7 matched exact simulated cycles for the tested 4×4 baseline only.
2. **Full-shape analytical extrapolation:** OP1–OP3 baseline totals use the formula without full-workload RTL simulation.
3. **Analytical, RTL-unvalidated alternatives:** 8×8, 16×16, and `T_K=8` cycle estimates are not observed RTL results.

No-stall analytical estimates:

| Configuration | OP1 cycles | OP2 cycles | OP3 cycles |
|---|---:|---:|---:|
| 4×4, `T_K=4` — full-shape extrapolation | 85,283,840 | 854,528 | 2,665,600 |
| 8×8, `T_K=4` — unvalidated | 41,043,200 | 821,504 | 2,562,880 |
| 16×16, `T_K=4` — unvalidated | 20,152,640 | 804,992 | 2,511,520 |
| 4×4, `T_K=8` — unvalidated | 75,453,440 | 756,224 | 2,358,400 |

These are not real-chip seconds, throughput, frequency, power, area, or measured speedup. No dot-product timing model exists.

## Physical-layout result

The accepted baseline completed LibreLane Classic using LibreLane 3.0.17, SKY130 `sky130A`, `sky130_fd_sc_hd`, and Open PDKs revision `8afc8346a57fe1ab7934ba5a6056ea8b43078e71`. The run took 43:48.81, reached maximum RSS 1,756,944 KiB, and exited 0. Flow steps were serialized with `-j 1`; detailed routing and KLayout DRC each used four internal threads.

The first frontend attempt failed because default Yosys rejected accepted unpacked-array port syntax. Only the physical configuration was changed to use Slang; RTL and expected answers were not changed.

| Tool report | Result |
|---|---:|
| Magic DRC / KLayout DRC / XOR differences | **0 / 0 / 0** |
| Netgen LVS | **“Circuits match uniquely.”** |
| Route DRC / disconnected pins / antenna nets/pins | **0 / 0 / 0/0** |
| Setup / hold violations | **0 / 0**, only under relaxed 100 ns constraint |
| Maximum-slew violations | **5,073 — unresolved** |
| Maximum-capacitance violations | **14 — unresolved** |
| Maximum-fanout violations | **30 — unresolved** |
| Die area | **371,571 µm² ≈ 0.371571 mm²** |
| Core area | **351,590 µm² ≈ 0.351590 mm²** |
| Instance utilization | **0.62301**, not OP1–OP3 PE utilization |

The relaxed **100 ns** constraint is not a target frequency or timing closure. SKY130/Open PDKs is an experimental learning flow here, not production signoff. No workload-derived switching activity or `VSRC_LOC_FILES` was supplied, so no real-chip power conclusion is made.

![LibreLane layout rendering of the 4×4 baseline; not a manufactured-chip photograph](evidence/physical/mini_npu_top.png)

## Evidence and documentation

- [Step 1 workload summary](docs/step_01_summary.md)
- [Step 2 golden-model summary](docs/step_02_summary.md)
- [Step 3 architecture](docs/step_03_architecture.md) and [interface](docs/step_03_interface.md)
- [Step 4 RTL summary](docs/step_04_summary.md)
- [Step 5 verification plan](docs/step_05_verification_plan.md) and [summary](docs/step_05_summary.md)
- [Step 6 architecture comparison](docs/step_06_summary.md)
- [Step 7 timing summary](docs/step_07_summary.md)
- [Step 8 analytical cycle summary](docs/step_08_summary.md)
- [Step 9 physical execution summary](docs/step_09_execution_summary.md)
- [Final preservation audit](results/final_preservation_audit.txt)

Historical step documents retain their checkpoint wording. The final report and README govern final project status. Known historical documentation issues are disclosed in the final report.

## Cloud cleanup

The authorized Droplet and uploaded Mini-NPU SSH public key were permanently deleted after local evidence verification. Post-cleanup inspection found no project Droplet, snapshot, image, volume, backup, reserved IP, firewall, or personal access token. No local private key or unrelated resource was deleted.

Final invoice reconciliation remains pending provider posting; the server was not kept running while waiting. See [the deletion record](docs/cloud_cleanup.md).

## Repository boundary

This package is prepared for the proposed `SarahLakzit/mini-npu` GitHub project, but no repository has been created or published and no commit history is invented. The lightweight archive excludes credentials, personal email addresses, SSH keys, payment data, `.venv`, caches, tools, PDKs, full raw retrieval, large design databases, and unnecessary intermediates.
