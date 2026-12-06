# Project structure guide

This map describes the clean GitHub-ready package. The full local workspace additionally contains raw physical evidence and historical working material that are intentionally not published in the lightweight archive.

## Top-level map

```text
mini-npu/
├── README.md                         Project overview, status, and quick start
├── Makefile                          Test, lint, simulation, and analytical commands
├── requirements.txt                  Core project dependency note
├── requirements-verification.txt     Pinned cocotb verification dependency
├── workload/                         Fixed reference-model facts and OP1–OP3 shapes
├── golden_model/                     Exact integer answer key and JSON vectors
├── rtl/                              Accepted 4×4 SystemVerilog implementation
├── verification/                     Software, smoke, cocotb, timing, replay runners
├── comparison/                       Step 6 and Step 8 analytical models, tests, CSVs
├── timing/                           Step 7 small-case exact-cycle model and tests
├── physical/                         Relative-path flow config, assumptions, RTL hashes
├── evidence/                         Selected lightweight physical evidence
├── results/                          Selected logs, seeds, reports, and preservation audit
├── scripts/                          Local final-document and release builders
└── docs/                             Step records, final reports, guides, cleanup record
```

## Workload and software answer key

- `workload/model_selection.md` explains the fixed reference model, inference terminology, saved-state distinctions, official sources, assumptions, and unknowns.
- `workload/operator_shapes.csv` is the authoritative project record for OP1–OP3 M/K/N dimensions, real MACs, configuration fields, derivations, and exact source URLs.
- `workload/qwen3_8_flash_next_config.json` preserves the official configuration used for derivation.
- `golden_model/matmul.py` computes exact Python-integer matrix products.
- `golden_model/vectors/` contains small human-auditable cases. Full OP1–OP3 matrices and outputs are not materialized.

## RTL and verification

- `rtl/mac_pe.sv` implements one multiply-accumulate processing element.
- `rtl/systolic_array.sv` implements the array and feeder movement.
- `rtl/mini_npu_top.sv` implements buffers, phase control, streams, output handling, and errors.
- `verification/test_golden_model.py` checks the exact software answer key and workload metadata.
- `verification/rtl_smoke.cpp` and `verification/run_rtl_smoke.py` provide the small C++/Verilator smoke path.
- `verification/rtl_tests.py` and `verification/run_rtl_verify.py` provide directed/randomized cocotb verification and range checks.
- `verification/rtl_timing_tests.py` and `verification/run_timing_verify.py` compare predicted and observed small-case cycles exactly.

Arithmetic, protocol, and timing status are independent. A cocotb XML failure produces a nonzero runner status.

## Analytical models

- `comparison/architecture_model.py` calculates tile counts, real/padded MACs, structural ratios, listed storage, and protocol data movement.
- `comparison/cycle_estimates.py` applies the additive no-stall formula to full OP1–OP3 shapes.
- `timing/cycle_model.py` models the tested 4×4 baseline with input stalls and output backpressure.

Analytical results are not RTL observations. Only documented Step 7 small cases have exact RTL timing validation. Alternative configurations and the dot-product engine remain unimplemented.

## Physical configuration and selected evidence

- `physical/config.json` fixes the accepted baseline, selects SKY130 and the Slang frontend, and sets the relaxed 100 ns learning constraint.
- `physical/run_assumptions.md` records physical-only choices and the flow-step-serial/multithreaded-internal-tools distinction.
- `physical/rtl_sha256.txt` binds the run to the accepted RTL hashes.
- `evidence/physical/mini_npu_top.png` is a LibreLane layout rendering, not a chip photograph.
- `evidence/physical/metrics.json` and `metrics.csv` are final tool metrics.
- `evidence/physical/timing_summary.rpt` records setup/hold and electrical violations.
- `evidence/physical/drc.magic.rpt` and `drc.klayout.json` record the named DRC decks’ results.
- `evidence/physical/netgen-lvs.log` contains the connectivity comparison conclusion.
- `evidence/physical/run_provenance.md` maps these selected files to the preserved full local run.

Large GDS, DEF, ODB, SPEF, SDF, netlists, PDKs, tools, and raw intermediates are deliberately excluded from the public archive. Their exclusion does not change the accepted local evidence or its 897/897 checksum result.

## Documentation reading order

For a beginner-friendly review:

1. `README.md` — final status and quick demonstration.
2. `docs/final_summary_zh.md` — concise Chinese summary.
3. `docs/final_report.md` or `docs/final_report.pdf` — complete English report.
4. `docs/step_01_summary.md` through `docs/step_09_execution_summary.md` — chronological evidence.
5. `docs/reproduction.md` — exact commands and prerequisites.
6. `docs/cloud_cleanup.md` — public-safe cloud deletion record.
7. `results/final_preservation_audit.txt` — protected-file hash comparison.

Historical step documents preserve the state and wording at their checkpoints. Final status and corrections are governed by the final report, README, Step 5 corrected inventory, Step 8 correction, and Step 9 execution summary.

## Excluded material and safety

The GitHub-ready tree and ZIP exclude:

- `.git`, `.venv`, build outputs, Python caches, and `.DS_Store`.
- Credentials, personal email addresses, SSH keys, API tokens, and payment information.
- Tools, AppImages, PDKs, full raw retrieved evidence, and oversized design databases.
- Local raw billing observations and unrelated resources.

No Git history is included or invented. No GitHub repository has been created or published.
