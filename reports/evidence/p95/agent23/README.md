# p95 helper evidence — agent-23 (candidate 393df311 / tag ps4-fake-pkg-v2.1)

All JSON files here are verbatim real command outputs (or deterministic tool
outputs over real inputs) produced on agent-23's host on 2027-01-01. Raw
stdout/stderr captures of the gate command runs are under `raw/`.

| file | content |
| --- | --- |
| `gate_rerun_summary_agent23.json` | Recorded commands, return codes, durations, stdout/stderr hashes and parsed verdicts for the five exact gate commands on candidate `393df311` and on tag tree `35e15dee`. |
| `final_verdict_393df311.json` | `release_gate.py` verdict JSON on `393df311`: `BLOCKED`, exit 2, 15 blockers, 12/12 console gates PENDING, 14 components (8 PASS / 5 BLOCKED / 1 FAIL). |
| `truth_gate_393df311.json` | `release_truth_gate.py` verdict on `393df311`: `pending`, exit 3, 12 PENDING / 0 PASS / 0 FAIL, 0 truth errors. |
| `verify_p30_reference_393df311.json` | `verify_p30_release.py --reference-dir analysis/bundle_v2`: PASS 37/37 (bundle manifest `e74af7a2…`, 2,681 entries, 10 packs). |
| `verify_p30_artifact_393df311.json` | `verify_p30_release.py --release-dir reports/evidence/p93/release_metadata` on `393df311`: FAIL 35/45 — candidate tree still carries old split-release metadata (`50899a05…`), not v2.1. |
| `wave5_no_placeholders_393df311.json` | `check_wave5_no_placeholders.py --strict` live scan on `393df311`: PASS, 0 blockers/warnings/findings, 292 files, 0/10 rules triggered. |
| `tag_verify_p30_artifact_35e15dee.json` | `verify_p30_release.py --release-dir reports/evidence/p93/release_metadata` on tag tree: 92/99 pass; the 7 failures are only the uncommitted `.pkg` presence/hash/magic and derived sums/report cross-checks. |
| `provenance_audit_agent23.json` | Tag `ps4-fake-pkg-v2.1` (`35e15dee`) provenance/reproducibility audit: 10/18 checks OK, 8 defects (ancestry/tree mismatch vs declared `5ad3c14a`, missing gate tooling on tag, stale in-tree prepared manifest, external `dgps4-a30` reproduce paths, p93 source-commit claim, build-info key mislabel). |
| `blocker_closure_agent23.json` | 15-row p85 blocker closure re-evaluation on `393df311` + tag: 5 CLOSED (live) / 6 PARTIAL / 4 OPEN; full facts and per-row checks. |
| `crash_closure_agent23.json` | Boot-slice crash-chain matrix re-run with the fresh `393df311` `dg_boot_slice_cli.exe` (sha `337c1ffc…`) on final-shape payload clones; ELF host-token scans (interim `be81fbd2` mangled vs canonical `a1b86d9f` clean); local artifact hashes. |
| `orig_bytes_check_agent23.json` | Original-game byte compare: original exe/pak/ucas/utoc hashes, boot anchors, 85/85 movie ranges match uniform720 manifest inputs (484,012,981 B), 170/170 shipped movie copies match manifest outputs. |
| `build_summary_393df311.json` | Parsed clean host build/CTest log (197/198, `dg_bar_runtime_tests` fails on stale `censusSha256` pin) and gameplay-data unittest log (18/22, 4 stale-pin failures). |

Key negative caveats recorded honestly:
- `393df311`'s committed `analysis/release_gate/final/components.json` is
  byte-identical to the p85 baseline (`274edaa3…`, generated
  `2026-12-30T15:41:38Z`), so the exact `release_gate.py` command reports the
  p85 snapshot's 15 blockers/findings even where the live tree has advanced.
- The local p93 PKG `ef46de03…` (2,784,952,320 B) is a local rebuild sharing the
  canonical ELF `a1b86d9f…` and payload pins, but not the canonical v2.1 PKG
  `c1d9a22a…` (different eboot `0d435234…` vs `38ff5b9e…`). Canonical artifact
  pins are verified from tag metadata (`tag_verify_p30_artifact_35e15dee.json`)
  and tag evidence (`reports/evidence/p93/agent59/a59_freshdl_official.json`,
  `live_release_verification_v21.json` = 64/64 PASS); agent-23 did not freshly
  download `c1d9a22a` from gofile on this host.
- No PS4 hardware run exists; all console gates stay PENDING and no signoff
  may be RELEASE_READY.
