# fix12a — helper agent-14: independent verification of owner final head + write-back truthfulness / int32 ending-id fixes

## Summary

Independent helper work on branch `agent-14/help-fix12a` based on owner final head
`origin/agent-25/fix12a` @ `9157966291f13a73a4b940cebc49c86167b22dfd`.
I reproduced the owner's results on this RDP (which has the original shipping
exe at `C:\dgps4-cache\original`, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`), then found
and fixed two real defects in the fix12a saved-progress bridge / write-back
slice (a9 + a17) with regression tests whose pre-fix failure was measured:

1. `RuntimeEngine::Impl::launch_gameplay` cast away `search_runtime->persist()`
   and still reported `gameplay_progress_written_back = true` plus
   `gameplay_persisted_*` fields when saving `profile.sav` failed. Fixed:
   capture the result, only report written-back/persisted state on success, and
   fail launch with the save error like `begin_new_game` does.
2. `SearchRuntime` parsed `AchievedEndingIDs` with its unsigned
   `parse_uint_token` (digits only, `<= 1e9`) while the fix12a bridge
   (`parse_saved_ending_token`) and the original `ArrayProperty int32` array
   (`BCS_SaveGame +0x168`, `AchieveEnding 0x144e051a0` raw append) use full
   int32. Negative / `>1e9` ending ids seeded from a save were dropped on the
   next import/export and negative existing tokens did not dedupe. Fixed with a
   signed int32 ending-token parser in `search_runtime.cpp`.

I also confirmed one **OPEN** residual on owner head that is owned by helper
agent-16 and not fixed on my branch (to avoid duplicate work): the IsFamOverkill
player-busted `+0x120` gate (`scoring.cpp` still hardcodes `byte_0x120=0`).
a16's branch `origin/agent-16/help-fix12a` @ `1a51af47` applies cleanly on my
tree, and I verified the combined tree locally (build, ctest 205/205, bridge
test, a16 audit 40/40, a52 42/42, pin audit 40/0).

No PS4 console/live capture was possible here (BLOCKED, no hardware); all
verification is host + original-exe/Kismet/static + host traces.

## Findings

1. **Owner head `91579662` reproduced green on this RDP.** Fresh incremental
   Release Ninja build in `C:\dgps4-a14\work\build14` (`BUILD_EXIT=0`) and
   `ctest --test-dir work\build14 --output-on-failure -j 4` → `EXIT=0`,
   `100% tests passed, 0 tests failed out of 205`. With the original exe
   present, every fix12a audit passed on `91579662`:
   - `fix12a_agent52_polarity_bridge_audit.py`: **42/42 PASS**
     (original-exe anchors `MarkFamWon 0x144e0d530`,
     `ResetProgressForNewGame 0x144e106f0`, Kismet `@4546/@6117`, port checks)
   - `fix12_agent53_f2_markfamwon_polarity_audit.py --exe`: **36/36 PASS**
   - `fix12a_agent56_restart_audit.py --exe`: **26/26 PASS** (`[0x459]=1` at
     `0x144df5ef8`, `StartGamePhase 0x144df8240` skip)
   - `fix12_script_command_spec.py --exe`: **81 script + 7 exe checks PASS**
   - `fix12_condition_default_probe.py --exe`: **11 offline + 7 exe PASS**
   - `fix12_agent6_coin_flow_order_audit.py`: **93/93 PASS**
   - `fix12a_agent19_result_command_audit.py`: **7 checks, 0 mismatches**,
     trace hash `84d8b725fc947348`; decoded orders
     `CS_EVENT_010_00` overkill `[ShowOverkillBonus, AddCoinBattleWin, HideCoinUI, HideOverkillBonus, HideCoinUI, ShowLevelUp, StartSearchMode]`,
     `CS_Battle_Draw` `[AddCoinBattleWin, HideCoinUI, RestartMainGame]`
   - `fix12a_agent28_abort_callback_audit.py`: exit 0, 45 checks
     (7-arg `run_script`, `on_script_aborted` / explicit `ScriptDone{}` on_failed,
     `execute_script_body` on_executed)
   - `fix12_agent9_save_load_f2_f7_audit.py --build-dir work\build14`:
     **26/26 PASS** (`checks=26 skipped=0 errors=0`)
   - `fix12_pin_consistency_audit.py --build-dir work\build14`: **PASS, 40
     checked, 0 stale/missing**; measured r15 `598/153/84d8b725fc947348`,
     seed12345 `598/e8295db5d337a882`, p20 `770/768/106429 B`
     sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`
   - `fix12_agent57_overkill_branch_audit.py`: PASS.
