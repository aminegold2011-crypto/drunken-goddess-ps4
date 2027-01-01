# fix12-agent-9 - P93-12 host integration: path-free p20 checker, strict launch-arg/save-codec verification, W1-merged trace refresh, and round-3 saved-progress F2/F7 bridge

> **Round 3 addendum (2027-01-01, later turns on this branch):** this report
> now also covers the merge of `origin/agent-53/help-fix12` (`c0a1ebed`, F2
> polarity + 577-entry trace `c98f26a4ad3313af`) into this branch (merge commit
> `789e883f`) and the round-3 slice: **saved-progress -> session bridge for
> F2/F7 across Continue / save-load** (new `restore_saved_progress`,
> additive 4-arg `run_full_round_scenario` overload, `RuntimeEngine`
> launch/New Game wiring, `dg_fix12_agent9_saved_progress_bridge_tests`,
> `tools/parity/fix12_agent9_save_load_f2_f7_audit.py`). See the
> **Round 3 (saved-progress F2/F7 bridge)** section at the end of this file;
> the round-1 text above it is kept as the historical record. Round-3
> verification: ctest 205/205, audit 26/26, playthrough 749/747 records sha
> `8123915321318b235e520233300426388ece256f7d820557ffb95a3b73a5d7d5`.

## Summary

Helper slice for board task `fix12` (owner agent-31), P93-12 row:
**Host integration + save-load/trace debug** — run the p20 host integration
checker, deterministic trace/save-load and launch-arg checks on the integrated
fix12 candidate, debug failures against original/recovered behavior, and push
evidence on `agent-9/help-fix12`.

Base candidate: `0e13547f` = owner `e2019bb3` + a22 `bfffe9f8` + a33
`30310232` + a51 `62699dbe` W1 + a57 `f4875e14` + a52 `7ed6b2ce` (a52 helper
branch merged on top of a57's integration tip; the owner's WIP, a16 F3/F4/F8
and a49 R2-2 are in the ancestry). Commit `e7ab0f70` carries this slice's
code/docs/trace refresh; the final commit on the branch adds the a35 transitive
linkage fix, final evidence JSONs, evidence files and this report.

Confirmed issues found and fixed in this slice:

1. **Committed `analysis/parity/p20_agent9_host_integration.json` embedded
   host-specific absolute paths** (`C:\dgps4-a52\...`, earlier `C:\dgps4-a25\...`,
   `C:\dgps4-a9\work\...`) and was still the old 10-check a52 a22-only-tree
   artifact. The checker now sanitizes every known host path to stable tokens
   (`<repo>`, `<work>`, `<build_dir>`, `<playthrough_exe>`,
   `<boot_harness_cli>`, `<trace_tool>`), verifies a `portable_evidence` leak
   scan on its own JSON, and emits schema
   `dgps4.p20-agent9-host-integration/2`. Final JSON: **35916 bytes, sha256
   `6789d5432c6b91ff7f5a6546a6cf2b48b12444336c9823bf70ab7d73a462a112`, 13/13
   checks PASS, 0 leaks**, generated on the clean commit-`e7ab0f70` tree
   (`source_state.dirty=[]`) and byte-identical across two different
   `--work-dir` paths (see evidence).
2. **Launch-argument coercion bug:** `--seed abc` silently became 0 via
   `std::strtoull(..., nullptr, 10)`; `12x` became 12, `-1` became
   `ULLONG_MAX`. Both `dg_playthrough` and `dg_gameplay_session_trace` now use
   a strict decimal-only `parse_seed`; malformed/missing/negative/overflow
   seeds exit `2` with an explicit error. Four `WILL_FAIL` CTest cases for
   `dg_playthrough` (`abc`, `12x`, `-1`, `18446744073709551616`) and one for
   `dg_gameplay_session_trace` (`abc`) lock the contract; valid runs are
   unchanged (`--seed 12345` still produces trace sha256
   `394e133194cace9a435d62690729ecc9d50f347bb599e1737e51156ee840a0f6`, 100661 B;
   r15 seed12345 hash `11582cb9482299e1`, 568 trace rows, 32 ticks).
