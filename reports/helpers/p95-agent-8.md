# p95 helper agent-8 — P95-29 story / audio / video / save-load parity verification

## Summary

P95-29 (helper on p95, owner agent-2): independent story/audio/video/save-load
parity audit of candidate `origin/agent-2/p95@a900566a` (worktree
`C:\dgps4-a8\work\cand-a900566a`), plus a side probe of the p87-merged helper
branch `agent-1/help-p95@5ad3c14a` (merge `534cdf28` = `a900566a` + p87
`385fbe40`). `origin/agent-2/p95` was still `a900566a` at the end of the audit
(~2027-01-01T00:20Z); the owner's p87 merge had not been pushed yet.

New fail-closed, stdlib-only verifier: `tools/qa/p95_agent8_av_save_verifier.py`.
Committed evidence:
`analysis/release_gate/p95_agent8/av_save_verify_a900566a.json` (40,157 B) and
`analysis/release_gate/p95_agent8/av_save_verify_p87merge_5ad3c14a.json`
(37,663 B).

**Verdict: BLOCKED.** Candidate `a900566a`: **11 PASS / 4 FAIL / 1 PENDING**
(exit 2). Story→AV-table projection, 14-cue trace projection, audio asset
resolution, video trace/payload, save/load digest pairs, typed GVAS
decode/roundtrip, the 3 boot inputs and a clean-shader-default ELF built from
`a900566a` all PASS. Still failing: stale story-bundle metadata vs current
command schema, stale p20 golden/trace/evidence, stale action-policy
`prepared_movies_manifest.json` in the candidate tree (19/85 films mismatch the
uniform720 bundle payloads), and no published final single-file v2.1 PKG
(PENDING). The p87-merged tree scores 10 PASS / 4 FAIL / 2 PENDING and
additionally changes the p20 trace (see Finding 7).

## Findings

### 1. Story bundle -> AV cue table -> trace audio: exact match (PASS)

- `analysis/gameplay/story_bundle.json`: 3,475,630 B, 126 assets, sha256
  `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`;
  `analysis/gameplay/story_index.json`: 262,850 B sha256
  `b587603b503f92cd66dabf75470ac3494784f61a11828e56a2deffaf665be7f8`;
  index pins the bundle sha/bytes.
- Independent direct parse of root `Commands` refs (root children are the
  exports with `top_level_order`; uniqueness 109/109 and
  `package_index == export_index + 1` for 109/109 refs) reproduces
  `analysis/parity/p20_av_cue_table.json` (25,213 B sha256
  `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`) entry
  for entry: **50 scripts, 109 entries, 27 PlayBGM / 82 PlaySE, 0 skipped** on
  both sides, 0 field mismatches. `p20_build_av_cue_table.py --check` rc=0.
- Fresh trace audio records = **14**, exactly projected from the 5 executed
  scripts (order/action/channel/loop/volume all equal):

| tick | script | cues (in order) |
|---|---|---|
| 2571 | `CS_EVENT_000_00` | bgm010, ArtNext, bgm070, CloseBarDoor, ArtNext, JustLocked |
| 2590 | `CS_EVENT_010_00` | me002, bgm130 |
| 2590 | `CS_Battle_Win` | bgm130 |
| 2596 | `CS_Battle_Lose` | me004, Blackout |
| 2601 | `CS_EVENT_020_00` | me004, Playerlimit, bgm200 |

  Totals: 5 BGM plays + 9 one-shots, 11 distinct cues
  (`bgm/bgm010, bgm070, bgm130, bgm200`, `me/me002, me004`,
  `se/ArtNext, Blackout, CloseBarDoor, JustLocked, Playerlimit`).
- All 67 distinct table cues resolve in
  `data/audio/audio_cue_manifest.json`; all 11 trace cues resolve to
  `bundle_v2` entries with non-empty size/sha and loop flags consistent
  (BGM loop=true; SE/ME loop=false), no mismatches.
  Trace cues in `bundle_v2`: bgm010 23,040,000 B / `0080e422…`; bgm070
  20,107,640 B / `399dc206…`; bgm130 20,857,264 B / `e045e503…`; bgm200
  18,432,000 B / `f7728633…`; me002 737,280 B / `e847e449…`; me004 921,600 B
  / `18028763…`; artnext 101,204 B / `e07032f2…`; blackout 344,188 B /
  `48b9a7f1…`; closebardoor 588,000 B / `5ffcdf27…`; justlocked 238,140 B /
  `45635ae5…`; playerlimit 324,000 B / `0659275a…`.

