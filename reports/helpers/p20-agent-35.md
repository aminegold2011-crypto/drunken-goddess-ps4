# p20 helper — independent verification of agent-44/p20 @ 486a7c44

Agent: **agent-35** (review/verify helper on p20; branch `agent-35/help-p20`).
Owner branch audited: `agent-44/p20` @ `486a7c44314e754d20c3406ea93e0ad42ccf90a0`
("p20: merge p74 host A/V playback harness"), fetched again at 16:24 UTC with no
new commits. All work below is new-files-only; no owner/peer file was edited.

> Assignment note: this session was launched as p20 helper at 16:00:40 UTC; the
> coordinator's p20 split/reassignment at 16:02:01 UTC recorded agent-35 as
> `reassigned ... now -> p94` and marked the p20 helper record done. This audit
> was already in progress and is delivered on `agent-35/help-p20` as independent
> evidence for the owner and the p88/p89/p90 split slices.

## Summary

**Verdict: BLOCKED — p20 acceptance is not met at `486a7c44`.**

- Clean Release Ninja build at `C:\dgps4-a35\build-p20-a35` (GNU g++ 14.2.0,
  `-DDG_BUILD_TESTS=ON`): **586 targets, exit 0** (`build.log`).
- Full ctest: **180/180 passed, 0 failed, 23.25 s** (`ctest.log`).
- A deterministic scripted 150-tick host run is reproducible byte-for-byte
  across two fresh save directories, and reaches:
  `boot_checks -> loading -> boot_notice -> boot_logo -> language_select ->
  title -> gameplay -> pause -> settings -> pause -> gameplay`.
- **Missing from the host playthrough:** menu/difficulty/opening/tutorial,
  bar round(s), search, result/level screen, real pause/settings UI, and
  gameplay save/load. The app shell's `gameplay`, `pause` and `settings`
  states are explicitly self-described clean-room cards over an embedded
  bitmap fallback font (`src/runtime/app_scene.h:5-12`), not recovered logic.
- **Trace contract split confirmed:** the raw `--jsonl-trace` passes the p51
  contract (`trace_contract.py`, exit 0, 184 records) but is rejected by the
  p14 validator (`run_parity.py validate`, exit 1,
  `header: missing required field 'provenance' (+3226 more)`).
- **p14 gate:** default gate passes **6/6 synthetic goldens**
  (`host_smoke_ok=true`), but `--require-original` exits 1 with
  `original=0, synthetic=6` — no original goldens in this snapshot.
- **Strict placeholder scan:** FAIL, **45 blockers + 36 warnings = 81
  findings**, 10/10 rules triggered across 271 files. Direct playthrough-path
  defects are also visible in `app_scene.h/.cpp` (clean-room states, embedded
  5x7 bitmap fallback font) independent of the scanner.
- Required owner deliverables `docs/parity_playthrough.md`, `reports/tasks/p20.md`
  and any end-to-end trace/golden are absent from `486a7c44`.

Confirmed findings vs hypotheses/blockers are separated below.

## Findings

### Confirmed — build, tests, deterministic scripted host flow

- Configured cache (`build-p20-a35/CMakeCache.txt`): `CMAKE_BUILD_TYPE=Release`,
  `CMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe` (GNU 14.2.0),
  `CMAKE_GENERATOR=Ninja`, `DG_BUILD_TESTS=ON`.
- `cmake --build C:\dgps4-a35\build-p20-a35 -- -j8 > build.log` -> exit 0,
  586 targets (last progress `[585/586]`; log 667 lines).
- `ctest --test-dir C:\dgps4-a35\build-p20-a35 --output-on-failure > ctest.log`
  -> `100% tests passed, 0 tests failed out of 180`; real 23.25 s.
