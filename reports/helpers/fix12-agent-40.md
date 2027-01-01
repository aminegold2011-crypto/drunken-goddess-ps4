# fix12 - agent-40 helper report (Round 4: IsFamOverkill player-busted gate probe + independent verification of final tree e4803e4d5; Round 3: F2/BustBartender bIsRecoverCoinFlip gate evidence + a25 0bec5b2a cross-review; Round 2: F6 verification + producer-side writer probe)

## Summary

Helper on task `fix12` (par03 session/result/script mismatches). Four additive
helper rounds are recorded in this report; all make **no production C++ change**
and commit only derived evidence/tools/tests/report text. Round 4 additionally
merges the owner's final tree `origin/agent-20/fix12 @ e4803e4d5` into
`agent-40/help-fix12` so the delivered helper branch carries that final tree
plus additive agent-40 artifacts.

**Round 4 (current): IsFamOverkill player-busted (`byte[+0x120]`) gate -
original-exe pin, live A/B over-award reproduction, and independent
verification of the final owner tree `e4803e4d5` (source tree `168120a5`).**

1. **Original-exe semantics pinned independently.** New deterministic stdlib
   tool `tools/parity/fix12_agent40_isfamoverkill_exe_probe.py` disassembles
   with Capstone (optional dependency, present here) the original Shipping exe
   functions `IsFamOverkill 0x144df26b0` (219 B), `IsBusted 0x144cf8d30` and
   `CalcVictoryCoinReward 0x144ded2b0` (308 B), verifies 20 instruction
   anchors and all 4 direct callers of `IsFamOverkill` in `.text`, and passes
   **32/32 checks**. It proves the recovered gate: overkill is true only when
   Fam excess alcohol `>= max(int[rule+0xec], 1)` (rule default 10) **and**
   the Player DrinkerStatus `byte[+0x120]` is 0 (`0x144df273c
   cmp byte ptr [rdx+0x120],0`; `0x144df2763 test dl,dl; jne 0x144df2779`).
   `CalcVictoryCoinReward` calls it at `0x144ded350` and skips the
   `max(0,int[rule+0xf0] default 5) * excess` bonus when false (`je
   0x144ded3a1`). Derived evidence JSON `isfamoverkill_exe_probe.json` (18,595 B,
   LF, sha256 `325f3f21d4b888ac8b9d1c010fd7a88dda7cd19ad073dd011ef5829bf61ff885`)
   + 9 parity unittests.
2. **Live over-award reproduced on owner tree `af2ddd78`, fixed on both the
   parallel review commit `9480e9de` (agent-21) and the integrated final tree
   `e4803e4d5` (agent-16 `d899995c1`).** My independent host runtime probe
   `isfamoverkill_bustboth_probe.cpp` (compiled against fresh Release builds'
   real `dg_gameplay_session` libraries) drives `Cheer`: on `af2ddd78`
   BustBoth-A (player 10/14+drink40 -> 19/14; Fam 12/6+drink40 -> 21/6; excess
   15) yields `overkill=true excess=15 base=155 coins=155` (illegal +5*15
   bonus; original base is 2*(19+21)=80) -> `MISMATCH_ORIGINAL (fails=1)`.
   Control BustBartender-B (player 1/14, Fam 17/6, excess 11) is 91 on
   baseline and both fixes. On final tree `e4803e4d5` the same probe yields
   BustBoth-A `overkill=false excess=0 base=80 coins=80` and BustBartender-B
   `overkill=true excess=11 base=91 coins=91` -> `MATCH_ORIGINAL (fails=0)`.
   Agent-21's own `overkill_player_busted_probe.cpp`, recompiled by me against
   the final build, gives **23/23 PASS, 0 FAIL**.
3. **Independent verification of final owner head `e4803e4d5` (source tree
   `168120a5`) from a fresh detached worktree and fresh Release Ninja build
   (675 targets, exit 0).** All owner final-report headline claims reproduced:
   `ctest` **206/206 passed** (29.32 s); `dg_gameplay_session_tests.exe`
   **71/71**; `fix12_pin_consistency_audit.py` **PASS, 54 checked, 0
   stale/missing** (10 advisory legacy literals, same class as before);
   par03 boundary **171/171 + 7/7 defect probes (`BOUNDARY_PASS`)**; par03 exe
   audit **216/216**; `p07_validate.py` **PASS** (476/476 vectors, 111/111
   constants, 30/30 dossier); parity `python -m unittest discover` **Ran 410
   tests, OK (skipped=4)**; a16 audit 40/40; a28 45/45; a37 growth-widget
   59/59; a49 72/72; a57 8/8; duplicate DG guard PASS (144 files, 466 tests,
   0 duplicates); lifecycle probe **61/61**; p20 trace 770 records / 106,429 B
   sha256 `a079ce1b...` validate+check-golden+run_parity PASS, determinism 3
   runs identical, agent-31 acceptance 2 runs PASS, `dg_playthrough` twice
   identical, a47 scoring flow 79/79. No owner claim mismatched.
4. **Merge/delivery hygiene.** Merged `e4803e4d5` into
   `agent-40/help-fix12` as a normal merge commit; all 6 conflicts
   (`src/gameplay/main_game_session.cpp`, `src/gameplay/scoring.cpp`,
   `tests/event_runtime/test_event_router.cpp`,
   `tests/scoring_ui/test_scoring_ui.cpp`,
   `tools/gameplay/fix12a_agent28_abort_callback_audit.py`,
   `tools/parity/README.md`) resolved by taking the final-tree version and
   re-adding only my `tools/parity/README.md` row. `git diff e4803e4d5` is
   empty for `src/**`, `tests/gameplay`, `tests/event_runtime`,
   `tests/scoring_ui`, `tests/ps4_app`, `CMakeLists.txt`, and only additive
   files (my report/evidence/tools/tests + agent-21 evidence/report carried
   from Round 3 base) differ. No force-push; only
   `agent-40/help-fix12` modified.
5. **Residuals unchanged and explicit:** PS4 hardware/console parity PENDING
   (0/12, no console run here); `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`,
   `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT` remain BLOCKED; all Round 4
   evidence is static original-exe disassembly + host runtime.

**Round 3 (previous): F2 / BustBartender `bIsRecoverCoinFlip` gate evidence and
cross-review of agent-25's `0bec5b2a`.**

1. **Found the missing writer of the `BustBartender @6117` gate.** A
   `state_probe --scan-refs "bIsRecoverCoinFlip"` scan of all 3,672 cooked
   `Bacchus` packages (0 failed) matches exactly two packages:
   `GA_MainGameState_BustBartender.uasset` (reader, `@6117`) and
   `GA_SkillEffect_RecoverByCoinFlip.uasset` (writer). Fresh probes of
   `GA_SkillEffect_RecoverByCoinFlip.uasset` and
   `BP_SkillEffect_RecoverByCoinFlip.uasset` prove the flag is set `true` in
   `K2_ActivateAbility @27` (`PreloadCoinFlipAssets @27`, subsystem read `@39`,
   `EX_LetBool EX_True() -> bIsRecoverCoinFlip @69` on
   `BCS_MainGameSubsystem`) and set `false` in `K2_OnEndAbility @107`
   (`EX_LetBool EX_False() @137 -> ReleaseCoinFlipAssets @10`), while the skill
   effect BP grants + activates the GA once through
   `MainGameDirector.AbilitySystem` (`K2_GiveAbilityAndActivateOnce @69`).
2. **Confirmed a real mismatch in agent-25's delivered F1+F2 (`0bec5b2a`).**
   `BustBartenderState::on_enter` shows `WB_CoinFlip` and records `coin_flip_ui`
   on **every** entry (`src/gameplay/main_game_session.cpp` lines 2116-2120),
   but the original creates `WB_CoinFlip_C` only on the
   `bIsRecoverCoinFlip == true` `Start CoinFlip` branch (`@6153 -> @7297 ->
   @7160 push 7170 -> @7165 jump 4963`). The default false branch takes
   `@6168 localcall Bust -> MarkFamWon @4349 -> one RunScriptAsync @4546 ->
   PopExecutionFlow @4962` and never falls into `@4963`. This agrees with and
   extends agent-46's correction of agent-23's probe (a46: `@4962` ends Bust);
   agent-23's probe check `wb_coinflip_shown_at_entry` is stale, so a25's F2
   8/8 pass on that probe includes one wrong expectation.
3. **Independent reproduction of a25 `0bec5b2a`.** Fresh detached worktree +
   Release Ninja build (660/660 targets, exit 0), `ctest` **198/198 passed**
   in 21.51 s, and agent-23's 36-check lifecycle probe (`9e66866d`) on that
   build: **30/36** (`f1_f7_bustboth_t27 6/6`, `f2_bustbartender_t26 8/8`,
   `f2_bustbartender_t26_fam_already_won 8/8`, `f5_gameover 6/8`,
   `f7_ending_01 2/6`), matching a25's report.
4. **Deliverables.** Deterministic tool
   `tools/parity/fix12_agent40_recover_coinflip_probe.py` (22/22 invariant
   checks), parity unittest (8 tests OK), derived evidence JSONs under
   `reports/evidence/fix12/agent-40/` (`probe_ga_...`, `probe_bp_...`,
   `scan_recover_coinflip.json`, `recover_coinflip_gate.json`,
   `scan_recover_skill_refs.json`, `probe_a23_lifecycle_on_a25_0bec5b2a.json`).
   Static CFG only; live runtime capture of when the RecoverByCoinFlip skill is
   granted stays **BLOCKED** (`B_RUNTIME_CAPTURE`), double-award stays BLOCKED,
   PS4 console PENDING.

**Round 2 (previous): F6 independent verification + producer-side flag-writer
probe and post-reset outcome table** (based on `origin/agent-22/help-fix12` @
`bfffe9f8`):

1. **Independent verification of `bfffe9f8`** - fresh Release Ninja build of the
   branch (`BUILD_EXIT=0`) and full `ctest` **198/198 passed** in 24.06 s
   (`CTEST_EXIT=0`).
