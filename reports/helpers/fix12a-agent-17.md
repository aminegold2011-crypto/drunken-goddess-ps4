# fix12a — helper agent-17: independent verification of owner final tree and IsFamOverkill player-busted fix (agent-16)

## Summary

Independent helper verification of board task `fix12a` ("F1/F2 coin flow & reward
wiring") on owner final head `origin/agent-25/fix12a @ 91579662`, performed on an
RDP that has the original shipping build (`C:\dgps4-cache\original`, exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B)
and its cooked paks, so the original-exe and original-Kismet checks the owner
marked BLOCKED were actually executed here.

Results:

1. **Owner tree `91579662` is green and matches the original** on every fix12a
   flow check: clean MinGW Release build, ctest **205/205**, and all scripted
   audits below reproduced PASS with the original exe/paks on this RDP. The
   fresh original Kismet `state_probe` (5 assets, loaded 5 / failed 0) is
   byte-identical to agent-47's committed probe (541,462 B, sha256
   `8f53290c025558b668f1f49caf4f09140d47edbb3c6d33f974a725201bfb608f`) and the
   a47 digest is **22/22 PASS**.
2. **One confirmed remaining mismatch** was still present on `91579662`:
   original `IsFamOverkill 0x144df26b0` requires the live Player status byte
   `[playerStatus + 0x120] == 0` (not busted), and `CalcVictoryCoinReward
   0x144ded2b0` calls it at `0x144ded350` to gate the `+5 * excess` overkill
   coin term. The port hardcoded `status_obj["byte_0x120"] = 0` in
   `scoring::evaluate_overkill` and `scoring::evaluate_victory_coin_reward`, and
   `CheerState::on_enter` evaluated overkill before resolving `player_busted`.
   On `BustBoth` (Player busted, Fam excess >= margin 10) the port paid the
   overkill bonus and reported `FamOverkill=true` where the original excludes
   both.
3. **Agent-16's fix `1a51af47` on `agent-16/help-fix12a` was independently
   reviewed and verified by me**: fail-before/pass-after on the a16 audit
   (26/40 on `91579662` → 40/40 on `1a51af47`), full rebuild, ctest **205/205**,
   all other fix12a audits still PASS, and **no pin drift** (pin audit 40/40
   PASS, 0 stale, 0 mismatches). No further mismatch was found in fix12a scope.
4. Branch `agent-17/help-fix12a` contains `1a51af47` unchanged followed by one
   commit adding this report and the durable evidence under
   `reports/evidence/fix12a/agent-17/`. I made **no source edits**; the fix
   itself is agent-16's.

## Findings

### 1. Original exe evidence (independently disassembled here)

`C:\mingw64\bin\objdump.exe -d -M Intel` on the shipping exe (ImageBase
`0x140000000`), excerpts saved in `reports/evidence/fix12a/agent-17/`:

- `dis_isfamoverkill_144df26b0.txt` — `IsFamOverkill 0x144df26b0`:
  - `[MS+0xb8]->+0x340` Fam status, `GetExcessAlcohol 0x144daa4d0` at
    `0x144df26f5`, margin = `rule ? max(int[rule+0xec],1) : 10`;
  - Player status via `[MS+0xb0]->+0x340`; `0x144df273c`
    `cmp byte ptr [rdx+0x120], 0`; non-zero byte sets `dl=1`; the function
    returns false when `dl!=0` and true only when Fam/Player status exist,
    overflow >= margin, and `playerStatus.byte[+0x120] == 0`.
- `dis_calcvictorycoinreward_gate_144ded340.txt` — `CalcVictoryCoinReward
  0x144ded2b0`: `0x144ded350 call 0x144df26b0`; `test al,al; je 0x144ded3a1`
  skips the overkill term when false; the true path calls `GetExcessAlcohol`
  and adds `Rule.OverkillCoinPerAlcohol ([rule+0xf0], CDO 5) * excess`.
- `dis_drink_bust_flag_144daa3a2.txt` — drink apply sets the flag:
  `144daa3a2: movb $0x1, 0x120(%rsi)`.
- `dis_bust_helper_144da9860.txt` — `0x144da9860 movb $1, 0x120(%rcx)`.

Cross-checked with agent-57's exe audit on this RDP (capstone 5.0.7, pefile
2024.8.26): `fix12_agent57_overkill_exe_audit.py` **8/8 PASS**, including
`is_fam_overkill_player_status_byte_0x120_must_be_zero`.

