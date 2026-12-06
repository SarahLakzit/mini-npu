# Step 9 — Physical-layout preparation plan

**Status:** Planning and resource review only. No physical-design execution is approved yet.

**Accepted design baseline:** The existing signed-INT8 matrix-multiplication RTL with `R=4`, `C=4`, and `T_K=4`. Alternative array configurations are not part of this step.

**Reference workload scope:** The Mini-NPU accelerates selected calculations derived from the Qwen3.8-Flash-Next architecture. It does not run or accelerate the complete model.

## 1. Purpose and boundaries

Physical design means turning the accepted RTL (register-transfer level, our hardware description) into a placed and routed layout using a particular standard-cell library. This plan prepares that later work without doing it now.

This step does **not**:

- install or download tools, packages, or a PDK (process design kit, the foundry-related files used by the tools);
- run synthesis, floorplanning, placement, routing, or signoff checks;
- change RTL, workloads, golden-model files, expected answers, or accepted results;
- validate the 8×8, 16×16, or `T_K=8` alternatives;
- rent, purchase, or configure a remote machine; or
- claim silicon readiness, production suitability, measured chip performance, timing closure, physical area, or chip power.

The 10 ns clock used in cocotb simulations is a simulation convenience. **It is not a hardware frequency target.** A physical clock period, die/core dimensions, utilization target, pin-placement policy, and power-activity assumptions have not yet been selected.

## 2. Current Mac resources

These observations were made with explained, read-only queries on 2026-12-02. They describe this machine at that time; available storage can change.

| Item | Observed result | Read-only query or check |
|---|---|---|
| macOS | macOS 26.5.2, build 25F84 | `sw_vers` |
| Chip architecture | Apple M1, `arm64`, MacBookPro17,1 | `uname -m`; `sysctl -n machdep.cpu.brand_string hw.model` |
| CPU cores | 8 | `sysctl -n hw.ncpu` |
| Memory | 8,589,934,592 bytes = 8 GiB | `sysctl -n hw.memsize` |
| Storage | `df -h /` reported 11 GiB available on `/dev/disk3s1s1` | `df -h /` |
| Python | Python 3.12.16 | `python3 --version` and the previously verified interpreter checks |
| Git | 2.50.1 (Apple Git-155) | `git --version` |
| Verilator | 5.054, already used for RTL lint | `verilator --version` |
| cocotb | 2.0.1 in the project-local `.venv` | `.venv/bin/cocotb-config --version` |
| Homebrew | 7.0.18 | `brew --version` |
| GNU Make | 3.81 | `make --version` |
| C/C++ compiler frontend | Apple Clang 17.0.0, target `arm64-apple-darwin25.5.0` | `clang --version` |
| VS Code | Neither `code` on `PATH` nor `/Applications/Visual Studio Code.app` was found | `command -v code`; `test -d` |

The 11 GiB figure is the point-in-time available space reported for the root filesystem. It is not a promise that 11 GiB can safely be consumed, and it is not a complete inventory of every APFS volume.

The following commands were **not found on `PATH`**: `yosys`, `openroad`, `openlane`, `openlane2`, `librelane`, `magic`, `klayout`, `netgen`, `docker`, `podman`, and `nix`. Their absence here means that this inspection did not find an accessible installation; it does not prove that no unrelated files exist elsewhere on the computer.

### Resource implication

The Mac meets LibreLane's documented macOS minimum of macOS 15 and 8 GiB RAM, and its M1 processor meets the documented processor recommendation. It is below the documented 16 GiB RAM recommendation. The currently available 11 GiB also leaves little safety margin until exact installation and run sizes are measured. Therefore, local execution remains conditional on cleanup, a resource preflight, and separate approval.

