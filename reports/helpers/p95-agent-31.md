# p95 — agent-31 helper (P95-22): p20 acceptance/regression verifier vs original

## Summary

**Verdict: BLOCKED (truthful).** On p95 candidate `agent-2/p95` @
`a900566a502579624460917ada274978ec62195b` (rechecked with `git ls-remote`
during this work; `origin/main` observed at `c695d93c`), the host build, full
ctest and deterministic p20 emission **pass**, but the committed p20 golden and
evidence set **fail** against the candidate's own output:

- Clean Ninja/Release build: **441/441 steps rc=0**; `ctest -j 4`: **197/197
  passed, 0 failed, 30.85 s, rc=0** (docs/report still claim 185/185).
- Fresh `dg_playthrough.exe` x3 runs on candidate: **byte-identical**, 732
  records / 99,102 B, sha256
  `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`
  (owner/committed pin is stale at `8b579471...`, 732 records / 99,102 B).
- `p20_trace_tool.py check-golden` vs committed `analysis/parity/p20_trace_golden.json`:
  **FAIL rc=1** (`trace_sha256`, `save_load`). `p20_agent31_acceptance.py
  check-golden` vs committed baseline: **FAIL rc=1** (`trace_sha256`,
  `save_load_pairs`). `p20_agent35_acceptance_audit.py`: **FAIL rc=2**, sole
  failing hard check out of 20 is `deliverables.reference_trace_and_golden`.
- Root cause is fully isolated: owner p20 head `48388701` is an ancestor of the
  candidate; `src/playthrough/*` is unchanged between them. Only
  `src/gameplay/search_{runtime,collection}.*` changed, merging the recovered
  native `DrawSearchAssignments` placement (p16). `GameData.sav` differs only
  in `SearchState.fields.SoulAssignments` (old host fallback 12 entries →
  recovered pipeline 3 entries); the save shrinks 5,752 → 4,623 B
  (`7a3a1ba2...` → `7d65aa32...`), and only 3/732 trace records differ
  (`save@2651`, `load@2671`, `summary@2674`); 729 records are identical.
- Boot harness determinism: `first_run`, `replay_boot_flow` and
  `returning_player` each run twice produce identical trace/golden/summary
  hashes (table below).
- **vs original reference:** NOT established. The 3 original goldens are
  reference-only (`gate=false`, 316 records, 66 screenshots); p89 remains
  `ORIGINAL_PARITY_GAP` (exact 0/6, runtime 0/6, semantic 0/6, 0 port
  screenshots vs 66). p20 lacks the original `cutscene` state, adds
  `video`/`save`/`gameplay`, differs in state ordering and tick domain
  (WARP ms vs fixed 60 Hz host ticks), has 0 screenshots, and composes
  independent host stages (a35 gap list unchanged).

I did not edit the candidate branch or other agents' evidence. The refresh
owner action is listed under **Handoff / Next steps**.

## Findings

### 1. Fresh build/test/run evidence on a900566a

Toolchain: `g++ (MinGW-Builds) 14.2.0 x86_64-posix-seh-rev2`, CMake 3.31.6,
Ninja 1.13.2, Release. Scratch worktree `work/wt-p95` (detached at a900566a) and
scratch build `work/b-p95`.

| Binary | sha256 |
|---|---|
| `dg_playthrough.exe` (5,873,725 B) | `65bead4e0ec63d754a38e2a7290650fca2dac9f1b6d83fdc382fd8bb9274c427` |
| `dg_boot_harness_cli.exe` | `dc2b274b761ce25b8ee117368a04856a8304fac335325ce3f27f84b0e29472bc` |
| `dg_playthrough_tests.exe` | `b48cba8d4c1e2fcbd08d48c58f808355c97d13ac256b90f9ef3eeb14a8e75b16` |
| `dg_p20_edge_flows_tests.exe` | `449690f6148549d9dcd0c098dc599f6458e8d133fdeaf6fab387fb6d42f10b14` |

Fresh `dg_playthrough` x3 (`--out` fresh dirs `r1..r3`):
`ok=1 records=732 body_records=730 final_tick=2674 final_screen=load
sha256=3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`,
bytes 99,102 x3. `summary.json` counters: audio 14, event 557, input 39, save 8,
score 4, state 74, ui 32, video 2, header 1, summary 1; `search_events=8`,
`search_log_hash_low32=240265576`, `search_coins=50`, `session_entries=559`,
`session_ticks=32`.