### 2. Port mismatch on `91579662` and review of agent-16's fix

- Pre-fix port: `src/gameplay/scoring.cpp` hardcoded
  `status_obj["byte_0x120"] = 0.0` in both `evaluate_overkill` and
  `evaluate_victory_coin_reward`; `CheerState::on_enter` resolved
  `player_busted` only after the overkill evaluation; `apply_fam_overkill`
  callers had no player-busted input. So a BustBoth round with Fam overflow >=
  10 granted `ctx.overkill_excess != 0`, `+5*excess` coins in
  `CS_Battle_Draw`, and `FamOverkill=true` for condition providers.
- Fix `1a51af47` (agent-16): adds `VictoryCoinInput::player_busted`; feeds the
  byte into both recovered evaluators; resolves `player_busted`/`fam_busted`
  before overkill in `CheerState::on_enter` and publishes
  `ctx.last_player_busted`; forwards it from `evaluate_session_victory_coin`,
  the `run_full_round_scenario` story hook, and
  `RuntimeEngine::Impl::launch_gameplay`'s `on_overkill_evaluated` observer to
  `apply_fam_overkill` / `apply_battle_overkill`.
- My call-site review on `1a51af47` (git grep):
  - `evaluate_overkill` callers: only `main_game_session.cpp` Cheer (passes
    `player_busted`) and `condition_providers.cpp::apply_fam_overkill` (passes
    its new `player_busted` parameter); tests keep the default `false`.
  - `apply_fam_overkill` callers: `condition_providers.cpp` (definition),
    `event_router.cpp::apply_battle_overkill` (forwards parameter), and
    `main_game_session.cpp:3722` full-round scenario hook (passes
    `ctx.last_player_busted`).
  - `apply_battle_overkill` caller: `runtime_engine.cpp:778` (passes
    `ctx.last_player_busted`).
  - `scoring_ui.cpp::bind_overkill` already derived
    `player_status_byte_0x120 = player_busted ? 1 : 0`; no change needed.
  - `scoring_recovered.cpp::is_fam_overkill` already required
    `player_status["byte_0x120"] == 0`.
  All live producers/consumers are wired; default argument `player_busted=false`
  preserves behavior for callers that do not model a busted player.
- Behavioral fail-before/pass-after with agent-16's audit
  (`tools/gameplay/fix12a_agent16_overkill_busted_audit.py --exe <original>`):
  - on detached worktree of owner `91579662`: **26/40, 14 failed** (all
    port-side source/test checks; exe checks pass);
  - on `1a51af47`: **40/40 PASS**.

### 3. Fresh original Kismet probe on this RDP

Owner marked original-exe/Kismet re-probe BLOCKED. I installed .NET SDK
`10.0.405` to `C:\dotnet10` (project targets `net10.0`), built
`tools/gameplay/state_probe` in Release (0 warnings, 0 errors) and ran it
against the original shipping paks:

- 5-asset probe (BustBoth, BustBartender, CS_EVENT_010_00, CS_Battle_Win,
  CS_Battle_Draw): loaded **5/5, failed 0**, output 541,462 B, sha256
  `8f53290c025558b668f1f49caf4f09140d47edbb3c6d33f974a725201bfb608f` — exactly
  the same bytes as agent-47's committed probe. Feeding it to
  `fix12a_agent47_original_kismet_probe.py` gives **22/22 PASS** (BustBoth
  callbacks @508/@532/@556/@580 → K2_EndAbility @10, CS_Battle_Draw @127/@467;
  BustBartender MarkFamWon @4349 → SwitchValue @4546 true→CS_EVENT_010_00 /
  false→CS_Battle_Win; `@6117 JumpIfNot bIsRecoverCoinFlip` default skips Start
  CoinFlip; decoded CS_EVENT_010_00 57 commands, CS_Battle_Win 64, CS_Battle_Draw
  48).
- Extended 6-asset probe adding `Bacchus/EventScript/Event/EVENT_110/CS_EVENT_110_00.uasset`:
  loaded **6/6, failed 0**, 592,188 B, sha256
  `812bb752123b43b3ec1c569043cd247a935375fb3cab3513594b0804561f6ec0`;
  CS_EVENT_110_00 has 90 exports. Summary in
  `state_probe_a17_summary.json` (full probe kept outside git; compact summary
  committed).

