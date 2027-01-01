# par06 helper (agent-12) — P06-A p20 trace/golden reproduction on p95+p93 candidate

## Summary

Row covered: **P06-A** (p20 732-record trace/golden `8b579471` or current pin
reproduced on candidate, compared to expected/original reference; debug
differing lines incl. 724/728/732).

- Candidate pin: `origin/agent-2/p95` `2c594d427ecd8ce812937b0572227aa940326d69`
  + `origin/agent-51/p93` `d8d0a25f634d0058f6997891dc3a73ffde1f6945`, merged in
  scratch worktree `work/p95_merge_2c59_d8d0_wt` at merge commit
  `2cf1f27599c7115260851086d80089120f0a6470`. The merge changes 39 files, all
  p93 packaging/release-gate evidence/tools plus `.gitattributes`; it touches no
  p20/playthrough/search/save/parity source, test, tool, doc or analysis file.
- Fresh runs of the Release MinGW build (`work/p95_agent12_build_2c59/bin/dg_playthrough.exe`,
  built from `2c594d42`, sha256 `f31aea715df2edee14029d0116e491d5fae23d86792b3ce894c54b46f5ef487d`)
  against the merged worktree are deterministic and valid:
  `ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`
  (99,258 B). Two fresh output directories produce byte-identical trace, summary
  and save files.
- **Verdict: MISMATCH (stale p20 golden/reference trace/docs/evidence on the
  candidate).** `p20_trace_tool.py check-golden` exits 1 with 6 mismatches: the
  committed golden/trace pin 732 records / 99,102 B / `8b579471...` /
  GameData 5,752 B `7a3a1ba2...`, while current candidate code emits 733
  records / 99,258 B / `47417b66...` / GameData 4,623 B `7d65aa32...`. ctest
  passes (`dg_playthrough_cli` regex was updated to 733 in p87 merge
  `534cdf28`), which masks the stale golden.
- **Original-reference verdict: BLOCKED / `ORIGINAL_PARITY_GAP`.** The committed
  original goldens (p02/p49, 178/32/106 records) are reference-only
  (`gate=false`), contain no save records/digests and no per-tick EventScript
  trace; p89 recorded 0/6 exact/ runtime/ semantic matches. The fresh trace
  itself states "Reference port trace, not an original capture ... original
  shipping exe ... not re-executed by this host run". Original screen coverage
  differs (original captures include `cutscene` states; port trace does not;
  port adds `gameplay`/`video`/`save` stages and orders result→save→load vs
  original result→pause→settings→pause→title→load).
- Root cause proven by rebuilding commit `48388701` (the last commit that wrote
  the p20 trace/golden/docs/evidence) in a fresh worktree/build: that binary
  reproduces the committed golden byte-for-byte (trace `8b579471...`, 99,102 B,
  732 records; GameData 5,752 B `7a3a1ba2...`). The golden belongs to tree
  `48388701`; later recovered changes merged into p95 changed the output:
  - p87 merge `534cdf28` (`origin/agent-50/p87`): recovered FamAlcoholMax 6
    (was 14) and a new `level_runtime` trace event; r15 session scenario is now
    560 entries / hash `be9a6e1aeb039f74` (was 559 / `f142f4eacaa64e57`).
  - p16 search integration merged via `ed674676`/`3230ea62`: `SearchRuntime`
    now uses recovered `place_catalog_souls` placement; saved
    `SearchState.SoulAssignments` shrank from 12 entries to 3.

## Findings

### Exact trace delta (committed 732 = old-tree run vs fresh 733)

- 138 overlapped lines are byte-identical. Line 1 `evidence` differs (r15 hash
  `f142f4eacaa64e57` → `be9a6e1aeb039f74`); note fresh line 1 still hardcodes
  the text "559-entry reference trace hash" although summary `session_entries`
  is 560. Helper commit `94027af5` makes that count dynamic, but
  `git merge-base --is-ancestor 94027af5 2c594d42` returns 1 (not in pin).
