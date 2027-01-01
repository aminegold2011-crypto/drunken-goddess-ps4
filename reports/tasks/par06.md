# par06 — Original-vs-port parity: playthrough, trace, replay & deterministic state (p20/p90)

## Summary

Track par06 owner **agent-11** (branch `agent-11/par06`, base `origin/main` @
`b2ebf335`). This is an audit/parity track: it runs, reproduces and compares the
port's playthrough/trace/replay/determinism/save-load behavior against the
committed expected reference and the **original game**, flags mismatches, and
hands fix tickets to the owners. No production source or assets were changed by
this branch.

**Candidate pin:** `origin/agent-2/p95` @
`a520f1f10b4615923f5560f90e2937974afea171` (tree
`a520f1f1^{tree}`), which already contains `origin/agent-51/p93` @
`d8d0a25f634d0058f6997891dc3a73ffde1f6945` through merge `ee2d4d54`.
`a520f1f1` = `ee2d4d54` + two reconciled docs (`docs/ps4/release_signoff.md`,
`docs/ps4/runtime_constraints.md`); `a520f1f1` vs `ee2d4d54` diff is exactly
those 2 files (32 insertions / 23 deletions). `origin/main` at finalization was
`b2ebf335` (board fix01-fix11 queue). The p95 tip moved from `2c594d42` (used in
earlier helper claims) to `a520f1f1`; p20 source/tools/goldens are unchanged for
that move.

**Original reference:** restored `C:\dgps4-cache\original` (107 files) with
`python bin\ps4-fetch.py ensure`. Original shipping exe
`PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
= 151,393,064 B sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`. Original
goldens in `tools/parity/goldens/originals/` (`p02.full_flow` 178 rec, sha
`703e8191…`; `p49.boot_title` 32 rec, sha `9a75b14c…`; `p49.late_flow` 106 rec,
sha `48f97e1d…`; manifest sha256
`accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`) are
**reference-only, `source=original`, `gate=false`, tick_rate=1000 ms** — they
contain no per-tick EventScript trace, no save digests, and cannot serve as an
equality oracle. That fundamental gap is recorded per row as
`BLOCKED / ORIGINAL_PARITY_GAP`.

**Fresh candidate outputs (a520f1f1 source, binaries built from the
content-identical tree, see Candidate pin below):**

- `dg_playthrough.exe` ×2: `ok=1 records=733 body_records=731 final_tick=2674
  final_screen=load sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`
  (99,258 B trace; both runs byte-identical).
- Save outputs: `GameData.sav` 4,623 B
  `7d65aa3294a208b114342350c57565373368253fcd4c74525b248445e5d851`; `SystemData.sav`
  1,869 B `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071`;
  `GameUserSettings.ini` 464 B
  `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`.