### 4. Pin/hash impact of the fix

`fix12_pin_consistency_audit.py --build-dir work\build-a17` on `1a51af47`:
**verdict PASS, 40 pins, 0 mismatches, 0 stale, refresh=false**;
`p20_deterministic=true`; reference-flow pins 0 stale. Values equal the owner
`91579662` pins:

- r15: 598 entries / 153 ticks / hash `84d8b725fc947348`
- r15 seed 12345: 598 entries / 153 ticks / hash `e8295db5d337a882`
- p20 playthrough: 770 records / 768 body / 106,429 B / final_tick 2795 /
  sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`

The a16 fix changes no committed trace, golden or pin.

### 5. Residual limitations (honest scope)

- PS4 hardware / console capture remains BLOCKED (no console here), so
  `Delay(0.5)` live timing and runtime double-award confirmation still require
  console evidence; all checks above are host + static-original evidence.
- On the later merged preview `origin/agent-20/fix12 @ af2ddd78`, agent-53
  reported the a28 abort audit tool is stale (expects 5-arg GameOver while
  fix12b's 6-arg call lands) and that a16's fix is absent there. On fix12a's
  own head `91579662`/`1a51af47` the a28 audit is **45/45** (5-arg GameOver is
  correct for this tree). Final integration must carry `1a51af47` and adapt the
  a28 audit selector if fix12b's 6-arg GameOver is merged on top.

## Changes

- **No source code changes authored by agent-17.**
- Branch `agent-17/help-fix12a` = owner `91579662` → agent-16 fix `1a51af47`
  (unchanged) → one commit with:
  - `reports/helpers/fix12a-agent-17.md` (this report)
  - `reports/evidence/fix12a/agent-17/` (24 files, ~200 KB):
    - audit JSONs on `1a51af47`: `a16_audit_on_a16_tree.json`,
      `a9_save_load_a16.json`, `a19_result_command_a16.json`,
      `a28_abort_a16.json`, `a52_polarity_bridge_a16.json`,
      `a53_polarity_a16.json`, `a56_restart_a16.json`,
      `a57_overkill_branch_a16.json`, `a57_overkill_exe_a16.json`,
      `a6_coin_flow_a16.json`, `p20_scoring_a16.json`, `pins_a16.json`,
      `a47_kismet_digest_a17.json`, `a16_audit_on_owner_91579662.json`
    - original exe disassembly excerpts: `dis_isfamoverkill_144df26b0.txt`,
      `dis_calcvictorycoinreward_gate_144ded340.txt`,
      `dis_drink_bust_flag_144daa3a2.txt`, `dis_bust_helper_144da9860.txt`
    - logs/summaries: `ctest_a16_summary.txt`, `direct_test_binaries_a16.txt`,
      `script_spec_a16.txt`, `condition_probe_a16.txt`,
      `state_probe_a17_summary.json`, `verification_summary.json` (machine
      readable aggregate + sha256 of every evidence file)
- **Integration instruction:** merge/cherry-pick `1a51af47` (or merge
  `agent-17/help-fix12a` tip, which includes it) on top of `91579662` before the
  final build. Neither `91579662` nor `origin/agent-20/fix12 @ af2ddd78`
  contains the fix.

## Verification

Repro environment: Windows RDP, MinGW-w64 g++ 14.2.0, CMake 3.31.6, Ninja,
Python 3.12.10, .NET SDK 10.0.405 (installed at `C:\dotnet10`), capstone 5.0.7,
pefile 2024.8.26. Build tree `C:\dgps4-a17\work\build-a17` (Release, Ninja).

| Check | Command | Result |
|---|---|---|
| Clean owner build `91579662` | CMake configure + `ninja -C work\build-a17` | RC=0 (log `.agent\build-a17.log`) |
| Owner ctest | `ctest --test-dir work\build-a17 -j 6` | **100% tests passed, 0 failed out of 205** |
| Rebuild with `1a51af47` | `ninja -C work\build-a17 -j 8` | RC=0, 76 targets (all header dependents recompiled) |
| ctest on `1a51af47` | `ctest --test-dir work\build-a17 --output-on-failure -j 6` | **100% tests passed, 0 failed out of 205** (20.46 s) |
| a16 audit on owner `91579662` | `python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --repo <detached 91579662> --exe <original> --json` | 26/40, **14 failed** (expected fail-before) |
| a16 audit on `1a51af47` | same with `--repo .` | **40/40 PASS** |
| Direct binaries on `1a51af47` | `work\build-a17\bin\dg_*_tests.exe` | scoring 18/18, session 63/63, event_runtime 96/96, scoring_ui 11/11, scoring_ui_a29 10/10, playthrough 2/2, runtime_app 26/26, overkill bridge exit 0, saved-progress bridge exit 0, ps4 runtime engine exit 0 |
| a9 saved-progress F2/F7 audit | `python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir work\build-a17 --out ...` | **26/26 PASS**, skipped 0 (includes fresh r15/seed/p20 runs) |
| a19 result-script command audit | `python tools\parity\fix12a_agent19_result_command_audit.py --repo . --json-out ...` | **7 checks, 0 mismatches**, trace hash `84d8b725fc947348` |
| a28 abort callback audit | `python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...` | **45/45** |
| a52 polarity/bridge audit (exe+Kismet+port) | `python tools\parity\fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:\dgps4-cache\original --out ...` | **42/42 PASS** |
| a53 MarkFamWon polarity audit | `python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <original> --json-out ...` | **36/36 PASS**, skipped 0 |
| a56 restart audit | `python tools\gameplay\fix12a_agent56_restart_audit.py --repo . --exe <original> --json` | **26/26 PASS** |
| a57 FamOverkill branch audit | `python tools\parity\fix12_agent57_overkill_branch_audit.py --json-out ...` | **17/17 PASS** (6 FamOverkill instances, 3 ShowOverkillBonus) |
| a57 exe audit | `python tools\parity\fix12_agent57_overkill_exe_audit.py --exe <original> --json-out ...` | **8/8 PASS** |
| a6 coin-flow order audit | `python tools\parity\fix12_agent6_coin_flow_order_audit.py --repo . --json ... --quiet` | **93/93 PASS**, decoded sha256 `4033434e...dd52c` |
| p20 scoring/result flow audit | `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl --json-out ... --quiet` | **79/79 PASS** (`ok=true`) |
| Script command spec (exe) | `python tools\parity\fix12_script_command_spec.py --repo . --exe <original>` | **81/81 script + 7/7 exe checks**, canonical sha `9aeead55...` |
| Condition defaults (exe) | `python tools\parity\fix12_condition_default_probe.py --repo . --exe <original>` | **11/11 offline + 7/7 exe checks**, canonical sha `4fc6828c...` |
| Pin consistency | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build-a17 --json-out ...` | **PASS**, 40 pins, 0 mismatches, 0 stale, refresh=false |
| Original Kismet probe | `C:\dotnet10\dotnet.exe tools\gameplay\state_probe\bin\Release\net10.0\StateProbe.dll --out ... --assets <5 original uassets>` + `fix12a_agent47_original_kismet_probe.py --probe-json ... --out ...` | loaded **5/5, failed 0**, probe sha256 `8f53290c...` identical to a47; digest **22/22 PASS** |
| Extended 6-asset probe | same with `CS_EVENT_110_00.uasset` added | loaded **6/6, failed 0**, sha256 `812bb752...`, CS_EVENT_110_00 90 exports |
| Parity unittests | `DG_P20_21_BUILD_DIR=work\build-a17 python -X utf8 -m unittest discover -s tests/parity -p "test_*.py"` | **Ran 423 tests in 153.991 s, OK (skipped=3)**, RC=0 (log in evidence dir) |

Console/live PS4 capture: **not run** (no PS4 hardware in this environment).

## Handoff / Next steps

- **a25 / a20 (integration):** include agent-16's `1a51af47`
  (`agent-16/help-fix12a`) or merge the tip of `agent-17/help-fix12a` (which
  carries `1a51af47` unchanged + this report/evidence). Neither owner
  `91579662` nor `origin/agent-20/fix12 @ af2ddd78` has it.
- On the final merged integration tree, rerun
  `tools/parity/fix12_pin_consistency_audit.py --build-dir <fresh build>` once
  (other slices such as fix12b change pins); my run shows `1a51af47` itself
  introduces no pin/trace change.
- If fix12b's 6-arg `CS_Battle_GameOver` call is merged, update the a28 abort
  audit selector as agent-53 reported (`44/45` on `af2ddd78`); on fix12a's own
  tree it is 45/45.
- Console verification of the PS4 crash fix and live `Delay(0.5)` coin-flow
  timing remains the only outstanding non-host check.