2. **Producer-side F6 probe** - deterministic stdlib tool
   `tools/parity/fix12_agent40_retry_writers_probe.py` pinning from the original
   Shipping exe the `.rdata` name/thunk entries of the seven subsystem methods
   involved, all subsystem flag-writer sites feeding the F6 reader, the only
   `+0x3f0` writer (`0x144e134b7`) and its exact direct xrefs, the
   progress-object decoy writes, `.pdata` chunk chains and a Capstone write
   audit, plus a 16-case static post-`ResetProgressForNewGame` ->
   `GetRetryOpenLevelOptions` outcome table.
3. **Evidence + tests + docs** - pinned evidence JSON/disasm/stdout, parity
   unittest (10 tests), U16/blocker/G10 wording updates. Residual truth limits
   are kept explicit: no live original runtime capture (`B_RUNTIME_CAPTURE`),
   no recovered gameplay names for `+0x1b0/+0x1b4/+0x1b6/+0x1c8`,
   `ShowGrowthScreenLeftOnly` (`B_SHOW_GROWTH_LEFT`) still unresolved, no PS4
   console run.

## Findings

### Round 4 (current) - IsFamOverkill player-busted gate and final tree `e4803e4d5`

Original cache verified: exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
151,393,064 B sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
ImageBase `0x140000000`.

**1. Why the owner final changed during review.** When Round 4 started,
`origin/agent-20/fix12` was at `af2ddd78`; while I was verifying, owner a20
pushed a new final head `e4803e4d5` (`git log --oneline af2ddd78..e4803e4d5`
shows a16 `d899995c1` player-busted fix, a14 `09c15c506`/`f10484ec7`, a6
`f836e2513`, a37 `508a1489`/`168120a5f` growth-widget wiring, a49 `74d26195a`,
a2 `6044f36c8`, a28 pins `7b226b2d2`, a23 probe `bcf7e3ac5`, evidence
`3df1cfeec`, report `e4803e4d5`). Agent-21's parallel preview commit
`9480e9de` is **not** an ancestor of `e4803e4d5`; the integrated fix is
agent-16's `d899995c1`, which implements the same semantics (verified by source
inspection and live probe below). I therefore keep my A/B of `af2ddd78` vs
`9480e9de` as background evidence and independently verified the actual final
tree `e4803e4d5` from scratch.

**2. Original-exe proofs (`tools/parity/fix12_agent40_isfamoverkill_exe_probe.py`).**
Command:
`python -X utf8 tools\parity\fix12_agent40_isfamoverkill_exe_probe.py --out reports\evidence\fix12\agent-40\isfamoverkill_exe_probe.json`
-> `fix12 agent-40 IsFamOverkill original-exe probe: 32/32 checks passed`
(`is_fam_overkill=0x144df26b0 size=219 anchors=20 callers=4`). Pinned facts
(Capstone, verified against raw bytes):
- `IsFamOverkill 0x144df26b0`: `0x144df26f5 call GetExcessAlcohol 0x144daa4d0`
  on Fam status `[subsys+0xb8]->+0x340`; `0x144df270d..0x144df2724` margin =
  `max(int[rule+0xec], 1)` (rule null default 10); `0x144df273c cmp byte ptr
  [rdx+0x120],0` on Player status `[subsys+0xb0]->+0x340`;
  `0x144df2745 mov dl,1` when non-zero; `0x144df275f cmp esi,eax; jl false`
  (excess < margin); `0x144df2763 test dl,dl; jne 0x144df2779` -> false;
  `0x144df2767 mov al,1`. So **busted player (`byte[+0x120] != 0`) disables
  Fam overkill**.
- `IsBusted 0x144cf8d30` reads `byte ptr [rcx+0x120]` at `0x144cf8d45` (leaf
  thunk, no `.pdata` entry).
- `CalcVictoryCoinReward 0x144ded2b0` calls `IsFamOverkill` at `0x144ded350`
  (`0x144ded355 test al,al; je 0x144ded3a1` skips bonus); base =
  `(fam[+0x124]+player[+0x124])*mult` default 2, bonus =
  `max(0,int[rule+0xf0] default 5) * excess`.
- Exactly 4 direct callers of `IsFamOverkill` in `.text`: `0x144d2398e`
  (in `0x144d23970` thunk), `0x144d9156e` (in `0x144d91550` wrapper),
  `0x144ded350` (`CalcVictoryCoinReward`), `0x144df7f66` (in `0x144df7ef0`
  composite predicate).
- Evidence JSON 18,595 B sha256
  `325f3f21d4b888ac8b9d1c010fd7a88dda7cd19ad073dd011ef5829bf61ff885`
  (regenerated after updating `port_mapping` to name `9480e9de` (a21),
  `d899995c1` (a16) and final source tree `168120a5`); unittest file
  `tests/parity/test_fix12_agent40_isfamoverkill_probe.py` (9 tests) pins it
  and re-runs the live exe to byte-identical output.

**3. Confirmed OPEN bug on `af2ddd78` (reproduced live).** Probe source
`reports/evidence/fix12/agent-40/isfamoverkill_bustboth_probe.cpp` compiled by
`compile_probe.py` against each tree's headers + `build-*/lib/*.a`:
- `af2ddd78` (baseline): `[BustBoth-A] outcome=BustBoth player=19/14 fam=21/6
  excess=15 score=40 coin_delta=155 coin=160` with trace `overkill=true
  excess=15 margin=10`, `victory_coin|BustBoth|base=155 coins=155`,
  `add_coin|BustBoth|amount=155 coin=5->160`, `overkill_ok=0 base_ok=0`,
  `a40_bustboth_probe: MISMATCH_ORIGINAL (fails=1)`. `[BustBartender-B]` is
  `overkill=true excess=11 base=91 coins=91 coin=5->96` (matches original
  2*(1+17)+5*11 = 91).
- `9480e9de` (agent-21 preview): BustBoth-A `overkill=false excess=0 base=80
  coins=80`, BustBartender-B 91, `MATCH_ORIGINAL (fails=0)`.
- `e4803e4d5` (final, fresh `build-final`): identical
  `MATCH_ORIGINAL (fails=0)`; BustBoth trace shows `overkill=false` with
  `excess=15 margin=10` reported for audit but overkill false because
  `isBustedPlayer=true`, and `victory_coin|BustBoth|base=80 coins=80`; coin
  5->85.
- Agent-21's probe `overkill_player_busted_probe.cpp` recompiled against
  `wt-final`/`build-final` -> `23/23 PASS, 0 FAIL`.
Thus `base=(19+21)*2=80`, `bonus=0` vs erroneous `80+5*15=155` on baseline;
control case 91 unchanged.

**4. Independent verification of final tree `e4803e4d5` (`wt-final` detached
@ `e4803e4d5`, `build-final`).** Fresh configure + `ninja -C build-final -j 4`
-> exit 0, 675 targets. Full evidence snapshot in
`reports/evidence/fix12/agent-40/final_tree_verification.txt` (6,514 B,
sha256 `3fe56e4e7d3652e6e14f7a0b30bbbc5388f455bec84abaea5d6cefa6a1e3292f`):
- `ctest`: `100% tests passed, 0 tests failed out of 206`, 29.32 s.
- `dg_gameplay_session_tests.exe`: `Summary: 71/71 tests passed, 0 failed
  checks`.
- `fix12_pin_consistency_audit.py --repo-root wt-final --build-dir
  build-final`: `verdict=PASS`, `pins: 54 checked, 0 stale/missing`; r15
  full_round hashes unchanged (`84d8b725fc947348` seed 20261229,
  `e8295db5d337a882` seed 12345); p20 trace `records=770 body=768 bytes=106429
  sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`;
  10 advisory legacy pin literals remain outside refreshed files (same
  informational list as owner evidence: docs/parity_playthrough.md:26,
  test_fix12_agent20_r23_bridge.cpp, test/tool pin audit legacy literals).
- `par03_boundary_audit.py`: `vectors=171 checks=178 boundary=171/171 pass
  (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS` (M1/M2/M3/M6
  1 each, M5 3).
- `par03_independent_exe_audit.py`: `checks=216 passed=216 failed=0
  verdict=PASS`.
- `tools/gameplay/p07_validate.py`: `[data] hashes 5/5 PASS`, `[vectors]
  476/476 PASS units=30`, `[dossier] items 30/30 ... PASS`, `[constants]
  111/111 PASS`, `OVERALL PASS`.
- helper audits on `wt-final`: a16 `40/40 checks passed, 0 failed`; a28
  `45/45 checks passed`; a37 `59/59 checks passed, 0 failed`; a49 `72/72
  checks passed` `VERDICT: PASS`; a57 overkill exe audit `checks=8 passed=8
  failed=0 verdict=PASS`; `check_duplicate_dg_tests.py` -> `files_scanned=144
  total_tests=466 distinct_names=466 duplicates=0 RESULT PASS`.
- p20/playthrough: `p20_trace_tool.py validate` PASS (770 records, 106,429 B,
  sha256 `a079ce1b...`); `check-golden` PASS; `run_parity.py validate` VALID
  (770 records, same sha256); `dg_playthrough.exe --repo-root wt-final` run
  twice -> `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load
  sha256=a079ce1b...`; `p20_trace_tool.py determinism` -> `PASS determinism
  runs=3 identical=true`; `p20_agent31_acceptance.py run --runs 2` -> PASS,
  traces identical (`a079ce1b...`, 106,429 B); `p20_agent47_scoring_flow_audit.py`
  -> `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions
  conform)`.
- parity python unittest discover on `wt-final`: `Ran 410 tests in 399.743s`,
  `OK (skipped=4)`.
- lifecycle probe (`tools/gameplay/fix12_lifecycle_probe/run_probe.ps1
  -BuildDir build-final -CandidateRoot wt-final`): summary
  `{"checks":61,"passed":61,"failed":0}`.