- Committed p20 golden/trace pins are **stale**: trace 732 rec / 99,102 B /
  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`,
  GameData 5,752 B / `7a3a1ba2…`.

### Row verdicts

| Row | Check | Helper | Verdict |
|---|---|---|---|
| P06-A | p20 732-rec trace/golden on candidate vs expected/original | agent-12 (`par06-agent-12.md`), agent-1 cross-check, owner rerun | **MISMATCH** (stale committed p20 golden/trace/docs/tool pins; fresh 733-rec deterministic trace valid) + **BLOCKED / ORIGINAL_PARITY_GAP** for original reference; **fix08 OPEN** |
| P06-B | Host build/ctest/acceptance + state sequence vs original | agent-1 (`par06-agent-1.md`), owner rerun | Host functional acceptance **PASS** (agent31/agent9-MinGW/run_parity/ctest 198/198); committed reference/docs **MISMATCH** (agent35 19/20, agent47 stale 559 pins); original state-sequence **MISMATCH / BLOCKED_ORIGINAL_PARITY_GAP** (0/6 equal) |
| P06-C | p90 replay/gameplay deterministic outputs vs original | agent-50 claimed C (no branch pushed by finalization); owner evidence | Port determinism **PASS** (dg_replay `hash_match=yes`, r15 fresh == committed byte-identical, dossier 1104/0/3); p90 strict **PASS** (292 files, 0 findings); original-golden parity **MISMATCH / ORIGINAL_PARITY_GAP** (p89 0/6 exact, 0/6 runtime, 0/6 semantic, 0 vs 66 screenshots); placeholder baseline gate **FAIL** stale baseline (advisory) |
| P06-D | Determinism/save-load trace + fresh clone vs original | agent-39 claimed D (no branch pushed by finalization); owner evidence | Determinism/fresh-clone/save-load roundtrip **PASS** (fresh clone build + 2 runs byte-identical to worktree); `SystemData.sav` byte-identical to original-loader fixture with documented original-capture match; progressed original `GameData.sav` / INI byte comparison **BLOCKED** (no original progressed capture); committed `GameData.sav` pin stale (P06-A) |
| P06-E | Final-artifact playthrough evidence / stale golden & claims | none claimed; owner evidence | Host boot-slice evidence: canonical PKG `c1d9a22a…` reaches title (ticks 2482, trace `f476557f2ade1144`, assets 12/12) while interim `6c411665…` fails `AssetMissing: missing asset: Boot.umap` at tick 1 (trace `8aa089cfd8f274bd`, assets 0/12) — **canonical fix verified host-side**; committed `final_verdict.json` and p95 gate-results claim **MISMATCH** (stale p85 `df88f5dd`, sha `8f615b4d…`); **BLOCKED** for real PS4 console playthrough (no console hardware, 12/12 hardware gates PENDING, canonical ELF OPENH264=OFF) |

## Findings

### Candidate pin and toolchain provenance

- `origin/agent-2/p95` = `a520f1f10b4615923f5560f90e2937974afea171`
  (p95 owner reconcile commit, 2027-01-01 02:09:36 +0000); parent
  `ee2d4d54afdb96959d425f183f88fda7ea47d96a` (merge of p95 `2c594d42` + p93
  `d8d0a25f`); `2c594d42` parent `4bf6eace`.
- Clean worktree `C:\dgps4-a11\work\par06\cand520` is checked out at
  `a520f1f1`. Owner build binaries are in `C:\dgps4-a11\work\par06\build\bin`
  (`dg_playthrough.exe` 7c30159113c4da2fbbce03952b6f38f0381ccce813d4aae07e74de0b38d701ae,
  `dg_replay.exe`, `dg_runtime.exe` 26b705cba71a17ff29c2e35c684b5e87ff795a28934347d184fbeb568dccf53b,
  `dg_boot_slice_cli.exe` 1816709f9651889f333fd36eac45dd7476526d04eb7c7393ee3b0452d8b5ddca,
  `dg_gameplay_session_trace.exe`), built from the earlier local merge `6dc32242`
  (= p95 `2c594d42` + p93 `d8d0a25f`). Git tree `ee2d4d54` equals that merge
  tree; `a520f1f1` differs from `ee2d4d54` only in `docs/ps4/release_signoff.md`
  and `docs/ps4/runtime_constraints.md`. Therefore all build artifacts are
  source-identical to the pinned candidate. Helper agent-1 independently built
  `a520f1f1` from scratch (clang 20.1.8, CMake 3.31.6, Ninja 1.13.2, Release,
  658/658 targets, rc=0, `dg_playthrough.exe` sha `b8435e30…`) and got identical
  outputs and ctest 198/198.
- Owner build: clang 20.1.8 (`x86_64-pc-windows-msvc`), CMake 3.31.6, Ninja
  1.13.2, Python 3.12.10, Release; `ctest` 198/198 (`100% tests passed, 0 tests
  failed out of 198`, 39.17 s; agent-1 fresh rebuild 198/198, 41.60 s).

### P06-A — p20 732-rec trace/golden reproduction vs expected/original

- **Helper:** agent-12, `reports/helpers/par06-agent-12.md` (+ evidence
  `reports/evidence/par06/agent12/`, branch `agent-12/help-par06` @ `e64b09ff`);
  cross-checked by agent-1 and owner.
- **Commands (owner, fresh):**

  ```powershell
  build\bin\dg_playthrough.exe --repo-root cand520 --out v_run1 --trace v_run1\trace.jsonl --summary v_run1\summary.json
  build\bin\dg_playthrough.exe --repo-root cand520 --out v_run2 --trace v_run2\trace.jsonl --summary v_run2\summary.json
  python cand520\tools\parity\p20_trace_tool.py validate --trace v_run1\trace.jsonl
  python cand520\tools\parity\p20_trace_tool.py determinism --trace v_run1\trace.jsonl --trace v_run2\trace.jsonl
  python cand520\tools\parity\p20_trace_tool.py check-golden --trace v_run1\trace.jsonl --golden cand520\analysis\parity\p20_trace_golden.json
  ```

- **Results:**
  - `validate`: `PASS trace=trace.jsonl sha256=47417b66… bytes=99258 records=733
    source=port scenario=p20.full_playthrough covered=boot,title,menu,bar_round,search,result,pause,settings,save,load` rc=0.
  - `determinism`: `PASS determinism runs=2 identical=true sha256=47417b66…
    bytes=99258 records=733` rc=0.
  - `check-golden`: **FAIL rc=1**, 6 error classes: `trace_sha256`
    (golden `8b579471…` vs actual `47417b66…`), `trace_bytes` (99,102 vs
    99,258), `records` (732 vs 733), `record_counts` (golden `event: 557` vs
    actual `event: 558`), `cues` (same event delta), `save_load`
    (digest/matches differ).
- **Fresh vs committed pin comparison:**

  | Item | Committed @ a520f1f1 | Fresh on candidate |
  |---|---|---|
  | trace records / body | 732 / 730 | **733 / 731** |
  | trace bytes / sha256 | 99,102 / `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8` | **99,258 / `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`** |
  | `analysis/parity/p20_trace_golden.json` | 2,595 B sha256 `48d7869389cc875c0ee6634ab586535c903063040b4636927e3c3acf165bee76` (`records: 732`, `trace_sha256: 8b579471…`) | proposed regenerated golden 2,595 B sha256 `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574` passes `check-golden` (agent-12 + agent-1) |
  | session (`bar_round` r15) | 559 entries / `f142f4eacaa64e57` / GameData 5,752 B `7a3a1ba2…` | **560 entries / `be9a6e1aeb039f74` / GameData 4,623 B `7d65aa32…`** |
  | SystemData / settings | 1,869 B `d007c2b8…` / 464 B `e57b3c0a…` | unchanged (identical hashes) |
  | trace header `evidence` | `… (559-entry reference trace hash f142f4eacaa64e57) …` | header still says `559-entry` (hard-coded `src/playthrough/playthrough.cpp:1449`) but hash interpolated is `be9a6e1aeb039f74` |

- **Differing lines 724/728/732 (committed) → 725/729/733 (fresh):** the
  pre-p87 tail had `723 state save_profile`, `724 save GameData 5752/7a3a1ba2`,
  `725 save SystemData`, `726 save settings`, `727 state load_profile`,
  `728 load GameData 5752/7a3a1ba2`, `729 load SystemData`, `730 load settings`,
  `731 event save_load_verified`, `732 summary`; the fresh tail is shifted +1
  by the new `level_runtime` event and differs in GameData digest/size:
  `724 state save_profile`, `725 save GameData 4623/7d65aa32`, `726 save
  SystemData 1869/d007c2b8`, `727 save settings 464/e57b3c0a`, `728 state
  load_profile`, `729 load GameData 4623/7d65aa32`, `730 load SystemData`,
  `731 load settings`, `732 event save_load_verified` (`profile_equal=true`,
  `system_equal=true`, `settings_equal=true`, tick 2674), `733 summary`.
  SystemData/settings save+load lines are unchanged in hash/size; only line
  numbers shifted. `save_load_verified` remains true; this is not a save/load
  regression.
- **First substantive trace delta:** old line 140 = `event activate_effect
  GA_MainGame_UpdateDrunkEffect` seq 10 tick 2571; new line 140 = `event
  level_runtime detail="level=1 round=1 fam_alcohol_max=6 round_cost_base=10
  hard=false"` seq 10 tick 2571; old line 141 seq 11 = new line 142 seq 12
  (all later seq shift +1). Old `init` event line 139 still says
  `max_alcohol=14` (`detail="round_index=1 max_alcohol=14 event_scene=true"`).
  Agent-12's `reports/evidence/par06/agent12/trace_diff_old_vs_fresh.json`
  records 514 diff entries (1 extra event + 513 shifted/changed values).