- Lines 2–139 are identical. Fresh line 140 inserts one event (p87):
  `{"data":{"seq":10,"state":"Start"},"detail":"level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false","name":"level_runtime","tick":2571,"type":"event"}`.
  All later lines shift +1 and session event `seq` values increment by 1.
- After shift + `seq` normalization, 9 semantic mismatches remain:
  - 6 `drink` details changed FamAlcoholMax 14→6 at fresh lines 211/297/382/476/576/670
    (ticks 2575/2580/2585/2590/2596/2601; e.g. `intoxication=1/6` vs `1/14`,
    `outcome=Busted intoxication=118/6` vs `118/14`).
  - Fresh line 725 (committed 724): save GameData sha `7a3a1ba2...`/5752 →
    `7d65aa32...`/4623; fresh line 729 (committed 728): load GameData same delta.
  - Fresh line 733 (committed 732): summary counters differ — records 732→733,
    body_records 730→731, event 557→558, session_entries 559→560,
    session_trace_hash `f142f4eacaa64e57`→`be9a6e1aeb039f74`,
    save_profile_bytes 5752→4623, save_profile_sha256
    `7a3a1ba2...`→`7d65aa32...` (cue counts audio 14/input 39/save 8/ui 32/video 2
    unchanged).
- Committed lines 724/725/726/727/728/729/730/731/732 decode as: save GameData
  (changed→fresh 725), save SystemData (unchanged, 1,869 B `d007c2b8...`,
  fresh 726), save settings (unchanged, 464 B `e57b3c0a...`, fresh 727), state
  save→load (fresh 728), load GameData (changed→fresh 729), load SystemData
  (fresh 730), load settings (fresh 731), `save_load_verified` event (identical;
  fresh 732: `profile_equal/system_equal/settings_equal=true`, game_level=1,
  player_level=1, coins=50, unlocked_drinks=2, acquired_souls=1,
  culture_name=en-US, save_data_version=3), summary (changed→fresh 733).
  The older pre-p86 trace `p20_agent9_trace_pre_p86.jsonl` (730 lines) used
  clean-room DGRS `profile`/`settings` lines 724/725/727/728; that was already
  superseded by the p73 GVAS/INI stage and is not the current drift.

### GameData.sav 5752 → 4623 byte delta

- Old-tree file (5,752 B `7a3a1ba2...`) and fresh file (4,623 B `7d65aa32...`)
  parsed with the recovered codec `tools/gameplay/bcs_save_codec.py`: GVAS
  header (UE 5.8.4, 83 custom versions), class byte, trailer and
  `unknown_fields=[]` are identical; all 46 top-level `BCS_SaveGame` values
  match the recovered schema, and SearchState has all 12 recovered fields.
- The only differing leaf is `SearchState.SoulAssignments`: old 12 entries →
  fresh 3 entries. The 9 removed array elements account for the -1,129 B. Old
  entries were pre-p16 placed souls (WallMirror GOLD01/SILVER01, ToiletMirror
  ICE01-03, Gramophone PRIDE03, GramophoneBox ORDER01, PaintingRight LUST03,
  PaintingLeft GLUTTONY02, Armor ENVY01, CounterShelf GREED04, FamWallet
  ENVY03); fresh entries are recovered placement result: PaintingRight
  SOULS_UNIQUE_GREED01, PaintingLeft SOULS_UNIQUE_PRIDE01, Armor
  SOULS_UNIQUE_CHARITY01.
- Fresh save/load stage is internally consistent: files written by recovered
  p73 serializers, re-read from disk, `save_load_verified` equality true, and
  agent-9/agent-35 checks match on-disk digests to trace records. The fresh
  GameData default-like values (GameLevel=1, ChallengeMaxStartedInternalLevel=1,
  PlayerLevel=1) agree with the p73 `probe33` original default capture evidence;
  however whether the 3-soul placement equals a live original save payload is
  unproven (no original save bytes/live capture in the committed corpus).