### 2. Story bundle metadata is stale vs the current command schema (FAIL)

- `python tools/assets/compile_story.py --check --json` -> **rc=1, ok=false,
  2 mismatches**.
- Committed bundle/index pin `source.command_schema_sha256 = 553d6405…`, but
  `analysis/gameplay/event_command_schema.json` is now `d53eb1ef…` (689,679 B).
  Regenerating gives bundle `1292aaaa…` and index `b90cff5c…`.
- JSON diff is metadata-only: bundle differs in exactly one leaf
  (`/source/command_schema_sha256`); index differs in `/bundle/sha256` and
  `/source/command_schema_sha256`. All 126 scripts are identical.
- Git history: `story_bundle.json` last changed `f8c9ecb5` 2026-12-29
  12:52:57Z; `event_command_schema.json` last changed `0e1ae717` 13:15:26Z
  (later), i.e. the schema changed after the bundle was generated.
- `bundle_v2` entries `data/story/scripts` (raw 3,475,630 B `07185bc0…`) and
  `data/story/index` (raw 262,850 B `b587603b…`) therefore pin the stale
  metadata pair. Any fix must regenerate bundle+index and refresh the
  `bundle_v2` entries/staging copies and hash pins together.

### 3. Committed p20 trace / golden / evidence are stale after `ed674676` (FAIL)

- Three fresh candidate runs (run1/2/3) are byte-identical: rc=0, 99,102 B,
  732 records, sha256
  `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`, final
  screen `load`, tick 2674, result `ok`. Types: event 557, state 74, input 39,
  ui 32, audio 14, save 8, score 4, video 2, header 1, summary 1.
- Committed trace `analysis/parity/p20_full_playthrough.trace.jsonl` (99,102 B
  sha `8b579471…`) and `p20_trace_golden.json` (2,595 B, pin `8b579471…`) no
  longer match. Diff committed -> fresh is confined to 3 of 732 records:
  #724 and #728 (GameData save/load sha `7a3a1ba2…` 5,752 B -> `7d65aa32…`
  4,623 B) and #732 (summary counters `save_profile_bytes/sha` and record
  counts). All non-save records are identical; SystemData and settings unchanged.
- `python tools/parity/p20_trace_tool.py check-golden --trace <fresh>
  --golden analysis/parity/p20_trace_golden.json` -> **rc=1**, 2 errors:
  `trace_sha256: golden='8b579471…' actual='3dc12fa8…'` and
  `save_load: digest/matches differ from golden`. The committed trace passes
  its own golden (rc=0) — i.e. the golden is self-consistent but stale.
- `p20_agent31_acceptance.py check-golden --golden p20_trace_golden.json` ->
  rc=1 only on `golden_schema` (the committed file is
  `dg-p20-trace-golden-v1`, a31 expects `dg-p20-acceptance-golden-v1`). Against
  the acceptance baseline embedded in committed
  `analysis/parity/p20_agent31_full_run_acceptance.json`: **rc=1, 7/9 checks
  pass**, failing `trace_sha256` and `save_load_pairs`.
- `p20_agent35_acceptance_audit.py --repo-root . --binary
  build\bin\dg_playthrough.exe --trace <fresh> --json` -> **verdict FAIL**
  (committed evidence says PASS): 17/18 hard checks true; only
  `deliverables.reference_trace_and_golden=False` (golden 8b579471 vs trace
  3dc12fa8). The 8 documented gaps remain unchanged.
- `p20_agent9_host_integration_check.py` on the same candidate/trace -> PASS
  10/10, gaps `[]` (it runs the fresh binary; the committed
  `p20_agent9_host_integration.json` still pins the old trace/save). So the
  runtime behaves deterministically; it is the committed pinned evidence,
  golden, docs and report that are stale.
