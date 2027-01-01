# fix12d — agent-49 helper report (ShowEnding/HideEnding separate fades + deduplicated endings counters)

## Summary

Slice: verify/land agent-49 r4 (`492fcb4c`) — separate ShowEnding/HideEnding fade state and deduplicated endings-recorded counters — on the fix12d base (`c73d1677`, agent-20/fix12).

- Branch `agent-49/help-fix12d` contains:
  - `38df488e` = clean cherry-pick of `492fcb4c` (r4) onto `c73d1677` (10 files, +505/-7).
  - a follow-up commit with the r4 test-pin fix required on the fix12d base, a new original-exe audit tool (`tools/parity/fix12d_agent49_ending_fade_dedup_exe.py`), and evidence under `reports/evidence/fix12d/agent-49/`.
- `agent-60/fix12d` was **not on origin** at 09:37Z, 09:50Z or 10:00Z (`git ls-remote origin refs/heads/agent-60/fix12d` empty), so verification was done on a local integration preview and exact-owner-head verification remains **PENDING** (blocker below).
- Preview verified: `c73d1677` + r4 (`e8c387bd`) + a50 `fd87de64` (`f7736f95`) + a11 `bb4b8fa6` (`edcb693b`) + the tick-pin fix (`4243f58b`) in local worktree `work/wt_a49_preview`.
- **Found and fixed one real defect in the cherry-pick:** r4's new test `fix12_bridge_full_round_endings_recorded_is_deduplicated` pinned `round.ticks == 32` (the bf31797d value). On `c73d1677`, the recovered F3/F4 BustPlayer coin-flip chain makes the full round 153 ticks, so the cherry-picked test failed (`got 153 vs 32`, 4/5 bridge tests). The dedup test is now tick-agnostic (`DG_CHECK(round.ticks > 0ULL)`); full-round tick/hash pins stay in the session/playthrough tests. After the fix: bridge 5/5, event_runtime 97/97.
- Original-exe evidence (cache fetched with `python bin\ps4-fetch.py ensure`, exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B): new audit tool PASS 22/22; `verify_av_cues_exe.py` PASS 42/42 commands / 386 checks / 130 ctor fields; `p15_agent34_ending_closure.py --check --verify-exe` OK (`ending_scripts=11 exe=verified`). Decoded bundle: ShowEnding x11 and HideEnding x11 each carry their own `FadeSeconds` (ShowEnding distinct 0.0/0.3; HideEnding 0.3 + KeepBackSeconds 0.2/0.7/1.0).

## Findings

### Confirmed (r4 slice, verified on preview)

1. **Separate fade state.** `RuntimePresentationState` has `ending_fade_seconds` (ShowEnding `FadeSeconds`) and `ending_hide_fade_seconds` (HideEnding `FadeSeconds`); `RuntimePresentationService::on_presentation_event` writes HideEnding's fade only to `ending_hide_fade_seconds` and keep-back to `ending_keep_back_seconds`, never overwriting the ShowEnding fade (`src/event_runtime/include/dg/event_runtime/condition_providers.hpp:116-127`, `src/event_runtime/src/event_router.cpp:327-340`). Original exe confirms the two command classes have independent serialized properties:
   - `BCS_ChobiCommand_ShowEnding` ctor `0x144d86520`: `mov dword ptr [rbx + 0xd8], 0x3f000000` (FadeSeconds default 0.5f), `mov byte ptr [rbx + 0xdc], 0` (Wait=false); Execute `0x144d86610` loads `movss xmm0, [rbx+0xd8]` before `call 0x144d99e70`.
   - `BCS_ChobiCommand_HideEnding` ctor `0x144d7ef80`: `xor eax,eax; mov qword ptr [rbx+0x98], rax` (zeroes FadeSeconds `+0x98` and KeepBackSeconds `+0x9c` together), `mov byte ptr [rbx+0xa0], 1` (Wait=true); Execute `0x144d7f010`: `movss xmm2, [rbx+0x9c]`, `movss xmm1, [rbx+0x98]`, `call 0x144d99770`.
   - Unit test `event_router.ending_show_and_hide_fades_are_separate` passes with distinct values (show 0.8, hide 0.2, keep_back 0.4): `dg_event_runtime_tests` 97/97.

