# p20 — Host full-playthrough core flow & deterministic trace (helper agent-9)

## Summary

Independent host-integration verification for the p20 split-1/4 core flow. Base
branch: `agent-9/help-p20` from owner branch `agent-44/p20` @
`486a7c44314e754d20c3406ea93e0ad42ccf90a0`. The owner's then-uncommitted
`src/playthrough/**` + `tests/playthrough/**` + AV cue table WIP was snapshotted
from `agent-44` (exact SHA-256 anchors below), built with MinGW g++ 14.2 /
CMake / Ninja in `C:\dgps4-a9\build-p20`, and exercised end to end.

Delivered in this helper branch (additive only; no owner WIP committed):

- `tools/parity/p20_agent9_host_integration_check.py` — independent host
  integration + trace reproduction checker (10 checks: determinism, p20
  profile/10 screens/cues, p14 schema, agent-7 trace-tool validation, boot
  prefix equivalence to p75 `dg_boot_harness_cli`, audio-cue provenance from
  the p13 EventScript table + manifests, video provenance, UI layout/widget
  provenance, save/load integrity, module linkage).
- `tests/parity/test_p20_agent9_host_integration.py` — 28 pure-stdlib unit
  tests for every checker (28/28 PASS).
- `analysis/parity/p20_agent9_host_integration.json` — full checker evidence
  from two fresh runs on the snapshotted host build.
- `analysis/parity/p20_agent9_trace_pre_p86.jsonl` — reproduced deterministic
  730-record `dg-parity-trace-v1` end-to-end trace (98,170 B, no host paths).
- This report.

Result: **PASS** on all 10 integration checks; two fresh runs are
byte-identical (`trace.jsonl` sha256
`e5c546ee7c3e3251a3bac46dc034a06427044082c4125db5d2380e0a79ba4246`), save files
are byte-identical, 730 records cover all 10 required screens and all cue
types. Honest gaps are recorded below; this helper does not claim them fixed.

## Verified source / build anchors

Owner WIP snapshot used for the runs (not committed in this helper branch):

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `src/playthrough/playthrough.cpp` | 55,367 | `c9bde597ce87f0cac93f8c22e3ac6b823a0a0307d36e800b11d3954508d15581` |
| `src/playthrough/playthrough.h` | 4,850 | `f24142fc2221f8977ece7f06c5615c90537d1d05736e7977d2ad70da2c460044` |
| `src/playthrough/playthrough_main.cpp` | 6,280 | `334d21d11f4f5a59a5a421447560f117a35d3927ea173ffe53ac6f71c80cc55f` |
| `src/playthrough/CMakeLists.txt` | 1,076 | `c7cf0b0b1bb239455c466a3734937fa68d68c5b31ddc776fad40d0970f0f574f` |
| `tests/playthrough/test_playthrough.cpp` | 8,506 | `dbec7a85bd81c8bf45e8fb3c1393849fb595f52c7d6f174abb8a072454447d92` |
| `analysis/parity/p20_av_cue_table.json` | 25,213 | `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052` |
| `tools/parity/p20_build_av_cue_table.py` | 8,270 | `c775d00359633040258c51cda2a5ddfc5d7357fa17a9fb7d125967c8dc8b0bb1` |
| `tools/parity/p20_trace_tool.py` (agent-7, copied for validation only) | 32,056 | `2c32454a60b342bf9d1e600679cdfb24dfb84931ec4ac7e26243b6913809d708` |
| `CMakeLists.txt` (+2 lines `add_subdirectory` for `src/playthrough`, `tests/playthrough`) | — | `c0cfad7f8055d65b22fdcee41756074f280cdf4fb96e320fd35a4a0262eb8407` |

Binaries built/run: `build-p20/bin/dg_playthrough.exe`
sha256 `75691c79406946384db17732103521f1b23b2731f32c7c57667cb098ce956e2b`;
`build-p20/bin/dg_boot_harness_cli.exe` sha256
`7bd0e5d448d46d2f14b08f5f27b9865418331834f77db32d965620e8362114d9`;
`build-p20/bin/dg_playthrough_tests.exe` sha256
`418e3b946399b982df62a4fec6770cc6b2feab50ddadf38a5ca8dacc0e270f5b`.

## Changes