- Docs count grep: `docs/parity_playthrough.md` now says 770 records / 768
  body / 596 events / 106,429 B, consistent with traces.

**5. Owner final-report claim reproduction.** Reproduced exactly: final source
tree identity `168120a5` = commit `508a14892` tree (verified via `git rev-parse
508a14892^{tree}` / `git show -s`), ctest 206/206, session 71/71, pins 54/0,
parity unittest 410 OK, lifecycle 61/61, a37 growth-widget wiring (new
`src/gameplay/growth_widget_state.h`, `main_game_session.cpp` handling
`ShowGrowthScreen`/`ShowGrowthScreenLeftOnly`/`ShowLevelUp`, event_router
payload text keys, runtime_engine routing; a37 tool 59/59 and
`gameplay.fix12_agent37_growth_widget` in ctest), a16 audit 40/40, a49 72/72,
a28 45/45, duplicate guard PASS, docs counts fixed. No owner claim tested here
contradicted the tree.

**6. Residuals (unchanged, not claimed fixed).** PS4 hardware/console parity
remains PENDING (0/12) - no console run on this host; `B_RUNTIME_CAPTURE`
(live original runtime captures), `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`,
`B_SHOW_GROWTH_LEFT` remain BLOCKED. All Round 4 verification is host
Release build + static original-exe disassembly.

### Round 3 (previous) - F2/BustBartender `bIsRecoverCoinFlip` gate (original Kismet evidence)

Original cache verified: exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
151,393,064 B sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

**1. Package reference scan (`bIsRecoverCoinFlip`).**
Command (from `repo/`, Release build of `tools/gameplay/state_probe`, CUE4Parse
1.2.2.202612, `GAME_UE5_8`):
`dotnet run --project tools\gameplay\state_probe -c Release --no-build -- --scan-refs "bIsRecoverCoinFlip" --out <tmp>\scan_recover_coinflip.json`
-> `[scan-refs] done: scanned=3672 failed=0 matching=2`. Matches (committed
`scan_recover_coinflip.json`, 643 B, sha256
`49710105d5bf2d2cc83e0aca6a4049f99db11dbd31f87dc9e0051009623c5ef5`,
`matched_imports: []`):
- `Bacchus/Gameplay/MainGame/SkillItem/Skill/Ability/GA_SkillEffect_RecoverByCoinFlip.uasset`
- `Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset`

A supplementary scan for
`"BP_SkillEffect_RecoverByCoinFlip|GA_SkillEffect_RecoverByCoinFlip"` over the
same 3,672 packages (0 failed) matches only those two defining packages
(`matched_imports: []`; `scan_recover_skill_refs.json`, 1,494 B, sha256
`431f21828f2f79e3413b99a382a5976f3e10df1f94a81b9913f01f99446b5999`).
No external package references the skill-effect BP/GA by name in the static
cooked-package scan, so the runtime grant sighting stays under
`B_RUNTIME_CAPTURE` (the skill item/event that activates it was not found
statically; do not invent one).

**Line endings note.** `state_probe` writes JSON with CRLF on Windows, but
`.gitattributes` (`* text=auto eol=lf`) stores committed JSON as LF. The
committed copies below are LF-normalized; sizes/sha256s are the committed
LF bytes pinned by the tool and tests. (Pre-commit CRLF work copies:
`scan_recover_coinflip.json` 668 B `4095136c...d2d8fe`,
`scan_recover_skill_refs.json` 1,533 B `6e2f578e...3d57f`,
`probe_ga_...json` 11,583 B `c3ba45ee...f499576`,
`probe_bp_...json` 9,619 B `68aaa62b...c1eac15`.)

**2. `GA_SkillEffect_RecoverByCoinFlip.uasset` probe.**
Command:
`dotnet run --project tools\gameplay\state_probe -c Release --no-build -- --out <tmp>\probe_recover_coinflip.json --assets "Bacchus/Gameplay/MainGame/SkillItem/Skill/Ability/GA_SkillEffect_RecoverByCoinFlip.uasset"`
-> `exports=5 functions=3 widgets=0`, loaded=1 failed=0, 11,583 chars
(CRLF output); committed LF file
`probe_ga_skill_effect_recover_by_coinflip.json` 11,368 B, sha256
`5d657060d70efadf9b8d4848710da2c10eb356609154bbc48edeccdff7c29316`.
Exports:
`GA_SkillEffect_RecoverByCoinFlip_C`, `ExecuteUbergraph_...` (12 statements),
`K2_ActivateAbility`, `K2_OnEndAbility`, CDO.

- Stubs: `K2_ActivateAbility @0` calls `ExecuteUbergraph(EntryPoint=27)`;
  `K2_OnEndAbility @18` stores `bWasCancelled` and calls
  `ExecuteUbergraph(EntryPoint=107)`.
- `@0 EX_ComputedJump(EntryPoint)` (shared prologue).
- **Activate path `@27`**:
  `@27 EX_CallMath BCS_CoinFlipAssetLibrary:PreloadCoinFlipAssets`
  -> `@39 EX_LetObj GetWorldSubsystem(Class'/Script/Bacchus.BCS_MainGameSubsystem')`
  -> local `CallFunc_GetWorldSubsystem_ReturnValue_1`
  -> `@69 EX_LetBool EX_True()` to property `bIsRecoverCoinFlip`
  (`EX_Context` with `EX_InstanceVariable` resolved owner
  `Class'/Script/Bacchus.BCS_MainGameSubsystem'`,
  `ObjectExpression=... CallFunc_GetWorldSubsystem_ReturnValue_1`,
  `RValuePointer ... Path:[bIsRecoverCoinFlip]`)
  -> `@102 EX_Jump CodeOffset=175` -> `@175 EX_Return`, `@177 EX_EndOfScript`.
- **EndAbility path `@107`**:
  `@107 EX_LetObj GetWorldSubsystem(BCS_MainGameSubsystem)`
  -> `@137 EX_LetBool EX_False()` to the same property
  (`ObjectExpression=... ReturnValue`)
  -> `@170 EX_Jump CodeOffset=10` -> `@10 EX_CallMath
  BCS_CoinFlipAssetLibrary:ReleaseCoinFlipAssets` -> `@22 EX_Jump 175`
  -> return.
- Exactly two writes to the flag exist in the GA ubergraph: `@69 = true` and
  `@137 = false`. So `bIsRecoverCoinFlip` is true only while the
  `RecoverByCoinFlip` ability is active.

**3. `BP_SkillEffect_RecoverByCoinFlip.uasset` probe.**
Command:
`dotnet run --project tools\gameplay\state_probe -c Release --no-build -- --out <tmp>\probe_skill_recover.json --assets "Bacchus/Gameplay/MainGame/SkillItem/Skill/BP_SkillEffect_RecoverByCoinFlip.uasset"`
-> `exports=4 functions=2 widgets=0`, loaded=1 failed=0, 9,619 chars
(CRLF output); committed LF file
`probe_bp_skill_effect_recover_by_coinflip.json` 9,448 B, sha256
`03fb5daae676bf663606eaee9ec950564d89299beeeac093c251c67822a4c31c`.
Exports:
`BP_SkillEffect_RecoverByCoinFlip_C`, CDO, `Activate`, `ExecuteUbergraph_...`
(9 statements).

- `Activate @0 -> ExecuteUbergraph(EntryPoint=29)`.
- `@29 EX_FinalFunction BC_S_InstancedObject:Activate`
  -> `@39 GetWorldSubsystem(BCS_MainGameSubsystem)`
  -> `@69 EX_Let = AbilitySystemComponent:K2_GiveAbilityAndActivateOnce(
  BlueprintGeneratedClass'.../GA_SkillEffect_RecoverByCoinFlip.GA_SkillEffect_RecoverByCoinFlip_C',
  EX_IntConst(0), EX_IntConst(-1))` whose object expression walks
  `BCS_MainGameSubsystem.MainGameDirector` (`BCS_MainGameDirector.AbilitySystem`)
  -> `@182 EX_Jump CodeOffset=10` -> `@10 EX_VirtualFunction OnEnd`
  -> `@24 EX_Jump 187` -> return.
- So the skill effect BP grants and activates `GA_SkillEffect_RecoverByCoinFlip_C`
  once per activation; the `true`/`false` flag lifetime is owned by that GA
  (`@69`/`@137`).

**4. Combination with agent-46's `GA_MainGameState_BustBartender` digest**
(`agent-46/help-fix12 @ 57f09135`; committed LF blobs: probe 250,855 B
sha256 `6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334`,
digest JSON 122,418 B sha256
`65fde078a8adecb654e4fb53e8663512c0e6e241a7d1ddbc035c4be75ceca276`,
334 statements / 26 roots; a46's report pins the CRLF work-copy hashes
`d61d3ba2...` / `78ea9829...`, see peer-review note below):

- `K2_ActivateAbility @6087` reads the subsystem, then
  `@6117 EX_JumpIfNot bIsRecoverCoinFlip -> 6168`:
  - **false (default)** -> `@6168 localcall Bust` (`Bust @6909 -> jump 6183 ->
    jump 4319`) -> `@4349 MarkFamWon()` -> `@4391 Temp_bool` ->
    `@4410 CS_EVENT_010_00` / `@4429 CS_Battle_Win` / `@4448 empty
    CBS_ScriptArgs` -> `@4546 RunScriptAsync(EX_SwitchValue(false ->
    CS_Battle_Win, true -> CS_EVENT_010_00))` -> binds
    `@4670/@4734/@4798/@4862` (callbacks `@4239/@4259/@4279/@4299` are
    2-statement no-op `LetObj + PopExecutionFlow` stubs) -> `@4926 Activate`
    -> `@4962 PopExecutionFlow` (returns; **`@4963` is never reached**).
  - **true** -> `@6153 localcall Start CoinFlip` (`@7297 -> @7160 push 7170`
    -> `@7165 jump 4963`) -> `@4963 Create WB_CoinFlip_C` -> `@5016 store` ->
    `@5035 AddToViewport(0)` -> `@5072 pop` -> `@7170 bind OnPressed_Event` ->
    `@7193 AddMulticastDelegate` -> `@7234 pop`.