2. **Deduplicated endings counters.** `RuntimeSaveService::new_endings_recorded()` counts only `achieve_ending` events with `ending_id > 0` whose id is not already in `profile.achieved_ending_ids` before mutation; `EventRouter::runtime_save()` exposes the router-owned service only while it is the bound save service (cleared on replacement/rebind); `runtime_engine.cpp` (`gameplay_endings_recorded`) and `playthrough.cpp` (`script_endings_recorded`) use it with `count_kind("achieve_ending")` only as fallback when no runtime save service is bound. Original exe confirms append-only-when-absent dedup:
   - Wrapper `0x144d72190`: reads EndingID `[rsi+0x98]`, `jle` rejects non-positive, scans 0x38-byte entries matching `byte[rcx+0x18]==0` and `dword[rcx+0x20]==EndingID`, calls impl `0x144e051a0` only when found.
   - Impl `0x144e051a0`: `test edx,edx; je 0x144e05387` zero guard; for both ending-id int32 arrays (`[save+0x158]` and `[save+0x168]`) scans existing entries (`cmp dword ptr [rcx]/[rdx], edi`), jumps past the append when found (`je 0x144e052ee` / `je 0x144e05369`), and stores the id (`mov dword ptr [rax+rcx*4], edi`) only when absent; then `call 0x14211c740`. E8 callers of impl are exactly `0x144d1abde` and `0x144d72391`.
   - Unit test `event_router.endings_recorded_counts_deduplicated_new_entries` passes (preloaded id 2 → 0; new 1 → 1; duplicate 1 → still 1; preloaded 2 → still 1; new 3 → 2; non-positive 0 ignored; service replacement → `runtime_save()==nullptr`; rebind → fresh count 0).
   - `dg_ps4_runtime_engine_tests`: r4 assertion `CHECK_EQ(status.gameplay_endings_recorded, 1)` **passed**; the only failure in that binary is the pre-existing stale hash pin (`3a80607ffc002bcb` vs actual `d4693f732f73531a`).
   - Full-round playthrough counters: `script_endings_recorded=1`, `script_ending_shows=1`, `script_ending_hides=1`, `script_events_dispatched=658`, `script_events_routed=333`, `script_events_unrouted=0`, `script_faults=0`.

### Confirmed defect fixed on this branch

- `tests/gameplay/test_story_event_bridge.cpp` in r4 pinned `round.ticks == 32ULL`. On `c73d1677` the same full-round scenario runs 153 ticks (F3/F4 BustPlayer chain; same reason the base session tests are stale at 32/576). First run after cherry-pick: `Summary: 4/5 tests passed, 1 failed checks` → `test_story_event_bridge.cpp:320: round.ticks == 32ULL (got 153 vs 32)`. Fixed in the follow-up commit (helper branch) and preview `4243f58b`: `DG_CHECK(round.ticks > 0ULL)` with a comment; re-run `Summary: 5/5 tests passed, 0 failed checks`.

### Inherited base state (NOT caused by this slice)

- On preview, full `ctest` is `97% tests passed, 6 tests failed out of 201` — the same six stale-pin tests reported on unmodified `c73d1677` by a7/a32/a43 and by a11:
  - `137 gameplay.session_controller` (51/53 tests, 12 failed checks: expects 32 ticks/576 entries/`3a80607ffc002bcb`, seed12345 `4e4b5d9d06901372`; actual 153/597/`d4693f732f73531a` and `d0bde3b8aeb579cc`)
  - `185 dg_ps4_runtime_real_flow_tests` (stale 32/576)
  - `186 dg_ps4_runtime_engine_tests` (stale hash `3a80607ffc002bcb` vs `d4693f732f73531a`; r4 counter check passed)
  - `190 dg_fix12_agent51_overkill_bridge_tests` (stale 32/576/`3a80607ffc002bcb`)
  - `199 dg_playthrough_tests` (stale `session_entries` 576 vs 597)
  - `200 dg_playthrough_cli` (stale regex `records=748 body_records=746` vs actual 769/767)
