# fix12a — helper agent-35: independent final-head + original-exe/Kismet verification and review of agent-16's IsFamOverkill player-busted gate

## Summary

Helper agent-35 on `fix12a` (owner agent-25). I built and independently verified
the owner's final head `origin/agent-25/fix12a @ 91579662` in a clean worktree
merge on this RDP (`C:\dgps4-a35`, branch `agent-35/help-fix12a` @ `cfee040d`),
then independently reviewed and verified helper agent-16's
`IsFamOverkill`/player-busted (`+0x120`) fix (`origin/agent-16/help-fix12a @
1a51af47`, merged cleanly as `d9d9d2e5`).

Key point versus the owner report: the owner marked original-exe/Kismet
re-probes **BLOCKED** on its RDP (no `C:\dgps4-cache\original`). I fetched the
original cache on RDP a35 (`python bin\ps4-fetch.py ensure`; exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B) and **re-ran every original-asset / original-exe check on the
exact owner tree**: all pass (a47 Kismet probe 22/22 on a fresh 5-asset
`state_probe` dump, a52 42/42, a53 36/36, a56 26/26, a57 exe 8/8, spec 81+7,
condition probe 11+7, `p07 --exe` OVERALL PASS, par03 216/216 + boundary
171/171). No additional F1/F2 mismatch was found beyond the agent-16 finding
below.

Agent-16's fix (`1a51af47`) is **correct, matches the original exe bytes, and is
safe to merge**: it merges cleanly onto `91579662` (and onto my owner-final +
main merge), needs **no pin refresh** (traces and p20 are byte-identical), and
keeps all suites green (ctest 205/205, session 63/63, scoring 18/18, event
runtime 96/96, all original-exe audits green). Recommended for integrator a20.

## Findings

1. **Owner final head is green and reproduces all claimed host pins/audits**
   (independently confirmed on `cfee040d`, source-src equal to `91579662`):
   - Build: CMake 3.31.6 + Ninja + MinGW g++ 14.2.0 Release, `work\build-a35-fix12a`
     (673 initial steps, exit 0).
   - `ctest` **205/205**, `dg_gameplay_session_tests` **62/62**,
     `dg_scoring_tests` **17/17**,
     `dg_fix12_agent9_saved_progress_bridge_tests` all passed.
   - r15 `full_round --seed 20261229`: 598 entries, ticks=153, hash
     `84d8b725fc947348`; `--seed 12345`: `e8295db5d337a882`.
   - p20 `dg_playthrough`: 770 records / 768 body / 106429 B /
     `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`;
     `p20_trace_tool validate` PASS, `check-golden` PASS, agent-47 scoring-flow
     audit 79/79.
   - Reference flow: 818 records / 146463 B /
     `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`,
     2 runs deterministic, 63/63 checks.
   - Pin consistency audit: PASS, 40 checked, 0 stale/missing (10 legacy
     advisory tokens remain; not pins).
   - `tests/parity` unittest discover: 407 tests OK (skipped=4).