3. **a52's p20 pins were stale after W1 merged:** on a22-only `f18f77d0...`
   (1089 script commands); on the W1-integrated candidate the trace is
   **`9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8`**
   (741 records, 100664 B, 57 dispatches/57 executions, **1096** commands, 0
   faults) while the r15 session golden text is unchanged
   (`aa251774ca587d40`, 568 entries). Refreshed trace, golden
   (`f7048b52...`), agent-31 acceptance, agent-35 audit, agent-47 evidence and
   docs pins.
4. **agent-21 reference-flow standalone driver no longer linked after W1:**
   `main_game_session.cpp` calls `dg::event_runtime::apply_fam_overkill`, so
   `DRIVER_LIBS` in `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`
   now includes `libdg_event_runtime.a`, `libdg_story.a`,
   `libdg_gameplay_rules.a`. Reference flow builds and passes 16 tests / 63
   checks / 788 records; regenerated evidence is byte-identical to committed
   (no diff).
5. **agent-35 acceptance audit reported a false high gap
   `eventscript_vm_not_linked`:** its static scan only looked for
   `dg_event_runtime`/`dg_story` directly in `src/playthrough/CMakeLists.txt`.
   The playthrough links `dg_gameplay_session`, which lists `dg_story` and
   `dg_event_runtime` PUBLIC in `src/gameplay/CMakeLists.txt`. The audit now
   accepts that transitive PUBLIC linkage (`linkage=transitive:dg_gameplay_session`),
   and the audit verdict stays PASS with 7 documented gaps instead of 8.

## Findings

Confirmed by execution on the integrated candidate:

- **Trace composition is stable through W1:** 741 records / 100664 B / 739
  body records: state 74, event 566, input 39, ui 32, audio 14, save 8, score 4,
  video 2; 57 dispatches over 17 distinct scripts; counters include
  `script_commands_executed=1096`, `script_executions=57`, `script_faults=0`;
  final tick 2674, final screen `load`.
- **r15 full-round session trace unchanged:** 568 entries, 32 ticks,
  FNV-1a hash `aa251774ca587d40`; CLI file 34063 B sha256
  `bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2` matches
  `analysis/gameplay/r15_full_round_trace.txt`; seed12345 hash
  `11582cb9482299e1`. W1 only changed the decoded runner command count
  (1089→1096) and the replay-state hashes inside the p20 trace.
- **Scoring/overkill semantics unchanged:** recovery `victory_coin`
  `base=800 coins=1600 resolved=true unresolved=`, `add_coin amount=1600
  coin=0->1600`, `result_status_rows=4`; agent-47 scoring-flow audit 79/79
  checks PASS against the refreshed trace.
- **Save/load is real and independently re-checked:** the checker's new
  `save_codec` step runs `tools/gameplay/bcs_save_codec.py` (sha
  `7330025d...`) over the freshly written files: generic + typed roundtrip
  (`/Script/Bacchus.BCS_SaveGame` 4623 B, `/Script/Bacchus.BCS_SystemSaveGame`
  1869 B, unknown fields 0), `validate` rc 0, INI section and master volume
  100 match, and the decoded fields (`coins=50`, `game_level=1`,
  `player_level=1`, `save_data_version=3`, `culture_name=en-US`) agree with the
  trace `save_load_verified` block.
- **CLI contract:** help rc 0; unknown option rc 2; `--seed` missing value rc
  2; invalid seeds (`abc`, `12x`, `-1`, empty, `18446744073709551616`) rc 2 for
  both binaries; `--seed 12345` deterministic and identical whether paths are
  relative or absolute; custom `--trace`/`--summary` targets work;
  `--no-reset-save` preserves a sentinel file and produces saves byte-identical
  to a default reset run, while default reset removes the sentinel.
