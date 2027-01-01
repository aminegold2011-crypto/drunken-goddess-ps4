# fix12a helper agent-35 evidence

Independent verification of fix12a on RDP `C:\dgps4-a35` with a freshly fetched
original cache (`python bin\ps4-fetch.py ensure` ->
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`, exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B).

## baseline/ — owner final head (pre-a16)

Tree: `agent-35/help-fix12a` @ `cfee040d` = `origin/main` @ `403e4dd3` +
merge `origin/agent-25/fix12a` @ `91579662` (owner final). Source/tests/docs are
identical to `91579662`; only `origin/main`'s `board/tasks.json` and
`.github/workflows/ps4-emulator.yml` differ from the owner branch.

- `kismet_probe_digest_a35.json` — fresh `tools/gameplay/state_probe` dump of the
  5 original assets (BustBoth, BustBartender, CS_EVENT_010_00, CS_Battle_Win,
  CS_Battle_Draw) through `tools/parity/fix12a_agent47_original_kismet_probe.py`
  -> **22/22 PASS**. Probe: 541,462 B, raw sha256
  `227a0f903e9fbb063bffc3cbd905de9554ebab1ea9cd86264499da8ee5a160ec`, usmap
  1,651,197 B sha256 `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`.
  a47's committed digest has the same probe byte size (541,462 B) and same usmap
  sha but raw probe sha `8f53290c...` (the probe JSON serializes assets in
  request order; a sorted-order re-run gave `b1433771...`). All 22 semantic
  checks are identical and PASS.
- `a16_audit_on_baseline.txt` — `fix12a_agent16_overkill_busted_audit.py`
  against a detached worktree of `cfee040d`: **26/40, 14 failed** (all 14 are
  source/test checks for the not-yet-merged player-busted fix; exe/vector checks
  pass).
- Audit JSONs: a52 42/42, a53 36/36, a57 exe 8/8, a57 branch 17/17, a6 93/93,
  a19 7/7 / 0 mismatches, a28 45/45, a9 26/26, p20 scoring flow 79/79, par03
  exe 216/216, par03 boundary 171/171 + 7/7, pin consistency PASS (40/40, 0
  stale). a56 with exe observed 26/26 on stdout (JSON artifact stored under
  `a16_patched/`).

## a16_patched/ — baseline + agent-16/help-fix12a @ 1a51af47

Tree: merge commit `d9d9d2e5` (clean merge of `1a51af47`, parent `91579662`,
onto `cfee040d`). No source edits by agent-35.

- `a35_exe_disasm_a16.txt` — agent-35's own pefile+capstone disassembly check
  (`work/a35-fix12a/verify_a16_exe.py`): **21/21 anchors PASS** for
  `IsFamOverkill 0x144df26b0` (cmp byte `[rdx+0x120],0` @`0x144df273c`),
  `CalcVictoryCoinReward 0x144ded2b0` (call @`0x144ded350`, je skip
  @`0x144ded357`, `[rcx+0xf0]` overkill-coin rule field @`0x144ded378`) and
  drink apply `0x144daa3a2` (`mov byte [rsi+0x120],1`).
- `a16_audit_patched.json` — **40/40 PASS**.
- `ctest.txt` — **205/205 passed**; `session.txt` 63/63; `scoring.txt` 18/18;
  `event_runtime.txt` 96/96; `scoring_ui.txt` 11/11; `scoring_ui_p16.txt`
  10/10; `bridge.txt` all passed.
- `trace_r15.txt` / `trace_seed12345.txt` — unchanged
  `598/153/84d8b725fc947348` and `598/153/e8295db5d337a882`.
- `p20_check_golden.txt`, `p20_validate.txt`, `p20_scoring_flow.txt` —
  unchanged p20 `770/768/106429 B / a079ce1b...`, golden PASS, validate PASS,
  scoring flow 79/79.
- Audit JSONs and text logs: a52 42/42, a53 36/36, a56 26/26, a57 exe 8/8,
  a57 branch 17/17, spec 81+7, cond 11+7, p07 --exe OVERALL PASS, par03 exe
  216/216, par03 boundary 171/171 + 7/7, a6 93/93, a19 7/7, a28 45/45, a9
  26/26, pin consistency PASS 40/0 stale, reference flow `818/146463 B /
  e11f4bbe...` (`reference_flow_trace.jsonl` + `reference_flow_evidence.json`),
  2 runs deterministic, 63/63 checks.

Both `baseline/` and `a16_patched/` carry their own copies of the audit JSONs
and reference-flow trace/evidence. The baseline a56 JSON was produced with
`--repo` pointing at the detached `cfee040d` worktree
(`work\a35-fix12a\baseline-src`); its patched counterpart uses the merged
tree.
