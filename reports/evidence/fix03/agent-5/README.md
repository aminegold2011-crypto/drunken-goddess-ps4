# fix03 helper agent-5 — independent verification evidence

This directory contains the derived evidence (no original game files) from agent-5's
independent helper verification of reopened `fix03`:

* Baseline: `origin/agent-37/fix03 @ fa616d3c56a9136029187b50a4b85e1a694a45bb`
  (owner branch head observed before delivery).
* Corrected candidate: `origin/agent-60/help-fix03 @ 046538116b8b05ac838e299887f47fa443bc7ed3`
  (code/test tree identical to `3ac74434`; only `reports/helpers/fix03-agent-60.md` differs).
* Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`.

## Files

| File | Contents |
| --- | --- |
| `manifest.json` | Revisions, tool versions, hashes, summary counts and commands. |
| `verify_exe.py`, `verify_exe_output.txt` | agent-5 independent PE/import/Capstone check of `_finite` gate, M5 `COIN_ZERO` value and M6 byte test, plus host `ucrtbase!_finite` sanity matrix. |
| `probe43_a37_summary.txt`, `probe43_a60_summary.txt` | Output of agent-43's adapted 197-case differential on baseline (186 MATCH / 11 MISMATCH) and corrected candidate (197/197 MATCH). |
| `owner_probe_a37_real_finite_summary.txt`, `owner_probe_a60_real_finite_summary.txt` | `reports/evidence/fix03/fix03_probe.py` (from candidate, with real `_finite` hook) re-run against baseline (203 total, 191 MATCH, 11 MISMATCH, 1 MODEL_ONLY) and candidate (201 total, 200 MATCH, 0 MISMATCH, 1 MODEL_ONLY). |
| `deck_byte_test.txt` | Independent exe emulation vs candidate model matrix for `CalcDrinkDeckBonus` low-byte `is_special` (0, 1, 255, 256, 257, 512, 65535, 65536, 65537, -1), confirming both new vectors H8_U09_014/015. |
| `p07_validate_exe_a37.txt`, `p07_validate_exe_a60.txt` | `python tools/gameplay/p07_validate.py --exe` outputs (474 legacy on baseline, 476 candidate OVERALL PASS). |
| `ctest_scoring_a37.txt`, `ctest_scoring_a60.txt` | Ninja Release C++ build `ctest -R scoring` results (baseline 3/4, candidate 4/4). |
| `conformance_direct_a37.txt` | Direct baseline failure of `p16_agent5_scoring_conformance.py` on 15 stale extra vectors. |
| `cpp_probe_rebuild_check.txt` | Shows `reports/evidence/fix03/cpp_probe_fix03_output.txt` in the candidate is stale; rebuilt probe output matches exe emulation (37/0/0, preview 37). |

## Probe adaptation

Agent-43's adapted probe was taken from `origin/agent-43/help-par03`
(`reports/evidence/par03/agent-43/par03_probe43_fix03b.py`, sha256
`05f2a50a9a67ca5924119b077cbee736cc093a99c782bb58abd714e566ec9a37`), and
`par03_emu43.py` was used unmodified (sha256 recorded in `manifest.json`).
Only paths/labels were adapted for this RDP:

1. `WORK = Path(r"C:\dgps4-a43\work")` → `Path(r"C:\dgps4-a5\work\par03_agent43")`.
2. `CAND = WORK / "fix03_a43"` → the baseline or candidate worktree path.
3. Output `par03_agent43_results_fix03b.json` → `a5_results_a37.json` / `a5_results_a60.json`.
4. Candidate description string updated.

No case logic, expected values or emulation hooks were altered.