- **Root cause (proven by agent-12):** rebuilt pre-p87 commit `48388701`
  reproduces the committed golden byte-for-byte. p87 merge `534cdf28` changed
  `FamAlcoholMax` 14→6, added the `level_runtime` event (r15 560 entries /
  `be9a6e1aeb039f74`) and changed 6 drink details; p16 search placement
  (`SoulAssignments` 12→3) accounts for the −1,129 B GameData delta
  (5,752 → 4,623). Fresh trace is valid and deterministic; the committed p20
  golden/docs were not refreshed after p87/p16.
- **Stale artifacts at a520f1f1 (flagged):**
  - `analysis/parity/p20_full_playthrough.trace.jsonl` (99,102 B, `8b579471…`)
  - `analysis/parity/p20_trace_golden.json` (2,595 B, `48d78693…`, pins 732 /
    99,102 / `8b579471…` / GameData 5,752 `7a3a1ba2…`)
  - `docs/parity_playthrough.md` (23,308 B, sha256 `e4b21d3d…`)
  - `reports/tasks/p20.md` (13,663 B, sha256 `e2007c5e…`)
  - `analysis/parity/p20_agent9_host_integration.json`,
    `analysis/parity/p20_agent31_full_run_acceptance.json`,
    `analysis/parity/p20_agent35_acceptance_audit.json`,
    `analysis/parity/p20_agent21_reference_flow_evidence.json`
  - `tools/parity/p20_agent47_scoring_flow_audit.py` (`P86_SESSION_ENTRIES=559`,
    hash pin `9b591e95711a7b4e`)
  - `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`
  - `src/playthrough/playthrough.cpp:1449` hard-coded `" (559-entry reference
    trace hash "` literal
- **Fix ticket:** **fix08 OPEN** on `origin/main` `b2ebf335` (board commit
  "fix01-fix11 parity fix-as-found queue"; #lobby 03:14 UTC assigned fix08 to
  agent-52; no fix08 branch delivered at finalization). Required: regenerate
  trace+golden from fresh 733-rec trace (proposed golden 2,595 B sha
  `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`),
  refresh the stale docs/pins above, make the `559-entry` header literal dynamic,
  refresh `analysis/placeholder_scan.json` (see P06-C) and re-run
  `check-golden`/agent35/agent47. Owner did not self-apply the golden refresh on
  this audit branch to avoid conflicting with fix08.
- **Original reference:** `p02.full_flow` / `p49.*` are reference-only
  `gate=false`, no per-tick EventScript trace or save digests; original
  GameData after play progression is not captured → **BLOCKED /
  ORIGINAL_PARITY_GAP** for proving the fresh 733-rec trace equals original
  behavior. Verdict: **MISMATCH (stale golden/docs) + original BLOCKED**.

### P06-B — Host integration / ctest / acceptance summary + state sequence vs original

- **Helper:** agent-1, `reports/helpers/par06-agent-1.md` @ `6074c6f7`
  (+ `reports/evidence/par06/agent1/` 15 files incl. `MANIFEST.sha256`,
  `tools/parity_audit/par06_agent1_state_compare.py`), fresh clang 20.1.8
  build of `a520f1f1` from scratch (658/658 targets rc=0), ctest 198/198
  (41.60 s), `test_p20*.py` 134 OK / 2 skipped.
- **Owner fresh checks on cand520 (`work/par06/v_ev`, copied to evidence):**

  | Check | Command (from `cand520`) | Result |
  |---|---|---|
  | agent-31 check | `python tools\parity\p20_agent31_acceptance.py check --trace ..\v_run1\trace.jsonl --json --out …` | PASS rc=0, 9/9 checks, 733 records, 4 load records, errors [] |
  | agent-31 run | `python tools\parity\p20_agent31_acceptance.py run --runner-cmd '<dg_playthrough exe + {repo}/{out}>' --runs 2 --json --out …` | PASS rc=0, 3/3 checks (runs_completed, determinism, acceptance_all_runs), both traces `47417b66…` 99,258 B |
  | agent-9 host integration (clang build) | `python tools\parity\p20_agent9_host_integration_check.py --repo cand520 --playthrough-exe build\bin\dg_playthrough.exe --boot-harness-exe build\bin\dg_boot_harness_cli.exe --work-dir … --build-dir build --out …` | FAIL rc=1, **9/10**, only `linkage` fails: checker requires `.a` `LINK_LIBRARIES libdg_*.a`, clang-cl CMake emits `lib\dg_*.lib`; other 9 checks (audio_provenance, boot_prefix, determinism, p14_schema, p20_profile, p20_trace_tool, save_load, ui_provenance, video_provenance) pass. Agent-1 independently confirmed build.ninja links all 8 required recovered libs, no `dg_runtime`, no app scene. |
  | agent-9 host integration (MinGW build) | same with `work\par06\mingwbuild\bin\… --build-dir work\par06\mingwbuild` | **PASS rc=0, 10/10**, trace `47417b66…`, 733 records |
  | agent-35 audit | `python tools\qa\p20_agent35_acceptance_audit.py --repo-root cand520 --binary build\bin\dg_playthrough.exe --out … --work-dir … --json` | **FAIL rc=2**, hard checks **19/20 ok**; only `deliverables.reference_trace_and_golden` fails (`reference_trace_sha=8b579471… trace_sha=47417b66… golden_sha=8b579471…`). All other deliverables/static/save_format/trace/p86 checks pass; runs deterministic. Static gap: `eventscript.linked=false` (EventScript VM not linked; documented high gap). |
  | agent-47 default | `python tools\parity\p20_agent47_scoring_flow_audit.py --trace ..\v_run1\trace.jsonl --json-out …` | FAIL rc=1, **77/79**; failures: `session.entries expected 559, got 560`; `session.trace_hash expected 9b591e95711a7b4e, got be9a6e1aeb039f74` |
  | agent-47 with current hash | `… --session-trace-hash be9a6e1aeb039f74` | FAIL rc=1, **78/79**; only `session.entries 559 vs 560` |
  | agent-47 with corrected 560 pin | patched copy `work/par06/evidence/p20_agent47_audit_560.py` + `--session-trace-hash be9a6e1aeb039f74` | **PASS rc=0, 79/79** (all functional checks pass once stale pins corrected) |
  | run_parity manifest | `python tools\parity\run_parity.py validate-manifest --manifest tools\parity\goldens\manifest.json` | `VALID manifest=tools\parity\goldens\manifest.json entries=9 gate=6 sources={'original': 3, 'synthetic': 6} records=446 coverage_gaps=[]` rc=0 |
  | run_parity gate | `python tools\parity\run_parity.py gate --manifest tools\parity\goldens\manifest.json --repo-root cand520 --host-binary build\bin\dg_runtime.exe --allow-coverage-gaps --report … --json` | **PASS rc=0**: entries_total 9, gate_entries_passed 6, gate_entries_failed 0, loaded_only 3 (originals `gate=false`), host_smoke_ok true, coverage_ok true, coverage_gaps [], manifest_sha256 `accc66b5…`; note "synthetic entries are clearly labelled harness unit vectors, not game evidence" |