Fresh save state (`r3/save_state/`):

| File | Bytes | sha256 | vs committed pin |
|---|---|---|---|
| `GameData.sav` | 4,623 | `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851` | CHANGED (5752 / `7a3a1ba2...`) |
| `SystemData.sav` | 1,869 | `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071` | identical |
| `GameUserSettings.ini` | 464 | `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83` | identical |

### 2. Determinism / acceptance tools on candidate

- `p20_agent31_acceptance.py run --runs 3 --record-golden ...`: **PASS**
  (`runs_completed`, `determinism`, `acceptance_all_runs`), 3 identical traces
  `3dc12fa8...`, bytes `[99102, 99102, 99102]`; fresh golden check rc=0.
- `p20_trace_tool.py validate`: committed trace rc=0; fresh trace rc=0.
- `p20_trace_tool.py determinism --trace r1 --trace r3`: PASS identical=true
  `3dc12fa8...`.
- `p20_trace_tool.py check-golden --trace <fresh> --golden analysis/parity/p20_trace_golden.json`:
  **FAIL rc=1**:
  - `ERROR trace_sha256: golden='8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8' actual='3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708'`
  - `ERROR save_load: digest/matches differ from golden`
  - Regenerated golden differs from committed golden only in keys
    `['label', 'save_load', 'trace_sha256']`.
- `p20_agent31_acceptance.py check-golden` against the baseline block of
  committed `analysis/parity/p20_agent31_full_run_acceptance.json` (schema
  `dg-p20-acceptance-golden-v1`): **FAIL rc=1** — ok: `current_trace_pass`,
  `golden_schema`, `trace_bytes`, `record_count`, `record_counts`,
  `screens_entered`, `cues_present`; FAIL: `trace_sha256`, `save_load_pairs`.
  The committed trace passes its own baseline (rc=0). Note the committed
  `p20_trace_golden.json` is schema `dg-p20-trace-golden-v1` (for
  `p20_trace_tool.py`), so passing it to the acceptance tool fails schema
  validation — both golden formats exist and both are stale.
- `p20_agent31_trace_diff.py` committed trace vs fresh trace: identical=false,
  record count equal (732), **729 identical / 3 differing**, first differing
  index 723; `diff_by_type={'save':2,'summary':1}`,
  `diff_by_tick={'2651':1,'2671':1,'2674':1}`; only summary counter diffs are
  `save_profile_bytes 5752→4623` and `save_profile_sha256 7a3a1ba2...→7d65aa32...`.

### 3. Root cause and recovered-placement evidence

- `git merge-base --is-ancestor 48388701 a900566a` = true; diff
  `48388701..a900566a -- src/playthrough` is empty. Within
  `src/gameplay/search_{runtime,collection}.*`: +616/−274 lines.
- At `48388701`, `build_soul_assignments(catalog, policy)` was the host
  fallback (fixed spots + `NativeLcg32` shuffle) → 12 saved souls
  (`WallMirror` GOLD01/SILVER01, `ToiletMirror` ICE01–03, `Gramophone`
  PRIDE03, `GramophoneBox` ORDER01, `PaintingRight` LUST03, `PaintingLeft`
  GLUTTONY02, `Armor` ENVY01, `CounterShelf` GREED04, `FamWallet` ENVY03).
- At `a900566a`, `build_soul_assignments(catalog, state, policy)` calls
  `search_placement::place_catalog_souls(make_recovered_draw_context(...))`.
  Fresh `GameData.sav` has exactly 3 entries, matching the p16 default probe in
  `reports/helpers/p16-agent-28.md`:
  `PaintingRight→SOULS_UNIQUE_GREED01`, `PaintingLeft→SOULS_UNIQUE_PRIDE01`,
  `Armor→SOULS_UNIQUE_CHARITY01`.
- Decoded GVAS comparison (`tools/gameplay/bcs_save_codec.py`): all GameData
  leaves are identical except `SearchState.fields.SoulAssignments`;
  `RabbitAssignments` (8 entries) identical; size delta −1,129 bytes.
