# Physical baseline run assumptions

## Scope

This configuration targets only the accepted `R=4`, `C=4`, `T_K=4` RTL baseline. It does not change the RTL, reference model, OP1–OP3 workloads, expected answers, or earlier evidence. Mini-NPU accelerates selected calculations derived from the Qwen3.8-Flash-Next architecture, not the complete model.

## New physical-only choices

- **Clock constraint:** 100 ns on port `clk`. This is deliberately relaxed and exists so the learning flow has a complete timing constraint. It is not the 10 ns cocotb simulation clock, a target frequency, a measured maximum frequency, or a timing-closure claim.
- **Floorplan/die/core/utilization:** LibreLane defaults; no physical dimension or utilization target is asserted by this project.
- **Pin placement:** LibreLane defaults; no board/package pinout is specified.
- **PDK and cells:** `sky130A` with `sky130_fd_sc_hd`, using Open PDKs revision `8afc8346a57fe1ab7934ba5a6056ea8b43078e71`.
- **Flow:** LibreLane Classic, flow-step-serial execution (`-j 1`), with `R=4`, `C=4`, and `T_K=4` explicitly fixed in the physical configuration. Internal tools may use multiple threads; in the observed run, detailed routing and KLayout DRC each reported four threads.
- **SystemVerilog frontend:** `USE_SLANG=true`. The default Yosys 0.62 frontend rejected the accepted unpacked-array port syntax in `systolic_array.sv`; the bundled Slang plugin is LibreLane's supported alternative. This changes only how the unchanged RTL is read. The initial failed run is preserved as `baseline_4x4_tk4`; the corrected-frontend run uses a separate tag.
- **Power activity:** no workload-derived switching-activity file is supplied. Any power report is only a tool estimate under the flow's default and documented assumptions, not measured chip power.

All timing, area, and power outputs must be interpreted together with these choices and the exact tool/PDK revisions. No result establishes silicon readiness, production suitability, or manufactured-chip performance.
