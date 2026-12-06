# Final file manifest

This manifest records source files created or intentionally changed while completing the final Project 1 request. Generated staging copies and the ZIP are listed separately by the repository audit; they are not presented as independent source edits.

## Cloud cleanup records

Created:

1. `results/cloud_cleanup/01_pre_deletion_identity.md`
2. `results/cloud_cleanup/02_billing_observation.md` — local-only raw billing observation; excluded from the public archive.
3. `results/cloud_cleanup/03_console_verification.txt` — local-only console record; excluded from the public archive.
4. `docs/cloud_cleanup.md` — public-safe deletion and reconciliation record.

Modified:

5. `docs/step_09_execution_summary.md` — replaced the former active-server ending with completed cleanup and pending-invoice status.

## Final reports and guides

Created:

6. `docs/final_report.md`
7. `docs/final_report.pdf` — 13-page, visually inspected final PDF.
8. `docs/final_summary_zh.md`
9. `docs/reproduction.md`
10. `docs/project_structure.md`
11. `docs/final_file_manifest.md` — this manifest.

Modified:

12. `README.md` — intentional final documentation update from Step 8 status to final Project 1 status. This is the only intentional change among the 105 files in the accepted Step 8 archive.

## Selected public evidence

Created:

13. `evidence/README.md`
14. `evidence/physical/mini_npu_top.png`
15. `evidence/physical/metrics.json`
16. `evidence/physical/metrics.csv`
17. `evidence/physical/timing_summary.rpt`
18. `evidence/physical/drc.magic.rpt`
19. `evidence/physical/drc.klayout.json`
20. `evidence/physical/netgen-lvs.log`
21. `evidence/physical/run_provenance.md`

The seven binary/text report copies were verified byte-for-byte against their named sources using SHA-256. `run_provenance.md` and the evidence README are new explanatory documents.

## Final automation and audit records

Created:

22. `scripts/build_final_report.py` — local ReportLab documentation builder.
23. `scripts/build_release.py` — local allowlist packaging and audit builder; not needed for design reproduction and not copied into the public archive.
24. `results/final_pdf_qa.txt` — visual inspection and repair record.
25. `results/final_preservation_audit.txt` — accepted Step 8 byte comparison.
26. `results/final_repository_audit.txt` — staging/ZIP safety audit and complete archive file list.

Modified:

27. `physical/run_assumptions.md` — clarified that `-j 1` serializes flow steps while internal tools may use multiple threads.

## Generated handoff artifacts

- `deliverables/github/mini-npu/` — clean allowlisted staging tree, with no Git metadata.
- `deliverables/mini-npu-github-ready.zip` — proposed `SarahLakzit/mini-npu` review archive.
- `deliverables/mini-npu-github-ready.zip.sha256` — archive digest.
- `deliverables/mini-npu-github-ready-files.txt` — complete archive member list.

The exact archive file count, compressed size, uncompressed size, and SHA-256 are recorded after creation in `results/final_repository_audit.txt` and the digest sidecar.

## Deliberately excluded from the public archive

- `.git`, `.venv`, build products, caches, and `.DS_Store`.
- Credentials, personal email addresses, SSH keys, API secrets, and payment information.
- Tools, AppImages, PDKs, full raw retrieval, GDS/DEF/ODB/netlists, large databases, and unnecessary intermediates.
- Raw cloud billing/console records and local-path-heavy planning notes or raw logs.
- Supplied reference PDFs and other unnecessary bulk; official reference links remain in the report.

Historical local planning documents remain preserved in the full workspace. Their exclusion from the lightweight public archive is a packaging decision, not a deletion or modification.

## Protected design and accepted results

No RTL, workload definition, golden-model code, JSON vector, expected answer, accepted comparison CSV, or accepted Step 4–8 result was intentionally changed. The final preservation audit checks the complete 105-file Step 8 baseline and treats only the final README update as an allowed difference.

## Remaining unresolved items

1. DigitalOcean final invoice reconciliation is pending provider posting; the Droplet is already deleted.
2. Historical `docs/step_09_resource_scope.md` retains the disclosed AppImage digest transcription typo.
3. Historical `docs/step_04_summary.md` retains superseded forward-looking wording about all five original vectors; the corrected Step 5 inventory governs.
4. Physical maximum-slew, maximum-capacitance, and maximum-fanout violations remain unresolved design limitations.

No Git repository was initialized, no commit was created, and nothing was published to GitHub.