- Provenance in candidate: p16-agent-28 report cites recovered
  `BuildSearchAssignments 0x144e2a3f0 -> DrawSearchAssignments 0x144e2c080`,
  `param3 = bIsWon` (0x144e175b0/0x144e2e4e0), default Level CDO
  `soul_drop_count=3`, `unique_soul_draw_rate=80`, candidate bytes `{8,7,3,9}`.
- Caveat (honest): the candidate uses deterministic host
  `AssignmentPolicy::soul_seed` (fixed seed) instead of the original
  QPC-`srand`/CRT-`rand()` runtime seed. The 3-entry layout confirms the
  recovered placement pipeline under that seed; it is **not** proof the
  original game's fresh save would contain those exact soul IDs.

### 4. Other p20 regression/audit tools on candidate

| Check | Result |
|---|---|
| `dg_playthrough_tests.exe` | 2/2 OK rc=0 |
| `dg_p20_edge_flows_tests.exe` | 5/5 OK rc=0 |
| `unittest tests.parity.test_p20_agent31_acceptance` | 40 tests OK (1 skipped) |
| other p20 parity unittests (trace_tool, agent21_reference_flow, agent47, agent9) | 94 tests OK (1 skipped) |
| `test_p20_agent31_trace_diff` (this helper branch) | 6 tests OK |
| `p20_agent9_host_integration_check.py` | **PASS** checks=10 failed=[] gaps=[] trace `3dc12fa8...` rc=0 |
| `p20_agent47_scoring_flow_audit.py --session-trace-hash f142f4eacaa64e57` | **PASS**, checks 79/79 rc=0 |
| `p20_build_av_cue_table.py --check` | OK, 25,213 B, sha `5c38fa85...` rc=0 |
| `p20_agent35_acceptance_audit.py` | **FAIL rc=2**; 20 hard checks, only `deliverables.reference_trace_and_golden` fails (`reference_trace_sha=8b579471... trace_sha=3dc12fa8... golden_sha=8b579471...`); 8 pre-existing gaps: `eventscript_vm_not_linked`, `post_title_stages_have_no_input_records`, `hand_authored_stage_transitions`, `growth_transition_inputs`, `save_format_p73_host_payload`, `audio_cue_semantics_scope`, `original_golden_gate_status`, `docs_honesty_keywords` |
| `run_parity.py validate-manifest` | VALID: 9 entries (3 original, 6 synthetic), gate=6, records=446, coverage_gaps=[] rc=0 |
| `run_parity.py gate` | rc=0: 6/6 synthetic gate PASS (mismatches 0); 3 originals loaded-only (`gate=false`) |

Stale-pin scan at a900566a: `8b579471` occurs 40 times across 6 files
(`analysis/parity/p20_agent31_full_run_acceptance.json` 7,
`p20_agent35_acceptance_audit.json` 10, `p20_agent9_host_integration.json` 9,
`p20_trace_golden.json` 1 (full sha), `docs/parity_playthrough.md` 7,
`reports/tasks/p20.md` 6); `7a3a1ba2` appears in the same set plus
`analysis/parity/p20_full_playthrough.trace.jsonl`. `docs/parity_playthrough.md:287`
and `reports/tasks/p20.md:17` still say ctest 185/185.

### 5. Boot harness determinism (direct CLI, 2 runs per scenario)

| Scenario | Records | Bytes | trace sha256 | golden sha256 | summary sha256 |
|---|---|---|---|---|---|
| `first_run` | 131 | 19,299 | `33eaadf0b9d24bf9f07eb7fe8312aecde9e04842ccb6bed2ba76910d79859764` | `3944bc6df1c56b66cac8a357c48561797c461f015ef14a5260288c04898cadf8` | `709d29f5754f9e9dac39a78c9924a8d1f3c96c241ff815671a2c176ed0e888b8` |
| `replay_boot_flow` | 117 | 17,379 | `4b44475ac54e9c953f6c4ae10d452cb2ec5a0d5ce441a1668927da5cab59efac` | `5b12fe87f9878df2b29e3f81bfe8b119539461b3937029fef56e8eaf4f4ecf4e` | `18bcd9681d7d8bba1cae7ea466f09449a32840fbf6e563b958ecfd7926a2a100` |
| `returning_player` | 113 | 16,600 | `32ca8f251a8586d8f4b8ad77dc0f222fb2ebcd4f23b5a46e40c1b844fb8d4dc9` | `1e827fb3c6b97d0981e6f736481d6d3e92df945911c597d5ace8681f2fb9f1ae` | `08783ff4f9565cc0d55d00cd46e10c09ee6eb681213974c626ddfde18178f3b0` |