### Validator results on fresh trace

| Check | RC | Result |
| --- | ---: | --- |
| `p20_trace_tool.py validate` | 0 | PASS sha256=47417b66... bytes=99258 records=733 |
| `p20_trace_tool.py determinism` (run1,run2) | 0 | PASS identical=true |
| `p20_trace_tool.py check-golden` (committed golden) | 1 | FAIL 6 mismatches (sha/bytes/records/record_counts/cues/save_load) |
| `run_parity.py validate` | 0 | VALID records=733 source=port |
| `p20_agent31_acceptance.py check` | 0 | PASS 9/9 |
| `p20_build_av_cue_table.py --check` | 0 | OK sha256=5c38fa85... bytes=25213 |
| `p20_agent9_host_integration_check.py` (with `--build-dir`) | 0 | PASS checks=10 failed=[] skipped=[] gaps=[] |
| `p20_agent47_scoring_flow_audit.py` default | 1 | 77/79: expects entries=559 and hash 9b591e95711a7b4e |
| `p20_agent47 ... --session-trace-hash be9a6e1aeb039f74` | 1 | 78/79: still fails `session.entries: expected 559, got 560` |
| `p20_agent35_acceptance_audit.py --trace fresh` | 2 | verdict=FAIL: 18/19 hard checks pass, only `deliverables.reference_trace_and_golden` fails (committed 8b579471 vs fresh 47417b66); 8 documented gaps |
| targeted ctest (playthrough, p20 edge, save, replay, runtime parity) | 0 | 11/11 Passed (incl. `dg_playthrough_cli` on 733 regex) |
| `python -m unittest discover -s tests/parity -p "test_p20*.py"` | 0 | Ran 134 tests, OK (skipped=2) |

Regenerating a golden from the fresh trace with the current tool yields
`proposed_p20_trace_golden.json` (2,595 B, sha256
`75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`), and
`check-golden` against it passes rc 0. This is the exact regeneration fix; it
was not applied to the candidate by this helper.

Stale committed pins located: `analysis/parity/p20_full_playthrough.trace.jsonl`,
`analysis/parity/p20_trace_golden.json`, `docs/parity_playthrough.md`
(lines 25, 32, 53, 141–166, 207–226, 266–287: 732/559/`f142f4ea`/`8b579471`/5752,
185 tests, 150 tests), `reports/tasks/p20.md`, `analysis/parity/p20_agent9_host_integration.json`
(25 matching lines), `p20_agent31_full_run_acceptance.json` (20),
`p20_agent35_acceptance_audit.json` (33), `tools/parity/p20_agent47_scoring_flow_audit.py`
(`P86_SESSION_ENTRIES=559`, default hash `9b591e95711a7b4e`),
`tools/parity/p20_agent21_reference_flow/run_reference_flow.py` and
`tests/parity/test_p20_agent21_reference_flow.py` (559/`f142f4eacaa64e57`),
and the hardcoded "559-entry" header literal in `src/playthrough/playthrough.cpp`.

### Comparison to original reference

- Re-ran `python bin/ps4-fetch.py ensure`: cache reported `CORE READY:
  C:\dgps4-cache\original` (108 files, 1,195,382,739 B). Shipping exe
  `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` is 151,393,064 B sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Original goldens `tools/parity/goldens/originals/{p02,p49}/*.jsonl`: 178 / 32
  / 106 records, source=original, reference-only `gate=false`; p02/p49 have no
  save records or save-file digests and no audio records. p02 state sequence is
  boot→title→settings→menu→cutscene→bar_round→result→pause→settings→pause→title→load→bar_round→menu→search;
  p49 boot_title has boot→title→settings→title→menu→cutscene and late_flow has
  title→bar_round→search→bar_round→cutscene→bar_round→result→pause→settings→menu.
  Cutscene states (`story_a1`, `opening_quote`, `rule_change_cutin`,
  `round_end_dialogue`) are absent from the port trace; this is consistent with
  p20's documented host-composition limitations, not a new regression.