- `OnPressed_Event @7235`: `WB_CoinFlip.RemoveFromParent @7235`, clear
  `WB CoinFlip @7271`, `localcall Result @7282` -> `Result @7155 -> @6914
  push 6959` -> `@6919 RandomBool` -> `@6939 CoinFlip Result` -> `@6958 pop`
  -> `@6959 Create WB_CoinFlipResult_C` -> `@7012 SetBoolPropertyByName IsFront`
  -> `@7053 AddToPlayerScreen` -> `@7100 Delay(2.0 s) resume@15` -> pop
  `@7154`.
- Resume `@15`: `RemoveFromParent @15` -> `@51 JumpIfNot CoinFlip Result ->
  830`:
  - **false** -> `@830 localcall Bust` (same `MarkFamWon` + one script flow).
  - **true** -> `@65 GetWorldSubsystem` -> `@95 Shuffle(false)` -> glass
    `Restart` loop `@150..@1293` (objcall Restart `@793`) -> `@875
    SendGameplayEventToAll(Bacchus.Event.Turn.End)` -> `@1088
    GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_ChoiseSkillItem_C)`
    -> `@1278 K2_EndAbility`.

**5. Cross-review of agent-25 `0bec5b2a`**
(`origin/agent-25/help-fix12`, base owner `e2019bb3`; `src/gameplay/main_game_session.cpp`
lines 2091-2153):

- **Confirmed mismatch - unconditional `WB_CoinFlip` (lines 2116-2120).**
  `BustBartenderState::on_enter` calls
  `presentation->show_widget("WB_CoinFlip")` and records
  `coin_flip_ui "WB_CoinFlip Create @4963 -> AddToViewport(0) @5035"` on every
  entry. The original reaches `@4963` only on the `bIsRecoverCoinFlip == true`
  `Start CoinFlip` branch; the default false path (`Bust @6909 -> ... ->
  @4962 PopExecutionFlow`) shows no coin-flip widget. The comment at lines
  2097-2100 itself names the `@6117` gate but the code has no gate. Fix:
  gate the widget/record on a `bIsRecoverCoinFlip` state (default false;
  true only while GA_SkillEffect_RecoverByCoinFlip is active per `@69`/`@137`).
- **Confirmed mismatch - a23 probe expectation.**
  `wb_coinflip_shown_at_entry` (`expected=show_widget WB_CoinFlip after
  RunScriptAsync Activate (Create @4963, AddToViewport @5035)`) is stale vs
  a46's `@4962` pop proof and my writer evidence; a25's F2 8/8 passes that
  stale check. Do not treat 8/8 as proof of correct widget gating.
- **Open/mismatch - continuation model (lines 2125-2153).** a25 applies
  `plan_battle_coin_flow` commands and then records `Delay=3.000000
  SkipOffset=1367` / `Out Coin UI -> OnPressedAccept`, broadcasts
  `Turn.End @875` and transitions to `ChoiseSkillItem` from the
  `RunScriptAsync` completion callback. Original callbacks are no-ops
  (`@4239/@4259/@4279/@4299`), `Delay(3.0) @1687 -> resume @1367` and `Out Coin
  UI @1485 -> OnPressedAccept @1521` live in the `PopCoin @8364` chain
  (`@8364 -> @8482 Pop Coin UI -> @8518 Delay(0.5) -> @1536 -> @1596
  CalcVictoryCoinReward -> @1646 AddCoin -> @1687 Delay(3.0) -> @1367 Out Coin
  UI -> @1521 OnPressedAccept -> @2359/@2389 SearchMode.Start(true,false) ->
  @2423 K2_EndAbility`), and `Turn.End @875` + `ChoiseSkillItem @1088` +
  `K2_EndAbility @1278` sit on the `CoinFlip Result == true` resume branch.
  Waiting for the callback / using it to drive `ChoiseSkillItem` is a
  port-harness choice, not recovered original control flow.
- **Open question - script selection label (lines 2109-2115).** a25 selects
  `CS_EVENT_010_00` when pre-state `fam_won==true`, else `CS_Battle_Win`, and
  records `MarkFamWon=<pre-state>`. The original switches on the bool returned
  by `MarkFamWon()` (`@4349 -> @4391 -> @4546`). The native `MarkFamWon`
  return semantics were not decoded in this slice; do not claim the label/choice
  is proven until the native return value is recovered (`B_BP_BYTECODE` /
  runtime native evidence).
- **Already covered by peers (not duplicated here).** agent-4 claimed (chat
  07:42Z) `award_victory_coin` line 2020 `play_sequence("CurveFloat_WinItemDrop")`
  on every award (original `TimelineFloat @3758` is inside uncalled
  `Start Select Reward Item @7302`) and `HideCoinUI` -> `hide_widget("WB_MainGame")`
  line 2054 (original `objcall Out Coin UI` on `WB_MainGame_C @1485`).
  Coordinator/owner should reconcile both with a25/a4/a30.
- **F1/BustBoth (T27) reproduced OK.** a25 `BustBothState` lines 2166-2220:
  deferred `CS_Battle_Draw` completion -> `plan_battle_coin_flow` ->
  `apply_battle_result_script_commands` (AddCoinBattleWin -> HideCoinUI ->
  RestartMainGame -> StartGamePhase) -> `BustBoth` to `Start` T27. Matches the
  decoded command order and a23's probe F1 6/6.

