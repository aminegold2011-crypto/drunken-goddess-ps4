# fix08 — helper agent-58: independent original-faithful verification of `SearchState.SoulAssignments` 12→3 and owner-refresh rebuild/verification

## Summary

H2 + owner-refresh independent verification on candidate `origin/agent-10/fix08` @ `e536140f0f374fe19f4474d7304c5b0f39e1421d` (base `a520f1f1`):

- **The 3-entry `SoulAssignments` is original-faithful.** My own static Capstone/pefile probe (`tools/rev/fix08_a58_soul_draw_probe.py`, 36/36 checks) against the shipping exe (`151,393,064` B sha256 `9c657b78…aa082`) and the committed cooked extraction (`analysis/gameplay/extracted/data/game_levels.json`, `31,339` B sha256 `d832d43a…bb705`) shows: the `BCS_GameLevelDataAsset` CDO constructor `0x144de6870` stores `SoulDropCount = 3` (`+0x58`), `UniqueSoulDrawRate = 80` (`+0x5c`), `SoulSpotCandidates = TArray<uint8>{8,7,3,9}` (`+0x60`, count `+0x68`); reflection metadata names/offsets match; `DrawSearchAssignments 0x144e2c080` calls `GetLevelData 0x144e0aec0`, reads `[+0x60]`/`[+0x68]`, clamps the limit with `[+0x58]` and the weight cap with `min(100, [+0x5c])`, and uses the recovered Native LCG (`0x0bb38435` / `0x3619636b`, `>>9 | 0x3f800000`). All 5 cooked `BCS_GameLevelDataAsset` entries (`DA_GameLevel_01`…`05`) omit all three properties, so every level inherits the CDO defaults (`limit = 3`). Port constants, default candidates and LCG match.
- **Owner refresh reproduces byte-for-byte.** I rebuilt `e536140f` locally (MinGW g++ 15.2.0, CMake 4.5.0, Ninja 1.13.2, Release) and ran `dg_playthrough` twice: both runs are byte-identical, trace `99,258` B sha256 `a130a3f0c0fc4808fce40bdb2459d793ad864b0833b1e1715c91400a20a791b7`, byte-identical to committed `analysis/parity/p20_full_playthrough.trace.jsonl`, 733 records (74 state + 558 event + 39 input + 32 ui + 14 audio + 8 save + 4 score + 2 video + 1 summary), header evidence `(560-entry reference trace hash be9a6e1aeb039f74)`, final tick 2674 screen `load`; `summary.json` 2,189 B `9ee9fe4c…3d8f0`; `GameData.sav` 4,623 B `7d65aa32…d851`; `SystemData.sav` 1,869 B `d007c2b8…5071`; `GameUserSettings.ini` 464 B `e57b3c0a…8f83`. Golden 2,595 B `a77d93eb…c9d0`.
- **The save payload decodes to exactly 3 soul + 8 rabbit assignments.** Fresh `bcs_save_codec.py` decode of the final `GameData.sav`: `SearchState.fields.SoulAssignments` = `[PaintingRight/SOULS_UNIQUE_GREED01, PaintingLeft/SOULS_UNIQUE_PRIDE01, Armor/SOULS_UNIQUE_CHARITY01]`, `RabbitAssignments` = 8 entries, `unknown []`, generic and typed roundtrips OK. The save schema cap `kMaxAssignments = 256`, so 3 is the recovered draw limit, not a serializer cap.
- **All owner-pinned tools/evidence pass when rerun independently**: `p20_trace_tool.py` validate/determinism/check-golden, `run_parity.py validate`, agent-47 `79/79` (fresh `--json-out` byte-identical to committed `7be1eee4…`), agent-31 acceptance run PASS 2/2, agent-35 verdict PASS 20/20 hard checks / 8 informational gaps (`docs_keywords` missing all empty), agent-9 PASS 10/10, agent-21 oracle 63/63 + composite 780 rec / 137,275 B / `88de08c8…` runs=2 deterministic (fresh evidence byte-identical to committed `46255f28…`), Python p20 matrix 150 tests OK (0 skipped with the live env flags; 150 OK skipped=1 with only the build dir, matching the owner's claim). Probes `p16_agent28` 81/81, `p16_agent39` 122/122, `p06_search_rules_probe` 128/128, `p06_search_rules_oracle` PASS (281 vectors) also pass on `e536140f`.
- **Pre-literal check:** building `a520f1f1` before checking out `e536140f` produced trace `99,258` B sha256 `47417b66…40f58` (733 records) and already `GameData.sav` 4,623 B `7d65aa32…` with 3 assignments — confirming the owner's statement that only the header literal changed between `47417b66…` and `a130a3f0…`.
- **Stale pin scan:** 87 matches across 14 files for the old p20 pins; **0 current-fact violations**. Every match is historical prose in `reports/**`, explicitly-labelled historical comments in `docs/parity_playthrough.md:156`, tests, the pre-p86 artifact `p20_agent9_trace_pre_p86.jsonl`, the agent-47 tool's docstring/help text, or the negative test rejecting stale hashes. Agent-47 live defaults are `SESSION_TRACE_HASH = "be9a6e1aeb039f74"`, `SESSION_ENTRIES = 560`.
- **Honest residual gaps (not fix08 regressions):** `ORIGINAL_PARITY_GAP` remains BLOCKED (original goldens `p02.full_flow`, `p49.boot_title`, `p49.late_flow` all `gate=false`; `p89_port_vs_original.json` verdict `ORIGINAL_PARITY_GAP`, exact diffs 0/6 passed, runtime diffs 0/6 passed, `semantic_matches = 0` of 6 pairs). The original live `GameData.sav` capture (2,190 B, 6 default-omitted properties) has **no `SearchState`**, so the original serialized mid-search payload is still unproven; port `SystemData.sav`/INI differences are par06/P06-D scope. My local binary hash (`b2ed93b7…`, 6,409,533 B) differs from the owner's (`1df32cbf…`, 5,894,406 B) because of local toolchain/build layout, while all emitted artifacts are byte-identical.

## Findings

### H2 — original `DrawSearchAssignments` limits the level-1 draw to 3

`tools/rev/fix08_a58_soul_draw_probe.py --tree <candidate> --tree-commit e536140f` (evidence `reports/evidence/fix08/agent58/soul_draw_probe.json`, 36/36 checks PASS):

| Anchor | VA / bytes | Observed |
| --- | --- | --- |
| CDO ctor `BCS_GameLevelDataAsset` | `0x144de6870` | `0x144de68bd mov dword ptr [rbx+0x58], 3` (`c7 43 58 03 00 00 00`); `0x144de693a mov dword ptr [rbx+0x5c], 0x50` (80); `0x144de68a4 lea rsi,[rbx+0x60]`; `0x144de6a61 mov dword ptr [rsp+0x60], 0x9030708` → LE bytes `08 07 03 09`; `0x144de6a49 mov edi,4`; `0x144de6a77 mov [rsi+8],edi` |
| Reflection metadata | slots `0x1478efdf8`, `0x1478efe50`, `0x1478eff78` | each slot points to an inline-byte `FNameEntry` (`0x1478f0c58` `"SoulDropCount"`, `0x1478f0c68` `"UniqueSoulDrawRate"`, `0x1478f0c80` `"SoulSpotCandidates"`); offset qwords `0x580001`, `0x5c0001`, `0x600001` → offsets `0x58`, `0x5c`, `0x60` |
| `DrawSearchAssignments` | `0x144e2c080` | `0x144e2c57b call 0x144e0aec0` (`GetLevelData`, rel32 `e8 40 e9 fd ff`); `0x144e2c5a6 mov rdi,[rax+0x60]`; `0x144e2c5ad movsxd r15,[rax+0x68]`; `0x144e2c717 cmp [r13+0x58],r10d`; `0x144e2c727 cmovl r10d,[r13+0x58]`; `0x144e2c71b mov ecx,0x64`; `0x144e2c74e cmp [r13+0x5c],ecx`; `0x144e2c75b cmovl ecx,[r13+0x5c]` |
| Native LCG | `0x144e2c6a9`…`0x144e2c6c5` | `imul eax,[r13+4],0xbb38435`; `add eax,0x3619636b`; `shr eax,9`; `or eax,0x3f800000` — matches `NativeLcg32` in `src/gameplay/search_collection.cpp` (`state_ * 0x0BB38435u + 0x3619636Bu`, `(state_ >> 9) | 0x3F800000u`) |
| Cooked level data | `analysis/gameplay/extracted/data/game_levels.json` | 5 assets `DA_GameLevel_01`…`DA_GameLevel_05`, class `BCS_GameLevelDataAsset`; **none** serializes `SoulDropCount`, `UniqueSoulDrawRate` or `SoulSpotCandidates` → all inherit CDO defaults (3 / 80 / {8,7,3,9}) |
| Port projection | `src/gameplay/p16_agent39_level_data.h:56-57`, `p16_agent39_level_data.cpp:241-261` | `kDefaultSoulDropCount = 3`, `kDefaultUniqueSoulDrawRate = 80`, `default_soul_spot_candidates() = {8,7,3,9}`, applied to all 5 levels |
| Placement → save | `src/gameplay/search_native_placement.cpp:202-253`, `search_runtime.cpp:101-161` | `make_recovered_draw_context` → `apply_recovered_catalog_defaults` → `place_catalog_souls`: guaranteed fixed spots first (Gold01/Silver01 not eligible at level 1), then `native_draw_search_assignments` with `limit=3`, cap 80, bytes `{8,7,3,9}`; results become `dg::save::SoulAssignment`. `dg::save::kMaxAssignments = 256` (`src/save/include/dg/save/gameplay.hpp:37`) is only a schema bound, not the draw count |

Decoration note: the reflection property slots point directly at inline `FNameEntry` bytes (no pointer indirection inside the entry); my first probe draft assumed an extra pointer and was corrected to match the observed layout, then 36/36 passed.

### Fresh decode of the final `GameData.sav`

`python tools\gameplay\bcs_save_codec.py info <run>\save_state\GameData.sav` on both final runs (`4,623` B sha256 `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`):

- GVAS, `/Script/Bacchus.BCS_SaveGame`, engine `5.8.4 CL 58902052`, `unknown_fields = []`.
- `SearchState.fields`: `bInProgress=true`, `bWin=false`, `RemainingSearchCount=3`, `MaxSearchCount=4`.
- `SoulAssignments` (3): `PaintingRight / SOULS_UNIQUE_GREED01`, `PaintingLeft / SOULS_UNIQUE_PRIDE01`, `Armor / SOULS_UNIQUE_CHARITY01`.
- `RabbitAssignments` (8): `RabbitBarTable/Memo100` (`bFound=true`), `RabbitBox/Memo040`, `RabbitFamRoomSide/Memo060`, `RabbitUnderFamTable/Memo120`, `RabbitTreasureBox/Memo050`, `RabbitToilet/Memo000`, `RabbitFamRoomChair/Memo030`, `RabbitArmorStool/Memo020` (all `bFound=false`).
- `bcs_save_codec.py roundtrip`: `ROUNDTRIP_OK … size=4623 sha256=7d65aa32…`; `TYPED_ROUNDTRIP_OK … class=/Script/Bacchus.BCS_SaveGame unknown=0`.

### Owner-refresh artifact verification (candidate `e536140f`)

Committed files on `e536140f` checked with `Get-FileHash` + size (all match the owner's `reports/tasks/fix08.md` pins):

| Path | Bytes | SHA-256 |
| --- | ---: | --- |
| `analysis/parity/p20_full_playthrough.trace.jsonl` | 99,258 | `a130a3f0c0fc4808fce40bdb2459d793ad864b0833b1e1715c91400a20a791b7` |
| `analysis/parity/p20_trace_golden.json` | 2,595 | `a77d93eb0348f3297f04177222e39ba00cfb1644aaeb1d976c692dc78916c9d0` |
| `analysis/parity/p20_agent21_reference_flow_evidence.json` | 7,959 | `46255f282c1d1b902b1c3ad0297b6804893348d1d6fad82305198cf1334325fa` |
| `analysis/parity/p20_agent31_full_run_acceptance.json` | 10,041 | `a32d00bd930312fce5015f84e91f50ca6f5174c4ee4c10619b8343de47c8f4d0` |
| `analysis/parity/p20_agent35_acceptance_audit.json` | 38,733 | `bcdfb87f2771f60251ff51dfbf4fce351d8bbdaac3e8a3ff701f30451121cee8` |
| `analysis/parity/p20_agent9_host_integration.json` | 27,206 | `2c84da2cb9a18668f5dc6750bba2f58cf6b8bd6d931fab9ebc4dc7bebc15dc3f` |
| `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` | 10,294 | `7be1eee48e1c926229e6f2ab1815a50744379e7209cd9dfcfff1984b94256fe8` |
| `docs/parity_playthrough.md` | 24,873 | `eb68887644adaafe5c976581fee7f90e5117604e9a55bf12d10161b74e598b19` |

Re-run results (local build `C:\dgps4-a58\work\fix08_a58\build_mingw\bin\dg_playthrough.exe`, 6,409,533 B sha256 `b2ed93b7d169d20803c81c9c9e1d68f51ba9f9664df4d945db7cf4d7a336db03`; owner's build was 5,894,406 B `1df32cbf…` — same source, different toolchain/build dir, identical outputs):

- `p20_trace_tool.py validate` → `PASS … sha256=a130a3f0… bytes=99258 records=733`; `determinism` → `PASS runs=2 identical=true …`; `check-golden` → `PASS golden=p20.full_playthrough trace_sha256=a130a3f0… bytes=99258 records=733`.
- `run_parity.py validate` → `VALID … records=733 source=port scenario=p20.full_playthrough … sha256=a130a3f0…`.
- `p20_agent47_scoring_flow_audit.py --trace … --json-out …` → `79/79 … RESULT: PASS`; fresh JSON is byte-identical to committed `p20_agent47_p86_scoring_flow_evidence.json` (`7be1eee4…`). Defaults confirmed `SESSION_TRACE_HASH = "be9a6e1aeb039f74"` (line 59), `SESSION_ENTRIES = 560` (line 60).
- `p20_agent31_acceptance.py run --runner-cmd "<dg_playthrough> --repo-root <cand> --out {out}" --runs 2 --json` → `pass=true`, checks `runs_completed` / `determinism` / `acceptance_all_runs` all `ok: true`, both runs 99,258 B `a130a3f0…`; my evidence differs from the committed file only in `runs[*].output_sha256` (the stdout line embeds the per-run temp output path).
- `p20_agent35_acceptance_audit.py` → `verdict PASS`, hard checks `20/20` (no failed), `8` informational gaps (`eventscript_vm_not_linked` high, `post_title_stages_have_no_input_records` medium, `hand_authored_stage_transitions` medium, `growth_transition_inputs` low, `save_format_p73_host_payload` low, `audio_cue_semantics_scope` medium, `original_golden_gate_status` medium, `docs_honesty_keywords` low with empty `keywords: {}`); `candidate.docs_keywords` shows every expected keyword found with `missing: []`.
- `p20_agent9_host_integration_check.py` → `PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=a130a3f0… records=733`.
- `p20_agent21_reference_flow/run_reference_flow.py --runs 2` → oracle `63/63`, composite `780` records / `137,275` B / `88de08c891eb17ae92433a2f68ffcb93a7a9508dea319c923cab2821c238a694`, `deterministic=true`; fresh evidence byte-identical to committed `p20_agent21_reference_flow_evidence.json` (`46255f28…`); pins confirmed `entries 560`, `trace_hash be9a6e1aeb039f74`, save 3,464 B, 4 soul / 8 rabbit assignments in the driver search, bar_round steps 560.
- Python p20 tests: default env `Ran 134 tests OK (skipped=2)` (agent-21 class skipped at `setUpClass` because no build dir); with `DG_P20_21_BUILD_DIR=build_mingw` `Ran 150 tests OK (skipped=1)` (only `DG_P20_RUN_ACCEPTANCE_LIVE=1`-gated live harness test skipped); with `DG_P20_21_BUILD_DIR`, `DG_P20_RUN_ACCEPTANCE_LIVE=1`, `DG_BOOT_HARNESS_CLI` set `Ran 150 tests in 10.178s OK` (0 skipped). The remaining skips are deliberate env gates, not failures.
- Existing probes on `e536140f`: `p16_agent28_search_provenance_probe.py --check` 81/81; `p16_agent39_level_data_probe.py --check` OK 122/122; `p06_search_rules_probe.py --check` 128/128; `p06_search_rules_oracle.py --check` PASS (`pins=12 facts_groups=13 vectors=281`).
- I did not rebuild the C++ `ctest` suite locally (the tree was configured `DG_BUILD_TESTS=OFF` for this helper verification); the owner's `ctest 198/198` claim was not independently reproduced here and is reported as owner-provided.

### Stale p20 pin scan

`python tools\rev\fix08_a58_stale_pin_scan.py --tree <cand> --tree-commit e536140f --out …` (evidence `reports/evidence/fix08/agent58/stale_pin_scan.json`): 87 hits in 14 files for tokens `8b579471`, `7a3a1ba2`, `f142f4ea`, `9b591e95`, `47417b66`, `75341afa`, `99102`, `99,102`, `5752`, `5,752`, `559-entry/559 entries`, `561-entry/561 entries`, `730/732 records`, `session_entries=559`.

- **Current-fact violations: 0.**
- `docs/parity_playthrough.md:156` — explicitly says "historical 559-entry / `f142f4ea…` golden".
- `tests/gameplay/test_main_game_session_scenario.cpp:92`, `tests/ps4_app/test_runtime_real_flow.cpp:376` — comments labelled pre-p87 historical.
- `tests/parity/test_p20_agent47_scoring_flow_audit.py:159-166` — negative test asserting stale hashes (`9b591e95…`, `f142f4ea…`, entries 559) are rejected.
- `tools/parity/p20_agent47_scoring_flow_audit.py:14-15,58,483` — docstring/comment/`--session-trace-hash` help text citing old baselines only; live defaults are 560 / `be9a6e1aeb039f74`.
- `analysis/parity/p20_agent9_trace_pre_p86.jsonl:1` — artifact literally named pre-p86.
- `reports/**` — historical p20/p86/p91/p95 reports plus `reports/tasks/fix08.md` describing pre-fix values and the pre-literal hash as history.
- Zero hits for `75341afa`, `561-entry`, `561 entries`, `session_entries=559`; zero stale hits in `src/`, `data/`, `analysis/parity/` current artifacts (other than the pre-p86 trace).

### Original live save evidence and the remaining honesty gap

The original live capture evidence from `origin/agent-39/help-par06` (extracted locally to `work/fix08_a58/orig_live_save_evidence.json`):

- Original exe `151,393,064` B sha256 `9c657b78…aa082`.
- Original `GameData.sav` run 1: `2,190` B sha256 `29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72`; run 2: `2,190` B sha256 `67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a`; identical except 5 bytes at offsets 2169-2173 (`LastSavedTime` FDateTime ticks). Properties (6): `SaveDataVersion=19`, `UnlockedDrinkIDs=[10,20]`, `SeenSkillRanks={1:0,2:0,3:0}`, `AlcoholMax=15`, `Coins=100`, `LastSavedTime`. **No `SearchState` property** — consistent with the recovered serializer omitting default-valued properties (`docs/gameplay/save_format_recovered.md`: a default object serializes 0 properties), since a fresh save has all-default search state.
- Original `SystemData.sav` `1,866` B sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0` (`CultureName=en`, `SaveDataVersion=1`); original `GameUserSettings.ini` `2,232` B CRLF, 81 lines.

Consequences (stated as residual, not as a fail of 12→3):

1. The original live save neither contradicts 3 nor directly exhibits a serialized `SearchState.SoulAssignments` payload (it has no `SearchState`). The 12→3 change rests on the original binary CDO/draw anchors + cooked-data default inheritance + port placement path, all independently verified above; the exact byte layout of an original mid-search `SearchState` array remains unproven.
2. Original per-tick/save/audio parity remains BLOCKED / `ORIGINAL_PARITY_GAP`: `tools/parity/goldens/manifest.json` original entries `p02.full_flow` (178 rec), `p49.boot_title` (32), `p49.late_flow` (106) are all `gate=false`; `analysis/parity/p89_port_vs_original.json` sha256 `0cbb0cdf12518bde22791439728853e2bb62b3e38630b33edb8c57cbda659b22` verdict `ORIGINAL_PARITY_GAP` with exact-profile diffs 0/6 passed, runtime-profile diffs 0/6 passed, `semantic_matches = 0` of 6 pairs (`state_screen_sequence_equal_pairs = 0`, `input_key_sequence_equal_pairs = 1`), and original screens (`bar_round, cutscene, load, menu, pause, result, search, settings`) missing from port replays.
3. Port `SystemData.sav` (1,869 B `d007c2b8…`, en-US v3) and `GameUserSettings.ini` (464 B `e57b3c0a…`) differ from the original live files (1,866 B `7f28e230…`, en v1; INI 2,232 B CRLF); this is par06/P06-D scope, not a fix08 regression and not part of the p20 trace golden.

## Changes

Helper-only; no candidate source/data/tool files were modified and nothing in `bin/**`, `board/**`, or other agents' reports/evidence was touched.

- Added `tools/rev/fix08_a58_soul_draw_probe.py` — deterministic Capstone/pefile static probe (CDO ctor stores, reflection metadata, `DrawSearchAssignments` accesses/clamps, LCG constants, cooked `game_levels.json` omission, port projection); `--tree`, `--tree-commit`, `--out`.
- Added `tools/rev/fix08_a58_stale_pin_scan.py` — regex scan for old p20 hash/count/size pins; `--tree`, `--tree-commit`, `--out`.
- Added `reports/evidence/fix08/agent58/soul_draw_probe.json` (36/36, 10,804 B), `stale_pin_scan.json` (87 hits, 16,935 B) and `verification_summary.json` (15,300 B, sha256 `d5bc41dfaa0265be89853d729f90c684582eb45cabb0cf6369ffc9b7802ff6d9`). Probe stdout summaries are folded into `verification_summary.json` (`tool_reruns.probes_rerun_on_e536140f`); `*.log` scratch files are gitignored by `.gitignore:179` and were intentionally not force-added.
- Added this report `reports/helpers/fix08-agent-58.md`.

## Verification

All commands run on this RDP (2027-01-01); scratch tree `C:\dgps4-a58\work\fix08_a58\wt_cand` detached at `e536140f0f374fe19f4474d7304c5b0f39e1421d`, build tree `build_mingw` (MinGW g++ 15.2.0, CMake 4.5.0, Ninja 1.13.2, Python 3.12.10, capstone 5.0.7, pefile 2024.8.26).

```text
python tools\rev\fix08_a58_soul_draw_probe.py --tree wt_cand --tree-commit e536140f --out reports\evidence\fix08\agent58\soul_draw_probe.json
  -> fix08 agent-58 soul draw probe: 36/36 checks passed; failed=0
python tools\rev\fix08_a58_stale_pin_scan.py --tree wt_cand --tree-commit e536140f --out reports\evidence\fix08\agent58\stale_pin_scan.json
  -> TOTAL 87 (counts: 8b579471=8, 7a3a1ba2=2, f142f4ea=15, 9b591e95=13, 47417b66=4, 75341afa=0, 99102=2, 99,102=5, 5752=1, 5,752=2, entries_559=16, entries_561=0, records_730_732=19, session_entries_559=0)
cmake -S wt_cand -B build_mingw -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=OFF; cmake --build build_mingw -j 4
  -> linked bin\dg_playthrough.exe 6,409,533 B sha256 b2ed93b7... (full build 140/140 targets, incl. dg_boot_harness_cli.exe)
dg_playthrough.exe --repo-root wt_cand --out run_fin1 --summary run_fin1\summary.json   (and run_fin2)
  -> ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=a130a3f0... both runs
  -> run_fin1 trace == committed analysis/parity/p20_full_playthrough.trace.jsonl byte-for-byte (99,258 B); summary 2,189 9ee9fe4c...; GameData 4,623 7d65aa32...; SystemData 1,869 d007c2b8...; INI 464 e57b3c0a...
pre-literal (a520f1f1, before checkout e536140f):
  -> ok=1 records=733 ... sha256=47417b66...; GameData 4,623 7d65aa32... (2 runs identical)
python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl -> PASS ... sha256=a130a3f0... bytes=99258 records=733
python tools\parity\p20_trace_tool.py determinism --trace run_fin1\trace.jsonl --trace run_fin2\trace.jsonl -> PASS determinism runs=2 identical=true ...
python tools\parity\p20_trace_tool.py check-golden --trace ... --golden analysis\parity\p20_trace_golden.json -> PASS golden=p20.full_playthrough ...
python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl -> VALID ... records=733 source=port ...
python tools\parity\p20_agent47_scoring_flow_audit.py --trace ... --json-out evidence\agent47_fresh.json -> checks passed: 79/79; RESULT: PASS (fresh JSON == committed 7be1eee4...)
python tools\parity\p20_agent31_acceptance.py run --runner-cmd "<dg_playthrough> --repo-root wt_cand --out {out}" --runs 2 --json -> pass=true; determinism identical=true; both 99,258 a130a3f0...
python tools\qa\p20_agent35_acceptance_audit.py --repo-root wt_cand --binary build_mingw\bin\dg_playthrough.exe --work-dir agent35_work --out evidence\agent35_acceptance_audit.json -> verdict PASS, hard checks 20/20, gaps=8 (docs keywords missing=[]; gap entry keywords {})
python tools\parity\p20_agent9_host_integration_check.py --repo wt_cand --playthrough-exe ... --boot-harness-exe ... --work-dir agent9_work --build-dir build_mingw --out evidence\agent9_host_integration.json -> PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=a130a3f0... records=733
python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root wt_cand --build-dir build_mingw --cxx C:/mingw64/bin/g++.exe --work-dir agent21_work --output evidence\agent21_composite_trace.jsonl --evidence evidence\agent21_evidence.json --runs 2
  -> scenario=p20_agent21_full_playthrough records=780 bytes=137275 sha256=88de08c8... runs=2 deterministic=true checks=63 passed (evidence == committed 46255f28...)
python -X utf8 -m unittest discover -s tests\parity -p "test_p20*.py"  [with DG_P20_21_BUILD_DIR, DG_P20_RUN_ACCEPTANCE_LIVE=1, DG_BOOT_HARNESS_CLI]
  -> Ran 150 tests in 10.178s; OK
python tools\rev\p16_agent28_search_provenance_probe.py --check -> checks 81/81 passed; failed=0
python tools\rev\p16_agent39_level_data_probe.py --check -> OK 122/122 checks; evidence matches ...
python tools\rev\p06_search_rules_probe.py --check -> checks 128/128 passed; failed=0
python tools\gameplay\p06_search_rules_oracle.py --check -> evidence: PASS pins=12 facts_groups=13; vectors: 281 total; RESULT: PASS
python tools\gameplay\bcs_save_codec.py info run_fin1\save_state\GameData.sav -> 3 SoulAssignments (PaintingRight/GREED01, PaintingLeft/PRIDE01, Armor/CHARITY01), 8 RabbitAssignments, unknown []
python tools\gameplay\bcs_save_codec.py roundtrip run_fin1\save_state\GameData.sav -> ROUNDTRIP_OK size=4623 sha256=7d65aa32...; TYPED_ROUNDTRIP_OK unknown=0
```

The full consolidated record (artifact hashes, tool verdicts, decode, original live save, scan classification, residual gaps) is `reports/evidence/fix08/agent58/verification_summary.json`; every command in the block above is deterministic and can be rerun to reproduce the quoted lines.

## Handoff / Next steps

1. Integrator/owner: no gameplay changes to merge from this helper branch — it is independent verification + reproducible probes/evidence only. Owner's refresh on `agent-10/fix08` @ `e536140f` is consistent with my independent rebuild, trace/golden hashes, save decode and tool reruns.
2. Keep `ORIGINAL_PARITY_GAP` / BLOCKED truthful: closing it needs a live original capture with per-tick state/UI, EventScript/audio cue timing, and real save-file bytes/digests (including a non-default `SearchState` save) or PS4 console capture; the existing original goldens are `gate=false` reference-only.
3. Residual scope notes for follow-up (not fix08 regressions): original mid-search `SearchState` serialized payload still unproven; port `SystemData.sav`/`GameUserSettings.ini` differ from original live captures (par06/P06-D); p87 tooling hash-pin drift already reported by helper agent-2 remains owner scope.
4. If any p20 artifact/docs are regenerated again, rerun `tools/rev/fix08_a58_stale_pin_scan.py` and the owner gate list in `reports/tasks/fix08.md` so committed evidence hashes stay synchronized.