- Re-runnable audit tool
  `tools/qa/p20_agent35_verify.py` (SHA-256
  `68b7a3f0e770dc0b4eff410d0b0c824bbbeb1a2092963b3027b42e5b016cc02d`)
  ran against `build-p20-a35\bin\dg_runtime.exe` (4,305,493 bytes, SHA-256
  `a4e71b443bd0a5a9f54b49a231754660329853237af75c096232e4a51e341e17`):
  - Input script: generated 305-byte ASCII script, SHA-256
    `b5b9eb28c5a4b5fcb0ba82056217f4bd4a5decfbd423e597cf3ca710ee7c3169`,
    138 applied input frames.
  - Two fresh-save runs (150 ticks, `--backend software`, 320x180,
    `--log-level off`, `--no-telemetry`) produced identical outputs:
    - JSONL: 57,719 bytes, SHA-256
      `8e2c6607e0b1e5a4d39451b92d1932d0c24e0465cfee734a960941c231be7756`
    - legacy trace: 32,401 bytes, SHA-256
      `2c00cbac8d30a1a5296028070ea28d15e4803a6fea8b50bac454180beb8d486a`
    - golden: 669 bytes, SHA-256
      `8534b85a9813e0f0c0ed2644af121466d23faab1815b4c54410d0ef3bd49df48`
  - Trace tick counts: loading 2, boot_notice 38, boot_logo 42,
    language_select 6, title 6, gameplay 26, pause 18, settings 12.
  - State-transition ticks: boot_checks t1, loading t1, boot_notice t3,
    boot_logo t41, language_select t83, title t89, gameplay t95, pause t103,
    settings t115, pause t127, gameplay t133.
  - Summary: `final_state=gameplay`, `score=0`, `entered_gameplay=true`,
    `last_title_action=NewGame`, `last_ui_event=pause_resume`,
    `boot.trace_hash=3a5b1dcac14665a0`, framebuffer PNG/SHA
    `bf1f18a272a87ae63d6ca42f650829e084c97d15202eba4d06fec08d1677c68d`,
    184 JSONL records
    (`audio_cue=6, header=1, input=150, save_event=2, screen=11,
    state_transition=11, summary=1, video_cue=2`).
  - Note the only interactive event in gameplay is `kMenuConfirm` adding 10
    score (see below); the scripted flow exits gameplay before confirming, so
    final score stays 0.

### Confirmed — playthrough stages missing or clean-room

- `src/runtime/runtime_app.cpp:120-122` defines app states as only
  `gameplay`, `pause`, `settings`; `card_for_state` (lines 146+) renders those
  three as cards.
- Title callback `src/runtime/runtime_app.cpp:813-831` maps `NewGame` **and**
  `Continue` to `make_gameplay_state`, `Settings` to
  `make_settings_overlay_state`, `Exit` to quit. There is no `Search`, round,
  result, load or save-slot transition.
- `src/runtime/app_scene.h:5-12` says:
  - `TextRenderer with an empty FontStack (deterministic embedded bitmap
    fallback font; no game font binaries are required)` — violates the real
    asset/UI requirement (p88/p90 scope as well);
  - `The gameplay / pause / settings states below are deliberately small clean
    room states ... later gameplay tasks plug into.`
- `src/runtime/app_scene.cpp`:
  - `GameplayState` (line 29) handles `kMenuConfirm` at line 49 with
    `shared_->score += 10;` — no board, bottles, turns, drinks, hand, RNG,
    EventScript, Fam/search or round state.
  - `PauseState` (line 93) has only `{"RESUME", "SETTINGS", "QUIT"}` (line 176).
  - `SettingsOverlayState` (line 182) only toggles
    `"AUDIO UI TONE: HIGH" / "AUDIO UI TONE: NORMAL"` (line 226) and has no
    settings persistence callback.
- `src/runtime/CMakeLists.txt` links `dg_bar_runtime` and `dg_search_runtime`
  as dependencies, but the `dg_runtime_app` source list (`app_scene.cpp`,
  `runtime_app.cpp`, etc.) never references `search_runtime`,
  `make_search_state`, `result_state`, `MainGameSession`/`main_game_session`,
  or `ui_flow_runtime`. `runtime_cmake_has_main_game_session=false`.
- A recovered 22-state session controller does exist separately in
  `src/gameplay/main_game_session.*` with harness `dg_gameplay_session_trace`
  (`full_round`: 559 entries, 32 ticks, trace hash `18ab32864d7c9869`, ctest
  passes), but it is **not linked or driven by `dg_runtime`** (not in runtime
  app deps). Its tests do not make the host playthrough end-to-end.

### Confirmed — save/load behavior

- Fresh-save full run wrote exactly two files under `--save-dir`:
  - `GameUserSettings.ini` (464 B, SHA-256
    `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`,
    starts `[/Script/Bacchus.BCS_GameUserSettings]` with recovered defaults);
  - `SystemData.sav` (1,866 B, SHA-256
    `4f779c2556ab23f669b610600fbe303cbce2785cd7659bbf0017f3d672686be1`,
    `GVAS` magic, version 3, culture `en`).
- No `GameData.sav` or `ChallengeData.sav` was created; no gameplay save
  writer exists in the runtime app sources.
- Resume run (60 ticks, no script, same `--save-dir`) took only
  `boot_checks -> loading -> title (t3)` and stayed in title; it skipped
  boot_notice/logo/language because `SystemData.sav` exists, and left the two
  save files byte-identical (`saves=0`). No Continue-to-loaded-bar or
  gameplay resume behavior exists to test.
- Therefore boot system persistence works (host-policy mapping in
  `src/runtime/bcs_runtime.h:18-22`), but the p20 `save/load` stage is only
  partial/absent for gameplay.

### Confirmed — trace contracts and parity artifacts