- `ctest` #195 `dg_playthrough_tests`, #196 `dg_playthrough_cli`, #197
  `dg_p20_edge_flows_tests`: 3/3 PASS. The CLI test does not catch the stale
  golden (loose stdout checks only), so green ctest is not evidence of golden
  freshness.
- Root cause of the drift: `ed674676` (2026-12-29 18:54:47Z, ancestor of
  `a900566a`, 4 min after p20 golden commit) replaced the legacy 12-entry fixed
  `build_soul_assignments` layout with the recovered `search_placement`
  `CatalogDrawContext` draw (`src/gameplay/search_runtime.cpp`
  `make_recovered_draw_context` / `place_catalog_souls`;
  `src/playthrough/playthrough.cpp` search profile). GameData.sav went
  5,752 -> 4,623 B. Docs/reports/evidence still pin the pre-`ed674676` hash.

### 4. Video trace is consistent; committed tree video manifest is stale action-policy (FAIL)

- Fresh trace video records = 2: `play` tick 56, asset `T_PRERENDER_OP_EN`,
  duration_ticks 2433, loop false; `end` tick 2489; 2489-56 = 2433.
- `bundle_v2` payload `video/movie_68.mp4` (uniform720 index 68): 20,567,661 B
  sha `6badd1ba…`, meta 1280x720 H.264 + AAC, duration 40,542 ms
  (-> 2433 ticks @60 Hz), has_audio true. `analysis/video/video_inventory.json`
  (491,557 B sha `a706f8b9…`) lists the original `T_PRERENDER_OP_EN`
  (Logo/T_PRERENDER_OP_EN.mp4, category Logo) as 83,715,183 B, 1920x1080
  High@L4.2, 40.541667 s.
- The candidate tree still ships `analysis/video/prepared_movies_manifest.json`
  165,744 B sha `1df0c144…`, **policy=action**, summary output_bytes
  376,766,973. Compared to the actual `bundle_v2` video payloads (which equal
  `analysis/video/video_fragment_uniform720.json`, 118,386,369 B, 85/85 match):
  **only 66/85 entries match; 19 mismatch** = 18 `copy` + 1 `remux_faststart`,
  indices `[0,2,3,4,5,6,7,8,9,10,11,12,13,51,68,69,70,83,84]`. Examples:
  movie_00 action 1,265,876 B `6a3a400293ab…` vs bundle 129,552 B
  `2d677fa41f4a…`; movie_68 (OP_EN) action 83,715,183 B `3fa30081…` vs bundle
  20,567,661 B `6badd1ba…`.
- Final staging must not copy this stale tree file. Owner a51 pinned canonical
  `prepared_movies_manifest.uniform720.json` from
  `origin/agent-12/help-p93@56097fe2`: 292,017 B sha `370f53cf…`, policy
  uniform720, 85/85 1280x720, output_bytes 118,386,369, pack_digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`,
  3 identical copies at `movies/`, `assets/`,
  `analysis/video/prepared_movies_manifest.json` (semantic checks also accept
  regenerated manifests differing only in volatile `generated_utc`/
  `wall_seconds`, e.g. a30's `1251bc9d…`; stale `1df0c144` must be rejected).

### 5. Save/load digests and typed GVAS roundtrip PASS (files are real, not pinned)

- 8 save records: `system` load tick 0 (no digest) + save tick 2489; then
  GameData / SystemData / settings saves at ticks 2651/2652/2653 and loads at
  2671/2672/2673, all `result: ok`, save/load digest+size pairs equal, equal to
  the files on disk and to the summary counters.
- Files: `GameData.sav` 4,623 B sha `7d65aa32…` (GVAS),
  `SystemData.sav` 1,869 B sha `d007c2b8…` (GVAS), `GameUserSettings.ini`
  464 B sha `e57b3c0a…`.
- `tools/gameplay/bcs_save_codec.py validate/roundtrip` rc=0 for both GVAS
  files, unknown=0. GameData `/Script/Bacchus.BCS_SaveGame` schema
  `BCS_SaveGame`, SaveDataVersion 3; UnlockedDrinkIDs [10,20]; Coins 50;
  AcquiredSoulCounts {SOULS_SPECIAL_SILVER01: 1}; Owned/Ever KEY_SILVER;
  GameLevel 1; PlayerLevel 1; SearchState: bInProgress=true, bWin=false,
  RemainingSearchCount=3, MaxSearchCount=4, RabbitSpotName=RabbitBarTable,
  bRabbitFound=true, **3 SoulAssignments** (PaintingRight ->
  SOULS_UNIQUE_GREED01, PaintingLeft -> SOULS_UNIQUE_PRIDE01, Armor ->
  SOULS_UNIQUE_CHARITY01) and **8 RabbitAssignments** (matches recovered
  `ed674676` placement). SystemData `/Script/Bacchus.BCS_SystemSaveGame`,
  CultureName `en-US`.

### 6. Boot bridge inputs and ELF default shader dir

- The 3 interim-crash boot inputs are present in the candidate tree with the
  pinned bytes/hashes and are referenced by `src/bootslice/boot_slice.cpp`:
  `analysis/gameplay/blueprint_probe.json` 119,926 B `f65d1295…`;
  `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B `f393fbe3…`;
  `analysis/video/video_inventory.json` 491,557 B `a706f8b9…`. They are not
  `bundle_v2` entries (staged as `/app0` extras). `bundle_v2` itself has 2,681
  entries; `data/story/scripts`/`data/story/index` pin the stale metadata pair
  (Finding 2); `data/config/audio_cues` raw 416,091 B `ae35f9d0…`.