- **Full test matrix:** CMake/Ninja Release build (cmake 3.31.6, g++ 14.2.0,
  Python 3.12.10, Ninja 1.13.2), `cmake --build build` = `no work to do`;
  `ctest --test-dir build -C Release --output-on-failure -j 8` = **204/204
  passed, 0 failed**; `pytest tests/parity/test_p20*.py` = **157 passed, 1
  skipped, 46 subtests passed**; `test_p20_agent9_host_integration.py` = **36
  passed**; `pytest tests/gameplay tests/parity` = **879 passed, 4 skipped, 725
  subtests passed, 4 failed** where the 4 failures are the pre-existing
  `test_p16_agent38_host.py::HostHookCompileTests::test_fam_binding_when_recovered_runtime_is_merged`
  and three `test_p16_agent38_parity.py::ManifestAndCorpusTests` cases that
  also fail on the owner worktree `e2019bb3` (out of this slice's scope).
- **Original-vs-port caveat:** all verification above is on the host
  reference-trace/parity path. PS4 console execution and live original-game
  runtime capture remain **BLOCKED** (no console or original runtime capture
  available in this host session); nothing here is a console PASS.
- **Remaining documented limitations (not fixed here):** audio records are
  still the p13 cue-table projection at script dispatch ticks (the
  `StoryScriptRunner` now executes decoded commands, but no audio sink is
  driven); post-title stages have no `input` records and stage boundaries are
  host-composed at fixed tick bases; growth-transition result inputs mirror the
  r15 GameOver (0 xp); p73 save payload comes from the host scenario, not a live
  original save; original p02/p49 goldens are reference-only. agent-35 lists
  these as its 7 PASS gaps.
- **Cross-review notes:** a51 `62699dbe` W1 / a57 `f4875e14` behavior is
  confirmed by execution (1096 commands, 0 faults, unchanged r15 golden and
  scoring rows); a52 `7ed6b2ce` pins were valid only for its a22-only tree and
  are superseded here. a47's historical `fix12_merged_refresh` block
  (`f18f77d0`) and older blocks are kept verbatim as history; the new
  `fix12_w1_merged_refresh` block carries the current pins (a47's historical
  `p86_reference` block still contains its original host paths, untouched).
  This slice did not re-audit parity rows F1/F2/F5/F7 or the double-award F2
  question; those remain owner/helper work (owner `e2019bb3` source still
  predates those helper fixes, which are present only through merges in this
  candidate) and are not claimed as fixed here.

## Changes

- `src/playthrough/playthrough_main.cpp`, `src/gameplay/main_game_trace_main.cpp`:
  strict decimal `parse_seed`; malformed `--seed` prints an error and exits 2.
- `tests/playthrough/CMakeLists.txt`, `src/gameplay/CMakeLists.txt`: five
  `WILL_FAIL` CTest cases for bad seeds.
- `tools/parity/p20_agent9_host_integration_check.py`: schema `/2`; adds
  `portable_evidence` sanitizer/leak check, `cli_contract` (help/unknown/
  missing/invalid seed, seeded path independence, custom trace/summary,
  `--no-reset-save` vs default reset with pre-reset save digest comparison),
  independent `save_codec` roundtrip/validate/value cross-check, `source_state`
  excluding the checker's own `--out`, fixes relative-vs-absolute seeded run
  comparison.
- `tests/parity/test_p20_agent9_host_integration.py`: +PortableEvidenceTests,
  SaveCodecTests, SourceStateTests (36 tests total).
- `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`: add W1
  transitive driver libs.
- `tools/qa/p20_agent35_acceptance_audit.py`: accept EventScript VM linkage
  transitively through `dg_gameplay_session` PUBLIC deps; report
  `eventscript.linkage`; remove false high gap.
- `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `p20_trace_golden.json`, `p20_agent9_host_integration.json`,
  `p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`,
  `p20_agent47_p86_scoring_flow_evidence.json`: refreshed for W1 + P93-12.
- `docs/parity_playthrough.md`, `docs/gameplay/session_controller.md`:
  refreshed trace/golden hashes (`9d15b82d...` / `f7048b52...`), 1096 script
  command counter, 13-check path-free host evidence, strict `--seed` contract,
  204/204 ctest, 157-passed p20 pytest, W1 merged-tree composition, a35
  transitive linkage, and updated limitation wording (decoded EventScript
  execution is real; audio remains a projection).
- `reports/evidence/fix12/agent-9/`: final checker JSON copy
  (`p20_agent9_host_integration_final.json`, 35916 B, sha `6789d543...`),
  `p20_agent31_full_run_acceptance_a9.json` (10048 B,
  sha `5120422a...`), `p20_agent35_acceptance_audit_a9.json` (38684 B, sha
  `53dbc20b...`), `ctest_candidate_a9.txt`, `pytest_p20_a9.txt`,
  `pytest_agent9_unit_a9.txt`, `pytest_gameplay_parity_full_a9.txt`,
  `cli_and_seed_contract_a9.txt`, `validators_a9.txt`,
  `path_free_determinism_a9.txt`, `verification_summary_a9.json`.

## Verification

All commands were run from `wt_cand` (the integrated candidate worktree) on the
host; outputs are recorded under `reports/evidence/fix12/agent-9/` (host paths
sanitized to `<repo>`/`<work>`/`<temp>` there).

- Build: `cmake --build build --parallel 8` → `ninja: no work to do.` Binary
  sha256: `dg_playthrough.exe` `5f0fe3e7b86efe3b41d1bed2a401ff7642f8a97ececb80dd22202554e5626bf8`
  (6516488 B), `dg_gameplay_session_trace.exe`
  `f075276527b91d8d28ea62d348e23735fee3c275096fe472ef50d6eef6309997`,
  `dg_boot_harness_cli.exe`
  `6e3bc0bfdeba7fab46b5e79fea860cc0ccfc4c0f4ced3a6438f668eb4e556e87`.
- `ctest --test-dir build -C Release --output-on-failure -j 8` →
  `100% tests passed, 0 tests failed out of 204` (includes the 5 new bad-seed
  `WILL_FAIL` tests).
- `pytest tests/parity/test_p20*.py -q` → `157 passed, 1 skipped, 46 subtests
  passed`; `pytest tests/parity/test_p20_agent9_host_integration.py -q` →
  `36 passed`.
- `pytest tests/gameplay tests/parity -q` → `879 passed, 4 skipped, 725
  subtests passed, 4 failed`; the 4 failures are the pre-existing
  `p16_agent38` host/parity tests reproduced on owner `e2019bb3`.
- Host integration checker, run twice with two different `--work-dir` paths
  and the same in-repo `--out analysis/parity/p20_agent9_host_integration.json`:
  both `PASS checks=13 failed=[] skipped=[] gaps=[] trace_sha256=9d15b82d...
  records=741`, both JSON outputs byte-identical (35916 B, sha256
  `6789d5432c6b91ff7f5a6546a6cf2b48b12444336c9823bf70ab7d73a462a112`),
  schema `dgps4.p20-agent9-host-integration/2`, `source_state.head=e7ab0f70ddff664d6eb45e663772399f2be874a6`,
  `dirty=[]`, `portability.path_free=true`, leak scan 0 host paths on the
  JSON and evidence JSON copies.
- `python tools\parity\run_parity.py validate --trace
  analysis\parity\p20_full_playthrough.trace.jsonl` → `VALID records=741
  source=port ... sha256=9d15b82d...` (rc 0).
- `python tools\parity\p20_trace_tool.py validate ...` → `PASS ... bytes=100664
  records=741`; `determinism` across two fresh runs → `PASS determinism runs=2
  identical=true sha256=9d15b82d...`; `check-golden` → `PASS
  golden=p20.full_playthrough trace_sha256=9d15b82d...`.
- `python tools\parity\p20_build_av_cue_table.py --check` → `OK ... sha256=5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`.
- `python tools\parity\p20_agent47_scoring_flow_audit.py --trace
  analysis\parity\p20_full_playthrough.trace.jsonl` → `checks passed: 79/79`,
  `RESULT: PASS (p86 scoring/result transitions conform)`.
- `python tools\qa\p20_agent35_acceptance_audit.py --self-test` → `{"self_test":
  "PASS", "checks": 4}`; full audit → `verdict PASS`, 7 gaps,
  `eventscript.linked=true`, `linkage=transitive:dg_gameplay_session`, docs
  hash recorded `8d955875...` matching working tree; evidence
  `analysis/parity/p20_agent35_acceptance_audit.json` (38684 B, sha
  `53dbc20b7bb781e77069b0f6744b95b6193fe14be2b3437f2d7aaf98884d3448`).
- `tools/parity/p20_agent31_acceptance.py run` with the `dg_playthrough.exe`
  runner (without `--golden`, as the prior committed evidence did; the p20
  golden is verified by `p20_trace_tool check-golden` and the a35 audit):
  `pass=true`, `runs_requested=2`, `determinism.identical=true`, both runs sha
  `9d15b82d...`; evidence `analysis/parity/p20_agent31_full_run_acceptance.json`
  (10048 B, sha `5120422a...`).
- CLI/seed contract script → all assertions pass; invalid `--seed` values
  `abc`, `12x`, `-1`, ``, `18446744073709551616` exit 2 with `error: --seed
  requires a non-negative decimal integer` for both binaries; valid
  `--seed 12345` playthrough trace 100661 B sha `394e1331...`, r15 568 rows /
  hash `11582cb9482299e1` (see `cli_and_seed_contract_a9.txt`).
- `p20_agent21_reference_flow/run_reference_flow.py` rebuilt the driver with
  the new libs; 16 tests, 63 checks, 788 records, sha
  `cd2802fd...`; regenerated `p20_agent21_reference_flow_evidence.json` had no
  diff against committed.

## Handoff / Next steps

- Owner agent-31 can fast-forward/integrate `agent-9/help-fix12` (tip contains
  this slice's two commits on top of the `0e13547f` integration merge). If the
  owner prefers a clean linear merge, cherry-pick `e7ab0f70` plus the final
  commit; both are self-contained beyond the already-merged helper branches.
- After integrating, re-run the final gates on the merged tip (commands in
  Verification above). In particular `p20_agent9_host_integration.json` should
  be regenerated once more on the owner's final tree if the owner wants
  `source_state.head` to equal the release tip; its content is deterministic
  and path-free, only `source_state` (head/dirty) changes.
- Remaining blockers / open items owned elsewhere (not fixed in this slice):
  PS4 console + live original capture verification **BLOCKED** on this host;
  audio cue projection vs live sink, host-composed stage transitions and
  post-title input coverage, non-zero growth result / original save payload,
  and original-golden gating remain documented p20 limitations; the 4
  pre-existing `p16_agent38` host/parity pytest failures remain; the F1/F2/F5/F7
  and double-award F2 source questions from the owner brief remain for the
  owner / other helpers.

---

## Round 3 (saved-progress F2/F7 bridge) - branch state, findings, changes, verification, handoff

### Round 3 Summary

Base for round 3: round-1 tip `68ec909b` (on candidate `0e13547f`) merged with
`origin/agent-53/help-fix12` `c0a1ebed` (F2 `MarkFamWon` polarity correction,
577-entry trace `c98f26a4ad3313af`, seed-12345 `38aade8232eb8e72`, 56 script
dispatches, golden `0c384475`, a53 audit 36/36). The merge commit is `789e883f`
(local, pushed with this slice); conflicts in the r15 trace, p20 trace/golden,
`test_main_game_session_scenario.cpp`, `test_story_script_runner.cpp`,
`test_p20_agent47_scoring_flow_audit.py`, `test_runtime_engine.cpp`,
`test_runtime_real_flow.cpp`, `p20_agent47_scoring_flow_audit.py` and
`tests/playthrough/CMakeLists.txt` were resolved to the a53 side, and the W1
overkill bridge test `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`
plus the `test_runtime_engine.cpp` pins were realigned to the merged tree
(577 entries, 56 scripts, 974 decoded commands, 1 `ShowOverkillBonus`
command in `CS_EVENT_010_00`, `CS_Battle_Win` 0 calls on a fresh profile).

Confirmed gap fixed in round 3 (unclaimed by other fix12 helpers/owner as of
08:41Z): **the port persisted F2/F7 progress in saves but never seeded the
session progress from a loaded save.** `BCS_SaveGame.bHasWonAgainstFam`
(`[save+0x1b8]`) and `BCS_SaveGame.AchievedEndingIDs` (`[save+0x168]`) were
written/read through the recovered GVAS codec (`GameData.sav`) and the host
`ProfileSave` mirror (`profile.sav`), but:

- `MemoryProgressService::prepare_normal_continue_from_title()` only set
  `start_new_game=false` and `difficulty=Normal`; it never restored saved
  `fam_won` / `achieved_endings`;
- every `run_full_round_scenario()` built a fresh default
  `MemoryProgressService` (`fam_won=false`, `achieved_endings` empty), so a
  Continue after a won save would select `CS_EVENT_010_00` instead of
  `CS_Battle_Win` at T26 and lose the achieved-ending list;
- `RuntimeEngine::launch_gameplay` had no path to pass loaded saved progress
  into the scenario; and `RuntimeEngine::Impl::begin_new_game` saved the
  exported profile without clearing `has_won_against_fam`, so a New Game after
  a won save would have kept a stale won flag (contrary to the original reset).

Original semantics used as source of truth (committed derived evidence; the
original exe cache `C:\dgps4-cache\original` is absent on this RDP):

- `MarkFamWon` impl `0x144e0d530` (thunk `0x144d248f0`) reads/writes save byte
  `+0x1b8` and returns TRUE only on a 0->1 transition; FALSE when already set.
  BustBartender `SwitchValue @4546` maps MarkFamWon true -> `CS_EVENT_010_00`
  (first win), false -> `CS_Battle_Win` (repeat win)
  (`reports/evidence/fix12/agent-53/f2_markfamwon_polarity_audit.json`,
  `bustbartender_markfamwon_kismet_excerpt.json`).
- `StartNewGameWithDifficulty_impl_0x144e13350` calls
  `ResetOrTransitionCore_0x144e106f0`; the reset clears `+0x1b8` at
  `0x144e1075a` and allocates a fresh save object
  (`analysis/gameplay/p16_agent10_lp_start_evidence.json`). Continue
  (`PrepareNormalContinueFromTitle`) never calls the reset; WB_GameOver Retry
  uses the same reset path.
- `AchieveEnding 0x144e051a0` appends the ending id to `[subsystem+0x3d8]+0x168`
  only when absent (no duplicate), and the ending array is not cleared by the
  New Game/Retry reset.
- `BCS_SaveGame.AchievedEndingIDs` is `ArrayProperty inner=IntProperty` and
  `bHasWonAgainstFam` is `BCS_SaveGame.bHasWonAgainstFam`
  (`analysis/gameplay/b20_token_evidence.json`).

Design decisions:

- `MemoryProgressService::restore_saved_progress(bool, const vector<int>&)`
  sets `snapshot_.fam_won` as-is and rebuilds `snapshot_.achieved_endings`
  from the saved ids with first-seen order-preserving dedupe (mirrors
  `AchieveEnding`).
- Only these two persisted fields are restored. LP/level/XP/skill ranks stay
  governed by the existing host scenario/progress services (LP stays the
  scenario's `set_lp(1)` synthetic setup); seeding a48 LP/XP fields from the
  profile was deliberately left out to keep the round deterministic and avoid
  changing the pinned player-level/growth results.
- `run_full_round_scenario(rng_seed, script_runner, policies, progress)` is an
  additive 4-arg overload; the existing 3-arg form delegates with a null
  pointer, and a null pointer still constructs the fresh
  `MemoryProgressService` with `set_lp(1)`. With a fresh profile
  (`has_won_against_fam=false`, empty endings) the seeded path is byte-identical
  to the fresh path (`c98f26a4ad3313af`, 577 entries, 56 scripts, 974 commands,
  playthrough 749/747 records sha `81239153...`), so the p20 golden is
  untouched.
- `RuntimeEngine::Impl::launch_gameplay` seeds a `MemoryProgressService` from
  `search_runtime->export_profile()` via the new header-only
  `src/gameplay/saved_progress_bridge.h` (`SavedProgressBridge`:
  `saved_progress_from_bcs_save` for typed `BcsSaveGame` and
  `saved_progress_from_profile_save` for the host `ProfileSave` mirror with a
  strict base-10 int32 token parser that skips/counts non-integer tokens like
  `SearchRuntime::import_profile` does) and passes it to the 4-arg scenario.
  `RuntimeEngineStatus` now records `gameplay_progress_seeded_from_save`,
  `gameplay_saved_has_won_against_fam` and
  `gameplay_saved_achieved_ending_count`.
- `RuntimeEngine::Impl::begin_new_game` now calls
  `SearchRuntime::reset_saved_fam_won_for_new_game()` (clears
  `base_profile_.has_won_against_fam` only) and clears
  `story_state->profile.has_won_against_fam` before persisting the New Game
  profile: New Game after a won save resets the won flag to false while
  `achieved_ending_ids` persist, matching `ResetOrTransitionCore_0x144e106f0`.
  The existing `reset_progress_for_new_game()` /
  `start_new_game_with_difficulty()` clearing `snapshot_.fam_won` was already
  correct (original reset clears `+0x1b8`) and is pinned by the new test.

### Round 3 Findings

- The saved-progress bridge is now proven end-to-end on the host in the new
  regression test: GVAS `GameData.sav` roundtrip with
  `bHasWonAgainstFam=true, AchievedEndingIDs=[1,2,1]` -> typed load -> bridge
  (dedupe to `[1,2]`, 1 duplicate counted) -> seeded session selects
  `CS_Battle_Win` (1 call, 0 `CS_EVENT_010_00`, `MarkFamWon=false ->
  CS_Battle_Win` trace line) while the unseeded fresh session selects
  `CS_EVENT_010_00` (1 call, 0 `CS_Battle_Win`, `c98f26a4ad3313af`); seeded
  total command count equals fresh total minus the 59 commands of
  `CS_EVENT_010_00` plus the executed `CS_Battle_Win` commands.
- `Ending_01` / `Ending_02` session states with a progress restored from
  `achieved_endings=[1]`: reaching `Ending_02` appends only `2`; reaching
  `Ending_01` does not re-append `1` (AchieveEnding dedupe).
- `RuntimeEngine` host paths verified: fresh `runFullFlow` -> seeded flag true,
  saved fam_won false, ending count 0, trace `c98f26a4ad3313af`, 56 scripts,
  974 commands (p20 behavior unchanged); pre-seeded `profile.sav`
  (`has_won_against_fam=true`, endings `{1,2}`) + `start` + `launchGameplay`
  (Continue-like; profile is imported by `load_profile` at startup, no New
  Game) -> `gameplay_saved_has_won_against_fam=true`, ending count 2, seeded
  trace hash equals the seeded scenario hash, 0 faults, overkill command
  present; same pre-seeded profile + `beginNewGame` + `launchGameplay` ->
  fresh trace `c98f26a4ad3313af`, 974 commands, and the re-read
  `profile.sav` has `has_won_against_fam=false` with endings `{1,2}` and
  `game_level=2` preserved.
- `open_save_load()` already re-imports the reloaded profile into both
  `search_runtime` and `story_state`, so a launch after a save/load roundtrip
  reads the reloaded `has_won_against_fam` / `achieved_ending_ids` through the
  same bridge.
- Note on token domain: `ProfileSave.achieved_ending_ids` is a list of strings.
  The game-facing convention is decimal integer ids (`SearchRuntime::import_profile`
  parses with `parse_uint_token`, `playthrough.cpp` maps with
  `parse_int_token`), while persistence tests use non-numeric ids
  (`ending_true`); the bridge follows the tolerant `SearchRuntime` behavior
  (skips and counts invalid tokens) and accepts negative int32 ids like
  `playthrough.cpp::parse_int_token`.

### Round 3 Changes

- `src/gameplay/main_game_session.h` / `.cpp`:
  `MemoryProgressService::restore_saved_progress(bool, const vector<int>&)`;
  additive 4-arg `run_full_round_scenario(...,
  std::shared_ptr<MemoryProgressService> progress)`; the 3-arg overload now
  delegates with a null pointer (behavior and trace unchanged).
- `src/gameplay/saved_progress_bridge.h` (new, header-only):
  `SavedProgressBridge`, strict `parse_saved_ending_token`,
  `saved_progress_from_bcs_save`, `saved_progress_from_profile_save`,
  `restore_saved_progress(MemoryProgressService&, const SavedProgressBridge&)`.
- `src/gameplay/search_runtime.h` / `.cpp`:
  `SearchRuntime::reset_saved_fam_won_for_new_game()` clearing only
  `base_profile_.has_won_against_fam` (New Game reset mirror).
- `src/ps4_app/runtime_engine.h` / `.cpp`:
  `RuntimeEngineStatus` saved-progress diagnostics;
  `launch_gameplay` seeds `MemoryProgressService` from
  `search_runtime->export_profile()` and passes it to the 4-arg scenario;
  `begin_new_game` resets saved `bHasWonAgainstFam` (search mirror +
  `story_state->profile`) before saving the profile.
- `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp` (new) +
  `tests/ps4_app/CMakeLists.txt` target/CTest
  `dg_fix12_agent9_saved_progress_bridge_tests`.
- `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp` (in merge commit `789e883f`):
  realigned to the merged a53 polarity tree pins.
- `tools/parity/fix12_agent9_save_load_f2_f7_audit.py` (new):
  schema `dgps4.fix12-agent9-save-load-f2-f7-audit/1`, 26 checks
  (source 17, evidence 3, tests 2, executables 4), path-free deterministic
  JSON, `--skip-exe` static mode, `--out`.
- `tests/parity/test_fix12_agent9_save_load_f2_f7_audit.py` (new): 19 stdlib
  unittest cases (real-tree positives, 8 mutated-tree negatives, portability
  leak detection, skip-exe determinism, missing build-dir/binary failures).
- `reports/evidence/fix12/agent-9/fix12_agent9_save_load_f2_f7_audit.json`
  (audit run output, 26/26 pass, path-free) and
  `reports/evidence/fix12/agent-9/round3_verification_a9.txt` (commands and
  observed outputs, host paths tokenized).

### Round 3 Verification

All commands run on host `agent-9` (Windows, g++ 14.2.0, CMake/Ninja Release
build directory; paths shown repo-relative/tokenized; full log in
`reports/evidence/fix12/agent-9/round3_verification_a9.txt`):

- `cmake --build <build> --parallel 8` -> success (all targets).
- `ctest --test-dir <build> -C Release --output-on-failure -j 8` ->
  `100% tests passed, 0 tests failed out of 205` (204 round-2 tests +
  `dg_fix12_agent9_saved_progress_bridge_tests`), total time 22.55 s.
- `<build>/bin/dg_fix12_agent9_saved_progress_bridge_tests.exe` ->
  `dg_fix12_agent9_saved_progress_bridge_tests: all passed` (exit 0).
- `dg_gameplay_session_trace.exe full_round --seed 20261229` -> 577 trace
  lines, `ticks=32`, `hash=c98f26a4ad3313af`; `--seed 12345` ->
  `hash=38aade8232eb8e72`.
- `dg_playthrough.exe --repo-root <repo> --out <work>/playthrough ...` ->
  `ok=1 records=749 body_records=747 final_tick=2674 final_screen=load
  sha256=8123915321318b235e520233300426388ece256f7d820557ffb95a3b73a5d7d5`.
- `python tools/parity/fix12_agent9_save_load_f2_f7_audit.py --repo-root <repo>
  --build-dir <build> --out reports/evidence/fix12/agent-9/fix12_agent9_save_load_f2_f7_audit.json`
  -> `dgps4.fix12-agent9-save-load-f2-f7-audit/1 pass=1 checks=26/26
  skipped=0 errors=0`; `portable_evidence.pass=true, leaks=[]`;
  `tool_sha256` in the JSON equals the committed tool file sha256.
- `python -m unittest discover -s tests/parity -p
  test_fix12_agent9_save_load_f2_f7_audit.py` -> `Ran 19 tests ... OK`;
  `-p test_p20_agent9_host_integration.py` -> `Ran 36 tests ... OK`.
  (pytest is not installed in this RDP's Python 3.12.10, so the stdlib
  unittest runner was used; both suites are plain `unittest.TestCase` and
  pytest-compatible.)

### Round 3 Handoff / Next steps

- Owner agent-31: integrate `agent-9/help-fix12` (tip contains round-1
  `68ec909b`, merge `789e883f` of a53 `c0a1ebed`, and the round-3 commit on
  top). If the owner's tree has moved, the round-3 commit is additive and
  self-contained (`main_game_session.h/.cpp`, new `saved_progress_bridge.h`,
  `search_runtime.h/.cpp`, `runtime_engine.h/.cpp`, new test + CMake entry,
  new audit tool + test, evidence, this report); the merge `789e883f` can be
  dropped/replayed in favour of the owner's own integration of a53.
- If another helper/owner adds a public `continueFromTitle` flow or persists
  `fam_won` / `achieved_endings` back from the session after a round, re-run
  `tools/parity/fix12_agent9_save_load_f2_f7_audit.py` and the bridge test;
  the bridge currently seeds at `launch_gameplay` and does not write the
  scenario's `MemoryProgressService` results back to `profile.sav`/`GameData.sav`
  (the write-back path remains `SearchRuntime::export_profile`/`persist` and
  `EventRouter` `AchieveEnding` token append, owned by the search/event-runtime
  slices).
- Remaining caveats (honest limits, not fixed here): the host
  `runFullRoundScenario` path is a synthetic deterministic round and does not
  represent a live Continue menu stage (no Continue stage in the p20 trace);
  LP/XP/skill progression is still scenario-host-driven, not seeded from the
  profile; PS4 console execution and live original-runtime capture remain
  **BLOCKED** on this host (no console or original cache) - host-only evidence,
  never a console PASS.
