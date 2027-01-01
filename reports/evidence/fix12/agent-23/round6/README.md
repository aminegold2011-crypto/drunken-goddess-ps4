# fix12 agent-23 round-6 evidence (independent verification of owner af2ddd78)

Scope: independent fresh build and original-game/exe verification of
`origin/agent-20/fix12` @ `af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` (source
tree `5cb71c28`), plus verification of helper fixes and a fixed/combined preview.
All commands were run on `C:\dgps4-a23` on 2027-01-01. Original exe:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(151,393,064 B).

## Files

- `verification.json` - machine-readable summary of every check, hash, defect and fix branch.
- `defect_source_lines.txt` - exact af2 source excerpts for open defects F-R6-1..F-R6-6.
- `ready_fix_branches.txt` - helper branches/commits ready for owner merge with verification state.
- `original_exe_independent_check.json/.py` - agent-23 capstone checks directly on original exe (7/7).
- `ctest_af2.txt`, `session_af2.txt`, `pin_audit_af2.txt`, `pin_audit_refresh_clean_af2.txt`,
  `p20_validate_af2.txt`, `p20_check_golden_af2.txt`, `parity_unittest_af2.txt`,
  `reference_flow.txt`, `reference_flow_evidence.json`, `p07_validate_af2.txt`,
  `par03_boundary_af2.txt`, `par03_exe_audit_summary.json`, `a31_acceptance.json` - af2 host/reproduced gates.
- `a28_abort_audit_af2.txt` / `a28_abort_audit_fixed_tool_af2.txt` - 44/45 stale tool vs 45/45 fixed tool.
- `a52_polarity.txt`, `a53_polarity.txt`, `a6_order.txt`, `a19_result.txt`, `a47_flow.txt`,
  `a9_host.txt`, `a9_save_load.txt`, `a31_acceptance.txt`, `a35_acceptance_summary.json`,
  `a43_conformance.txt`, `a49_fade_dedup.txt`, `f5_evidence.txt`, `f6_retry_options.txt`,
  `f6_retry_writers.txt`, `a57_overkill_exe.txt`, `a57_overkill_branch.txt`,
  `a57_event_id.json`, `a56_restart_audit.json` - original-exe/audit outputs reproduced on af2.
- `a16_overkill_audit_af2.json` (26/40), `a49_retry_audit_af2.json/.txt` (66/69),
  `pin_audit_expanded_53.txt` (53/0 PASS), `duplicate_test_guard_af2.txt` - confirmed open defects/tool tests.
- `overkill_behavior_probe.cpp/.txt` - af2+fix behavior probe (coins 826 -> 266 when player_busted).
- `probe_v2_summary.txt`, `probe_v2_stale_expectations_before_a34_fix.txt`,
  `probe_v2_fixed_preview_run.txt/.json` - lifecycle probe v2 (55/61 stale expectations -> 61/61 on af2+fixes).
- `ctest_fixed_preview.txt`, `session_fixed_preview.txt`, `scoring_fixed_preview.txt`,
  `event_fixed_preview.txt`, `scoring_ui_fixed_preview.txt`, `pin_audit_fixed_preview.txt`,
  `a16_overkill_audit_fixed_preview.json`, `fix_overkill_1dda000e_src.patch` - af2 + 1dda000e preview.
- `combined_preview_ctest.txt`, `combined_preview_session.txt`, `combined_preview_pin_audit.txt`,
  `combined_preview_a16.json`, `combined_preview_a49.json/.txt`,
  `combined_preview_probe_v2.json`, `duplicate_test_guard_combined.txt` - fresh build of
  `origin/agent-2/help-fix12` @ `0acbc01a` (all green, see verification.json).
- `check_duplicate_dg_tests_2d999c83.py` - fix12b guard tool recovered from 2d999c83 and run on af2/combined.

No original game binaries or media are committed here; all outputs are small text/JSON/derived logs.