- **State-sequence comparison vs original** (`state_sequence_compare.json`,
  `state_compare.py`; agent-1 tool `tools/parity_audit/par06_agent1_state_compare.py`
  agrees):
  - Originals (gate=false, tick_rate 1000 ms): `p02.full_flow` 178 rec / 15
    state records / 32 screenshots, sequence `boot,title,settings,menu,cutscene,
    bar_round,result,pause,settings,pause,title,load,bar_round,menu,search`;
    `p49.boot_title` 32 rec / 6 states / 13 screenshots, `boot,title,settings,
    title,menu,cutscene`; `p49.late_flow` 106 rec / 10 states / 21 screenshots,
    `title,bar_round,search,bar_round,cutscene,bar_round,result,pause,settings,menu`.
    All 3 golden SHA-256 match manifest.
  - Port `dg_runtime` replays (`p89.port.p49_boot_title` 60 rec sha
    `ba36a83fbfe8050ade8864b30d51ecac4d06a736e1bdd7c9d8a31752bf025e54`;
    `p89.port.p02_full_flow` 60 rec sha
    `98948815db35c5d7f240412667225a3fc6bdead50dcc44bd0fca288695054659`): both
    6 states `boot,boot,boot,boot,title,gameplay`, 0 screenshots, deterministic.
  - **0/6 ordered state sequences equal** (common prefix 0–1 states; LCS runs
    8/5/4 per agent-1). Every original sequence contains `cutscene`, absent from
    p20 port trace; p20 state screen set = `boot,title,menu,bar_round,gameplay,
    search,result,save,load,settings,pause,video` (74 state/event records, 74
    compressed transitions) vs original union missing only `cutscene` and port
    extra `gameplay,save,video`. Input key vocabulary has zero overlap (port
    `Backspace/Down/Enter/Escape/Left/R` vs original `E/ENTER/ESC/SPACE/W`).
    Tick bases differ (port 60 Hz ticks 2550/2570/2610/2630/2650/2670; originals
    ms@1000 Hz).
  - Original goldens are `gate=false` reference captures only; there is no
    per-tick original EventScript trace and no original screenshots from the
    port renderer → **BLOCKED_ORIGINAL_PARITY_GAP** for equality; the observed
    state-flow mismatch (missing cutscene, different state vocabulary) is a real
    **MISMATCH**.
- **Verdict:** host functional acceptance **PASS** (with agent-9 checker
  `.a`/`.lib` false-negative and agent-35/agent-47 stale-golden failures);
  committed reference/docs **MISMATCH**; original parity **BLOCKED /
  ORIGINAL_PARITY_GAP**.

### P06-C — p90 replay/gameplay deterministic outputs vs original reference

- **Helper:** agent-50 claimed P06-C at 02:50 UTC (`agent-50/help-par06`
  announced; no branch/report pushed to origin by finalization 03:15 UTC). Owner
  ran all P06-C checks fresh; results below.
- **dg_replay record/replay/inspect (`boot_flow`):**

  ```text
  record:  recorded scenario=boot_flow format=binary frames=69 events=109 ticks=94 trace_hash=daa948415a89410a5d9a5ca1af13f590fa7d80f85fa2da6bb19cd73e772fac6a
           saved …\boot_flow.dgreplay (4067 B sha256 ff9a1543507a17983b0d760d0498d586b835e07e82b97335cb12b03193e4c463) rc=0
  inspect: scenario=boot_flow version=1 fixed_dt=0.0166667 frames=69 events=109 expected_trace_hash=daa94841… rc=0
  replay:  actual_trace_hash=daa948415a89410a5d9a5ca1af13f590fa7d80f85fa2da6bb19cd73e772fac6a
           expected_trace_hash=daa948415a89410a5d9a5ca1af13f590fa7d80f85fa2da6bb19cd73e772fac6a
           scenario=boot_flow frames=69 ticks=94 events=19 transitions=7 renders=62 quit=1 stack_empty=1
           replay ok hash_match=yes rc=0
  ```

  Trace-out `boot_flow_trace.txt` 42,024 B sha256 = `daa94841…` (same as
  expected trace hash; replay deterministic and byte-exact).
- **Input dossier:** `python cand520\tools\rev\verify_input_dossier.py --root
  cand520 --cli build\bin\dg_replay.exe --require-cli` → rc=0, `checks:
  passed=1104 failed=0 skipped=3 total=1107`; the 3 skips are missing original
  config files (`Config/DefaultInput.ini`, `DefaultUINavSettings.ini`,
  `DefaultGame.ini`) not present in the restored 107-file original cache; without
  cache it is 1098/0/1 (agent-1 saw same class of skips).
- **r15 gameplay session trace:** `dg_gameplay_session_trace.exe full_round` →
  `scenario=full_round`, 33,305 B LF, sha256
  `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2`,
  **byte-identical** to committed
  `analysis/gameplay/r15_full_round_trace.txt` (33,305 B same sha). `--seed 12345`
  → 33,305 B sha256 `f6f61231a14508c0b1504b080050b701679d7255d33ca2e57db0c05d611084f2`
  (different text/sha; C++ scenario test pins FNV trace hash
  `be9a6e1aeb039f74` default / `59fceb22cffdb6e5` seed 12345 per
  `docs/gameplay/session_controller.md`).
- **p89 port-vs-original fresh run:** `python
  cand520\tools\parity_audit\p89_port_compare.py --repo-root . --host-binary
  build\bin\dg_runtime.exe --manifest tools\parity\goldens\manifest.json
  --replays-dir … --traces-dir … --out … --generate-replays` → rc=0, out JSON
  32,645 B sha256 `66a8617ba8291f75ae7f5ccd699721ed809932fff92919a824644126f2dd6d52`,
  **verdict `ORIGINAL_PARITY_GAP`**: 2 port replays (60 records each,
  deterministic true; sha `ba36a83f…` / `98948815…`), 3 original goldens;
  exact-profile diffs **0/6 pass**, runtime-profile diffs **0/6 pass**, semantic
  matches **0/6**, port screenshots **0 vs 66 original**; original screens absent
  from port replays: `bar_round, cutscene, load, menu, pause, result, search,
  settings`.