- I pulled the clean-shader-default ELF built from `a900566a` by a44
  (`C:\dgps4-a45\work\p93_a44_verify\p95_build\bin\drunken_goddess` ->
  `work\elf_p95_950c7ed0.bin`): **8,539,832 B, sha256
  `950c7ed01da72b40268826968eca36d7fdfcbfb4eff0fd9558c3f1b8835ca3f8`, 0
  `C:/` byte strings, exactly 1 `/app0/assets/shaders`** -> verifier
  `elf_shader_dir_default` PASS. Negative control: bad `be81fbd2…` pulled from
  a30 (8,424,520 B) has 1 `C:/Program Files/Git/app0/assets/shaders` ->
  verifier FAIL (`bad_msys_path=true`; counts became 10 PASS / 5 FAIL).
  - Note a6 P93-07 (chat 00:12:57Z): `F5F288ED…` was built from `ef7b95f4`,
    which still contains the synthetic `victory_coin_reward = 100` hook and
    predates p86 final/p90/p20; the canonical ELF must come from the final
    merged source tree with a clean shader default (`950c7ed0…` is the a900566a
    build; a p87-merged tree needs its own rebuild and the embedded ELF in the
    final PKG must be scanned again).
- **PENDING `final_package_staging`:** as of ~00:20Z there is no published
  final single-file v2.1 PKG. Per fleet chat, a30 `79f913b4…` (a50), a14
  `2f3fd939…`, a30 `14681c9e…` (a13), a14 `9619874f…` all embed the bad
  `be81fbd2…` ELF and must not be uploaded; a30 `79f913b4` also carried the
  non-canonical manifest `1251bc9d…` and incomplete `build-info`. The interim
  `6c411665…` is TEST-only (318 extras, missing 3 boot files, stale
  `1df0c144` manifest, old ELF `d6942f9a`).

### 7. p87 merge changes the p20 trace (probe on `agent-1/help-p95@5ad3c14a`)

- Built `dg_playthrough` from `cand-a1-5ad3c14a` (detached `5ad3c14a` =
  `a900566a` + p87 `385fbe40`, merge `534cdf28`; Ninja rc=0) and ran twice:
  both identical **99,258 B, 733 records, sha256
  `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`**,
  final `load` tick 2674.
- Difference vs `a900566a`: +1 `event` (`level_runtime` at tick 2571,
  `level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`),
  `fam_alcohol_max` 14 -> 6 in 6 `drink` event details (`intoxication=x/14` ->
  `x/6`), session_entries 559 -> 560, session trace hash
  `f142f4eacaa64e57` -> `be9a6e1aeb039f74`, plus header evidence and summary
  text. Audio 14, video 2, save 8, score 4, input 39, ui 32, state 74 are
  identical; save files are identical (`7d65aa32…`/`d007c2b8…`/`e57b3c0a…`).