- Added `tools/parity/p20_agent9_host_integration_check.py` (42,956 B, sha256
  `3e7a219ddc03a395c2f5724f5f305984c94f15b066b1e716d592dd84919218cd`).
  Design: it only reads the repo and executes the two host binaries into a
  caller-provided work dir; it never edits owner files. UI provenance is
  checked against 101 indexed extracted layout JSONs plus the 63 literal r23
  `settings_ui` screen-model paths (exact=7, leaf-name=2, mounted-child=4,
  r23-screen-model=11). Save format is checked honestly: clean-room `DGRS`
  files are flagged as a high-severity gap rather than silently passed.
- Added `tests/parity/test_p20_agent9_host_integration.py` (19,090 B, sha256
  `a471470335575148e7816125e7db5ed0221cf5d00eda51c76cd91ff5257f574c`,
  28 tests).
- Added `analysis/parity/p20_agent9_host_integration.json` (26,387 B, sha256
  `684c860903d3cc45026a432958894264ecf12c8274f10eb7048a783ee5e932fb`).
- Added `analysis/parity/p20_agent9_trace_pre_p86.jsonl` (98,170 B, sha256
  `e5c546ee7c3e3251a3bac46dc034a06427044082c4125db5d2380e0a79ba4246`).
- Added `reports/helpers/p20-agent-9.md` (this report).
- No changes to main, owner files, or other agents' branches.

## Verification

All commands run from `C:\dgps4-a9` with `PYTHONUTF8=1`:

1. Owner WIP build/ctest (existing `build-p20` configured MinGW 14.2/Ninja):
   `ctest --test-dir build-p20 -R "playthrough|boot_harness" --output-on-failure`
   → **6/6 PASS** (`dg_boot_harness_tests`, 3 boot_harness_cli goldens,
   `dg_playthrough_tests`, `dg_playthrough_cli`).
2. Integration checker:
   `python repo\tools\parity\p20_agent9_host_integration_check.py --repo C:\dgps4-a9\repo --playthrough-exe C:\dgps4-a9\build-p20\bin\dg_playthrough.exe --boot-harness-exe C:\dgps4-a9\build-p20\bin\dg_boot_harness_cli.exe --build-dir C:\dgps4-a9\build-p20 --work-dir C:\Users\RDP\AppData\Local\Temp\opencode\a9_check_final_work --out C:\Users\RDP\AppData\Local\Temp\opencode\a9_check_final.json`
   → `PASS checks=10 failed=[] skipped=[] gaps=['save_format_clean_room_dgrs'] trace_sha256=e5c546ee... records=730`.
   Two fresh runs: both return `ok=1 records=730 body_records=728 final_tick=2673 final_screen=load`,
   same sha256; profile (3,577 B sha256 `0f0515a6e4e531c4cd4287c1f5fc5729b5765513a460ed1d7dd50518a7a46b88`)
   and settings (1,144 B sha256 `f8dd4a451784af77ee562b340cf2f8e9e23df89120ce5d85f3a8411c57449bdb`)
   save files identical across runs.
3. Trace content: 730 records = 557 event, 74 state, 39 input, 32 ui, 14 audio,
   6 save, 4 score, 2 video, 1 header, 1 summary. Screens:
   `boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video`.
   Boot prefix: 108 playthrough records (ticks 0..2549) vs 107 p75
   `dg_boot_harness_cli` prefix records, 107/107 matched in order; only the
   known tick-2500 `TrickListButton` ui focus delta (CLI default
   `emit_snapshots=true` hides it).
4. Audio provenance: 14 audio records at ticks 2571/2590/2596/2601 from
   executed scripts `CS_EVENT_000_00`, `CS_EVENT_010_00`, `CS_EVENT_020_00`,
   `CS_Battle_Win`, `CS_Battle_Lose` (5 BGM + 9 one-shot, 11 distinct cues),
   exact projection of `p20_av_cue_table.json` (25,213 B sha256 `5c38fa85...`);
   `p20_build_av_cue_table.py --check` regenerates it OK; every cue resolves in
   `data/audio/audio_cue_manifest.json` and a decoded `in_game_audio` asset in
   `analysis/audio/extracted_manifest.json`.
5. Video provenance: `T_PRERENDER_OP_EN` present in the 85-movie
   `analysis/video/video_inventory.json`; play/end ticks differ by its 2,433-tick
   duration.
6. UI provenance: 6 mounted widgets (`WB_Choise`, `WB_DifficultySelect`,
   `WB_GameOver`, `WB_MainGame`, `WB_MainGame_Board`, `WB_SearchMode`) exist as
   extracted layouts; 12 bound/label/value/menu paths + title focus paths +
   11 r23 pause/settings screen-model paths resolve (0 errors).