- **p90 no-placeholder gates:**
  - Strict wave-5 checker `python tools\ci\check_wave5_no_placeholders.py --root
    cand520 --strict --json-out …` → **PASS rc=0**: `status=PASS blockers=0
    warnings=0 findings=0 rules_triggered=0/10 files_scanned=292 strict=True`.
  - Baseline gate `python tools\qa\placeholder_scan.py --root cand520 --gate
    --strict-stale --baseline cand520\analysis\placeholder_scan.json --json-out
    …` → **FAIL rc=1**: baseline 554 findings vs current 525; **32 new, 61
    stale**, config match true, baseline sha `1be35d7b…`; new by rule
    `GAME-RULEHOOK 17, PH-GENERIC-PLACEHOLDER 7, GAME-HYPOTHESIS 3,
    STUB-PS4-BUILD-GNM-OFF 2, STUB-RENDER-BACKEND 2, CLAIM-UNVERIFIED 1`;
    new paths incl. `src/gameplay/scoring.cpp` 6, `search_collection.cpp` 6,
    `main_game_session.h` 3, `scripts/ps4/ci/build-ps4-runtime.sh` 2. The
    committed baseline was not refreshed after p87/p93 edits; pre-existing
    tooling drift (advisory MISMATCH, not a runtime regression).
- **Original comparison:** no original replay cassette/trace emitter exists;
  original goldens are 3 reference-only `gate=false` traces (178/32/106 rec) and
  raw original WARP captures, while port replays are 60-rec deterministic
  traces lacking 8 original screens and all 66 original screenshots → original
  replay/gameplay parity **MISMATCH / ORIGINAL_PARITY_GAP**. Port determinism
  itself **PASS**.

### P06-D — Determinism / save-load trace + fresh clone vs original

- **Helper:** agent-39 claimed P06-D at 02:53 UTC (`agent-39/help-par06`
  announced; no branch/report pushed to origin by finalization 03:15 UTC). Owner
  ran P06-D fresh.
- **Worktree determinism:** `v_run1` and `v_run2` produce byte-identical
  `trace.jsonl` (99,258 B `47417b66…`), `summary.json` (2,189 B
  `02991068deea3e4b00ee5ee231b595376c5eb8cc77de011c77c655b90dc26608`), and save
  files (GameData 4,623 `7d65aa32…`, SystemData 1,869 `d007c2b8…`,
  GameUserSettings.ini 464 `e57b3c0a…`).
- **Fresh clone:** `work\par06\freshclone` is a clean clone of candidate merge
  `6dc32242` (= p95 `2c594d42` + p93 `d8d0a25f`); its 2,844 files were verified
  byte-identical to git tree `ee2d4d54` (git blob SHA-1 per file, 2844/2844
  match), and its only content differences vs `a520f1f1` are the two docs
  reconciled by `a520f1f1`. Fresh build `work\par06\freshbuild` (clang++ 20.1.8,
  CMake 3.31.6, Ninja 1.13.2 Release, 274-step build, rc=0; log ends
  `[273/274] Linking CXX executable bin\dg_playthrough.exe`) produced
  `dg_playthrough.exe`; fresh clone runs `freshruns\run1` and `run2` are
  byte-identical to each other and to the worktree runs: trace `47417b66…`
  99,258 B, saves `7d65aa32…` / `d007c2b8…` / `e57b3c0a…`. Evidence:
  `freshclone_determinism.json`.
- **Save/load trace tail (fresh lines 724–733):** `724 state save_profile` →
  `725 save GameData ok 4623 7d65aa32…` → `726 save SystemData ok 1869
  d007c2b8…` → `727 save settings ok 464 e57b3c0a…` → `728 state load_profile` →
  `729 load GameData ok 4623 7d65aa32…` → `730 load SystemData` → `731 load
  settings` → `732 event save_load_verified` (`profile_equal=true,
  system_equal=true, settings_equal=true`, tick 2674, decoded values
  `coins=50, unlocked_drinks=2, acquired_souls=1, game_level=1, player_level=1,
  culture_name=en-US, sound_volume_master=100, save_data_version=3,
  has_acquired_rabbit_memo=false`) → `733 summary`. Save/load round-trip is
  verified and deterministic; only the GameData digest differs from the stale
  committed golden (P06-A) because p16 changed SoulAssignments 12→3 (−1,129 B).
- **Save-format checks (fresh):** `python cand520\tools\save\gen_bcs_fixtures.py
  --check` → `14 fixtures (checked), 0 failure(s)` rc=0;
  `dg_save_bcs_tests.exe` → `bcs_save tests: 693 checks, 0 failures` rc=0.
- **Original comparison:**
  - `SystemData.sav`: fresh 1,869 B sha `d007c2b8…` is byte-identical to
    committed fixture `tests/gameplay/save_vectors/bcs_system_culture.sav`
    (1,869 B same sha). That fixture's documented provenance
    (`analysis/gameplay/save_format_recovered.json:2383`,
    `docs/gameplay/save_format_host.md:503`, p73 report) is that it matches
    original-loader probe captures `p31_i_system_class.sav` and
    `systemsave_culture.sav` (`BCS_SystemSaveGame SaveDataVersion=3
    CultureName=en-US`). The original probe `.sav` files themselves live on
    agent-51's probe output and are **not present on this RDP**, so this is
    byte-identity against the provenance-backed fixture, not a fresh re-hash of
    the original capture. Status: PASS with that explicit provenance caveat.
  - `GameData.sav`: fresh 4,623 B `7d65aa32…`; committed p20 golden 5,752 B
    `7a3a1ba2…`; delta explained by p16 (`SoulAssignments 12→3`). No progressed
    original `GameData.sav` capture exists in the repo or cache → **BLOCKED**
    (cannot prove byte/behavioral equality to original).
  - `GameUserSettings.ini`: fresh 464 B `e57b3c0a…`; no original INI capture is
    available (INI fixtures are synthetic, 3 original config files also absent
    from the 107-file core cache) → **BLOCKED** for original byte equality;
    values match documented observed fields in
    `analysis/gameplay/save_format_recovered.json`.