- No failure involves endings, fades, dedup counters, or F7 navigation; preview introduces zero new failures versus base.
- Preview trace and playthrough match independently reported c73d1677 actuals: full round 597 rows / 153 ticks / hash `d4693f732f73531a` (601 lines incl. header/footer, 37,533 B, sha256 `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`), seed 12345 hash `d0bde3b8aeb579cc`, playthrough `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load`, trace sha256 `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7` (106,311 B), summary sha256 `1dcc168ba05d7c7156702816fc96eb77a32306ecd493913a6db88a478b569d23`; two runs byte-identical.

### Hypothesis / not claimed

- Mapping the two exe ending arrays `[save+0x158]` / `[save+0x168]` to the specific UPROPERTY names `EndingIDsReachedThisRun` / `AchievedEndingIDs` is inferred from `docs/gameplay/save_schema.md` + observed append order; the dedup-before-append fact itself is directly disassembled. The port counts new entries against `profile.achieved_ending_ids` (persistent list), which matches the recovery docs' persistent/run split.
- A35's independent cross-review (`7ac841c0`) is evidence/report-only; it was not merged into the source preview. Owner should apply its findings in the fix12d report.

## Changes

On `agent-49/help-fix12d` (on top of `c73d1677`):

- `38df488e` (cherry-pick of `492fcb4c`): `condition_providers.hpp`, `event_router.hpp`, `event_router.cpp`, `playthrough.cpp`, `runtime_engine.cpp`, `tests/event_runtime/test_event_router.cpp`, `tests/gameplay/test_story_event_bridge.cpp`, `tests/ps4_app/test_runtime_engine.cpp`, plus r4 evidence/report files.
- Follow-up commit:
  - `tests/gameplay/test_story_event_bridge.cpp`: tick-agnostic dedup test (`round.ticks > 0ULL`) replacing stale `== 32ULL`.
  - `tools/parity/fix12d_agent49_ending_fade_dedup_exe.py`: deterministic original-exe + story-bundle audit for ShowEnding/HideEnding separate properties and AchieveEnding dedup append (22 checks; SKIP exit 2 if exe/deps missing).
  - `reports/evidence/fix12d/agent-49/`: `fix12d_agent49_summary.json`, `exe_audit.json/.txt`, `av_cues_exe_verification.json/.txt`, `p15_agent34_ending_closure_check.txt`, `preview_build.log`, `ctest_full_201_preview.txt`, targeted test logs, `full_round_trace.jsonl`, `playthrough_run.txt`, `playthrough_summary.json`.
  - `reports/helpers/fix12d-agent-49.md`: this report.

## Verification

All commands run on this RDP (Windows, MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, Python 3.12.10).