Official requirements: [LibreLane macOS installation](https://librelane.readthedocs.io/en/stable/installation/nix_installation/installation_macos.html) and [LibreLane Linux installation](https://librelane.readthedocs.io/en/latest/installation/nix_installation/installation_linux.html).

## 3. Proposed open-source flow

### 3.1 Primary candidate

Use **LibreLane**, the community-maintained successor to OpenLane 2, as the flow orchestrator (the program that coordinates the individual tools and their compatible versions). Use its **Nix-based native installation** as the first candidate on this Mac, subject to a later installation review.

Proposed initial configuration:

| Choice | Proposal | Purpose |
|---|---|---|
| Flow | LibreLane `Classic` | Coordinates synthesis through layout and checks |
| PDK variant | `sky130A` | Open-source SKY130 design files |
| Standard-cell library | `sky130_fd_sc_hd` | High-density digital standard cells |
| RTL lint | Existing Verilator | Checks the SystemVerilog before physical design |
| Synthesis | Yosys | Converts RTL into a gate-level netlist |
| Floorplan, placement, CTS, routing, extraction, and static timing | OpenROAD and its associated components | Builds and analyses the physical implementation |
| Layout handling/export and DRC | Magic, with KLayout where enabled | Produces/views layout and checks geometric design rules |
| Connectivity/LVS | Netgen | Compares the extracted layout circuit with the intended netlist |

CTS means clock-tree synthesis (building the clock distribution network). DRC means design-rule checking (checking layout geometry rules). LVS means layout versus schematic (checking that layout connectivity matches the intended circuit).

LibreLane documentation states that Nix runs natively on macOS and Linux on both `x86-64` and `aarch64`. It recommends Nix rather than manually assembling separately versioned tools. Docker is also supported, but on macOS it requires a virtual machine and therefore more resources; it is not the preferred first route for this 8 GiB Mac. KLayout provides macOS builds, but a particular standalone package has not been installation-tested with macOS 26.5.2 on this M1. Prefer the flow-pinned version if the installation is later approved.

Official references:

- LibreLane repository: <https://github.com/librelane/librelane>
- Installation overview: <https://librelane.readthedocs.io/en/stable/installation/index.html>
- Native Nix on macOS: <https://librelane.readthedocs.io/en/stable/installation/nix_installation/installation_macos.html>
- Native Nix on Linux: <https://librelane.readthedocs.io/en/latest/installation/nix_installation/installation_linux.html>
- Docker installation: <https://librelane.readthedocs.io/en/latest/installation/docker_installation/index.html>
- Newcomer tutorial and output descriptions: <https://librelane.readthedocs.io/en/latest/getting_started/newcomers/>
- PDK handling: <https://librelane.readthedocs.io/en/latest/usage/about_pdks.html>
- OpenROAD build documentation: <https://openroad.readthedocs.io/en/latest/user/Build.html>
- Yosys installation documentation: <https://yosyshq.readthedocs.io/projects/yosys/en/latest/getting_started/installation.html>
- Magic repository and build pointers: <https://github.com/RTimothyEdwards/magic>
- KLayout builds/downloads: <https://www.klayout.de/build.html>
- SKY130 documentation: <https://skywater-pdk.readthedocs.io/en/main/>

Standalone OpenROAD currently documents Bazel-based source builds and prebuilt packages for supported Ubuntu environments. Yosys separately documents macOS support. For this beginner project, those facts do **not** justify assembling an unpinned tool collection; the preferred proposal remains LibreLane's pinned environment.

### 3.2 PDK warning

The official SKY130 documentation describes the open-source PDK as an experimental preview/alpha and not intended for production settings. This project may use it for learning and tool-generated reports, but must not describe the resulting layout as production-ready or silicon-ready.

Source: [SKY130 official documentation](https://skywater-pdk.readthedocs.io/en/main/).

### 3.3 Download, installation, and working-space review

| Item | What is documented or known | What remains unverified |
|---|---|---|
| Initial Nix package pull | LibreLane's setup documentation says approximately 3 GiB of packages and around 10 minutes to pull cached binaries. The time is documentation about setup, not a prediction for this machine. | Actual transferred bytes, final disk use, and elapsed time on this Mac/network |
| PDK | OpenLane 2's official PDK documentation reports installations of roughly 700 MiB–1.5 GiB. This is a historical OpenLane 2 reference range, not a measurement of the exact current LibreLane/Ciel package. | Exact pinned Ciel/Open PDKs revision, selected-variant size, temporary download size, and installed size |
| LibreLane and pinned tools | Nix is the proposed native route. | Total closure size (all dependencies together), additional cache space, and compatibility on this exact macOS version |
| Design runs | The accepted design is a small 4×4 array, but no physical run has been performed. | Run-directory growth, temporary files, retained intermediate outputs, runtime, and peak memory |

A simple subtraction illustrates the constraint without pretending to measure installation size: 11 GiB currently available minus approximately 3 GiB of documented packages and the historical 0.7–1.5 GiB PDK range leaves roughly **6.5–7.3 GiB before** accounting for installer/Nix overhead, temporary files, design outputs, and a safety reserve. This is not a verified total requirement.

Before any installation approval, the exact package set and PDK revision must be identified, and their download and installed sizes must be measured or obtained from official package metadata. A project-specific storage reserve should also be agreed upon; any such reserve is a planning choice, not an official LibreLane requirement.

### 3.4 Runtime and memory expectations

Mini-NPU runtime is **unknown**. No minute estimate is made here. Lint should be much lighter than placement, routing, extraction, and signoff, but the actual cost must be measured.

LibreLane's documentation suggests `-j1` for machines with less than 16 GiB RAM, so serial execution is the appropriate initial proposal for this Mac. If execution is later approved, save wall time and peak memory from actual process-statistics output for every stage. Do not infer real-chip speed from tool runtime.

## 4. Local Mac versus separately approved remote Linux

| Consideration | Local Mac | Remote Linux fallback |
|---|---|---|
| Proposed system | Existing M1 Mac, macOS 26.5.2, native ARM LibreLane/Nix route | Ubuntu 22.04 or newer, initially 16 GiB RAM, with storage sized after the same package/PDK review |
| Architecture | `aarch64`/Apple M1 is documented as supported | `x86-64` is a conservative initial choice for binary availability; LibreLane also documents ARM support |
| Current resources | 8 GiB RAM and 11 GiB reported available | No machine exists for this project; specifications and price are unverified |
| Main benefit | No rental charge; files remain local; uses existing machine | More memory and storage can be selected; avoids constrained local resources |
| Main risks | Below 16 GiB recommendation, limited free storage, possible swapping or failed runs | Setup complexity, data transfer, recurring charges, and the need to secure and later remove remote resources |
| Approval | Requires cleanup/size review and explicit installation approval | Requires a separate provider, configuration, price, and duration review before creation |

No remote price quote was obtained. A future review must include hourly or per-second compute charges, persistent-disk charges, data-transfer charges, possible public-IP charges, and charges that continue while a stopped machine's disk remains allocated. The cheapest-looking compute rate is not necessarily the lowest total cost.

If the Mac cannot safely support the flow, the fallback is to stop and propose a separately approved remote Linux environment. If neither local installation nor remote use is approved, the project remains at its validated RTL/analytical stage.

## 5. Intended physical-design stages

Every stage is future work. A stage starts only after its input checks pass and the required execution has been approved.

### Stage 0 — Preflight and preservation

1. Confirm that the input is the accepted `R=4`, `C=4`, `T_K=4` RTL and record input-file hashes.
2. Record tool versions, host architecture, LibreLane/PDK revisions, and available memory/storage.
3. Preserve the existing arithmetic, protocol, and timing evidence.
4. Choose and document the physical configuration. The simulation clock must not be copied silently into hardware constraints.

### Stage 1 — RTL lint

Run the existing Verilator lint flow. Lint checks for suspicious or unsupported RTL constructs; it does not prove physical correctness. Any new error or warning must be reviewed rather than hidden.

### Stage 2 — Synthesis

Use LibreLane's pinned Yosys environment to translate the RTL into a mapped gate-level netlist (a circuit made from SKY130 standard cells). Save the netlist, logs, resource/area estimates, and resolved configuration. Check for synthesis errors, unresolved cells, unexpected inferred memories/latches, and top-level/interface mismatches.

### Stage 3 — Floorplan

Define the die and core boundaries, standard-cell placement area, I/O pin locations, and initial utilization. These values are currently unchosen. Review whether the shape and pin arrangement are reasonable before placement.

### Stage 4 — Placement and clock-tree synthesis

Place standard cells legally within the core, then build the clock distribution network during CTS. Save placement and CTS reports. Inspect utilization, overflow/congestion indicators, buffer insertion, and clock-tree reports without interpreting them as silicon measurements.

### Stage 5 — Routing

Connect the placed cells with metal wires. Save global/detailed-routing logs and reports. Check for routing failure, unresolved congestion, disconnected pins, and antenna violations where the flow reports them.

### Stage 6 — Layout export

Export final design data and GDSII (the geometric layout file) through the flow's Magic/KLayout steps. Save DEF and other available layout/netlist views. If both Magic and KLayout GDSII exports are enabled, inspect the flow's XOR comparison results rather than assuming the files match.

### Stage 7 — Extraction, timing, connectivity, and physical checks

1. Run available DRC checks and preserve the violation report, including a nonzero result.
2. Run parasitic extraction (estimating wire resistance and capacitance) and retain SPEF where produced.
3. Run post-route static timing analysis (STA) using the extracted parasitics and reviewed constraints.
4. Run Netgen LVS and require an explicit matching-circuits result before calling connectivity passed.
5. Save available area and power reports with all activity and corner assumptions.

DRC clean, LVS match, and STA passing are separate claims. None implies the others, and none alone establishes manufacturability or production readiness.

## 6. Expected future deliverables and automatic checks

### 6.1 Proposed deliverables

These are planned paths, not files created by Step 9:

```text
physical/
  config.json                 # LibreLane design configuration
  constraints.sdc             # Reviewed timing constraints; values not yet selected
  resolved_config.json        # Effective flow configuration, if exported separately
  revisions.json              # Host, flow, tools, PDK, and input hashes
  runs/
    <run-name>/
      logs/                   # Complete stage logs
      reports/                # Tool-generated reports and metrics
      results/                # Netlist/layout outputs actually produced
      process_stats/          # Wall time and peak-memory records
  step_physical_summary.md     # Evidence-linked result summary
```

Retain the final mapped netlist and available DEF, GDSII, LEF, Liberty, SDF, SPEF, and extracted-netlist outputs where the selected flow produces them. Do not require a file format that a particular pinned flow does not emit; instead, record its absence.

### 6.2 Automatic gates

| Check | Evidence required before making the associated claim |
|---|---|
| Reproducibility | Tool versions, host architecture, resolved configuration, PDK revision/hash, and hashes of every RTL/constraint input |
| Resource sufficiency | Pre-run free-space/memory record and per-stage wall-time/peak-memory output |
| RTL preservation | Accepted software/RTL/timing regressions still pass independently; no RTL change is hidden inside the physical run |
| Lint | Verilator returns success with no unreviewed new diagnostics |
| Synthesis | Successful mapped netlist, no unresolved cells/errors, and reviewed synthesis diagnostics |
| Placement/CTS | Legal placement and completed CTS, with saved reports and reviewed congestion/clock diagnostics |
| Routing | Completed routing plus saved disconnected-pin, congestion, and antenna reports where available |
| Layout export | Final GDSII exists and is nonempty; available Magic/KLayout XOR results are inspected |
| DRC | Exact violation count and report are preserved; “DRC clean” only if the applicable check reports zero violations |
| Connectivity/LVS | Netgen explicitly reports matching circuits; a tool exit code alone is insufficient without the report |
| Timing | Setup and hold slack/violations for every configured timing corner, with constraints reviewed; no timing-closure claim unless all required checks pass |
| Area | Tool-reported cell/core/die area tied to the exact configuration and run |
| Power | Tool estimate tied to clock, voltage, corner, and switching-activity assumptions; unknown activity must remain labelled unknown |

Area and power reports are **tool estimates under documented assumptions**, not measurements from a manufactured chip. Timing reports likewise apply to the chosen library, constraints, corners, and extracted model—not to a fabricated or tested chip.

A future summary must distinguish clearly among:

1. commands executed and their exit statuses;
2. facts read from preserved reports;
3. assumptions selected for the run; and
4. unsupported or unverified claims.

## 7. Storage-saving cleanup plan

**No cleanup is performed in Step 9.** Deletion and package-cache cleanup each require a later explanation, a size listing, and explicit approval.

Proposed later procedure:

1. Measure `.venv`, Nix store paths relevant to the flow, PDK installations, run directories, temporary files, and caches before deleting anything.
2. Preserve the project-local `.venv`, because it contains the accepted cocotb 2.0.1 verification environment.
3. Continue excluding `.venv`, build products, caches, and bulky run intermediates from project ZIPs and version control.
4. Archive final reports, logs, configuration, revisions, and selected final layout outputs before removing approved intermediate run data.
5. Use the flow's PDK pruning facility only after identifying inactive PDKs and receiving approval. OpenLane 2 documents `volare prune`; the exact current LibreLane/Ciel command and effect must be confirmed before use.
6. Treat Nix garbage collection as a separate destructive action. Explain what will become unreachable and require approval before running it.
7. Re-run read-only storage measurements after cleanup and record what was removed.

OpenLane 2 PDK-size/pruning reference: <https://openlane2.readthedocs.io/en/latest/usage/about_pdks.html>. The size range and pruning details on that page are not presented as measured current LibreLane/Ciel results.

## 8. Fallback and stop conditions

Stop rather than repeatedly retrying if any of these occurs:

- the verified package/PDK/run requirements do not leave the agreed storage reserve;
- memory pressure, swapping, or failures make the 8 GiB Mac unsuitable;
- the pinned flow does not support this exact host environment;
- a stage fails or produces unexplained reports; or
- the physical configuration cannot be constrained without guessing.

First preserve logs and process statistics. Then clean only specifically approved artifacts. If local execution remains unsuitable, prepare a separate remote-Linux proposal containing the provider, Ubuntu version, architecture, memory, storage, estimated total cost, security/data-transfer arrangements, and deletion plan. Do not create the remote machine without approval.

## 9. Review requested before Step 9 execution

The next review should approve or reject the **plan only**, especially:

1. LibreLane with native Nix as the primary candidate;
2. `sky130A` with `sky130_fd_sc_hd` as the learning PDK/library choice;
3. local-first investigation with serial execution, but no installation yet;
4. the evidence and pass/fail gates above; and
5. the separately approved remote-Linux fallback.

After plan approval, the immediate next action is still **measurement and exact installation scoping**, not an automatic installation. Any installation command, cleanup command, physical-design run, or remote purchase will be explained and submitted for permission separately.