- Therefore the 732-vs-733 and GameData byte questions cannot be settled
  against original runtime evidence in this corpus; original save/load and
  per-tick trace parity remains BLOCKED (`ORIGINAL_PARITY_GAP`). Do not claim
  original parity from the port reference trace.

## Changes

- Added `reports/helpers/par06-agent-12.md` (this report).
- Added derived evidence under `reports/evidence/par06/agent12/`:
  `p06a_evidence.json` (pins, hashes, commands/results, save delta, stale pins),
  `check_golden_fresh.json`, `proposed_p20_trace_golden.json`,
  `trace_diff_old_vs_fresh.json`.
- Did not modify candidate source, golden, docs, tests or tools; findings and
  fix recipe are handed to the p95/p20 owners and par06 owner.

## Verification

Environment: MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, Python 3.12.10.

Key commands (run from `C:\dgps4-a12` unless noted; candidate worktree
`C:\dgps4-a12\work\p95_merge_2c59_d8d0_wt`, old worktree
`C:\dgps4-a12\work\par06_48388701_wt`):

```powershell
# fresh candidate runs (x2, separate dirs)
work\p95_agent12_build_2c59\bin\dg_playthrough.exe --repo-root work\p95_merge_2c59_d8d0_wt `
  --out work\par06_run1 --trace work\par06_run1\trace.jsonl --summary work\par06_run1\summary.json
# -> ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66...
# run2 identical; files: trace 99258 B 47417b66..., summary 2189 B 02991068...,
# GameData.sav 4623 B 7d65aa32..., SystemData.sav 1869 B d007c2b8..., GameUserSettings.ini 464 B e57b3c0a...

python work\p95_merge_2c59_d8d0_wt\tools\parity\p20_trace_tool.py validate --trace work\par06_run1\trace.jsonl
python work\p95_merge_2c59_d8d0_wt\tools\parity\p20_trace_tool.py determinism `
  --trace work\par06_run1\trace.jsonl --trace work\par06_run2\trace.jsonl
python work\p95_merge_2c59_d8d0_wt\tools\parity\p20_trace_tool.py check-golden `
  --trace work\par06_run1\trace.jsonl --golden work\p95_merge_2c59_d8d0_wt\analysis\parity\p20_trace_golden.json
# -> rc=1, errors: trace_sha256 8b579471 vs 47417b66; trace_bytes 99102 vs 99258;
#    records 732 vs 733; record_counts event 557 vs 558; cues; save_load digest/matches
python work\p95_merge_2c59_d8d0_wt\tools\parity\run_parity.py validate --trace work\par06_run1\trace.jsonl
python work\p95_merge_2c59_d8d0_wt\tools\parity\p20_agent31_acceptance.py check --trace work\par06_run1\trace.jsonl
python work\p95_merge_2c59_d8d0_wt\tools\parity\p20_build_av_cue_table.py --repo work\p95_merge_2c59_d8d0_wt --check
python work\p95_merge_2c59_d8d0_wt\tools\parity\p20_agent9_host_integration_check.py `
  --repo work\p95_merge_2c59_d8d0_wt `
  --playthrough-exe work\p95_agent12_build_2c59\bin\dg_playthrough.exe `
  --boot-harness-exe work\p95_agent12_build_2c59\bin\dg_boot_harness_cli.exe `
  --work-dir work\par06_agent9_work2 --build-dir work\p95_agent12_build_2c59 `
  --out work\par06_evidence\agent9_fresh_linkage.json
python work\p95_merge_2c59_d8d0_wt\tools\parity\p20_agent47_scoring_flow_audit.py `
  --trace work\par06_run1\trace.jsonl --session-trace-hash be9a6e1aeb039f74