- **Original exe cache**: `python bin\ps4-fetch.py ensure` → `Extracted 107 files into C:\dgps4-cache\original in 11s` / `CORE READY`; exe identity verified by sha256 `9c657b78…aa082`, size 151,393,064.
- **New exe audit**: `python -X utf8 tools\parity\fix12d_agent49_ending_fade_dedup_exe.py --json …\exe_audit.json` → `checks: 22/22 passed, 0 failed` / `RESULT: PASS`.
- **Existing AV-cue verifier**: `python tools\gameplay\verify_av_cues_exe.py --json …` → `commands: 42/42 passed; checks: 386 total, 0 failed; ctor fields verified: 130` / `RESULT: PASS`.
- **Existing ending-closure verifier**: `python -X utf8 tools\gameplay\p15_agent34_ending_closure.py --check --verify-exe --exe "…\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"` → `[p15-a34] check OK self_digest=sha256:d6fdbdba…e540 states=22 next_links=10 imports=54 ending_scripts=11 exe=verified`.
- **Preview configure/build**: `cmake -G Ninja -S work\wt_a49_preview -B work\build-a49-preview -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON` → rc 0; `cmake --build work\build-a49-preview -j 8` → `EXIT=0` (first attempt stopped by the 600 s tool timeout after 458 objects; restarted incrementally to 207/207).
- **Full ctest**: `ctest --test-dir work\build-a49-preview --output-on-failure -j 8` → `97% tests passed, 6 tests failed out of 201`, failures exactly the six inherited stale-pin tests listed above.
- **Targeted tests** (`work\build-a49-preview\bin\…`):
  - `dg_event_runtime_tests.exe` → `97 test(s) run, 0 failed` (includes both r4 tests).
  - `dg_story_event_bridge_tests.exe` → before fix `4/5 tests passed, 1 failed checks` (line 320 ticks 153 vs 32); after fix `5/5 tests passed, 0 failed checks`.
  - `dg_fix12_agent20_r23_bridge_tests.exe` → `3/3 tests passed, 0 failed checks`.
  - `dg_ps4_runtime_engine_tests.exe` → one failure only `test_runtime_engine.cpp:203` stale hash pin; r4 `gameplay_endings_recorded==1` passed.
  - `dg_gameplay_session_tests.exe` → `Summary: 51/53 tests passed, 12 failed checks` (all stale 32/576/hash pins; F7 and a50 nav tests pass).
- **Trace**: `dg_gameplay_session_trace.exe full_round` → `ticks=153`, `hash=d4693f732f73531a`, 601 lines (597 trace rows), 37,533 B, sha256 `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`; `full_round --seed 12345` → `hash=d0bde3b8aeb579cc`, 601 lines, 38,134 B, sha256 `3d1d5a5aebb21ffe94c7cf84da4a10c3553f9f1a099b3bb0e48c2c1be1def299`. Both match c73d1677 actuals.
- **Playthrough**: `dg_playthrough.exe --repo-root work\wt_a49_preview --out … --trace … --summary …` → `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load`; trace 106,311 B sha256 `a419bbc5…8dd7`; summary sha256 `1dcc168b…9d23`; second run byte-identical; counters `script_endings_recorded=1 script_ending_shows=1 script_ending_hides=1`.
- **Preview commits**: `e8c387bd` (r4), `f7736f95` (a50 fd87de64; conflict in `main_game_session.cpp` resolved by keeping base `GameOverState` F5 flow-gated handler and adding `handle_wb_gameover_navigation` overrides only to Ending_01/Ending_02), `edcb693b` (a11 bb4b8fa6), `4243f58b` (tick-pin fix).

## Handoff / Next steps

- **For owner agent-60:** cherry-pick `38df488e` (or merge `agent-49/help-fix12d`), plus take the tick-pin fix commit (`git cherry-pick 38df488e..agent-49/help-fix12d` or apply the one-line test change `DG_CHECK(round.ticks > 0ULL)` in `tests/gameplay/test_story_event_bridge.cpp`). Keep `ending_hide_fade_seconds` and `new_endings_recorded()` intact when resolving other slices. On the final head refresh the inherited stale pins/goldens (597/153/`d4693f732f73531a`, p20 769/`a419bbc5…`) in the session/playthrough/real-flow/overkill-bridge/runtime-engine tests.
- **Exact owner head verification (PENDING):** `agent-60/fix12d` was not on origin at report time; once pushed, fetch it and re-run r4 targeted tests + ctest + original-exe audit on that exact commit and append results to the fix12d thread.
- **Truthful blockers:** live original runtime capture is **BLOCKED** (no capture harness); PS4 console verification is **PENDING** (host/static tests only, not claimed PASS).