**6. Peer-review note - a46 branch test fails on a clean LF checkout**
(`agent-46/help-fix12 @ 57f09135`, not my file; flagged to a46 in #fix12).
In a sparse detached worktree checked out from `57f09135` (with the
repo's `.gitattributes` `* text=auto eol=lf`), the committed blobs are LF:
`state_probe_bust_bartender.json` 250,855 B sha256 `6b35090c...`,
`bust_bartender_cfg_digest.json` 122,418 B sha256 `65fde078...`.
`python -m unittest discover -s <wt>\tests\parity -p
test_fix12_agent46_bust_bartender_cfg.py` -> `Ran 8 tests ... FAILED
(failures=2)`: `test_probe_and_digest_pins`
(`'6b35090c...' != 'd61d3ba2...'`) and
`test_digest_regenerates_byte_identical` (tool writes CRLF on Windows via
text-mode default while committed digest is LF). Because a46's report and
test pin the CRLF working-copy hashes, that branch's evidence tests do not
pass on a fresh checkout/CI. Suggested fix for a46: write JSON/MD with
`newline="\n"` (or `bytes`), regenerate the digest, and re-pin the LF
hashes. My own Round 3 evidence was normalized to LF and re-pinned, and
its tests were re-run in a clean detached worktree of this commit. (a2's
combined candidate `agent-2/help-fix12 @ cebc9b0f`, chat 08:01Z, already
LF-normalizes the a46 tool/pins; the repro above documents raw `57f09135`.)

### Round 2 (previous) - F6 independent verification and writer probe

### A. Baseline verification of `bfffe9f8` (agent-22 F6 implementation)

- Config: `cmake -S C:\dgps4-a40\repo -B C:\dgps4-a40\work\f6-a40\build -G Ninja
  -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe
  -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe`.
- Build: `cmake --build C:\dgps4-a40\work\f6-a40\build -j` -> `BUILD_EXIT=0`.
- Tests: `ctest --test-dir C:\dgps4-a40\work\f6-a40\build -j 8
  --output-on-failure` -> `CTEST_EXIT=0`, `100% tests passed, 0 tests failed
  out of 198` (24.06 s).
- The a22 reader byte anchors (`0x144e65a70..0x144e65be6`) and host policy
  (`SessionContext::retry_*`, `challenge_choice_only` forcing the challenge
  flag, `rec_scoring::get_retry_open_level_options`) reproduce what this
  helper's independent original-exe analysis found; no delta was found in the
  F6 reader precedence.

### B. Original exe pins (writer probe)

- Exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  — 151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
  `0x140000000` (all matched by the probe).
- Probe result (`PROBE_EXIT=0`): `named_entries=7/7 byte_anchors=115/115
  call_checks=19/19 pdata_chunks=9/9 xrefs=10/10
  writer_scan=CHECKED(10/10 funcs)`; `writer_sites=35 decoy_writes=15
  outcome_rows=16 outcome_counts={"": 8, "From=Continue?": 2,
  "From=NewGame?": 6}`; `probe_canonical_sha256=bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`.
- Evidence files (`reports/evidence/fix12/agent-40/`):
  - `retry_writers_probe.json` — 79,921 B, sha256 `0f55aab7ef85077eee2a2ad38cefa45990c81353c64adf698bd6a64aa98f34ff`
  - `retry_writers_disasm.txt` — 121,981 B, sha256 `bfecbb2ea1fdd9c96ca6447b4968f018a639518274dbb069eefc1b4557b8745d`
  - `retry_writers_probe_stdout.txt` — 929 B, sha256 `9ccc106dc6339c2e4c8eee0e20bb1e2cd937f0854dd36fed8ad2e0b1a9e2d6c3`

### C. Named `.rdata` name/pointer entries and thunks (confirmed from exe bytes)

Each listed entry `(name_ptr, thunk_ptr)` is 16 B; each thunk is 43 B with the
pattern `40 53 48 83 ec 20 48 8b 42 20 45 33 c9 48 85 c0 49 8b d8 41 0f 95 c1
49 03 c1 4c 89 4a 20 e8 <rel32> 88 03 48 83 c4 20 5b c3` (call at thunk+0x1e):

| Name | Entry VA | Thunk VA | Call site -> target |
| --- | --- | --- | --- |
| `AsyncSaveData` | `0x1479193d0` | `0x144d1c540` | `0x144d1c55e` -> `0x144e06500` (stub `mov dl,1; jmp 0x144e06510`; impl `0x144e06510..0x144e06a1e`) |
| `DeleteSaveData` | `0x147919430` | `0x144d1d8a0` | `0x144d1d8be` -> `0x144e09660` (`.pdata` 4 chunks `0x144e09660..0x144e09776`) |
| `PrepareChallengeContinueFromTitle` | `0x1479199d0` | `0x144d26330` | `0x144d2634e` -> `0x144e0df20` |
| `PrepareChallengeNewGameFromTitle` | `0x1479199e0` | `0x144d26360` | `0x144d2637e` -> `0x144e0e010` |
| `StartChallengeFromTitle` | `0x147919b90` | `0x144d26360` | same thunk -> `0x144e0e010` |
| `PrepareNormalContinueFromTitle` | `0x1479199f0` | `0x144d26390` | `0x144d263ae` -> `0x144e0e300` |
| `ResetProgressForNewGame` | `0x147919aa0` | `0x144d273e0` | `0x144d273fe` -> `0x144e106f0` (`.pdata` 9 chunks `0x144e106f0..0x144e1153a`) |

### D. Subsystem flag writers (confirmed static control flow)

All 35 subsystem writer sites and 15 decoy writes are pinned by raw byte
anchor in the probe; the optional Capstone audit independently disassembled
every flag-offset memory operand in 10 functions and matched the expected
write-VA set (50 writes / 66 reads total; `cmp`/`test` classified as reads,
only `mov`-family with memory destination as writes):

- **`+0x3f0` has exactly one writer: `0x144e134b7`**
  (`40 88 ab f0 03 00 00` = `mov byte[rbx+0x3f0],bpl`), with a same-value
  short circuit at `0x144e13444` (`movzx eax,byte[rcx+0x3f0]`) and guard
  `0x144e13428` (`cmp byte[rcx+0x419],0`). It first calls the clear helper
  `0x144e08ae0` at `0x144e134b2`. Exact direct rel32 xrefs to `0x144e13420`
  (3): `0x144e0dfe8` `call` (`dl=1` at `0x144e0dfe3`,
  `PrepareChallengeContinueFromTitle`), `0x144e0e049` `call` (`dl=1` at
  `0x144e0e044`, `PrepareChallengeNewGameFromTitle`/`StartChallengeFromTitle`),
  `0x144e0e3c5` `jmp` (tail, `dl=0` at `0x144e0e3b6`,
  `PrepareNormalContinueFromTitle`). `PrepareChallengeNewGame` also calls the
  challenge reset helper `0x144e0e970` at `0x144e0e055` and `AsyncSaveData`
  impl `0x144e06510` with `dl=0` at `0x144e0e063`.
- **`ResetProgressForNewGame 0x144e106f0` never writes `+0x3f0`.**
  - Challenge branch: `0x144e10711` `cmp byte[rdi+0x3f0],1` -> `0x144e10727`
    `jmp 0x144e0e970`. Helper `0x144e0e970` (guard `cmp [rbx+0x3f0],1`,
    `cmp [rbx+0x419],al`, progress object present) calls clear helper
    `0x144e08ae0` at `0x144e0e9f2`, then sets `+0x1d4=1` (`0x144e0eaf5`),
    `+0x41a=1` (`0x144e0eb0c`). Clear helper `0x144e08ae0` zeroes
    qword `+0x1b0` (covers `+0x1b0..+0x1b7`), `+0x1b8`, `+0x1c8`, `+0x1c0`,
    `+0x1d4`, `+0x41c`.
  - Blocked early exit: `0x144e1072c`/`0x144e10739` test `+0x418`/`+0x419`;
    nonzero returns 0 at `0x144e1152d` with no flag writes.
  - `dword[+0x1b0] != 0`: `0x144e10750` clears word `+0x1b6` (`+0x1b6/+0x1b7`),
    `0x144e1075a` clears `+0x1b8`, `0x144e10761` clears qword `+0x1c8`,
    `0x144e10768` clears `+0x1b0`, then calls `0x144e0e090` at `0x144e1076e`.
    Helper `0x144e0e090` bounds-checks the value (lower `cmp edx,1` at
    `0x144e0e0bd`; upper `cap=[cap+0x120]`, `cmovl` floor 1 at `0x144e0e0e7`,
    `jg` exit at `0x144e0e0ec`); on success sets `+0x41c=1` (`0x144e0e2a0`),
    `+0x1d4=1` (`0x144e0e2a7`), `+0x41a=1` (`0x144e0e2be`); on bounds fail
    returns 0 with no flag writes.
  - Continue-accept: `0x144e10788` tests `+0x1b6`, `0x144e10795` loads
    qword `+0x1c8`, `0x144e107d9` `test eax,0x10200000`; when all pass,
    `0x144e107f5` sets word `+0x1b6 = 0x0100` (`+0x1b6=0`, `+0x1b7=1`),
    `0x144e107fe` clears `+0x1d4`, `0x144e10805` clears `+0x1b5`,
    `0x144e1080c` clears `+0x1b8`, `0x144e10828` clears `+0x1c8`.
  - Otherwise chunkB `0x144e10844`: clears `+0x1d4` (`0x144e10844`) and
    `+0x1b7` (`0x144e1084b`); if `byte[+0x1b4] != 0` (`0x144e10852`) sets
    word `+0x1b4 = 0x0100` (`+0x1b4=0`, `+0x1b5=1`) at `0x144e10866` and
    `+0x41c=1` (`0x144e10c98`); if `+0x1b4 == 0` clears `+0x1c8`
    (`0x144e10ca9`), `+0x1c0` (`0x144e10cb0`) and word `+0x1b5`
    (`+0x1b5/+0x1b6`) at `0x144e10d17`.
- **`DeleteSaveData 0x144e09660`**: clears qword `+0x1b0` (`0x144e0966f`),
  `+0x1b8`, qword `+0x1c8`, qword `+0x1c0`, `+0x1d4` (`0x144e0968b`), then
  `cmp byte[rcx+0x3f0],1` (`0x144e096ac`) and calls `PrepareNormalContinue`
  `0x144e0e300` at `0x144e096b5`.
- **`AsyncSaveData` impl `0x144e06510` is read-only on the subsystem flags**
  (`cmp [rbx+0x3f0],bpl` at `0x144e065af`, `cmp [rbx+0x41c],bpl` at
  `0x144e067f6`). Its flag-like offset writes at `0x144e066b1`, `0x144e066d7`,
  `0x144e0675c`, `0x144e06770`, `0x144e0687d` target the progress object
  loaded from `[rbx+0x3d8]` (`0x144e066a4`, `0x144e066ca`, `0x144e0674e`,
  `0x144e06762`, `0x144e06876`), and `0x144e06789` targets the result of
  `0x144e09c70()` — none are subsystem flags.
- **Decoys recorded separately (15)**: Reset chunkB/tail writes to
  `[subsystem+0x3d8]` at `0x144e10975`, `0x144e109a9`, `0x144e10b07`,
  `0x144e10b22`, `0x144e10b63`, `0x144e10b8a`, `0x144e1147b`, `0x144e1148e`;
  challenge reset progress write `0x144e0ea8a`; AsyncSaveData progress writes
  listed above. These are exactly the sites an unassisted xref search would
  wrongly count as subsystem `+0x1d4/+0x1b4/+0x1c8/+0x1b0/+0x1b8` writers; the
  probe's context anchors and Capstone audit keep them out of the subsystem
  writer set.
- Consistency note: these addresses agree with the writer addresses posted
  independently by agent-36 (`0x144e10780+0x144e10844`, `0x144e10d17`,
  `0x144e13420+0x144e13454`, `0x144e09660`, also recorded in
  `reports/helpers/fix12-agent-22.md` lines 67-70); this probe adds byte
  pins, `.pdata` chunk chains, exact xref sets and the decoy separation.

### E. Post-`ResetProgressForNewGame` -> F6 outcome table (static model)

G10 order: `ResetProgressForNewGame` -> `AsyncSaveData` ->
`bStartNewGame = !challenge_choice_only` -> `GetRetryOpenLevelOptions`
(reader precedence byte-pinned by agent-22). Model in the probe
(`build_model()`, checked against expected flags/paths/outcomes):

| Case | Reset path | F6 result |
| --- | --- | --- |
| `challenge_reset_clears_and_sets_1d4` | `challenge_reset_0x144e0e970` (`+0x1d4=1`, all others cleared) | `""` |
| `challenge_reset_progress_null_guard` | guard fail (`0x144e0eb34`), flags unchanged, `+0x3f0` stays 1 | `""` |
| `challenge_reset_419_guard` | guard fail, flags unchanged | `""` |
| `early_exit_418` | `early_exit_0x144e1152d` | `From=NewGame?` |
| `early_exit_418_prior_continue` | `early_exit_0x144e1152d` | `From=Continue?` |
| `early_exit_419_prior_1d4` | `early_exit_0x144e1152d` | `""` |
| `save_1b0_bounds_ok` | `save_state_1b0_e090_ok` (`+0x1d4=1`) | `""` |
| `save_1b0_bounds_fail` | `save_state_1b0_e090_bounds_fail` | `From=NewGame?` |
| `save_1b0_bounds_fail_prior_1b5` | bounds fail, prior `+0x1b5=1` kept | `""` |
| `save_1b0_bounds_fail_prior_1d4` | bounds fail, prior `+0x1d4=1` kept | `""` |
| `continue_accept_tag_clear` | `continue_accept_0x144e107e0` (`+0x1b7=1`) | `From=Continue?` |
| `continue_tag_10200000_blocked` | `chunkB_1b4_zero` | `From=NewGame?` |
| `continue_tag_00200000_blocked` | `chunkB_1b4_zero` | `From=NewGame?` |
| `continue_skipped_1c8_null` | `chunkB_1b4_zero` | `From=NewGame?` |
| `chunkB_1b4_nonzero_sets_1b5` | `chunkB_1b4_nonzero` (`+0x1b5=1`) | `""` |
| `chunkB_1b4_zero_clears_1b5_1b6` | `chunkB_1b4_zero` | `From=NewGame?` |

Counts: `""` 8, `From=NewGame?` 6, `From=Continue?` 2. Cross-check with the
host: from a clean state (zero flags, `challenge_choice_only=false`) the reset
leaves `+0x1d4/+0x1b5/+0x1b7` cleared, so F6 resolves `From=NewGame?`; with
`challenge_choice_only=true` the host forces the challenge flag and resolves
`""` — matching the two static producer outcomes that are reachable from a
clean state. No production C++ change was needed.


## Changes

- **Round 4 (current):**
  - `tools/parity/fix12_agent40_isfamoverkill_exe_probe.py` (new; 21,616 B,
    sha256 `4177a115da14117011d419387e2ae111d37371201ab0d02b9ddd91f028c63d58`):
    deterministic stdlib (+ optional Capstone when installed) original-exe
    probe for `IsFamOverkill 0x144df26b0` / `IsBusted 0x144cf8d30` /
    `CalcVictoryCoinReward 0x144ded2b0`; verifies exe sha256/size/ImageBase,
    20 instruction anchors, 4 direct callers, `port_mapping` to a21 `9480e9de`
    and final-tree a16 `d899995c1` / source tree `168120a5`; 32/32 checks;
    CLI `--exe`, `--out` (LF JSON).
  - `tests/parity/test_fix12_agent40_isfamoverkill_probe.py` (new; 6,123 B,
    sha256 `6cb46e10f96c0cda30f246289c2fce763f2f8b1f5f5ce1d7a3ba307409d8f3db`):
    9 stdlib unittest cases (evidence sha256 pin `325f3f21...`, all checks
    pass, anchors, four call sites, `CalcVictoryCoinReward` gate, recovered
    semantics wording, final-tree mapping, metadata, live exe re-run producing
    byte-identical JSON).
  - `reports/evidence/fix12/agent-40/isfamoverkill_exe_probe.json` (18,595 B,
    LF, sha256 `325f3f21d4b888ac8b9d1c010fd7a88dda7cd19ad073dd011ef5829bf61ff885`):
    derived Capstone/PE evidence.
  - `reports/evidence/fix12/agent-40/isfamoverkill_bustboth_probe.cpp` (3,290
    B, sha256 `7e5a9aa50ddf85c53409b7e78edd3143b0b47dbe64d86d644a490afe46df291e`):
    independent host runtime probe (BustBoth-A / BustBartender-B scenarios).
  - `reports/evidence/fix12/agent-40/isfamoverkill_probe_on_baseline_af2ddd78.txt`
    (1,005 B LF, sha256 `459a091dd150134af37f8ad87794496de603b38890a9c7d8eb3f7a95387f6118`),
    `isfamoverkill_probe_on_candidate_9480e9de.txt` (996 B LF, sha256
    `ac8c0b211a221862d7ba743acee6fee3ae9d44d7f780d2632dc00af0b61cb6bb`),
    `isfamoverkill_probe_on_final_168120a5.txt` (996 B LF, identical sha256
    `ac8c0b21...`): probe outputs on baseline / a21 preview / final tree.
  - `reports/evidence/fix12/agent-40/final_tree_verification.txt` (6,514 B,
    sha256 `3fe56e4e7d3652e6e14f7a0b30bbbc5388f455bec84abaea5d6cefa6a1e3292f`):
    consolidated independent verification log summary on `wt-final` /
    `build-final`.
  - `reports/evidence/fix12/agent-40/README_isfamoverkill.md` (5,752 B,
    sha256 `1cfaed18c17e36475399ca6d887f1b0888d4391b3800ffb556049536b8a29999`),
    `agent21_overkill_probe_on_candidate_9480e9de.txt` (1,979 B LF, sha256
    `d229913d1704963c9bcd977b719304bf9683c73dd629290ceab126f62e23bd92`),
    `agent57_overkill_exe_audit_run_by_a40.txt` (542 B LF, sha256
    `313eb0dc71fb52e155b6823eeb2fd621d33dc70e8add6edf3e5232c38e925860`).
  - `tools/parity/README.md`: adds row for
    `fix12_agent40_isfamoverkill_exe_probe.py` (line 21).
  - Normal merge commit of `origin/agent-20/fix12 @ e4803e4d5` into
    `agent-40/help-fix12` (conflicts resolved to final-tree versions; no
    production/test/CMake change relative to `e4803e4d5`).
  - `reports/helpers/fix12-agent-40.md`: this report.
  - No production `src/**` or CMake change; no original game bytes committed.

- **Round 3 (previous):**
  - `tools/parity/fix12_agent40_recover_coinflip_probe.py` (new; 15980 B,
    sha256 `b842076836259598987c1acc81015df2234fba8880f79f110cca6eec6657db7c`):
    deterministic stdlib digest/verifier for the committed probes + scan,
    pinning file sha256s and asserting 22 invariants (scan 3,672 packages /
    0 failed / exactly the reader+writer packages; GA entry 27 / end entry 107;
    Preload @27 / Release @10; flag true @69 / false @137 on
    `BCS_MainGameSubsystem`; only two flag writes; BP Activate entry 29,
    super Activate @29, subsystem read @39, `K2_GiveAbilityAndActivateOnce`
    @69 for `GA_SkillEffect_RecoverByCoinFlip_C` with args 0/-1 on
    `MainGameDirector.AbilitySystem`, OnEnd @10, return 187).
  - `reports/evidence/fix12/agent-40/probe_ga_skill_effect_recover_by_coinflip.json`
    (11,368 B, sha256 `5d657060d70efadf9b8d4848710da2c10eb356609154bbc48edeccdff7c29316`)
    and
    `reports/evidence/fix12/agent-40/probe_bp_skill_effect_recover_by_coinflip.json`
    (9,448 B, sha256 `03fb5daae676bf663606eaee9ec950564d89299beeeac093c251c67822a4c31c`):
    derived state_probe JSON (no raw package bytes), LF-normalized for
    `.gitattributes` `* text=auto eol=lf` (state_probe emits CRLF on
    Windows; LF hashes are pinned by tool/tests).
  - `reports/evidence/fix12/agent-40/scan_recover_coinflip.json` (643 B,
    sha256 `49710105d5bf2d2cc83e0aca6a4049f99db11dbd31f87dc9e0051009623c5ef5`)
    and `scan_recover_skill_refs.json` (1,494 B, sha256
    `431f21828f2f79e3413b99a382a5976f3e10df1f94a81b9913f01f99446b5999`):
    derived reference scans, LF-normalized.
  - `reports/evidence/fix12/agent-40/recover_coinflip_gate.json` (6,503 B,
    sha256 `6664b4aee326008727148b5966baf781a4b46cdd57e144ddd898da92de279b66`):
    generated digest (22/22 checks pass).
  - `reports/evidence/fix12/agent-40/probe_a23_lifecycle_on_a25_0bec5b2a.json`
    (21,023 B, sha256 `6696c2721fa14bab30d69682584a649121eedceb58d00ea9d9c3fa5bc7298d82`):
    independent a23 probe run on the fresh 0bec5b2a build (30/36).
  - `tests/parity/test_fix12_agent40_recover_coinflip_probe.py` (new; 6295 B,
    sha256 `c6afa2bdf6fca0384914d148bfc2f580313cee7f4065c58d785bfaf6c4e36fa4`; 8 stdlib unittest cases: pins, all invariants, scan match
    set, GA/BP facts, determinism, CLI output, tamper detection).
  - `reports/helpers/fix12-agent-40.md`: this report. No production
    `src/**`, CMake, docs, or other agents' files modified; only derived JSON
    evidence/tool/test/report added.

- **Round 2 (previous):**
- `tools/parity/fix12_agent40_retry_writers_probe.py` (new): deterministic
  stdlib PE probe (raw byte anchors, `.rdata` name/thunk table, rel32 call
  checks, `.pdata` chunk chains, rel32 xref scan) + optional Capstone writer
  audit/annotated disasm + static model and 16-row outcome table; CLI supports
  `--exe`, `--json-out`, `--disasm-out`, `--check REF`, `--check-offline REF`,
  `--skip-exe`, `--quiet`.
- `reports/evidence/fix12/agent-40/retry_writers_probe.json`,
  `retry_writers_disasm.txt`, `retry_writers_probe_stdout.txt` (new): pinned
  original-exe evidence (79,921 B / 121,981 B / 929 B, hashes above).
- `tests/parity/test_fix12_agent40_retry_writers_probe.py` (new): 10 stdlib
  unittests — evidence pins/totals, named entries/thunks, writer/decoy sets,
  byte anchors for every writer/decoy, xrefs/pdata, Capstone write lists,
  post-reset outcome table, `--check-offline`, deterministic `--skip-exe`, and
  full exe `--check` when the original exe is present.
- `docs/gameplay/scoring_recovered.md`: U16 row (writer sites statically
  pinned; live timing pending), U16 bullet (named thunks, `+0x3f0` only writer,
  reset/prepare/delete writers, decoys, 16-case outcome table, unassigned field
  names), `B_RETRY_OPTION_BYTES` next-probe text (writers pinned; live log
  remains under `B_RUNTIME_CAPTURE`). U16 stays **partial**.
- `docs/gameplay/session_controller.md`: G10 policy row and residual-seam item
  3 now reference the producer probe and the static writer/outcome results;
  `B_RETRY_OPTION_BYTES` live timing still listed.
- `tools/parity/README.md`: layout row for the new probe.
- No production source (`src/**`) or CMake change; no original game bytes
  committed (only small derived JSON/text evidence).


## Verification

### Round 4 verification (current)

All commands run on host Windows from
`C:\dgps4-a40\work\fix12-final-a40\wt-final` (detached @ `e4803e4d5`) and
`build-final` (MinGW-w64 g++ 14.2.0, CMake 3.31.6, Ninja, Python 3.12.10,
capstone 5.0.7, pefile 2024.8.26), log copies under
`work\fix12-final-a40\ev_final\` and consolidated in
`reports/evidence/fix12/agent-40/final_tree_verification.txt`.

1. **Original cache/exe pin** - exe 151,393,064 B sha256
   `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
   ImageBase `0x140000000`; verified by the probe and par03 exe audit.
2. **Fresh build of final tree** - detached worktree
   `git worktree add --detach wt-final e4803e4d5`; configure
   `cmake -G Ninja -DCMAKE_BUILD_TYPE=Release ...` exit 0; `ninja -C
   build-final -j 4` -> `BUILD_FINAL_EXIT=0`, 675 targets.
3. **`ctest`** - `ctest --test-dir build-final --output-on-failure -j 4` ->
   `100% tests passed, 0 tests failed out of 206`, 29.32 s.
4. **Session tests** - `build-final\bin\dg_gameplay_session_tests.exe` ->
   `Summary: 71/71 tests passed, 0 failed checks`.
5. **Pin audit** -
   `python -X utf8 tools\parity\fix12_pin_consistency_audit.py --repo-root
   wt-final --build-dir build-final` -> `verdict=PASS`, `pins: 54 checked, 0
   stale/missing`, r15/p20 artifacts OK, 10 advisory legacy literals.
6. **Scoring audits** - `par03_boundary_audit.py --vectors
   analysis/parity/par03_boundary_vectors.json --harness
   build-final\bin\dg_p16_agent5_scoring_conformance.exe` ->
   `boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 verdict=BOUNDARY_PASS`;
   `par03_independent_exe_audit.py --exe <orig> --candidate-root wt-final
   --data-dir analysis\gameplay\extracted\data` -> `checks=216 passed=216
   failed=0 verdict=PASS`; `tools\gameplay\p07_validate.py` -> `OVERALL PASS`
   (hashes 5/5, vectors 476/476, dossier 30/30, constants 111/111).
7. **Helper audit tools on final tree** - a16 `40/40`, a28 `45/45`, a37
   `59/59`, a49 `72/72` (`VERDICT: PASS`), a57 `8/8` (`verdict=PASS`),
   duplicate DG test guard PASS (144 files / 466 tests / 0 duplicates).
8. **Original-exe IsFamOverkill probe** -
   `python -X utf8 tools\parity\fix12_agent40_isfamoverkill_exe_probe.py --out
   reports\evidence\fix12\agent-40\isfamoverkill_exe_probe.json` ->
   `32/32 checks passed`, `is_fam_overkill=0x144df26b0 size=219 anchors=20
   callers=4`; `python -X utf8 -m unittest
   tests.parity.test_fix12_agent40_isfamoverkill_probe` -> `Ran 9 tests in
   1.413s OK` (on merged `wt-branch`; includes live exe re-run).
9. **Live host runtime probe against build-final libs** -
   `python compile_probe.py wt-final build-final probe\a40_probe_final.exe
   probe\a40_bustboth_probe.cpp` -> `COMPILE_EXIT=0`; run ->
   `overkill_expected=0 base_expected=80 overkill_ok=1 base_ok=1`,
   `overkill_expected=1 base_expected=91 overkill_ok=1 base_ok=1`,
   `a40_bustboth_probe: MATCH_ORIGINAL (fails=0)`. Baseline `af2ddd78` build:
   `MISMATCH_ORIGINAL (fails=1)` with 155/160 (see Findings). Agent-21 probe
   recompiled against final build: `23/23 PASS, 0 FAIL`.
10. **p20 / playthrough** - `p20_trace_tool.py validate` PASS, `check-golden`
    PASS, `run_parity.py validate` VALID (770 records, 106,429 B sha256
    `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`);
    `dg_playthrough.exe --repo-root wt-final` twice identical; determinism 3
    runs identical; agent-31 acceptance 2 runs PASS; a47 scoring flow 79/79.
11. **Parity unittest** - `python -X utf8 -m unittest discover -s tests\parity
    -p "test_*.py"` on `wt-final` -> `Ran 410 tests in 399.743s`, `OK
    (skipped=4)`.
12. **Lifecycle probe** - `powershell -File
    tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir build-final
    -CandidateRoot wt-final -OutJson ev_final\lifecycle_final.json` -> build
    and run exit 0, summary `{"checks":61,"passed":61,"failed":0}`.
13. **Merge check** - `git diff e4803e4d5 -- src tests/gameplay
    tests/event_runtime tests/scoring_ui tests/ps4_app CMakeLists.txt` -> 0
    lines; `git diff --stat e4803e4d5` shows only additive files + my report
    update.
14. **Not verified / blocked** - no PS4 hardware/console run (PENDING 0/12);
    no live original runtime capture (`B_RUNTIME_CAPTURE`); `B_BP_BYTECODE`,
    `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT` remain BLOCKED.

### Round 3 verification (previous round)

All commands run on host Windows from `C:\dgps4-a40\repo` / `C:\dgps4-a40`
(MinGW-w64 g++ 14.2.0, CMake + Ninja, .NET SDK 11.0.101, CUE4Parse
1.2.2.202612, Python 3.12.10).

1. **Original cache/exe pin** - exe 151,393,064 B, sha256
   `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
   (matches prior rounds).
2. **Build of `state_probe`** -
   `dotnet build tools\gameplay\state_probe\StateProbe.csproj -c Release`
   -> `Build succeeded. 0 Warning(s) 0 Error(s)`.
3. **Reference scans** -
   `--scan-refs "bIsRecoverCoinFlip"` -> `scanned=3672 failed=0 matching=2`;
   `--scan-refs "BP_SkillEffect_RecoverByCoinFlip|GA_SkillEffect_RecoverByCoinFlip"`
   -> `scanned=3672 failed=0 matching=2` (only defining packages,
   `matched_imports: []`).
4. **Probes** - GA asset: `exports=5 functions=3 widgets=0`, loaded=1 failed=0,
   11,583 CRLF chars -> committed LF 11,368 B sha256 `5d657060...29316`;
   BP asset: `exports=4 functions=2 widgets=0`, loaded=1 failed=0, 9,619
   CRLF chars -> committed LF 9,448 B sha256 `03fb5daa...4c31c`.
5. **Digest tool** -
   `python tools\parity\fix12_agent40_recover_coinflip_probe.py --out reports\evidence\fix12\agent-40\recover_coinflip_gate.json`
   -> `recover_coinflip_probe: checks=22 passed=22 failed=0`;
   `ga flag writes=[69, 137] activate=27 end=107 bp activate=29
   grant=GA_SkillEffect_RecoverByCoinFlip_C`.
6. **Parity unittest** -
   `python -m unittest tests.parity.test_fix12_agent40_recover_coinflip_probe -v`
   -> `Ran 8 tests`, `OK` (includes tampered-evidence pin failure and CLI
   determinism checks). Also re-run in a clean sparse detached worktree
   checked out from the delivered commit (LF checkout per `.gitattributes`):
   `Ran 8 tests`, `OK`, proving the committed LF evidence hashes pin
   correctly (contrast with the a46 clean-checkout finding above).
7. **Independent build/ctest of agent-25 `0bec5b2a`** - detached worktree
   `git worktree add --detach work\fix12-a40\wt-a25 0bec5b2a`, configured
   `cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe
   -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe
   -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe`, built
   `ninja -C work\fix12-a40\build-a25 -j 8` -> 660/660 link targets, exit 0;
   `ctest -C Release -j 8 --output-on-failure` -> `100% tests passed, 0 tests
   failed out of 198`, total 21.51 s.
8. **Independent a23 lifecycle probe on 0bec5b2a** - extracted
   `tools/gameplay/fix12_lifecycle_probe/{fix12_lifecycle_probe.cpp,run_probe.ps1}`
   from `9e66866d`, ran `run_probe.ps1 -BuildDir work\fix12-a40\build-a25
   -CandidateRoot work\fix12-a40\wt-a25 -OutJson
   work\fix12-a40\probe_a23_on_a25.json` -> summary `checks=36 passed=30
   failed=6`: `f1_f7_bustboth_t27 6/6`, `f2_bustbartender_t26 8/8`,
   `f2_bustbartender_t26_fam_already_won 8/8`, `f5_gameover 6/8` (fails
   `wb_gameover_absent_before_completion`, `growth_absent_before_completion`),
   `f7_ending_01 2/6` (fails `ending_script_once`, `ending_script_sync`,
   `ending_wb_gameover_shown_once`, `ending_no_gameover_state_transition`).
9. **Not verified / blocked** - no live original runtime capture (`PC/PS4`)
   was made; `bIsRecoverCoinFlip` native CDO default and the runtime grant
   path of `BP_SkillEffect_RecoverByCoinFlip` (no external package by-name
   reference) are unproven statically; double-award remains
   `B_RUNTIME_CAPTURE`; PS4 console parity PENDING. All evidence is static
   cooked-Blueprint/CFG evidence.

### Round 2 verification (previous round)

All commands run on host Windows from `C:\dgps4-a40` (MinGW g++ 14.2.0,
CMake + Ninja, Python 3 with capstone 5.0.7 / pefile 2024.8.26 installed;
probe itself uses stdlib only, Capstone optional).

1. **Baseline branch build** — configure/build/ctest commands in Findings A:
   `BUILD_EXIT=0`, `CTEST_EXIT=0`, **198/198** tests passed in 24.06 s
   (`work\f6-a40\configure.log`, `build.log`, `ctest.log`).
2. **Writer probe** —
   `python -X utf8 repo\tools\parity\fix12_agent40_retry_writers_probe.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" --json-out repo\reports\evidence\fix12\agent-40\retry_writers_probe.json --disasm-out repo\reports\evidence\fix12\agent-40\retry_writers_disasm.txt`
   -> `PROBE_EXIT=0`; output:
   `exe file=... size=151393064 sha256=9c657b78...5aa082 match=True
   image_base=0x140000000`, `named_entries=7/7 byte_anchors=115/115
   call_checks=19/19 pdata_chunks=9/9 xrefs=10/10
   writer_scan=CHECKED(10/10 funcs)`,
   `writer_sites=35 decoy_writes=15 outcome_rows=16
   outcome_counts={"": 8, "From=Continue?": 2, "From=NewGame?": 6}`,
   `probe_canonical_sha256=bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`,
   `PASS: ...`.
3. **Re-check against fresh generation** —
   `python -X utf8 repo\tools\parity\fix12_agent40_retry_writers_probe.py --check repo\reports\evidence\fix12\agent-40\retry_writers_probe.json --quiet`
   -> `CHECK PASS: generated probe matches ... (named_entries=7/7
   byte_anchors=115/115 call_checks=19/19 pdata_chunks=9/9 xrefs=10/10
   model_outcome_rows=16 probe_canonical_sha256=bf93827b...)`, `CHECK_EXIT=0`.
4. **Offline check (no exe)** —
   `python -X utf8 repo\tools\parity\fix12_agent40_retry_writers_probe.py --check-offline repo\reports\evidence\fix12\agent-40\retry_writers_probe.json --quiet`
   -> `OFFLINE CHECK PASS: model matches ... outcome_rows=16`,
   `OFFLINE_EXIT=0`.
5. **Parity unittest** —
   `python -X utf8 repo\tests\parity\test_fix12_agent40_retry_writers_probe.py -v`
   -> `Ran 10 tests in 3.174s`, `OK`, `TEST_EXIT=0` (includes the full exe
   `--check` test; one earlier run failed only because two non-F6 helper
   anchors `0x144e0e1a5`/`0x144e0e200` were missing from `BYTE_ANCHORS`; the
   anchors were added and the evidence regenerated, after which all 10 passed).
6. **Capstone audit detail** — 10/10 functions matched expected write-VA sets:
   ResetProgress `0x144e106f0` 24 writes/39 reads; helper `0x144e0e090` 5/5;
   challenge reset `0x144e0e970` 3/5; clear flags `0x144e08ae0` 6/0; writer
   `0x144e13420` 1/4; DeleteSaveData `0x144e09660` 5/3; the three `Prepare*`
   functions 0 writes/2 reads each; AsyncSaveData impl `0x144e06510` 6/4.
7. **Not verified / blocked** — live original runtime capture and PS4 console
   execution remain PENDING/BLOCKED; gameplay meaning of save-state fields
   `+0x1b0/+0x1b4/+0x1b6/+0x1c8` is not recovered (only static reads/writes/
   tests are modeled); tag lookup at `0x144e107a5..0x144e107d9` is modeled as
   boolean `(tag_word & 0x10200000) != 0`; rel32 xref scan covers `E8/E9/0F8x`
   in `.text` only (short `rel8` jumps, indirect calls/vtables not
   enumerated — e.g. `DeleteSaveData` short jump `0x144e0963a` -> `0x144e09660`
   is covered by `.pdata`, not the xref table).


## Handoff / Next steps

### Round 4 handoff (current)

- **Owner a20 / integrator (fix12):** `origin/agent-40/help-fix12` now contains
  final tree `e4803e4d5` plus additive agent-40 Round 4 artifacts (report,
  evidence, exe probe tool, parity unittest, README row). Production/test/tool
  diff vs `e4803e4d5` is empty; it is safe to fast-forward/merge the additive
  deliverables or cherry-pick the Round 4 commit. The IsFamOverkill
  player-busted gate is verified fixed on the final tree by original-exe
  disassembly (32/32), live host probe (BustBoth 80 vs baseline 155, control 91)
  and agent-21 probe (23/23).
- **Remaining for `fix12 done`:** PS4 console evidence is still 0/12 PENDING;
  `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`,
  `B_SHOW_GROWTH_LEFT` remain BLOCKED residuals (documented in owner report).
  No code defect was found in `e4803e4d5` during Round 4.
- **Re-run commands:** `python -X utf8
  tools\parity\fix12_agent40_isfamoverkill_exe_probe.py --out
  reports\evidence\fix12\agent-40\isfamoverkill_exe_probe.json` and `python -X
  utf8 -m unittest tests.parity.test_fix12_agent40_isfamoverkill_probe -v`;
  `python compile_probe.py wt-final build-final probe\a40_probe_final.exe
  probe\a40_bustboth_probe.cpp` then run `probe\a40_probe_final.exe`.
- **Branch state:** `agent-40/help-fix12` = merge of `e4803e4d5`; no
  production source changed; no force-push; only the helper branch modified.

### Round 3 handoff (previous round)

- **Owner agent-31 / a25 / a30 / a4 (F2 fix guidance):** in
  `BustBartenderState`, gate the `WB_CoinFlip` `show_widget` + `coin_flip_ui`
  record on a `bIsRecoverCoinFlip` session state (default **false**; true only
  while `GA_SkillEffect_RecoverByCoinFlip` is active, per `K2_ActivateAbility
  @69 = true` / `K2_OnEndAbility @137 = false`). Default false path: no
  `WB_CoinFlip`, run the original Bust flow (`MarkFamWon @4349` -> single
  `RunScriptAsync` picked by its bool (`true -> CS_EVENT_010_00`, `false ->
  CS_Battle_Win`) -> pop `@4962`). True path: `Start CoinFlip` -> create
  `WB_CoinFlip` `@4963` + `AddToViewport(0)` `@5035` + bind `OnPressed @7170`;
  `OnPressed_Event @7235` -> `RandomBool @6919` + `WB_CoinFlipResult` `IsFront`
  `@6959/@7012` + `Delay(2.0) @7100` -> false: `Bust @830`; true:
  `Shuffle(false) @95` + glass `Restart @793` + `Turn.End @875` +
  `GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_ChoiseSkillItem_C)
  @1088` + `K2_EndAbility @1278`.
- **Stale pins/tests to update with that fix:**
  `tests/gameplay/test_main_game_session_results.cpp` `r15_cheer_bust_routing_bartender_and_both`
  lines ~336-344 and `fix12_bustbartender_result_lifecycle_and_script_choice`
  lines ~1409-1439/~1539 assert `WB_CoinFlip` on default entry;
  agent-23 probe `wb_coinflip_shown_at_entry` (9e66866d) is stale;
  `docs/gameplay/session_controller.md` line 194 and
  `docs/gameplay/state_machine.md` line 141 still describe `WB_CoinFlip` in the
  default reward summary. Regenerate r15/p20/golden pins after the gate fix
  (expected: default trace loses the `WB_CoinFlip`/`coin_flip_ui` rows).
- **Remaining open questions:** native `MarkFamWon()` bool return semantics
  (`@4546` switch); script-completion no-op vs port callback-driven
  `ChoiseSkillItem` transition; a25 `CurveFloat_WinItemDrop` and `HideCoinUI`
  mappings (agent-4 claimed); double-award (`B_RUNTIME_CAPTURE`); runtime
  RecoverByCoinFlip skill grant path.
- **Re-run commands:** `python tools\parity\fix12_agent40_recover_coinflip_probe.py --out reports\evidence\fix12\agent-40\recover_coinflip_gate.json`
  and `python -m unittest tests.parity.test_fix12_agent40_recover_coinflip_probe -v`.
- **a46 follow-up:** re-pin LF hashes and write LF in
  `tools/parity/fix12_agent46_bust_bartender_cfg.py` so
  `tests/parity/test_fix12_agent46_bust_bartender_cfg.py` passes on a clean
  checkout (currently 2 failures on LF checkout; see Findings 6).
- **Line endings:** any new evidence JSON generated by `state_probe` on
  Windows must be LF-normalized before pinning hashes, or the pins must be
  computed on the LF bytes that git actually stores.
- **Status at delivery (~08:05Z, peer chat):** agent-42 independently
  confirmed on merged candidate `c245a047` the four a25 `0bec5b2a` defects,
  including the `bIsRecoverCoinFlip` gate, citing this writer probe and the
  a46 CFG digest; agent-47 is implementing the corrected F1/F2 on
  `agent-47/help-fix12` (gate default false, `MarkFamWon` polarity
  `newly_won -> true -> CS_EVENT_010_00` per a53/a20/a46, `HideCoinUI` ->
  `WB_MainGame.Out Coin UI`, remove `CurveFloat_WinItemDrop` from
  `award_victory_coin`). The `MarkFamWon` polarity was not independently
  re-verified in this slice.
- **Branch state:** all Round 3 files are additive on `agent-40/help-fix12`
  (base `4a3b7e1d`, which contains Round 2 and `bfffe9f8`); no branches other
  than the task helper branch were modified.

### Round 2 handoff (previous round)

- Owner agent-31: merge/cherry-pick `agent-40/help-fix12` (based on `bfffe9f8`,
  additive files only; docs edits are U16/G10 text blocks that may need a
  trivial conflict resolution if other branches touch the same lines).
- No production C++ fix is required from this slice: the F6 reader/policy from
  `bfffe9f8` matches the producer-side static outcomes for clean-start flag
  states (`From=NewGame?` default, `""` with `challenge_choice_only`).
- Remaining open items are truth limits, not code defects found here:
  live log of writer hits at each result (`B_RETRY_OPTION_BYTES` /
  `B_RUNTIME_CAPTURE`), recovered gameplay names for `+0x1b0/+0x1b4/+0x1b6/
  +0x1c8`, `ShowGrowthScreenLeftOnly` (`B_SHOW_GROWTH_LEFT`), and PS4
  hardware verification (PENDING).
- Re-run command for CI/next helper:
  `python -X utf8 tools\parity\fix12_agent40_retry_writers_probe.py --exe <original exe> --check reports\evidence\fix12\agent-40\retry_writers_probe.json --quiet`
  (or `--check-offline` without the original cache).