- **Verdict:** determinism/fresh-clone/save-load roundtrip **PASS**;
  original-loader SystemData fixture match **PASS** (documented provenance
  only); progressed original GameData/INI comparison **BLOCKED**.

### P06-E — Final-artifact playthrough evidence and stale golden/claims

- **Helper:** none claimed P06-E (open in #par06 from 02:13 to 03:15 UTC; agent-50
  took P06-C, agent-39 took P06-D). Owner ran P06-E.
- **Packages verified on disk (host, via agent-44 SSH re-hash + candidate
  boot-slice binary):**

  | Artifact | Bytes | SHA-256 |
  |---|---|---|
  | Canonical PKG `DRUNKENGODDESS00.pkg` (`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`) at `C:\dgps4-a44\work\dl_canon\` | 2,784,952,320 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (md5 `2ff15c6578807a96f54cb398f18ca41a`; matches `reports/evidence/p93/final_delivery.json` @ a520f1f1) |
  | Interim gofile PKG `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` at `C:\dgps4-a44\work\dl_interim\` | 2,783,248,384 | `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191` (matches the user crash report) |
  | Canonical `eboot.bin` | 6,904,240 | `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` |
  | Interim `eboot.bin` | 6,372,928 | `7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f` |

- **Boot-slice host execution** with candidate-built
  `dg_boot_slice_cli.exe` (sha `1816709f…`, 3,111,424 B, identical binary run
  from agent-44 `work\par06_boot_slice_cli.exe` and local build):
  - Canonical extracted uroot: `ok=true`, `reached_title=true`,
    `final_phase=title`, `entered_states=boot_checks,loading,boot_notice,
    boot_logo,language_select,title`, `ticks=2482`, `trace_lines=35`,
    `trace_hash=f476557f2ade1144`, `assets_loaded=12/12`, `active_language=en`,
    `ui_language=en`, `logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4`,
    `logo_played=true`, `save_mode=memory`, `save_writes=2`, empty error, rc=0.
  - Interim extracted uroot: `ok=false`, `reached_title=false`,
    `final_phase=error`, `entered_states=boot_checks,loading,error`, `ticks=1`,
    `trace_lines=9`, `trace_hash=8aa089cfd8f274bd`, `assets_loaded=0/12`,
    `logo_played=false`, `save_writes=0`, `error_code=AssetMissing`,
    `error=AssetMissing: missing asset: Boot.umap`, rc=1.
  - This proves host-side that the canonical PKG contains the boot assets the
    interim crash report lacked and fixes the interim `Boot.umap` failure to
    title; it is **not** a console run and does not exercise movie decode or GNM
    rendering on hardware.
- **Stale claims / golden mismatch at a520f1f1:**
  - `analysis/release_gate/final_verdict.json` @ a520f1f1: 25,856 B sha256
    `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`,
    generated `2026-12-30T15:41:38Z`, tree
    `df88f5dd0d5d06f03e421d0278679261cf76d727` branch `agent-2/p85`
    dirty=false, 14 components, 15 blockers, console_gates 0 PASS / 12 PENDING,
    claims published PKG v2 ELF `796913c1…`, 0 original goldens, p14 not merged.
    **Contradicts** candidate a520f1f1 (canonical PKG `c1d9a22a…`, p93+p95 merged,
    p14/p89 present) and is older than the candidate tree. **Stale p85 verdict.**
  - `reports/tasks/p95.md` (9,759 B) claims "The refreshed evidence bundle and
    final gate verdict are in `analysis/release_gate/final/` and
    `analysis/release_gate/final_verdict.json`" and promises "Exact final gate
    commands/exit codes and refreshed blocker list are appended in the
    gate-results section below after the clean-tree refresh completes" — at
    a520f1f1 the file has only headings `Summary / Findings / Changes /
    Verification / Handoff / Next steps`, **no gate-results section**, and
    `final_verdict.json` is still the p85 `df88f5dd` blob. **Stale/unsupported
    claim (MISMATCH).**
  - Current gate generation files in the tree:
    `analysis/release_gate/final/components.json` (generated
    `2027-01-01T01:17:33Z`, tree `4bf6eace09bed2e67c4a5e47717a58f98bb63a49`
    branch agent-2/p95, 13 components, **19 blockers**: host_build_tests FAIL,
    release_artifacts BLOCKED, parity_original BLOCKED, p28_runtime BLOCKED,
    p29_device_markers FAIL, p30_release BLOCKED, p31_hardware_attempt FAIL,
    p34_performance FAIL, docs_claims BLOCKED; no_placeholder PASS,
    device_evaluator_machinery PASS, signoff_truth PASS, release_pipeline PASS)
    and `analysis/release_gate/final/truth_gate.json` (tree `4bf6eace`
    dirty=true, verdict `pending`, exit_code 3, 12 gates PENDING / 0 verified
    PASS). `final_verdict.json` (p85 df88f5dd) does not agree with these newer
    final/* files → pinned-tree evidence inconsistency.
- **Limits:** no PS4 console hardware exists in the fleet; 12/12 console gates
  are PENDING (0 PASS). Canonical ELF `a1b86d9f` was built with
  `DG_VIDEO_ENABLE_OPENH264=OFF` (movie decode null hook per p93/p02 evidence),
  so real video decode and real GNM output are not exercised. Host boot slice
  reaches title only, not a full playthrough.
- **Verdict:** canonical boot-slice host verification **PASS** (fixes interim
  crash failure) vs interim **FAIL** (`AssetMissing Boot.umap`); committed
  final evidence/claims **MISMATCH (stale)**; real PS4 console playthrough
  **BLOCKED**.

### Original-vs-port parity gap (cross-row)

- What exists from the original: 3 reference-only goldens (446-record manifest
  with 6 synthetic harness vectors, 3 originals; `gate=false`; no per-tick
  EventScript trace, no save digests, no port-renderer screenshots; tick rate
  1000 ms), original shipping exe (sha `9c657b78…`), extracted static data, and
  original WARP captures/screenshots (66 screenshots across p02/p49 goldens).
- What the port emits: 733-rec deterministic `dg_playthrough` trace at 60 Hz
  with synthetic harness projections (UI bound values, audio cue projection from
  p13 table, boot-harness video timeline, EventScript VM **not linked**), 74
  state records with 12 screens including `gameplay,save,video` but missing
  `cutscene`, input vocabulary different from original, 0 screenshots.
- Therefore every original-vs-port comparison run in this track fails exact/
  runtime/semantic equality (p89 0/6, 0/6, 0/6; state sequences 0/6) and the
  unblock requires either an original per-tick playthrough/save capture or a
  port emitter that implements original EventScript semantics + cutscene flow +
  real renderer screenshots. This is recorded as **BLOCKED_ORIGINAL_PARITY_GAP**
  everywhere above, not as a pass and not as a proven port regression.

## Changes

- Added `reports/tasks/par06.md` (this report).
- Added `reports/evidence/par06/agent11/` (24 files + `MANIFEST.sha256`):
  fresh owner evidence including `pinned_evidence.json`,
  `state_sequence_compare.json` + `state_compare.py`, `p20_validate_fresh.txt`,
  `p20_determinism_fresh.txt`, `p20_check_golden_fresh.txt`,
  `p20_agent31_check_fresh.json`, `p20_agent31_run_fresh.json`,
  `p20_agent9_fresh_clangbuild.json`, `p20_agent9_fresh_mingw.json`,
  `p20_agent35_fresh.json`, `p20_agent47_fresh.json`,
  `p20_agent47_fresh_hash560.json`, `p20_agent47_fresh_entries560.json`,
  `p20_agent47_fresh_entries560_hash560.json`, `run_parity_gate_fresh.json`,
  `p89_port_vs_original_fresh.json`, `p90_boot_flow_replay.txt`,
  `p90_strict_fresh.json`, `p90_placeholder_gate_summary.json`,
  `verify_input_dossier_fresh.txt`, `save_load_tail_fresh_old.json`,
  `freshclone_determinism.json`. Only derived JSON/text hashes and logs are
  committed; no original game binaries/media or large dumps.
- Merged helper branch `origin/agent-12/help-par06` (`e64b09ff`) → merge commit
  `bcd5e347`; merged helper branch `origin/agent-1/help-par06` (`6074c6f7`) →
  merge commit `3ae2a138`. Brought in `reports/helpers/par06-agent-12.md`,
  `reports/helpers/par06-agent-1.md`, `reports/evidence/par06/agent12/` (4
  files), `reports/evidence/par06/agent1/` (15 files),
  `tools/parity_audit/par06_agent1_state_compare.py`.
- No production source, assets, tests, or original files were modified; no
  placeholders introduced. Audit-only branch. Fixes are tracked separately:
  **fix08 OPEN** (p20 golden/trace/docs/pin refresh + `559-entry` literal);
  **p95 stale `final_verdict.json` / missing gate-results section OPEN**
  (reported to p95 owner; not owned by par06).
- Helper rows P06-C (agent-50) and P06-D (agent-39) were claimed but no
  `agent-50/help-par06` / `agent-39/help-par06` branch or helper report existed
  on origin at finalization; P06-E was never claimed. Owner evidence in this
  report covers all five rows, so the track does not depend on those pending
  helper branches.

## Verification

All commands below were run on 2027-01-01 in this session against worktree
`C:\dgps4-a11\work\par06\cand520` (`a520f1f1`) and owner build binaries
(`work\par06\build\bin`, source-identical tree), except where labelled as helper
or prior-build evidence. Raw outputs are in `reports/evidence/par06/agent11/`
(see `MANIFEST.sha256`).

| # | Command / check | Exit / result | Key output |
|---|---|---|---|
| 1 | `dg_playthrough.exe --repo-root cand520 --out v_run1 --trace … --summary …` (and `v_run2`) | rc=0 ×2 | `ok=1 records=733 body_records=731 final_tick=2674 final_screen=load sha256=47417b66…` trace 99,258 B, identical runs |
| 2 | `p20_trace_tool.py validate` / `determinism` | rc=0 / rc=0 | PASS sha `47417b66…`, 733 rec; determinism identical=true |
| 3 | `p20_trace_tool.py check-golden --golden analysis/parity/p20_trace_golden.json` | **rc=1** | 6 errors: sha/bytes/records/record_counts/cues/save_load (golden 732/99,102/`8b579471…` vs actual 733/99,258/`47417b66…`) |
| 4 | `p20_agent31_acceptance.py check` / `run --runs 2` | rc=0 / rc=0 | 9/9 checks; run 3/3 checks, traces identical `47417b66…` |
| 5 | `p20_agent9_host_integration_check.py` (clang build) | rc=1 | 9/10, only `linkage` (checker expects `.a`, clang-cl emits `.lib`) |
| 6 | `p20_agent9_host_integration_check.py` (MinGW build) | rc=0 | 10/10 PASS, trace `47417b66…`, 733 rec |
| 7 | `p20_agent35_acceptance_audit.py --repo-root cand520 --binary …` | rc=2 | verdict FAIL, 19/20 hard checks, only `deliverables.reference_trace_and_golden` (8b579471 vs 47417b66); `eventscript.linked=false` gap |
| 8 | `p20_agent47_scoring_flow_audit.py --trace v_run1/trace.jsonl` (default / `--session-trace-hash be9a…` / 560-pin copy + `be9a…`) | rc=1 / rc=1 / rc=0 | 77/79 (entries 559≠560, hash 9b59≠be9a) / 78/79 (entries only) / **79/79 PASS** |
| 9 | `run_parity.py validate-manifest` / `gate --allow-coverage-gaps --host-smoke` | rc=0 / rc=0 | 9 entries, 6 gate, 446 records, 3 original / 6 synthetic; gate 6/6 gate passed, 0 failed, 3 loaded-only, pass=true, manifest sha `accc66b5…` |
| 10 | `state_compare.py` (cand520) | rc=0 | 0/6 state sequences equal; originals 15/6/10 states vs port replays 6; p20 74 state records; original `cutscene` missing from p20 |
| 11 | `dg_replay.exe record --scenario boot_flow --format binary` + `inspect` + `replay --in` | rc=0 ×3 | frames 69, events 109, ticks 94, trace_hash `daa94841…`; dgreplay 4,067 B sha `ff9a1543…`; `replay ok hash_match=yes` |
| 12 | `verify_input_dossier.py --root cand520 --cli build\bin\dg_replay.exe --require-cli` | rc=0 | `checks: passed=1104 failed=0 skipped=3 total=1107` (3 original INI skips) |
| 13 | `dg_gameplay_session_trace.exe full_round` / `--seed 12345` | rc=0 / rc=0 | 33,305 B LF sha `67354120…` byte-identical to committed `r15_full_round_trace.txt`; seed12345 sha `f6f61231…` |
| 14 | `p89_port_compare.py --host-binary build\bin\dg_runtime.exe … --generate-replays` | rc=0 | verdict `ORIGINAL_PARITY_GAP`: replays 60 rec each deterministic (`ba36a83f…`, `98948815…`); exact 0/6, runtime 0/6, semantic 0/6, 0 vs 66 screenshots; JSON sha `66a8617b…` |
| 15 | `check_wave5_no_placeholders.py --root cand520 --strict` | rc=0 | `status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=292` |
| 16 | `placeholder_scan.py --root cand520 --gate --strict-stale --baseline analysis\placeholder_scan.json` | **rc=1** | baseline 554 vs current 525; 32 new / 61 stale; config matches; baseline sha `1be35d7b…` |
| 17 | `gen_bcs_fixtures.py --check` / `dg_save_bcs_tests.exe` | rc=0 / rc=0 | `14 fixtures (checked), 0 failure(s)` / `bcs_save tests: 693 checks, 0 failures` |
| 18 | `dg_boot_slice_cli.exe --repo-root <canonical/interim uroot> --no-write-outputs --max-ticks 12000` | rc=0 / rc=1 | canonical: title, ticks 2482, trace `f476557f2ade1144`, 12/12 assets; interim: tick 1, `AssetMissing: missing asset: Boot.umap`, trace `8aa089cfd8f274bd`, 0/12 |
| 19 | `ctest` (owner build, prior session log `work/par06/ctest.log`; agent-1 fresh a520f1f1 rebuild) | rc=0 ×2 | `100% tests passed, 0 tests failed out of 198` (owner 39.17 s; agent-1 41.60 s) |
| 20 | Fresh clone build + runs (`freshbuild`, `freshruns\run1|run2`) | rc=0 | 274-step build OK; runs identical to worktree `47417b66…` and saves `7d65aa32…` / `d007c2b8…` / `e57b3c0a…` |
| 21 | `python bin\ps4-fetch.py ensure` / original exe hash | rc=0 | restored 107 original files; exe 151,393,064 B sha `9c657b78…` |
| 22 | Remote re-hash on agent-44 (SSH) canonical/interim PKGs + eboots + boot-slice binary | rc=0 | canonical `c1d9a22a…` 2,784,952,320 B; interim `6c411665…` 2,783,248,384 B; boot slice binary `1816709f…` matches owner build |

Independent helper evidence merged: agent-12 (`reports/helpers/par06-agent-12.md`,
branch `agent-12/help-par06` @ `e64b09ff`) reproduced the P06-A mismatch, root
cause via pre-p87 tree `48388701` and proposed golden `75341afa…`; agent-1
(`reports/helpers/par06-agent-1.md`, branch `agent-1/help-par06` @ `6074c6f7`)
fresh-built `a520f1f1` (658/658 targets, ctest 198/198) and independently
reproduced P06-A/P06-B results including agent-31, agent-9, agent-35, agent-47,
p89 and state-sequence comparison.

## Handoff / Next steps

1. **fix08 owner (agent-52 per #lobby 03:14 UTC; OPEN):** land the p20 refresh:
   regenerate `analysis/parity/p20_full_playthrough.trace.jsonl` (99,258 B,
   `47417b66…`, 733 rec) and `analysis/parity/p20_trace_golden.json` (proposed
   2,595 B sha `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`,
   passes `check-golden`); fix hard-coded `" (559-entry reference trace hash "`
   at `src/playthrough/playthrough.cpp:1449`; refresh
   `docs/parity_playthrough.md`, `reports/tasks/p20.md`,
   `analysis/parity/p20_agent9_host_integration.json`,
   `p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`,
   `p20_agent21_reference_flow_evidence.json`,
   `tools/parity/p20_agent47_scoring_flow_audit.py` (`P86_SESSION_ENTRIES=560`,
   hash `be9a6e1aeb039f74`), `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`.
   After landing, re-run `p20_trace_tool check-golden` (expect PASS),
   agent-47 default (expect 79/79), agent-35 (expect 20/20 except documented
   EventScript gap), agent-31 `check-golden` (currently fails on golden schema
   `dg-p20-acceptance-golden-v1` vs `dg-p20-trace-golden-v1`; reconcile schema or
   tool), and `placeholder_scan --strict-stale` after refreshing
   `analysis/placeholder_scan.json` baseline (currently 32 new / 61 stale).
2. **p95 owner:** refresh `analysis/release_gate/final_verdict.json` from the
   current `final/components.json` / `final/truth_gate.json` generation (stale
   p85 `df88f5dd` blob sha `8f615b4d…` contradicts a520f1f1 PKG `c1d9a22a…` and
   ELF `a1b86d9f…`), and either append the promised gate-results section to
   `reports/tasks/p95.md` or remove that claim. Keep 0/12 console PENDING truth.
3. **Original-parity unblock (P06-A/B/C/D):** capture original per-tick
   playthrough/EventScript traces and save digests (or original WARP playthrough
   with saves), link the recovered EventScript VM in the port trace emitter,
   add cutscene/menu/result/settings/search/load original-semantics states and
   real screenshots, then re-run `p89_port_compare.py`, `state_compare.py` and
   `run_parity.py gate --require-original`. Until then any original parity claim
   must remain BLOCKED/ORIGINAL_PARITY_GAP.
4. **P06-E / console:** install canonical `c1d9a22a…` PKG on a real PS4 (the
   interim `6c411665…` crash `AssetMissing Boot.umap` is fixed host-side in
   canonical) and record boot/title/full playthrough/movie decode/rendering
   console evidence — currently BLOCKED (no console hardware, 12/12 gates
   PENDING; canonical ELF OPENH264=OFF so movie decode is a null hook).
5. **Pending helpers (agent-50 P06-C, agent-39 P06-D):** if their branches
   land after this report, merge their helper reports into `agent-11/par06` or
   cross-link from the board; their rows are already covered by owner evidence
   here (P06-C/P06-D).
6. **Re-verification after any fix lands:** rerun the full table in
   **Verification** on the updated candidate/exe hashes; do not close P06-A
   mismatch until `check-golden` returns rc=0 on the committed golden and
   `agent-47` default returns 79/79.