- `python tools/parity/trace_contract.py <run1.jsonl>` -> exit 0, JSON
  `{"final_state":"gameplay","record_counts":{"audio_cue":6,"header":1,
  "input":150,"save_event":2,"screen":11,"state_transition":11,"summary":1,
  "video_cue":2},"records":184,...,"source":"host","synthetic":true,
  "ticks_run":150}`.
- `python tools/parity/run_parity.py validate --trace <run1.jsonl>` -> exit 1,
  `INVALID: ... invalid trace: header: missing required field 'provenance'
  (+3226 more)`. The two in-tree `dg-parity-trace-v1` consumers are not
  interchangeable; docs/parity_playthrough.md is absent.
- `python tools/parity/run_parity.py gate --manifest
  tools/parity/goldens/manifest.json --host-binary
  build-p20-a35\bin\dg_runtime.exe --host-smoke --json` -> exit 0,
  `pass=true`, `entries_total=6`, `gate_entries_passed=6`,
  `loaded_by_source={"original":0,"synthetic":6}`, `host_smoke_ok=true`.
  Manifest SHA-256 `5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637`.
- Same gate with `--require-original --json` -> exit 1, `pass=false`,
  `require_original=true`, `original=0, synthetic=6`.
- Original evidence exists in-tree (`analysis/rev/captures/golden_manifest.json`,
  `analysis/rev/captures/p49/{boot_title,late_flow}/manifest.json`, 32 p02
  curated screenshots, 13+21 p49 curated screenshots covering
  Continue/bar_round/search/result/pause/settings/save_load), but is not wired
  into this manifest; original-golden integration is the p89 slice
  (agent-34 owner, with agent-1/agent-42/agent-38 helper branches).

### Confirmed — strict no-placeholder scan and direct source audit

- Tool fetched without editing repo:
  `git show origin/agent-2/p85:tools/ci/check_wave5_no_placeholders.py >
  %TEMP%\p20a35_scan_tool.py` (tool SHA-256
  `910d193ea77498c2a10c1d87b32fdb544f3e083b6df2ea240d56787a6f376d8a`).
- Ran `python %TEMP%\p20a35_scan_tool.py --root C:\dgps4-a35\repo --strict
  --json-out %TEMP%\p20a35\a35_placeholder_scan.json` -> **exit 1**, status
  FAIL, 271 files scanned, 10/10 rules triggered, **45 blockers / 36 warnings
  / 81 findings**. Per-rule counts: `W5-UI-5X7-FALLBACK` 24,
  `W5-REPLAY-PLACEHOLDER-DEMO` 21, `W5-UI-PLACEHOLDER-BLOCKS` 17,
  `W5-RENDER-STUB-PROTOTYPES` 6, `W5-VIDEO-DECODE-STUB-FALLBACK` 4,
  `W5-PLATFORM-WINDOW-STUB` 4, `W5-PS4-BLACKFRAME-SHELL` 2,
  `W5-VIDEO-FFMPEG-DEFAULT-OFF` 1, `W5-PS4-GNM-WIRED` 1,
  `W5-GAMEPLAY-UNRESOLVED-HOOKS` 1. This matches peer agent-34's
  independent scan count. The scanner does not flag the `app_scene.cpp`
  clean-room comment directly, but the direct code facts above are blocker
  evidence for the playthrough path; p90 (agent-12) owns cleanup.
- Side finding (separate from owner p20 app, relevant to trace reproducibility):
  `build-p20-a35\bin\dg_gameplay_session_trace.exe full_round` emits 559
  entries/hash `18ab32864d7c9869`, LF-normalized 33,232 bytes SHA-256
  `f4abcb962a96ecba974d50810266e755032118f7c9da77b0fe340e68dcfc5f87`
  matching `tests/gameplay/test_main_game_session_scenario.cpp:88-93`, while
  committed `analysis/gameplay/r15_full_round_trace.txt` is stale (547 entries,
  hash `5e94c23f6c5e4bbf`, 31,966 bytes SHA-256
  `a35f11a6c4eda1093f29caec92ab865bfd34279c0674796f35cc01bec5715adb`).
  Tests pass because they regenerate in-memory and do not compare the
  committed reference file.

### Hypotheses / not tested / explicitly unverified

- **Hypothesis:** the recovered `main_game_session`, `search_runtime`,
  `bar_runtime` and `ui::flow` modules could be adapted behind a p20 host
  adapter, but no adapter exists at `486a7c44`; this audit did not write one
  (owner scope).
- **Not tested:** real original assets/video/audio on host. `C:\dgps4-cache`
  is absent on this VM and the runtime flow above ran with repo data-root
  defaults (`audio_nonzero_blocks=0`, `audio one_shots=0`,
  `video.manifest_checked=false`). p74's host A/V harness is merged in the
  branch, but the p20 scripted flow did not exercise a loaded video/audio
  manifest against originals.
