# Step 9 — Remote physical-layout execution summary

## Status and scope

The LibreLane Classic flow completed with exit status **0** for the accepted **R=4, C=4, T_K=4** RTL baseline. The run produced placed/routed layout views and physical-check reports. It is a learning result using an experimental open PDK, not a silicon-ready, production, manufactured-chip, or timing-closure claim.

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

No RTL, workload, golden-model, expected-answer, or accepted Step 1–8 result was changed. The three uploaded RTL files matched their accepted local SHA-256 hashes before execution.

## Remote host and pinned tools

- DigitalOcean Droplet: `mini-npu-physical-01`, ID `626440063`, SFO3.
- Ubuntu 22.04.5 LTS x86-64; 4 vCPUs; 7.8 GiB RAM; 160 GiB SSD plan.
- Public address used for key-only SSH: `137.184.116.28`.
- LibreLane **3.0.17** AppImage; Ciel **2.4.0**; Yosys **0.62**; Verilator **5.044**; OpenROAD revision `dcf36133a369abc8f3c5e5738cd4d82e4903c0e0`; KLayout **0.30.7**.
- AppImage SHA-256: `c8ef5ae26b1fc53dd1dd30fe2f1a1da6ab0fdf471dd5a94c2b85d2b3db36833c`.
- PDK: `sky130A`; standard-cell library: `sky130_fd_sc_hd`.
- Open PDKs revision: `8afc8346a57fe1ab7934ba5a6056ea8b43078e71`.
- Installed PDK disk usage: **2.2 GiB** as reported by `du -sh`; AppImage: **1.4 GiB** as reported by `du -sh`.

The earlier resource-scope document contains a one-character AppImage-digest transcription error (`a14` instead of the official and measured `a94`). The downloaded AppImage matches the official release digest above. The accepted planning document was not silently edited.

## Physical-only assumptions

These choices are recorded in `physical/run_assumptions.md` and the resolved run configuration:

- A deliberately relaxed **100 ns** constraint on `clk` was supplied so the learning flow could run. It is not the 10 ns simulation clock, a target frequency, or a measured maximum frequency.
- `R=4`, `C=4`, and `T_K=4` were explicitly fixed through `SYNTH_PARAMETERS`.
- Floorplan dimensions, utilization, and pin placement were left to LibreLane defaults.
- No workload-derived switching-activity file was supplied. Power output is therefore only an assumption-dependent tool estimate, not measured chip power.
- The flow used LibreLane's generic generated PnR/signoff SDC fallback because separate custom SDC files were not supplied.

## Frontend issue and justified configuration correction

The first run tag, `baseline_4x4_tk4`, stopped in Yosys JSON-header generation. The default Yosys frontend rejected the accepted unpacked-array port syntax at `systolic_array.sv:13`; Verilator had accepted the same file.

The bundled Slang plugin was then confirmed to be present. The physical configuration alone was changed to set `USE_SLANG=true`, and a separate run tag, `baseline_4x4_tk4_slang`, preserved the failed attempt. No RTL was rewritten and no warning was hidden.

## Execution and resource observations

The successful run used:

```bash
librelane -j 1 --run-tag baseline_4x4_tk4_slang --condensed physical/config.json
```

Observed by `/usr/bin/time -v`:

- Wall time: **43:48.81**.
- Maximum resident set size: **1,756,944 KiB**.
- Exit status: **0**.
- Whole-run average CPU utilization: **225%**.

`-j 1` serialized LibreLane's flow steps, but it did not make every internal subprocess single-threaded. Detailed routing and KLayout DRC each reported **4 threads**. Therefore this is a **flow-step-serial run with some multithreaded internal tools**, not a strictly single-threaded execution claim.

## Reported results

The following are facts from the final metrics and preserved tool reports for this exact run:

| Check or metric | Observed result | Interpretation boundary |
|---|---:|---|
| LibreLane flow | Exit 0; flow complete | Does not erase warnings below |
| Verilator lint errors/warnings | 0 / 0 | Static lint only |
| Unmapped instances | 0 | Synthesis mapping check |
| Inferred latches | 0 | Synthesis report observation |
| Detailed-route DRC errors | 0 | Router's final report |
| Disconnected pins | 0 | Tool-reported connectivity check |
| Antenna violating nets/pins | 0 / 0 | Tool-reported antenna checks |
| Magic DRC errors | **0** | Applies to this Magic deck/run |
| KLayout DRC errors | **0** | Applies to this KLayout deck/run |
| Magic/KLayout XOR differences | **0** | Compared exported views in this flow |
| Netgen LVS | **“Circuits match uniquely.”** | Layout/netlist connectivity match, not functional proof |
| Setup violations | 0; worst reported setup slack **58.351416 ns** | Only under the relaxed 100 ns constraint and modelled corners |
| Hold violations | 0; worst reported hold slack **0.091598 ns** | Same constraint/corner limitations |
| Max-slew violations | **5,073** worst-corner metric | Timing/design-rule violation; prevents a timing-closure claim |
| Max-capacitance violations | **14** worst-corner metric | Additional unresolved electrical violation |
| Max-fanout violations | **30** per listed corner metric | Additional design-rule warning requiring review |
| Die area | **371,571 µm²** (about **0.371571 mm²**) | Tool-reported layout area, not a manufactured-chip measurement |
| Core area | **351,590 µm²** (about **0.351590 mm²**) | Tool-reported core area |
| Instance utilization | **0.62301** (62.301%) | Resolved-layout metric, not OP1–OP3 PE utilization |

Setup/hold slack must not be quoted without the 100 ns assumption and the unresolved slew/capacitance/fanout results. Power and IR-drop reports are retained, but no workload-derived activity or `VSRC_LOC_FILES` was supplied; the flow explicitly warned that missing voltage-source locations can make IR-drop analysis inaccurate. No power, frequency, throughput, or real-chip latency conclusion is made.

## Retrieved evidence

The remote evidence bundle contains final GDSII, DEF, LEF, gate-level netlists, SDC, SDF, SPEF, SPICE, metrics, resolved configuration, stage logs, reports, process statistics, tool/host records, and input hashes. Temporary/intermediate design databases and the final ODB were excluded from retrieval.

Key local locations:

- `retrieved/step-physical/run/resolved.json`
- `retrieved/step-physical/run/final/metrics.json`
- `retrieved/step-physical/run/final/gds/mini_npu_top.gds`
- `retrieved/step-physical/run/final/def/mini_npu_top.def`
- `retrieved/step-physical/run/55-openroad-stapostpnr/summary.rpt`
- `retrieved/step-physical/run/64-magic-drc/reports/drc.magic.rpt`
- `retrieved/step-physical/run/65-klayout-drc/reports/drc.klayout.json`
- `retrieved/step-physical/run/70-netgen-lvs/netgen-lvs.log`
- `retrieved/step-physical/SHA256SUMS`
- `retrieved/step-physical/checksum_verification.txt`

**Retrieval/checksum status:** all **897 manifest entries reported OK** on the Mac, with **zero mismatches**. The initial `shasum` command verified 222 entries before its background time limit; the resumable Python standard-library check verified the remaining 675. **898 evidence files including `SHA256SUMS`** were retrieved, and `checksum_verification.txt` records the completed local verification.

The accepted-file preservation audit passed: **105/105 accepted Step 8 files are byte-identical**, with no missing, changed, or unexpected additional files. Evidence: `results/step_09_preservation_audit.txt`.

## Cloud cleanup

The Droplet was created at **2026-12-04 12:34 p.m. EST** according to its DigitalOcean activity tooltip. After the owner explicitly authorized deletion and all required evidence was confirmed locally, DigitalOcean permanently deleted Droplet ID `626440063` and displayed **“Droplet deleted successfully.”** The uploaded Mini-NPU SSH public key was also removed. No dedicated firewall was present. Post-cleanup inspection found no project resources, active Droplets, snapshots, custom images, volumes, backups, reserved IPs, firewalls, or personal access tokens. No local private key or local file was deleted.

Final invoice reconciliation remains pending because DigitalOcean Billing History reported no billing history and stated that billing information updates daily. No server was retained while waiting. See `docs/cloud_cleanup.md`.
