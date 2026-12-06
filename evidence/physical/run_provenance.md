# Physical run provenance

## Accepted run

- Design: `mini_npu_top`.
- Accepted RTL: `R=4`, `C=4`, `T_K=4`; signed INT8 inputs and exact signed INT32 accumulation.
- Successful run tag: `baseline_4x4_tk4_slang`.
- Command: `librelane -j 1 --run-tag baseline_4x4_tk4_slang --condensed physical/config.json`.
- Exit status: 0.
- Wall time: 43:48.81.
- Maximum resident set size: 1,756,944 KiB.
- Whole-run average CPU utilization: 225%.
- Threading: flow steps serialized with `-j 1`; detailed routing and KLayout DRC each reported four internal threads.

## Tools and PDK

- LibreLane 3.0.17.
- Ciel 2.4.0.
- Yosys 0.62.
- Remote Verilator 5.044.
- OpenROAD revision `dcf36133a369abc8f3c5e5738cd4d82e4903c0e0`.
- KLayout 0.30.7.
- PDK `sky130A`; standard-cell library `sky130_fd_sc_hd`.
- Open PDKs revision `8afc8346a57fe1ab7934ba5a6056ea8b43078e71`.
- LibreLane AppImage SHA-256 `c8ef5ae26b1fc53dd1dd30fe2f1a1da6ab0fdf471dd5a94c2b85d2b3db36833c`.

## Source binding and frontend correction

`physical/rtl_sha256.txt` records the accepted local hashes, which matched the uploaded RTL before execution.

The first run, `baseline_4x4_tk4`, failed because default Yosys rejected the accepted unpacked-array port syntax at `systolic_array.sv:13`. The successful run changed only the physical configuration to use the bundled Slang frontend and explicit baseline parameters. RTL was not changed, and the failed run remains part of the historical local evidence.

## Assumptions and limitations

- Relaxed 100 ns clock constraint; not the 10 ns simulation clock, a target frequency, or timing closure.
- LibreLane defaults for floorplan/utilization/pins and generated generic PnR/signoff SDC fallback.
- No workload-derived switching activity or `VSRC_LOC_FILES`; no real-chip power or IR-drop conclusion.
- Experimental SKY130/Open PDKs learning flow, not foundry or production signoff.
- 5,073 maximum-slew, 14 maximum-capacitance, and 30 maximum-fanout violations remain.
- Die/core area and utilization are tool-reported layout metrics, not manufactured-chip measurements or OP1–OP3 PE utilization.

## Selected-file source root

All copied physical reports and the image originate under:

```text
retrieved/step-physical/run/
```

The full local retrieval and `checksum_verification.txt` remain outside the lightweight archive. The local checksum result was 897/897 manifest entries OK with zero mismatches.