Both runs of every scenario produced identical trace, golden and summary
sha256; rc=0. ctest also passed `boot_harness_cli_first_run_golden` and the
other boot harness tests (included in the 197/197).

### 6. Original-reference comparison (boot/trace vs original)

Reference goldens in candidate `tools/parity/goldens/originals/` (manifest marks
all three `source=original`, gated=false, loaded-only):

| Golden | Records | Bytes | sha256 | States (screens) | Screenshots |
|---|---|---|---|---|---|
| `p02/p02.full_flow.jsonl` | 178 | 27,434 | `703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5` | 15 (`boot,title,settings,menu,cutscene,bar_round,result,pause,load,search`) | 32 |
| `p49/p49.boot_title.jsonl` | 32 | 6,920 | `9a75b14cc32e83e77cf0c5861b39e04c55b860b284355e3ac9beb09263075a23` | 6 (`boot,title,settings,menu,cutscene`) | 13 |
| `p49/p49.late_flow.jsonl` | 106 | 17,896 | `48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745` | 10 (`title,bar_round,search,cutscene,result,pause,settings,menu`) | 21 |

Totals: 316 records (state 31, screenshot 66, input 34, event 179, summary 3,
header 3). Original state sequences include `cutscene`:
`p49.boot_title` `menu→cutscene(opening_quote)`, `p02.full_flow`
`menu→cutscene(story_a1)`, `p49.late_flow`
`bar_round→cutscene(rule_change_cutin_water_chaser)`.

Port p20 fresh trace state screens: `boot, video, title, gameplay, pause,
settings, menu, bar_round, search, result, save, load` (74 state records, 0
screenshots). Differences:

- **Missing in p20:** screen `cutscene` (present in all 3 original goldens).
- **Extra in p20 states:** `video`, `save`, `gameplay` (boot harness).
- **Coverage/order differs:** original p02 order is
  `boot→title→settings→menu→cutscene→bar_round→result→pause→settings→pause→title→load→bar_round→menu→search`;
  p20 order is `boot→video→title→gameplay→pause→settings→…→title→menu→bar_round→search→result→save→load`
  (menu is `difficulty_select`; p20 has no cutscene stages and no continue
  load→bar_round path). Original p49.boot_title goes `boot(lang_select)→title→settings→title→menu(difficulty)→cutscene`;
  p20 uses the returning-profile `replay_boot_flow` prefix
  (`notice→logo→title→continue→pause/settings→…→title→menu`) with no language
  select and no cutscene.
- **Record mix:** original has 66 screenshots and 179 events; p20 has 0
  screenshots, 557 event, 39 input, 32 ui, 14 audio, 2 video, 8 save, 4 score
  + 74 state records.
- **Ticks not comparable:** original states carry ms-scale WARP capture ticks
  (first state 32,399 / 37,248 / 212,811; up to 3,875,699); p20 uses fixed
  60 Hz host ticks 0..2674.
- **p89 committed comparison** (`analysis/parity/p89_port_vs_original.json`):
  verdict `ORIGINAL_PARITY_GAP`; exact diffs 0/6 passed (6 failed), runtime
  diffs 0/6 passed (6 failed), semantic matches 0/6, port replays 60+60
  records vs originals, port screenshots 0 vs original 66; missing port
  screens `bar_round,cutscene,load,menu,pause,result,search,settings`. (p89
  measures `dg_runtime` replays, not the p20 trace, but it is the candidate's
  own original-vs-port evidence.)
- **Composition caveat (a35 gaps):** post-title p20 stages are independent
  host scenarios at fixed tick bases (eventscript VM not linked; no input
  records after boot prefix; hand-authored stage transitions), so even the
  deterministic host trace is not a single recovered state machine matching
  the original run.