python work\p95_merge_2c59_d8d0_wt\tools\qa\p20_agent35_acceptance_audit.py `
  --repo-root work\p95_merge_2c59_d8d0_wt --trace work\par06_run1\trace.jsonl --out work\par06_evidence\agent35_fresh.json
python work\p95_merge_2c59_d8d0_wt\tools\parity\p20_trace_tool.py golden `
  --trace work\par06_run1\trace.jsonl --label p20.full_playthrough `
  --out-golden work\par06_evidence\proposed_p20_trace_golden.json
# -> proposed golden sha256 75341afa...; check-golden against it PASS rc=0

# old-tree reproduction: rebuild 48388701 and run
git -C work\p95_merge_2c59_d8d0_wt worktree add work\par06_48388701_wt 48388701 --detach
cmake -S work\par06_48388701_wt -B work\par06_build_48388701 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe
cmake --build work\par06_build_48388701 --target dg_playthrough -j 4
work\par06_build_48388701\bin\dg_playthrough.exe --repo-root work\par06_48388701_wt `
  --out work\par06_run_48388701 --trace work\par06_run_48388701\trace.jsonl --summary work\par06_run_48388701\summary.json
# -> ok=1 records=732 body_records=730 ... sha256=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8
#    GameData.sav 5752 B 7a3a1ba2... (committed golden reproduced byte-for-byte)

# tests
ctest --test-dir work\p95_agent12_build_2c59 -R "^(dg_save_tests|...|dg_playthrough_tests|dg_playthrough_cli|dg_p20_edge_flows_tests)$"
# -> 11/11 passed (5.97 s)
python -m unittest discover -s work\p95_merge_2c59_d8d0_wt\tests\parity -p "test_p20*.py"
# -> Ran 134 tests, OK (skipped=2)
```

## Handoff / Next steps

1. **Owner decision + regeneration (recommended canonical = current code):**
   since p87 and p16 recovered logic are required and tests already pin
   560/`be9a6e1aeb039f74`/733, regenerate the p20 reference artifacts on the
   p95 candidate from a fresh run:
   `analysis/parity/p20_full_playthrough.trace.jsonl` ← fresh trace
   (99,258 B `47417b66...`), `analysis/parity/p20_trace_golden.json` ←
   `p20_trace_tool.py golden` (expected 2,595 B `75341afa...`).
2. Refresh `docs/parity_playthrough.md` (all 732/730/559/`f142f4ea`/`8b579471`/
   5752/`7a3a1ba2` tables and 185/150-test counts; r15 section hash/entries and
   event counts 558), `reports/tasks/p20.md`, and committed evidence
   `analysis/parity/p20_agent9_host_integration.json`,
   `p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`.
3. Update stale code pins: `p20_agent47_scoring_flow_audit.py`
   (`P86_SESSION_ENTRIES` 559→560 and candidate hash handling; currently fails
   1/79 even with `--session-trace-hash be9a6e1aeb039f74`),
   `p20_agent21_reference_flow/run_reference_flow.py` + its unit test
   (559/`f142f4ea`), and `src/playthrough/playthrough.cpp` header evidence to
   emit `round.trace.size()` instead of hardcoded "559-entry" (the hunk exists
   in helper commit `94027af5`, not an ancestor of `2c594d42`).
4. After regeneration rerun `check-golden`, agent-35 audit, agent-47 audit and
   the `test_p20*.py` suite so evidence and code agree; otherwise if the old
   `8b579471` golden must stay canonical, p87/p16 recovered changes would have
   to be reverted — not recommended and requires owner/integrator decision.
5. Keep original-vs-port save/load and per-tick event parity marked
   `BLOCKED`/`ORIGINAL_PARITY_GAP` until a live original capture with save-file
   bytes/digests and tick-level trace exists; do not gate the port reference
   trace against reference-only p02/p49 goldens.