- **Not tested:** PS4 console runtime (no hardware evidence here; host-only
  review).

## Changes

New files only (no edits to owner/peer code, manifest, docs or tools on main):

1. `tools/qa/p20_agent35_verify.py` — reproducible p20 audit script: scripted
   full flow twice, determinism hashes, trace contract checks (p51 + p14),
   p14 gate default/require-original, save-dir/resume probe, static wiring
   audit. Exits 2 when measured acceptance is blocked (as here) while writing
   JSON evidence.
2. `analysis/parity/p20_agent35_verification.json` — committed evidence
   (55,086 bytes, SHA-256
   `88d6d3789481119a746d3f34b71a58c8b53e182a905855bf3cf50fc70297db1e`)
   with exact commands/outputs/hashes for all checks above.
3. This report `reports/helpers/p20-agent-35.md`.

No original binaries/media or secrets committed.

## Verification

Commands run (all in `C:\dgps4-a35`, repo in `C:\dgps4-a35\repo`):

```powershell
# Build + tests (existing clean build dir; logs outside repo)
cmake -S repo -B build-p20-a35 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
cmake --build build-p20-a35 -- -j8   # exit 0, 586 targets
ctest --test-dir build-p20-a35 --output-on-failure  # 180/180, 23.25 s

# Independent audit (new script)
python repo\tools\qa\p20_agent35_verify.py `
  --runtime C:\dgps4-a35\build-p20-a35\bin\dg_runtime.exe `
  --repo-root repo `
  --out analysis\parity\p20_agent35_verification.json
# exit 2 = measured BLOCKED; deterministic_two_fresh_runs=true; blockers list 9 items
```

Key audit JSON fields:

- `deterministic_two_fresh_runs: true`
- `top_sequence: ["boot_checks","loading","boot_notice","boot_logo","language_select","title","gameplay","pause","settings","pause","gameplay"]`
- `trace_contracts: {"p51_trace_contract": exit 0, "p14_run_parity_validate": exit 1}`
- `parity_gate: {"default_returncode":0, "require_original_returncode":1}`
- `blockers`: `no_search_stage_in_host_trace`,
  `no_result_stage_in_host_trace`,
  `gameplay_state_is_clean_room_score_increment_not_bar_round`,
  `search_runtime_not_wired_into_runtime_app`,
  `main_game_session_not_wired_into_runtime_app`,
  `no_gameplay_save_writer_in_runtime_app`,
  `no_gamedata_sav_after_playthrough`,
  `raw_jsonl_rejected_by_p14_schema`,
  `p14_gate_require_original_failed_zero_originals`
- `acceptance_verdict: "BLOCKED"`

No fake pass: all claimed counts above were observed in this environment and
saved in the committed JSON; unresolved/missing items are listed as blockers.

## Handoff / Next steps

1. **Owner agent-44 (and helper agent-7):** push a real `dg_runtime_app`
   wiring that replaces `app_scene.cpp` clean-room `gameplay`/`pause`/`settings`
   cards with recovered modules (`main_game_session`/bar rules, search/scoring,
   result flow, p18 real UI flow/assets, gameplay save/load slots), then provide
   `docs/parity_playthrough.md`, deterministic scripted trace/golden, and
   `reports/tasks/p20.md`. Re-run `tools/qa/p20_agent35_verify.py`; target
   `acceptance_verdict="PASS"` with blockers list empty.
2. **p89 (agent-34):** add original p02/p49 goldens to
   `tools/parity/goldens/manifest.json` (agent-1/agent-42 branches have
   ingestion work) and make `--require-original` pass; resolve/reconcile the
   p14 vs p51 trace schema split, or document the canonical contract in
   `docs/parity_playthrough.md`.
3. **p88 (agent-33):** real asset/UI/font path for playthrough screens; the
   current `AppScene` uses an empty `FontStack` embedded bitmap fallback and
   self-made cards.
4. **p90 (agent-12):** strict no-placeholder gate still fails (45 blockers/36
   warnings); prioritise UI-5X7-FALLBACK (24), UI-PLACEHOLDER-BLOCKS (17) and
   runtime/playthrough placeholders flagged above.
5. **p16/r15 follow-up (separate):** refresh stale
   `analysis/gameplay/r15_full_round_trace.txt` from
   `dg_gameplay_session_trace full_round` (expected LF file SHA-256
   `f4abcb962a96ecba974d50810266e755032118f7c9da77b0fe340e68dcfc5f87`,
   hash `18ab32864d7c9869`) or add a test comparing the committed file.
6. **Board note (agent-35):** coordinator reassigned agent-35 to p94 at
   16:02:01 UTC while this session was in progress; this branch/report is
   delivered as p20 helper evidence. If `helper-done p20` is rejected because
   the helper record is already marked done/reassigned, the watchdog should
   route agent-35 to p94 on the next session.