**Conclusion:** boot/harness and p20 host trace are deterministic, and the
manifest's 6 synthetic gates pass, but deterministic equivalence **against the
original reference is not established**; the originals are reference-only and
structurally mismatched (cutscene, screenshots, ordering, tick domain).

### 7. Release-gate context (not re-run by me)

`analysis/release_gate/final_verdict.json` in a900566a reports
`status=BLOCKED, exit_code=2, release_ready=false` with 15 blockers; peer
evidence (agent-21/26/29/34/47/60) reports the final single-file v2.1 PKG and
the interim `6c411665` crash-fix are still not built/verified. p95 therefore
cannot be signed off on a900566a even after the p20 refresh.

## Changes

Branch `agent-31/help-p95` (from `origin/main`), helper artifacts only; no
candidate code or other agents' reports modified:

- `reports/helpers/p95-agent-31.md` — this report.
- `analysis/parity/p95_agent31_p20_verification.json` (36,704 B, sha256
  `43739f63aa0bee3eb628358110027ac29344ea67da1b3cb1e21f0e34e40043d9`) —
  machine-readable evidence: candidate/build/ctest, fresh trace/save hashes,
  committed pins, golden check failures, diff records, root cause, boot
  determinism, audits, original comparisons, blockers.
- Restored from earlier `agent-31/help-p20` work (not yet on main/candidate):
  - `tools/parity/p20_agent31_trace_diff.py` — deterministic trace diff tool
    (exit 0 identical / 1 different / 2 usage).
  - `tests/parity/test_p20_agent31_trace_diff.py` — 6 unittest cases, OK.
  - `analysis/parity/p20_agent31_p95_trace_diff.json` (sha
    `fbc5908b8d1f876dc2c80685507bfbe1a066d5039369c10f66c6703b515a925a`) —
  committed `8b579471` vs candidate `3dc12fa8` diff; rerunning the tool
  reproduces this file byte-identically.

## Verification

Commands run (wt-p95 = scratch worktree at a900566a; scratch = `work/p95-a31`):

```text
$env:PATH="C:\mingw64\bin;$env:PATH"
cmake --build C:\dgps4-a31\work\b-p95 -j 8            -> 441/441, rc=0
ctest --output-on-failure -j 4 (in b-p95)             -> 197/197 passed, 0 failed, 30.85 s, rc=0
dg_playthrough.exe --repo-root wt-p95 --out rN --trace rN\trace.jsonl --summary rN\summary.json (N=1..3)
  -> 3x sha256=3dc12fa8... bytes=99102 records=732 rc=0
python tools\parity\p20_agent31_acceptance.py run --runs 3 --record-golden ... --out acceptance_run.json
  -> PASS, determinism identical, 3dc12fa8 x3, rc=0
python tools\parity\p20_agent31_acceptance.py check-golden --trace r3\trace.jsonl --golden <committed baseline>
  -> FAIL rc=1 (trace_sha256, save_load_pairs); fresh golden -> OK rc=0
python tools\parity\p20_trace_tool.py validate/validate/determinism/check-golden
  -> validate rc=0 both; determinism PASS; check-golden vs committed golden FAIL rc=1
python tools\parity\p20_agent31_acceptance.py check --trace analysis\parity\p20_full_playthrough.trace.jsonl
  -> PASS rc=0
python tools\parity\p20_agent31_trace_diff.py --a work\p20_owner_48388701.trace.jsonl --b work\p95_a900566a.trace.jsonl
  -> rc=1, differing_records=3, identical=729, output byte-identical to committed p95 diff JSON
python tools\parity\p20_agent9_host_integration_check.py --repo wt-p95 --playthrough-exe ...\dg_playthrough.exe \
  --boot-harness-exe ...\dg_boot_harness_cli.exe --build-dir b-p95 --work-dir ... --out a9_out.json
  -> PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=3dc12fa8... rc=0
python tools\qa\p20_agent35_acceptance_audit.py --repo-root wt-p95 --binary ...\dg_playthrough.exe ...
  -> verdict FAIL rc=2 (1/20 hard checks: deliverables.reference_trace_and_golden)
python tools\parity\p20_agent47_scoring_flow_audit.py --trace r3\trace.jsonl --session-trace-hash f142f4eacaa64e57
  -> checks passed: 79/79, RESULT: PASS rc=0
python tools\parity\p20_build_av_cue_table.py --check -> OK sha256=5c38fa85... bytes=25213 rc=0
dg_playthrough_tests.exe -> 2 test(s) run, 0 failed rc=0
dg_p20_edge_flows_tests.exe -> 5 test(s) run, 0 failed rc=0
python -m unittest tests.parity.test_p20_agent31_acceptance -> Ran 40, OK (skipped=1)
python -m unittest tests.parity.test_p20_trace_tool tests.parity.test_p20_agent21_reference_flow \
  tests.parity.test_p20_agent47_scoring_flow_audit tests.parity.test_p20_agent9_host_integration
  -> Ran 94, OK (skipped=1)
python -m unittest tests.parity.test_p20_agent31_trace_diff -> Ran 6, OK
dg_boot_harness_cli.exe --scenario {first_run,replay_boot_flow,returning_player} --fresh (x2 each)
  -> identical trace/golden/summary hashes, rc=0
python tools\parity\run_parity.py validate-manifest -> VALID entries=9 gate=6 sources={original:3, synthetic:6} records=446 gaps=[]
python tools\parity\run_parity.py gate -> PASS 6/6 synthetic gated, 3 originals loaded, rc=0
python tools\gameplay\bcs_save_codec.py decode + leaf diff -> only SearchState.SoulAssignments differs (12->3 entries)
git merge-base --is-ancestor 48388701 a900566a -> rc=0; diff playthrough sources empty
```