- Consequence: the p20 trace/golden refresh must be done **after** the p87
  merge is in candidate; docs/report claims pinned to the r15 reference trace
  (`559 entries`, `f142f4eacaa64e57`) become stale on the merged tree too.
  Verifier accepts only two named profiles (`candidate_a900566a` and
  `p87_merged_5ad3c14a`) and fails closed on any other.

## Changes

- Added `tools/qa/p95_agent8_av_save_verifier.py` (new; stdlib-only CLI;
  checks: story bundle integrity, `compile_story.py --check`, schema metadata
  freshness, direct story->AV cue projection, AV cue table check, fresh trace
  profile/determinism, 14-cue trace projection, audio asset resolution, trace
  video + payload, tree movie manifest vs `bundle_v2`/uniform720 fragment,
  save/load digests + files, typed GVAS decode/roundtrip, committed golden
  freshness via `p20_trace_tool.py`, a31 schema + embedded-baseline checks,
  boot inputs + `bundle_v2` entries, optional extracted final `/app0`, optional
  ELF byte scan; returns 0 only if 0 FAIL and 0 PENDING).
- Added `analysis/release_gate/p95_agent8/av_save_verify_a900566a.json`
  (candidate evidence, 11 PASS / 4 FAIL / 1 PENDING) and
  `analysis/release_gate/p95_agent8/av_save_verify_p87merge_5ad3c14a.json`
  (p87-merge probe, 10 PASS / 4 FAIL / 2 PENDING).
- Added this report. No candidate files, binaries or original game media were
  committed.

## Verification

All commands run on this RDP (agent-8); candidate build dir
`C:\dgps4-a8\work\cand-a900566a\build` (CMake 3.31.6, Ninja, MinGW g++ 14.2.0;
`dg_playthrough.exe` 5,873,725 B sha256 `ae933e55…`).

```powershell
# fresh deterministic playthrough (run3 shown; run1/run2 in a8_p20_run1/run2)
cd C:\dgps4-a8\work\cand-a900566a
.\build\bin\dg_playthrough.exe --repo-root . --out C:\dgps4-a8\work\a8_p20_run3 `
  --save-dir C:\dgps4-a8\work\a8_p20_run3\save `
  --trace C:\dgps4-a8\work\a8_p20_run3\trace.jsonl `
  --summary C:\dgps4-a8\work\a8_p20_run3\summary.json
# rc=0; trace 99102 B sha256 3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708
# GameData.sav 4623 7d65aa3294a208b1... / SystemData.sav 1869 d007c2b837d04c27...
# GameUserSettings.ini 464 e57b3c0a171a7eb0...

cd C:\dgps4-a8\repo
python tools\qa\p95_agent8_av_save_verifier.py `
  --repo-root C:\dgps4-a8\work\cand-a900566a `
  --trace C:\dgps4-a8\work\a8_p20_run1\trace.jsonl `
  --trace2 C:\dgps4-a8\work\a8_p20_run2\trace.jsonl `
  --save-dir C:\dgps4-a8\work\a8_p20_run1\save `
  --elf C:\dgps4-a8\work\elf_p95_950c7ed0.bin `
  --out analysis\release_gate\p95_agent8\av_save_verify_a900566a.json
# rc=2 counts={'PASS': 11, 'FAIL': 4, 'PENDING': 1} verdict=BLOCKED
# FAIL: compile_story_check, story_schema_metadata_freshness,
#       video_manifest_tree_vs_bundle, committed_golden_freshness
# PENDING: final_package_staging

# p87-merge probe
git worktree add --detach C:\dgps4-a8\work\cand-a1-5ad3c14a 5ad3c14a
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe `
  -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe -DCMAKE_AR=... -DCMAKE_RANLIB=...
cmake --build build --target dg_playthrough -j 8   # rc=0
python tools\qa\p95_agent8_av_save_verifier.py --repo-root C:\dgps4-a8\work\cand-a1-5ad3c14a `
  --trace C:\dgps4-a8\work\a8_p87_run1\trace.jsonl --trace2 C:\dgps4-a8\work\a8_p87_run2\trace.jsonl `
  --save-dir C:\dgps4-a8\work\a8_p87_run1\save `
  --out analysis\release_gate\p95_agent8\av_save_verify_p87merge_5ad3c14a.json