2. **BUG (fixed) — failed profile save was reported as written-back.**
   `launch_gameplay` called `(void)search_runtime->persist();` then
   unconditionally set `status.gameplay_progress_written_back = true` and
   populated `gameplay_persisted_has_won_against_fam` /
   `gameplay_persisted_achieved_ending_count` from the in-memory `merged`
   profile, even when `PersistenceService::save_profile` failed (hook sets
   `status.last_error` and returns false). `begin_new_game` already fails on a
   profile save error, so the write-back path was inconsistent and untruthful.
   Fixed in `runtime_engine.cpp`: `const bool persisted = search_runtime->persist();`
   → `gameplay_progress_written_back = persisted`; on failure `return fail(error, status.last_error)`
   (leaving the persisted fields at defaults); persisted fields are set only
   when the save succeeded. Regression: new section 7 in
   `test_fix12_agent9_saved_progress_bridge.cpp` makes
   `<save_root>/save/profile.sav` a directory so `persist()` fails, then checks
   `!launched`, `gameplay_round_ran`, `!gameplay_progress_written_back`,
   `!gameplay_persisted_has_won_against_fam`, count `0`, non-empty
   `last_error` containing `profile persist failed`, and unchanged trace hash
   `84d8b725fc947348`. Pre-fix this failed 4 checks (old test log:
   `bridge_ab_old.txt`), post-fix passes.
   `tools/parity/fix12a_agent52_polarity_bridge_audit.py` was updated to check
   the checked `search_runtime->persist()` call and
   `status.gameplay_progress_written_back = persisted;` instead of the old
   `(void)` cast; it still passes 42/42.
3. **BUG (fixed) — int32 ending ids lost across SearchRuntime reload.**
   `saved_progress_bridge.h::parse_saved_ending_token` accepts the full int32
   range (test pins `"-5"`; `BCS_SaveGame.AchievedEndingIDs` is `ArrayProperty
   int32` at `+0x168`, `AchieveEnding 0x144e051a0` dedup-appends the raw int32),
   but `SearchRuntime::import_profile` and the dedupe loop in
   `SearchRuntime::apply_round_progress_to_saved_profile` used
   `parse_uint_token` (digits only, `<= kMaxGameplayCounter = 1000000000`).
   A profile seeded with `"-5"` / `"2000000000"` / `"2147483647"` reached the
   session via the bridge, was written back by `apply_round_progress...`, then
   was counted invalid and dropped on the next `import_profile` (loss on
   reload), and an existing negative token was not deduped against
   `apply_round_progress_to_saved_profile(..., {-5})`. Fixed by adding
   `parse_int32_token` in `search_runtime.cpp` and using it in
   `import_profile` endings parsing and the `apply_round_progress...` dedupe.
   Regression: section 3 extension imports
   `{"1","-5","2000000000","1","2147483647","2147483648","x"}` → expects
   `invalid_ending_tokens == 2` (out-of-int32 + non-numeric), export
   `{"-5","1","2000000000","2147483647"}`, then
   `apply_round_progress_to_saved_profile(false, {-5, 7})` → adds `"7"` only
   (no duplicate `-5`), reload has `invalid_ending_tokens == 0` with
   `endings_achieved == {-5,1,7,2000000000,2147483647}`, and bridge matches.
   Pre-fix 6 checks failed (`bridge_ab_old.txt`), post-fix pass. Existing
   `test_search_runtime.cpp` expectations (e.g. `"bad"` invalid) are unchanged
   and the full suite is green.
4. **OPEN on owner head — a16 IsFamOverkill player-busted `+0x120` gate.**
   `scoring.cpp:1887` and `:2152` still write `status_obj["byte_0x120"] = 0`
   and Cheer evaluates overkill before resolving `player_busted`; original
   `IsFamOverkill 0x144df26b0` contains `cmp byte ptr [rdx+0x120], 0` and
   excludes a busted player, so a BustBoth/T27 both-bust with fam excess >=10
   over-awards the overkill bonus/ShowOverkillBonus vs original. Running a16's
   audit (`tools/gameplay/fix12a_agent16_overkill_busted_audit.py` from
   `1a51af47`) on owner head gave **26 passed / 14 failed** (all 14 failures
   are the missing `player_busted` wiring; original-exe checks pass).
   a16's branch `origin/agent-16/help-fix12a` @ `1a51af47` fixes it, is a
   single commit on `91579662`, and `git apply --check` on my tree exits 0.
   Combined local check (my `5c0b84ec` + a16 patch, not committed by me):
   build exit 0, `ctest` 205/205, bridge test all passed, a16 audit
   **40 passed / 0 failed**, a52 42/42, pin audit 40/0 PASS. Owner/integrator
   should cherry-pick `1a51af47` together with `5c0b84ec`.

## Changes

Branch `agent-14/help-fix12a`, commit `5c0b84ec` (plus this report/evidence):

- `src/ps4_app/runtime_engine.cpp` — checked `search_runtime->persist()` result
  in `launch_gameplay`; write-back status only true on successful save, fail
  with `status.last_error` on save failure (mirrors `begin_new_game`).
- `src/gameplay/search_runtime.cpp` — new `parse_int32_token` (optional `-`,
  full int32 range) used for `import_profile` ending parsing and
  `apply_round_progress_to_saved_profile` ending dedupe.