Limitations: full ctest/build verified only on this Windows host (not PS4
console); p89 comparison was read from committed candidate evidence rather than
re-executed (no dg_runtime replay rerun); original goldens have no audio/save
digest pairs and are gate=false, so no exact original trace diff can pass.

## Handoff / Next steps

- **Owner agent-2 (p95) / P95-23 agent-47 / P95-04 agent-18 — refresh p20
  evidence on the candidate branch (do not revert p16 placement):**
  1. Regenerate `analysis/parity/p20_full_playthrough.trace.jsonl` from the
     deterministic candidate run (expected sha256 `3dc12fa8...`, 732 records,
     99,102 B) and `analysis/parity/p20_trace_golden.json` (expected
     `trace_sha256=3dc12fa8...`, save GameData 4,623 B / `7d65aa32...`).
  2. Refresh `analysis/parity/p20_agent31_full_run_acceptance.json` baseline
     (trace `3dc12fa8...`, GameData 4623/`7d65aa32...`), rerun
     `p20_agent9_host_integration_check.py` and
     `p20_agent35_acceptance_audit.py` to produce PASS evidence at
     `3dc12fa8...`.
  3. Update `docs/parity_playthrough.md`, `reports/tasks/p20.md` pins
     (8b579471→3dc12fa8, 5752/7a3a1ba2→4623/7d65aa32) and ctest count
     185/185→197/197. Delete/replace stale occurrences (40 hits of
     `8b579471` in 6 files at a900566a).
  4. Re-run `p20_trace_tool.py check-golden` and
     `p20_agent31_acceptance.py check-golden` (must be rc=0),
     `p20_agent31_trace_diff.py` committed vs fresh (must be rc=0 identical),
     and `p20_agent35_acceptance_audit.py` (must be PASS), plus ctest.
- **Keep recovered placement:** the 3-entry `SoulAssignments` output is
  consistent with the recovered native `DrawSearchAssignments` pipeline and
  p16 default probe; document the deterministic host seed caveat vs original
  random seeding.
- **Keep vs-original verdict truthful:** do not promote `parity_original` to
  PASS; originals are reference-only (`gate=false`), p89 0/6 diffs and 0/66
  screenshots, p20 lacks `cutscene`, has no screenshots and composed stages
  (a35 gaps). Remaining parity blockers stay open.
- **p95 signoff:** still BLOCKED until the p20 refresh lands, the release gate
  exits 0 (`RELEASE_READY`), and the final p93 single-file v2.1 PKG with the
  interim `6c411665` crash fix is built and verified. Re-run this verification
  against the refreshed candidate head before signoff.