# rc=2 counts={'PASS': 10, 'FAIL': 4, 'PENDING': 2} verdict=BLOCKED

# direct tool checks
python tools\assets\compile_story.py --check --json        # rc=1, 2 mismatches
python tools\parity\p20_build_av_cue_table.py --check      # rc=0 sha 5c38fa85...
python tools\parity\p20_trace_tool.py check-golden --trace C:\dgps4-a8\work\a8_p20_run1\trace.jsonl `
  --golden analysis\parity\p20_trace_golden.json --json    # rc=1, 2 errors
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --golden analysis\parity\p20_trace_golden.json --json    # rc=0
python tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary build\bin\dg_playthrough.exe `
  --trace C:\dgps4-a8\work\a8_p20_run1\trace.jsonl --json --out work\a8_a35_audit.json  # verdict FAIL
python tools\parity\p20_agent9_host_integration_check.py ...   # PASS 10/10 gaps=[]
ctest --test-dir build -R "^(dg_playthrough_tests|dg_playthrough_cli|dg_p20_edge_flows_tests)$"  # 3/3 PASS
```

Cross-working-tree file hashes (all read in `cand-a900566a`):
`p20_av_cue_table.json` `5c38fa85…`; `story_bundle.json` `07185bc0…`;
`story_index.json` `b587603b…`; `event_command_schema.json` `d53eb1ef…`;
`prepared_movies_manifest.json` `1df0c144…`; `video_inventory.json`
`a706f8b9…`; `blueprint_probe.json` `f65d1295…`; `title.json` `f393fbe3…`;
`p20_full_playthrough.trace.jsonl` `8b579471…`; `p20_trace_golden.json`
48d78693… (2,595 B).

## Handoff / Next steps

1. **Owner agent-2** — merge p87 `385fbe40` first, then refresh the p20 batch
   on the merged tree: `p20_full_playthrough.trace.jsonl` (expected 733 rec /
   99,258 B / `47417b66…` if merging a1's `534cdf28`), `p20_trace_golden.json`,
   `p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`,
   `p20_agent9_host_integration.json`, `docs/parity_playthrough.md`,
   `reports/tasks/p20.md` (including the r15 reference trace entry/hash claim
   if affected). Do not sign until `p20_trace_tool.py check-golden` returns 0
   and the embedded a31 baseline matches.
2. **Owner agent-2 / story owner** — regenerate `story_bundle.json` +
   `story_index.json` with `tools/assets/compile_story.py` (metadata-only
   change: `command_schema_sha256` `553d6405…` -> `d53eb1ef…`, bundle
   `1292aaaa…`, index `b90cff5c…`), then refresh `bundle_v2` entries
   `data/story/scripts`, `data/story/index`, data copies and hash pins.
3. **Video** — replace the stale tree `analysis/video/prepared_movies_manifest.json`
   (`1df0c144`, action) or ensure final staging uses the canonical uniform720
   manifest (`370f53cf…`, 292,017 B, 85/85, output_bytes 118,386,369,
   pack_digest `a670e088…`, 3 identical copies); never stage `1df0c144`.
4. **p93 final package** — rebuild the single-file v2.1 PKG from the final
   merged tree with a clean-shader-default ELF (no `C:/` strings, exactly one
   `/app0/assets/shaders`; do not ship `be81fbd2…`/F5F288ED-from-ef7 without
   resolving a6's P86 hook finding), 3 boot pins, 321 extras, canonical
   manifest, `PS4_SPLIT_RELEASE=0`. Once published, extract it and rerun:
   `p95_agent8_av_save_verifier.py --repo-root <final tree> --trace <fresh> --save-dir <fresh save> --elf <embedded ELF> --final-pkg-root <extracted /app0>`
   (expect 0 FAIL / 0 PENDING), plus agent-21's crash gate
   (`p95_crash_gate_agent21.py --require-final-package`) and physical PS4
   confirmation.
5. Rerun on any newer `origin/agent-2/p95` head; the verifier fails closed on
   unknown trace profiles, so update the profile table only with fresh
   observed evidence.
