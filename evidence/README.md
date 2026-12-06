# Selected evidence

This directory contains a small, review-friendly subset of the accepted Project 1 evidence. It is not the complete raw run.

## Physical evidence

| File | Original local source | Meaning |
|---|---|---|
| `physical/mini_npu_top.png` | `retrieved/step-physical/run/final/render/mini_npu_top.png` | LibreLane placed/routed layout rendering; not a chip photograph |
| `physical/metrics.json` | `retrieved/step-physical/run/final/metrics.json` | Final machine-readable physical metrics |
| `physical/metrics.csv` | `retrieved/step-physical/run/final/metrics.csv` | Tabular form of final physical metrics |
| `physical/timing_summary.rpt` | `retrieved/step-physical/run/55-openroad-stapostpnr/summary.rpt` | Setup/hold summary and unresolved electrical violations |
| `physical/drc.magic.rpt` | `retrieved/step-physical/run/64-magic-drc/reports/drc.magic.rpt` | Magic DRC report for this deck/run |
| `physical/drc.klayout.json` | `retrieved/step-physical/run/65-klayout-drc/reports/drc.klayout.json` | KLayout DRC rule counts for this deck/run |
| `physical/netgen-lvs.log` | `retrieved/step-physical/run/70-netgen-lvs/netgen-lvs.log` | Layout-versus-schematic connectivity log |
| `physical/run_provenance.md` | Prepared from accepted Step 9 records | Exact run identity, versions, source mapping, and limitations |

## Integrity boundary

The full local retrieved bundle contains 898 evidence files including `SHA256SUMS`. Its 897 manifest entries were verified locally: **897/897 OK, zero mismatches**. The verification record remains in the full local workspace at `retrieved/step-physical/checksum_verification.txt`.

The selected files in this directory are byte-for-byte copies of their named sources. The release audit checks those copies independently. Excluding large raw files from the public archive is a packaging decision, not a change to the accepted local evidence.

## Interpretation

- Physical reports apply only to the recorded 4×4, `T_K=4`, SKY130 learning run.
- The 100 ns constraint was deliberately relaxed and is not timing closure.
- Maximum-slew, maximum-capacitance, and maximum-fanout violations remain unresolved.
- No manufactured-chip measurement, production signoff, complete-model acceleration, or model-accuracy result exists.