2. **Fresh original-Kismet probe on the owner tree: 22/22 PASS**
   (owner had this BLOCKED). `tools/gameplay/state_probe` (dotnet 11.0.101,
   CUE4Parse 1.2.2.202612) loaded the 5 original assets (BustBoth,
   BustBartender, CS_EVENT_010_00, CS_Battle_Win, CS_Battle_Draw), 0 failed:
   probe 541,462 B raw sha256 `227a0f903e9fbb063bffc3cbd905de9554ebab1ea9cd86264499da8ee5a160ec`,
   usmap 1,651,197 B sha256 `d43af4f5...` (identical to a47's digest). a47's
   committed digest has the same probe byte size (541,462 B) and usmap sha but
   raw probe sha `8f53290c...` (state_probe serializes assets in request order;
   my sorted-order re-run gave `b1433771...`); all 22 semantic checks are
   identical and PASS:
   BustBoth callbacks @508/@532/@556/@580 -> @10 `K2_EndAbility` (OnStarted
   @609 Return), ubergraph runs `CS_Battle_Draw` @127/@467; BustBartender
   callbacks @4239/@4259/@4279/@4299 are store+`EX_PopExecutionFlow` no-ops,
   `MarkFamWon` @4349 -> Temp_bool @4391 -> `SwitchValue` @4546 true
   `CS_EVENT_010_00` / false `CS_Battle_Win`, `bIsRecoverCoinFlip` @6117 ->
   false Bust @6168 -> jump @4319, true Start CoinFlip @6153;
   CS_EVENT_010_00 57 cmds (`If@7` Then ShowOverkillBonus, AddCoin@8,
   HideCoinUI@20, HideOverkillBonus@21, HideCoinUI@41, ShowLevelUp@44,
   StartSearchMode@46), CS_Battle_Win 64 cmds (AddCoin@26, HideCoinUI@53,
   HideOverkillBonus@54, ShowLevelUp@60), CS_Battle_Draw 48 cmds (AddCoin@26,
   HideCoinUI@30, RestartMainGame@45).

3. **Original-exe audits on the owner tree all pass** (RDP a35, original exe
   9c657b78...): a52 polarity/bridge **42/42**; a53 MarkFamWon polarity
   **36/36** (0 skipped); a56 RestartMainGame round semantics **26/26** with
   exe; a57 overkill exe **8/8** and branch **17/17**; script command spec
   **81 script + 7 exe**; condition default probe **11 offline + 7 exe**
   (probe canonical sha `4fc6828c...`); `p07_validate --exe` **OVERALL PASS**
   (476/476 vectors, 111/111 constants, 88/88 fingerprints, 14/14 data);
   `par03_independent_exe_audit` **216/216 PASS**; `par03_boundary_audit`
   **171/171 + 7/7 defect probes, open=0**; a6 coin-flow order **93/93**;
   a19 decoded-vs-runtime result-command audit **7/7, 0 mismatches** (trace
   hash `84d8b725fc947348`); a28 abort-callback audit **45/45**; a9 save/load
   audit **26/26**.

4. **Confirmed unaddressed mismatch on the owner tree — IsFamOverkill requires
   Player not busted (`+0x120 == 0`)** (found by a16/a31; I reproduced the exe
   evidence independently and verified a16's fix, findings 5–6). Original
   `IsFamOverkill 0x144df26b0` reads `cmp byte ptr [rdx + 0x120], 0`
   (`rdx = [playerStatus]` from `[subsys+0xb0]->+0x340`) at `0x144df273c`;
   `CalcVictoryCoinReward 0x144ded2b0` calls it at `0x144ded350` and skips the
   `[rule+0xf0] * excess` overkill bonus when false (`je 0x144ded3a1`
   @`0x144ded357`). Drink application sets `+0x120 = 1` on bust
   (`0x144daa3a2`). On the owner tree `scoring::evaluate_overkill` /
   `evaluate_victory_coin_reward` hardcoded `byte_0x120 = 0` and CheerState
   evaluated overkill before resolving `player_busted`, so a BustBoth/T27 draw
   with both Player and Fam bust paid `+5 * excess` that the original excludes.
   Baseline a16 audit tool on `cfee040d` source tree: **26/40, 14 failed** (all
   14 are the missing source/test checks).

5. **Independent review of agent-16's fix `1a51af47`** (parent `91579662`):
   adds `VictoryCoinInput::player_busted` and optional `player_busted=false`
   params to `evaluate_overkill`, `apply_fam_overkill`,
   `apply_battle_overkill`, `bind_overkill` (backward-compatible); `CheerState`
   now resolves `player_busted`/`fam_busted` before `evaluate_overkill` and
   publishes `ctx.last_player_busted` before `on_overkill_evaluated` and the
   full-round StoryScriptRunner bridge; `evaluate_session_victory_coin` and
   `RuntimeEngine` forward it; `scoring_ui::bind_overkill` sets
   `player_status_byte_0x120 = player_busted ? 1 : 0`. No changes to the
   CS_EVENT_110_00 gate, PopCoinUI sink, abort routing, ordering, T27 restart or
   a9 bridge. My own pefile+capstone check (21/21 anchors) confirms the exe
   bytes a16 cites: call `0x144daa4d0` @`0x144df26f5`, `cmp byte ptr
   [rdx+0x120], 0` @`0x144df273c`, branches @`0x144df2743..0x144df2767`, call
   IsFamOverkill @`0x144ded350`, skip @`0x144ded357`, rule field `[rcx+0xf0]`
   @`0x144ded378`, `imul`/`add` @`0x144ded393`/`0x144ded397`, bust flag write
   `mov byte ptr [rsi+0x120], 1` @`0x144daa3a2`.

6. **Agent-16 fix verified on top of owner final + main (`d9d9d2e5`)**: clean
   merge, incremental Ninja build 76 steps OK; a16 audit tool **40/40**;
   ctest **205/205**; session **63/63** (new
   `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player` OK);
   scoring **18/18** (new `fix12a_agent16_is_fam_overkill_excludes_busted_player`
   OK); event runtime **96/96**; scoring_ui **11/11**; p16_agent29 **10/10**;
   bridge all passed. Traces and p20 are **byte-identical** to baseline
   (`84d8b725fc947348`, `e8295db5d337a882`, p20
   `a079ce1b...` 770/768/106429 B, golden PASS, scoring flow 79/79, reference
   flow `e11f4bbe...` 818/63 checks), pin audit **PASS 40/0 stale**, so no pin
   refresh is required for this fix. All original-exe audits re-run green on
   the patched tree (a52 42/42, a53 36/36, a56 26/26, a57 8/8 + 17/17, spec
   81+7, cond 11+7, p07 --exe OVERALL PASS, par03 216/216, boundary 171/171 +
   7/7, a6 93/93, a19 7/7, a28 45/45, a9 26/26).

## Changes

Branch `agent-35/help-fix12a` (helper; no owner source edits by agent-35; no
edits to main or other agents' branches):

- `8d249e09` / `cfee040d` — merges of `origin/agent-25/fix12a`
  (`c3eaa84a`, then final `91579662`) into my helper branch started from
  `origin/main @ 403e4dd3`. Source/tests/docs equal `91579662`.
- `d9d9d2e5` — merge of `origin/agent-16/help-fix12a @ 1a51af47`
  (`IsFamOverkill` player-busted gate) for independent verification (clean,
  no conflicts).
- Evidence bundle `reports/evidence/fix12a/agent-35/`:
  - `baseline/` (owner final pre-a16: `summary.json`,
    `kismet_probe_digest_a35.json` 22/22, `a16_audit_on_baseline.txt` 26/40,
    all audit JSONs listed above);
  - `a16_patched/` (merged a16 tree: `summary.json`,
    `a35_exe_disasm_a16.txt` 21/21 independent disasm, `a16_audit_patched.json`
    40/40, ctest/test/trace/p20 logs, all audit JSONs);
  - `README.md` provenance and probe-order note.
- This report `reports/helpers/fix12a-agent-35.md`.

## Verification

Environment: Windows RDP `C:\dgps4-a35`; CMake 3.31.6, Ninja, MinGW g++ 14.2.0,
Python 3.12.10, dotnet 11.0.101 (state_probe net10.0), capstone 5.0.9, pefile
2024.8.26; original cache freshly fetched with `python bin\ps4-fetch.py ensure`
(exe sha256 `9c657b78...`, 151,393,064 B).

```powershell
# baseline (owner final 91579662 merged as cfee040d)
cmake -S repo -B work\build-a35-fix12a -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DDG_BUILD_TESTS=ON -DDG_CXX_STANDARD=20 `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe
cmake --build work\build-a35-fix12a -j 6            # 673 steps OK
ctest --test-dir work\build-a35-fix12a -j 4          # 205/205 passed
work\build-a35-fix12a\bin\dg_gameplay_session_tests.exe   # 62/62
work\build-a35-fix12a\bin\dg_scoring_tests.exe            # 17/17
work\build-a35-fix12a\bin\dg_gameplay_session_trace.exe full_round --seed 20261229  # 598/153/84d8b725fc947348
work\build-a35-fix12a\bin\dg_gameplay_session_trace.exe full_round --seed 12345     # 598/153/e8295db5d337a882
work\build-a35-fix12a\bin\dg_playthrough.exe --repo-root repo --out work\a35-fix12a\pt_fix12a
# 770 records / 768 body / 106429 B / sha256 a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77

# fresh original-asset probe + a47 digest
dotnet build repo\tools\gameplay\state_probe\StateProbe.csproj -c Release      # OK, 0 warnings
dotnet run --project repo\tools\gameplay\state_probe -c Release --no-build -- `
  --out C:\dgps4-a35\work\a35-fix12a\state_probe.json `
  --assets "@C:\dgps4-a35\work\a35-fix12a\probe_assets.txt"   # loaded=5 failed=0, 541462 B
python repo\tools\parity\fix12a_agent47_original_kismet_probe.py `
  --probe-json C:\dgps4-a35\work\a35-fix12a\state_probe.json `
  --out C:\dgps4-a35\work\a35-fix12a\a47_probe_digest.json     # 22/22 -> PASS

# original-exe audits (DG_ORIGINAL_EXE set to the shipping exe)
python tools\parity\fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:\dgps4-cache\original --out ...\a52.json   # 42/42 PASS
python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --json-out ...\a53.json --quiet                       # 36/36 PASS
python tools\gameplay\fix12a_agent56_restart_audit.py --repo . --json                                                           # 26/26
python tools\parity\fix12_agent57_overkill_exe_audit.py --json-out ...\a57_exe.json                                             # 8/8 PASS
python tools\parity\fix12_agent57_overkill_branch_audit.py --json-out ...\a57_branch.json                                       # 17/17 PASS
python tools\parity\fix12_script_command_spec.py --repo . --quiet                                                               # 81 script + 7 exe PASS
python tools\parity\fix12_condition_default_probe.py --repo .                                                                   # 11/11 + 7/7 PASS
python tools\gameplay\p07_validate.py --exe                                                                                     # OVERALL PASS (476/476, 111/111, 88/88, 14/14)
python tools\parity\par03_independent_exe_audit.py --exe <exe> --candidate-root . --data-dir analysis\gameplay\extracted\data --out ...  # 216/216 PASS
python tools\parity\par03_boundary_audit.py --harness work\build-a35-fix12a\bin\dg_p16_agent5_scoring_conformance.exe --out ...  # 171/171 + 7/7
python tools\parity\fix12_agent6_coin_flow_order_audit.py --repo . --quiet --json ...\a6.json                                   # 93/93 PASS
python tools\parity\fix12a_agent19_result_command_audit.py --repo . --json-out ...\a19.json --quiet                             # 7/7, 0 mismatches
python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...\a28.json                                                # 45/45 PASS
python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir work\build-a35-fix12a --out ...\a9.json     # 26/26 PASS
python tools\parity\p20_trace_tool.py validate --trace ...\pt_fix12a\trace.jsonl                                                # PASS
python tools\parity\p20_trace_tool.py check-golden --trace ...\pt_fix12a\trace.jsonl --golden analysis\parity\p20_trace_golden.json  # PASS
python tools\parity\p20_agent47_scoring_flow_audit.py --trace ...\pt_fix12a\trace.jsonl --json-out ...\p20_scoring_flow.json    # 79/79 PASS
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build-a35-fix12a --json-out ...\pins.json     # PASS 40 checked 0 stale
python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir work\build-a35-fix12a --runs 2 ... # 818/e11f4bbe..., 63/63 deterministic
python -X utf8 -m unittest discover -s tests\parity -p "test_*.py"                                                              # Ran 407 tests OK (skipped=4)
python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --repo work\a35-fix12a\baseline-src   # 26/40, 14 failed (baseline A/B)

# patched tree = baseline + merge agent-16/help-fix12a 1a51af47 (d9d9d2e5)
python work\a35-fix12a\verify_a16_exe.py C:\dgps4-a35\work\a35-fix12a\a16_exe_disasm_a35.txt   # 21/21 PASS
cmake --build work\build-a35-fix12a -j 4                          # 76 incremental steps OK
ctest --test-dir work\build-a35-fix12a -j 4                       # 205/205 passed
python tools\gameplay\fix12a_agent16_overkill_busted_audit.py     # 40/40 PASS
# direct tests: session 63/63, scoring 18/18, event_runtime 96/96, scoring_ui 11/11, p16_agent29 10/10, bridge all passed
# traces/p20 byte-identical; all audits above re-run green (see reports/evidence/fix12a/agent-35/a16_patched/)
```

Evidence (committed): `reports/evidence/fix12a/agent-35/baseline/` and
`reports/evidence/fix12a/agent-35/a16_patched/` (summary JSONs, probe digest,
independent disasm, test/trace logs, audit JSONs, README).

Failures/limits observed honestly:

- Initial `fix12a_agent57_overkill_exe_audit.py` run failed with missing Python
  modules `capstone` and `pefile`; installed them (`pip install capstone
  pefile`) and re-ran 8/8 PASS.
- `p20_agent31_acceptance.py check-golden` against
  `analysis/parity/p20_trace_golden.json` is a schema mismatch (that tool
  expects its own `dg-p20-acceptance-golden-v1` format); `p20_trace_tool.py
  check-golden`/`validate` and the a47 scoring-flow audit are the applicable
  p20 checks and PASS. No golden was regenerated.
- a47's raw probe sha `8f53290c...` was not reproduced byte-for-byte (same
  541,462 B size, same usmap sha, same 22/22 semantic checks; state_probe
  output depends on asset request order — my request order gave `227a0f90...`,
  sorted order `b1433771...`). All checks and digests that matter are
  identical.
- PS4 console / live hardware capture (live T26/T27 coin flow, double-award
  question) remains **BLOCKED** (no PS4 hardware here). Host-only verification
  claimed.
- Documented residuals unchanged: `AddCoinBattleWin` `Delay(0.5)` is a
  synchronous host grant in the same result tick (comment in
  `apply_battle_result_script_commands`), BustBartender's post-script
  continuation is a host model statically unlinked from @6117 Bust (a47/a25
  reports), double-award unresolved without live capture. I did not find
  further F1/F2 mismatches beyond the agent-16 overkill gate.

## Handoff / Next steps

- Integrator a20: include `origin/agent-16/help-fix12a @ 1a51af47` (one commit
  on owner final `91579662`) in the final `fix12` integration; it merges
  cleanly, fixes the confirmed `IsFamOverkill` player-busted reward mismatch,
  and requires no pin refresh (all pins/traces/golden byte-identical; ctest
  205/205). My branch `agent-35/help-fix12a` (`d9d9d2e5`) contains that merge
  plus this report/evidence and can be used as the verified reference.
- Owner a25: if you refresh `reports/tasks/fix12a.md`, add a16's fix to the
  integrated list (owner report currently predates it) and cite this
  independent original-exe verification; I did not edit owner files.
- Optional cleanup (pre-existing, not introduced here): 10 legacy advisory pin
  tokens reported by `fix12_pin_consistency_audit.py` (docs/tests/tool comments
  with old hashes `571eb369...`, `3a8060...`); they are advisory only and the
  audit verdict is PASS.
- Remaining blocked items need hardware: PS4 build run with T26/T27 coin flow
  capture to resolve the double-award and continuation questions.
