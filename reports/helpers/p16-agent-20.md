# p16 — helper agent-20: original search trace/parity evidence (p89) + search matrix verification

## Summary

Helper slice for p16 (agent-20), on branch `agent-20/help-p16` based on owner
`agent-60/p16` @ `b6fd9a2f`:

1. Integrated the outstanding helper branches `origin/agent-52/help-p16`
   (`3e870fa5`, includes agent-17's `030d9d13`/`31a828c5` catalog commits) and
   `origin/agent-28/help-p16` (`6d8e4523`, search_runtime B02 native placement
   rebind) via merge commit `43b27fde`.
2. Delivered real original-build search trace evidence from the p89 captures:
   `tools/gameplay/p16_agent20_p89_search_trace.py` extracts, pins and verifies
   the search-mode windows of `p02.full_flow` and `p49.late_flow` into
   `analysis/gameplay/p16_agent20_p89_search_trace.json`, derives two
   `dg-parity-trace-v1` search-window slices validated with
   `tools/parity/schema.py`, and cross-checks visible capture text against the
   pinned cooked localization tables.
3. Added deterministic tests
   (`tests/gameplay/test_p16_agent20_p89_search_trace.py`, registered as CTest
   `gameplay.p16_agent20_p89_search_trace`), documented the evidence in
   `docs/gameplay/search_runtime.md`, and re-verified the full search
   conformance matrix.

## Findings

### p89 original search windows (confirmed: WARP capture transcription, UI level)

Source goldens are on `origin/agent-34/p89` (not on the owner branch), pinned by
sha256/bytes/records; the original exe pin is size `151393064`, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

| Capture | Golden | sha256 / bytes / records | Search window |
| --- | --- | --- | --- |
| `p02.full_flow` | `tools/parity/goldens/originals/p02/p02.full_flow.jsonl` | `703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5` / 27434 / 178 | state 162 `menu -> search`, raw `explore_w3`, tick 3350537 through `search_bar_choose5` tick 3532767 (no exit state; capture ends in search, summary result quit); 15 records = 1 state, 4 screenshots, 1 input, 9 mouse events |
| `p49.late_flow` | `tools/parity/goldens/originals/p49/p49.late_flow.jsonl` | `48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745` / 17896 / 106 | state 16 `bar_round -> search`, raw `talk_dialogue_bottom`, tick 433476 through state 22 `search -> bar_round`, raw `challenge_intro_table`, tick 575528; 8 records = 2 states, 4 screenshots, 2 mouse events |

- **p02**: E press at tick 3379012 -> `search_talk_d1` (tick 3416545); four
  left clicks at client (480,300) ticks 3450783/3454869/3457813/3460217 ->
  `search_talk_c4` (3463908); five clicks at (479,476),(479,380),(479,476),
  (479,476),(479,476) -> `search_bar_choose5` (3532767). Pre-entry context:
  `deception_click_b` (menu, 3286117), click (810,450) [screen (818,481)] at
  3306594, W holds and an ESC press at 3335300.
- **p49**: pre-entry E press at 421543 from `bar_explore_round2` (bar_round,
  313391); screenshots `search_talk_menu` (433476, talk line "Bottom"),
  `search_talk_options` (498685, "Bottoms up."), `search_talk_c1` (535340,
  three-option menu), click (480,300)@531432 and click (480,222)@568592 ->
  exit to `challenge_intro_table`; post-exit click (480,470)@703443 ->
  `challenge_start` (709629, Level 1 Round 2 challenge bonus turn).
- **Localization cross-check (confirmed cooked data + visible capture text)**:
  `DA_LocalizeTextData_Bar_Femme` `BAR_F_NEXTBATTLE_PHASE000_030` = `Bottoms up.`
  (capture shows partial `Bottom` then `Bottoms up.`);
  `BAR_F_NEXTBATTLE_PHASE000_080` = `Hurry, let's do it. Hearts racing, heads floating,\nI'll let you finish happy.`
  (p02 `search_talk_d1` shows its prefix);
  `DA_LocalizeTextData_Battle` `BATTLE_D-HIGH_PHASE000_030` = `That's the stuff!`
  (p02 `search_bar_choose5`); `DA_LocalizeTextData_UI`
  `SYS_05BTN_CHO_000/_010/_020` = `Challenge Femme` / `Continue Exploring` /
  `One Drink, One Chat` in that order, matching `build_fam_talk_choices` normal
  mode order (p49 `search_talk_c1`).
- **Derived parity slices** (validated by `tools/parity/schema.py`):
  `p02_full_flow_search_window` sha256
  `8e305a5706f5278bb786bab0b7a34ebb23ad383495908bf82271aabd175f85f9`;
  `p49_late_flow_search_window` sha256
  `271249250c49a37b68a383a8fcc65402de1fb900dc327a4dad487e0fa36b5e1a`.
- **Limitations (explicit)**: p89 goldens are curated screenshot + `SendInput`
  transcriptions (reference-only, gate=false); they contain no search-rule event
  log, RNG draw, soul assignment or memory state. The p89 port replay on that
  branch reached only boot/title with a null renderer (port-vs-original diffs
  0/6 pass, original screens absent from port traces including `search`), so
  this delivery is original UI-flow / visible-text evidence, **not** rule-level
  or port-vs-original search parity. Rule behavior remains backed by p06/p16
  exe evidence and host tests.

### Search matrix verification (confirmed)

- `python tools/gameplay/p06_search_rules_oracle.py --check`: PASS, 281 vectors
  (`U01`..`U21` distribution as pinned), vectors sha256
  `f46131ace779669828ec98483b93572a852a6593d96169312a81b5830dd98868`.
- `python tools/rev/p06_search_rules_probe.py --check --expect-json analysis/rev/p06_search_rules_probe.json`:
  PASS, 128/128 checks, exe pin matched.
- `python tools/gameplay/p06_agent50_conformance.py --check`: PASS, 10 host
  conformance checks, 12 source anchors, 40/40 native vectors, 0 failures.
- `python -m unittest tests.rev.test_p06_agent50_conformance`: 9 tests OK;
  `python -m unittest tests.gameplay.test_p06_search_rules`: 40 tests OK.
- `python tools/gameplay/p16_agent29_search_conformance.py --harness <build>/bin/dg_p16_agent29_search_exe_conformance.exe --quiet`:
  PASS (STRICT), vectors 88/88, anchors 40/40, p06 oracle 65 match / 8
  divergence, 0 unexpected, 0 skipped.
- `python tools/gameplay/p16_agent51_search_conformance.py --harness <build>/bin/dg_p16_agent51_search_conformance.exe --extra-vectors analysis/gameplay/p16_agent51_extra_vectors.json`:
  PASS 200/200 (extra_agent51 160 + native_agent50 40, 9 groups, 0 failed).
- `python tools/gameplay/p16_agent46_c02_c09_vectors.py --check`: up to date,
  sha256 `62c2e74ea5474f6be4a87613a4a1017c90b338ed8c503228b0a71873354d8391`.
- `python tools/gameplay/p16_agent57_cleanroom_audit.py --diff`: drift items 167
  (moved lines only), new unclassified generic markers 0.
- `python tools/gameplay/p16_agent52_literal_audit.py --check`: PASS, files=6,
  raw_literals=14, violations=0.

### Pre-existing failures observed (outside this slice; not introduced here)

- `ctest` `gameplay.p16_agent45_signed_number` fails on
  `test_dossier_u18_resolved_grouping_evidence` (`scoring_recovered.json`
  summary resolved 18 vs expected 16); scoring/p86 scope, also failed on the
  base before these changes.
- `python -m unittest tests.gameplay.test_p16_agent57_cleanroom_audit` has 3
  failures on stale agent-57 inventory expectations (SRCH-UNRES-U17 now
  `recovered_with_caveats`, recovered-source sha256 drift after a17/a52/a28
  merges, synthetic SCOR-HYPO-H5 now `resolved`). The audit tool itself passes
  (`--diff` above); inventory refresh belongs to agent-57/owner.
- `tests/gameplay/test_p16_agent52_generated_data_literals.py` passes 20/20 on
  this branch (the earlier stale file-count issue noted in the a56 matrix is
  already resolved).

## Changes

- `tools/gameplay/p16_agent20_p89_search_trace.py` (new, 35709 bytes, sha256
  `f2c074cbbfb98f790d556ee713bfd19fc08e740744e0c54dd375f3adec26011d`):
  `--emit --goldens <dir>`, `--check [--goldens <dir>]`, `--json`; pins source
  goldens and localization tables; validates derived slices with
  `tools/parity/schema.py`.
- `analysis/gameplay/p16_agent20_p89_search_trace.json` (new, 25170 bytes,
  sha256 `bd776dbeab1d4fe978495a2ff87744200ea091db5c6175d47f7b816b339f674f`):
  schema `dgps4.p16-agent20-p89-search-trace.v1`, 2 captures / 2 search windows
  / 2 derived traces / 3 localization pins / 4 localization observations / 4
  UI-level observations with confidence labels.
- `tests/gameplay/test_p16_agent20_p89_search_trace.py` (new, 16771 bytes,
  sha256 `15f697b4cc44e84483bc96466fa3cf4e67d676feccedb322658b54241249b7d0`):
  14 unittest cases covering fixture pins, window records, derived schema
  validation, localization, tamper detection, CLI modes and optional
  re-extraction from p89 goldens (`P16_P89_GOLDENS` or `--goldens`).
- `tests/gameplay/CMakeLists.txt`: registers CTest
  `gameplay.p16_agent20_p89_search_trace`.
- `docs/gameplay/search_runtime.md`: added "Original capture evidence (p89)"
  section with pins, window facts, hashes and limitations.
- Merged helper commits already on branch: `3e870fa5` (a52: U10
  AdvanceChallengeRounds inline gates, U06 SetFamInRoom early-return, C03 ctor
  `0x14448f6f0` evidence, 281 oracle vectors; includes a17 catalog commits) and
  `6d8e4523` (a28: search_runtime B02 native placement rebind, context mapping,
  parity tests, docs), merge `43b27fde`.

## Verification

Commands run from `C:\dgps4-a20\repo` (Ninja Release build at
`C:\Users\RDP\AppData\Local\Temp\opencode\build-a20`, 505 targets, GCC
`C:/mingw64/bin/g++.exe`):

- `python tools/gameplay/p16_agent20_p89_search_trace.py --emit --goldens C:\Users\RDP\AppData\Local\Temp\opencode\p89\tools\parity\goldens\originals`
  -> `EMIT OK: analysis/gameplay/p16_agent20_p89_search_trace.json sha256=bd776dbeab1d4fe978495a2ff87744200ea091db5c6175d47f7b816b339f674f captures=2 windows=2`
- `python tools/gameplay/p16_agent20_p89_search_trace.py --check` -> PASS,
  captures=2 windows=2 source_goldens=2 derived_traces=2 localization_pins=3
  localization_observations=4 observations=4 source_regenerated=no.
- `python tools/gameplay/p16_agent20_p89_search_trace.py --check --goldens ...\p89\tools\parity\goldens\originals`
  -> PASS, `source_regenerated=yes`, same fixture sha256.
- `python -m unittest tests.gameplay.test_p16_agent20_p89_search_trace` -> 14
  tests OK with `P16_P89_GOLDENS` set; 13 OK + 1 skipped (re-extraction) without.
- `cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\build-a20 -j 8` ->
  re-ran CMake and configured cleanly (no compile work needed).
- `ctest --test-dir C:\Users\RDP\AppData\Local\Temp\opencode\build-a20 --output-on-failure -j 4`
  -> 162 tests, 161 passed, 1 failed (`gameplay.p16_agent45_signed_number`,
  pre-existing p86/scoring issue above); new
  `gameplay.p16_agent20_p89_search_trace` passed in 0.16s.
- Full search matrix commands listed under Findings all PASS; targeted search
  CTest set 13/13 PASS (including `search_runtime`,
  `search_p16_agent28_rebind`, `p16_agent51_search_conformance`,
  `p16_agent29_search_exe_conformance`, `p16_agent53_count_drinks_conformance`).

## Handoff / Next steps

- Owner agent-60 can merge `agent-20/help-p16` (contains `3e870fa5`, `6d8e4523`,
  `43b27fde` plus this p89 evidence commit); no conflicts with scoring/result,
  Fam/skill/level data, or other agents' reports were touched.
- Residual search items (tracked, unchanged by this slice): `param3`
  `DrawSearchAssignments` pass-byte caller provenance; native rabbit assignment
  layout; C09/B03 process-wide `srand`/CRT `rand()` call order; legacy
  host-only `draw_souls()`/`build_soul_draw_pool()`/`RuntimeOptions.draw_seed`
  remain explicitly labelled and are not called by the runtime.
- p89 goldens are not on the owner branch; re-extraction runs only when
  `--goldens` / `P16_P89_GOLDENS` points at
  `tools/parity/goldens/originals` from `origin/agent-34/p89` (or once the
  owner branch carries them). No game files or screenshots were committed.
- Follow-ups for other owners: p86/agent-45 should update the signed-number
  dossier summary expectation (18 vs 16); agent-57/owner should refresh the
  clean-room audit inventory after merged helper changes. Neither is caused by
  this slice.