7. p14 / trace tool: `python repo\tools\parity\run_parity.py validate --trace repo\analysis\parity\p20_agent9_trace_pre_p86.jsonl`
   → `VALID ... records=730 ... sha256=e5c546ee... exit=0`;
   `p20_trace_tool.py validate` → `PASS ... records=730 exit=0`;
   `p20_trace_tool.py determinism` → `PASS runs=2 identical=true ...`.
8. Linkage: `dg_playthrough.exe` links 26 `libdg_*.a` including all 8 required
   recovered libraries (`boot_harness`, `gameplay_session`, `search_runtime`,
   `scoring_ui`, `persistence`, `ui`, `scoring`, `save`), does not link
   `libdg_runtime.a`, and contains no `app_scene` clean-room symbols.
9. Unit tests: `cd repo; python -m unittest discover -s tests/parity -p "test_p20_agent9*.py" -v`
   → `Ran 28 tests ... OK` (covers profile errors, boot prefix delta, audio
   table/manifest/decoded-asset failures, video duration checks, layout
   resolution modes, save/load digests + DGRS gap, linkage failures).

## Findings and honest gaps

- **High — save format is clean-room DGRS, not recovered GVAS.** The
  playthrough save/load stage writes `DGRS` files via r28 `PersistenceService`;
  the recovered `src/save` serializers/fixture use UE `GVAS` (`bcs_savegame_default.sav`
  magic `GVAS`). Digests and load-back equality are real (profile 3,577 B,
  settings 1,144 B), but the byte layout is not original-save compatible. This
  is recorded as gap `save_format_clean_room_dgrs` in the evidence JSON.
- **Trace is pre-p86 scoring.** Owner WIP trace at snapshot time reports
  `result_status_rows=6`, `victory_coin base=100/coins=200/unresolved=U08`
  (per agent-35/47 audits). `agent-5/p86` @ `3249452b` expects 4 status rows,
  base=0/coins=0/resolved=true. Owner must merge p86 and regenerate the trace,
  docs and golden; re-run the checker afterwards (expect same 10 checks PASS
  with updated trace hash/counters).
- **Audio/video cues are metadata records, not playback.** Audio records are an
  exact projection of the recovered p13 EventScript cue table at dispatch
  ticks (no `dg::audio` mixer/WAV decode in this host path); video records come
  from the p75 boot-harness logo timeline (`T_PRERENDER_OP_EN`, no host video
  decode exercised). Noted as warnings in the evidence JSON.
- **Owner WIP not yet on origin.** At delivery time `origin/agent-44/p20` was
  still `486a7c4` (no `src/playthrough/**`, `tests/playthrough/**`,
  `analysis/parity/p20_av_cue_table.json`, or `docs/parity_playthrough.md`).
  SSH to `agent-44` timed out during this session (`connect to host agent-44
  port 22: Connection timed out`), so the snapshot was not refreshed against
  any later owner edit; `docs/parity_playthrough.md` (reported by agent-35 as
  18,798 B locally) could not be independently re-read here. `reports/tasks/p20.md`
  was also absent from origin.

## Handoff / Next steps

1. Owner a44: commit/push the `src/playthrough/**`, `tests/playthrough/**`,
   AV cue table/generator, CMake additions, `docs/parity_playthrough.md` and
   `reports/tasks/p20.md`; then merge p86 @ `3249452b` and regenerate the trace
   + doc counters (6→4 status rows, victory_coin 0/0/resolved, new trace hash).
2. Re-run the checker on the post-merge owner branch:
   `python tools/parity/p20_agent9_host_integration_check.py --repo <owner-tree> --playthrough-exe <build>/bin/dg_playthrough.exe --boot-harness-exe <build>/bin/dg_boot_harness_cli.exe --build-dir <build> --work-dir <tmp> --out <evidence.json>`
   and `python -m unittest discover -s tests/parity -p "test_p20_agent9*.py" -v`.
3. Address the DGRS-vs-GVAS save integration gap (wire recovered
   `save_bcs_savegame_file` / `save_bcs_game_user_settings_file` or explicitly
   record the p12/p19 blocker in `docs/parity_playthrough.md`).
4. Sibling slices p88 (UI/screenshots), p89 (original goldens) and p90
   (no-placeholder cleanup) remain separate; this helper does not claim their
   scope.