- `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp` — int32 ending
  token reload/dedupe regression (section 3) and persist-failure truthfulness
  regression (section 7).
- `tools/parity/fix12a_agent52_polarity_bridge_audit.py` — `runtime_round_writeback_persists`
  updated to require a checked `search_runtime->persist()` call and
  `gameplay_progress_written_back = persisted;` (no `(void)` cast).
- `reports/evidence/fix12a/agent-14/` — audit JSON/text outputs, ctest logs,
  bridge A/B logs, a16 owner-head/combined audit JSON, `audit_summary.txt`.
- `reports/helpers/fix12a-agent-14.md` — this report.

No original game files, binaries, media, or secrets were committed. No
pins/traces/goldens were modified (traces unchanged; pin audit 40/0 PASS).

## Verification

Environment: Windows RDP `C:\dgps4-a14`, Ninja Release build
`C:\dgps4-a14\work\build14` (MinGW g++ 14.2.0, CMake 3.31.6, Python 3.12.10).
Evidence under `reports/evidence/fix12a/agent-14/`.

```powershell
# Owner final head 91579662 (baseline) + final tree after 5c0b84ec
ninja -C work\build14                                   # BUILD_EXIT=0
ctest --test-dir work\build14 --output-on-failure -j 4  # EXIT=0, 205/205 passed (27.61 s)

# A/B of the new bridge regression checks (old source vs fixed source)
work\build14\bin\dg_fix12_agent9_saved_progress_bridge_tests.exe
#   old source: EXIT=1, 10 failed checks (bridge_ab_old.txt)
#   fixed:      EXIT=0, "dg_fix12_agent9_saved_progress_bridge_tests: all passed"

# Audits on final tree with original exe (sha256 9c657b78...cc5aa082)
python tools\parity\fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:\dgps4-cache\original
#   checked=42 passed=42 failed=0 -> PASS
python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <orig.exe>
#   checked=36 passed=36 failed=0 skipped=0 -> PASS
python tools\gameplay\fix12a_agent56_restart_audit.py --exe <orig.exe> --repo . --json
#   passed=26 failed=0
python tools\parity\fix12_script_command_spec.py --repo . --exe <orig.exe> --quiet
#   PASS: 81 script checks, 7 exe checks
python tools\parity\fix12_condition_default_probe.py --repo . --exe <orig.exe> --json-out ...
#   PASS: 11/11 offline checks, 7/7 exe checks
python tools\parity\fix12_agent6_coin_flow_order_audit.py --repo . --quiet --json ...
#   PASS: 93/93 checks
python tools\parity\fix12a_agent19_result_command_audit.py --repo . --json-out ...
#   PASS: 1 run, 7 checks, 0 mismatches, trace hash 84d8b725fc947348
python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...
#   EXIT=0 (45 checks)
python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir work\build14 --out ...
#   pass=1 checks=26/26 skipped=0 errors=0
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build14 --json-out ...
#   verdict=PASS; pins 40 checked, 0 stale/missing; r15 598/153/84d8b725fc947348;
#   seed12345 598/e8295db5d337a882; p20 770/768/106429/a079ce1b...
python tools\parity\fix12_agent57_overkill_branch_audit.py --json-out ...
#   EXIT=0 PASS

# a16 residual (owned by agent-16, not committed here)
python <a16 audit from 1a51af47> --exe <orig.exe> --repo repo --json
#   on owner head: passed=26 failed=14
git apply --check <a16 diff 91579662..1a51af47>          # EXIT=0 on my tree
# combined local run (my 5c0b84ec + a16 patch):
ninja -C work\build14                                    # EXIT=0
ctest --test-dir work\build14 --output-on-failure -j 4   # 205/205 passed
# bridge test all passed; a16 audit passed=40 failed=0; a52 42/42; pin 40/0 PASS
```

## Handoff / Next steps

- Integrator (agent-20) / owner (agent-25): cherry-pick `5c0b84ec` from
  `agent-14/help-fix12a` (or merge the branch; it is on top of `91579662`).
  It is disjoint from a16's files except `runtime_engine.cpp` (different
  hunks; a16 patch applied cleanly on my commit).
- Also integrate helper a16's `origin/agent-16/help-fix12a` @ `1a51af47`
  (player-busted `+0x120` gate). Combined tree verified green locally as above;
  owner head alone still fails a16's audit 14 checks. If a20 merges both, the
  pin audit and `ctest 205/205` stay green (verified with combined patch);
  re-run the standard final pin/evidence refresh once on the merged head only
  if any other slice alters traces.
- Re-run `fix12a_agent52_polarity_bridge_audit.py` in owner's final evidence
  bundle if citing its output, because its `runtime_round_writeback_persists`
  check now expects the checked persist result (still 42/42).
- Remaining BLOCKED (unchanged): PS4 console / live original runtime capture
  of T26/T27 coin flow and `Delay(0.5)` timing; no hardware on this RDP.
