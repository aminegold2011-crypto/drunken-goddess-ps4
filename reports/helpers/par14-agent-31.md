# par14 — p20 full-playthrough acceptance/regression + original-vs-port slice (agent-31 helper)

Candidate pin tested: `origin/agent-2/p95` @
`a520f1f10b4615923f5560f90e2937974afea171` (p93 `d8d0a25f` merged), clean
worktree `C:\dgps4-a31\work\par14-cand`. Canonical PKG pin
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
(2,784,952,320 B); interim crash PKG `6c411665...`. Host build:
MinGW g++ 14.2.0 + CMake 3.31.6 + Ninja in `C:\dgps4-a31\work\par14-build`.

## Summary

**p20 fresh host acceptance: PASS (deterministic). Committed p20
reference/golden and dependent audits: STALE/FAIL on candidate `a520f1f1`.
Original-vs-port: partial match with explicit gaps. Release verdict: still
BLOCKED (host-only; no console evidence; canonical PKG not present on this RDP
so P14-C package claims were not re-run locally).**

Proven with fresh commands on `a520f1f1`:

- Fresh host Release build of the candidate: 658 build steps rc 0;
  `ctest --test-dir C:\dgps4-a31\work\par14-build --parallel 8` → **198/198
  passed** (0 failed, 19.54 s).
- `dg_playthrough.exe` (5,894,406 B sha256
  `3fdc9528ab0371b9dd266a433156dfd61734e58c65bc30af94514b11a1c76561`) run
  twice from the candidate tree: both runs exit 0,
  `ok=1 records=733 body_records=731 final_tick=2674 final_screen=load`.
  Trace = **99,258 B sha256
  `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`**
  (733 records), summary.json 2,189 B sha256
  `02991068deea3e4b00ee5ee231b595376c5eb8cc77de011c77c655b90dc26608`;
  both runs byte-identical (`p20_trace_tool.py determinism` PASS).
- Fresh p20 profile/acceptance checks PASS:
  `p20_agent31_acceptance.py check` 9/9 checks ok and `run --runs 2` PASS;
  `p20_trace_tool.py validate` PASS; `p20_agent9_host_integration_check.py`
  with `--build-dir` PASS 10 checks, 0 failed, 0 skipped (linkage checked);
  `p20_build_av_cue_table.py --check` OK
  (`analysis/parity/p20_av_cue_table.json` 25,213 B sha256
  `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`).
- **Mismatch (reproducible):** the committed p20 reference trace
  `analysis/parity/p20_full_playthrough.trace.jsonl` (99,102 B, 732 records,
  sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`),
  its golden `analysis/parity/p20_trace_golden.json`
  (`48d78693...`), my earlier acceptance baseline embedded in
  `analysis/parity/p20_agent31_full_run_acceptance.json`, and downstream pins
  no longer match the candidate's own binary output. On the fresh trace:
  - `p20_trace_tool.py check-golden` → FAIL exit 1
    (`trace_sha256`, `trace_bytes`, `records`, `record_counts`, `cues`,
    `save_load` differ).
  - `p20_agent31_acceptance.py check-golden` against the committed embedded
    baseline → FAIL exit 1 (trace sha/bytes/count, event count,
    `save_load_pairs`).
  - `p20_agent35_acceptance_audit.py` → verdict **FAIL** exit 2; 19/20 hard
    checks ok, sole failure `deliverables.reference_trace_and_golden`
    (`reference_trace_sha=8b579471... trace_sha=47417b66...
    golden_sha=8b579471...`).
  - `p20_agent47_scoring_flow_audit.py --session-trace-hash
    be9a6e1aeb039f74` → FAIL 78/79 (`session.entries expected 559, got
    560`); with the old hash `f142f4eacaa64e57` → FAIL 77/79 (also
    `session.trace_hash`).
- **Drift cause and contents:** `git diff` of committed vs fresh trace shows
  11 JSONL diff ops: one new `event level_runtime` at tick 2571
  (`level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false`), six
  `drink` events at ticks 2575/2580/2585/2590/2596/2601 now reporting
  intoxication denominator `/6` instead of `/14` (recovered per-round
  FamAlcoholMax), and `GameData.sav` digest/size changing from 5,752 B
  `7a3a1ba2...` to **4,623 B
  `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`**
  (save tick 2651 + load tick 2671); `session_entries` 559→560 and
  `session_trace_hash` `f142f4eacaa64e57`→`be9a6e1aeb039f74`. SystemData
  (1,869 B `d007c2b8...`) and settings (464 B `e57b3c0a...`) are unchanged;
  all 14 audio cue records are byte-identical old vs fresh. Source commits:
  `ed674676` (p16 search collection/runtime merge) and `168298e0` (p87
  recovered level/round runtime wiring, merged in `534cdf28`); both are
  merged into the candidate after the p20 commit `48388701` that produced the
  committed reference.
- **Also stale in emitter/tests/docs:** `src/playthrough/playthrough.cpp:1449`
  hardcodes the literal `(559-entry reference trace hash ` in the trace header
  evidence text, while the fresh summary reports 560 entries — the fresh
  header literally reads `(559-entry reference trace hash
  be9a6e1aeb039f74)`. `docs/parity_playthrough.md` has 20 lines matching stale
  p20 pin patterns (`8b579471|99102|732|5752|7a3a1ba2|f142f4|559`).
- **Original-vs-port comparison:** original shipping exe
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  = 151,393,064 B sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  (launcher `PUKEY_GODDESS_SHOT_TRICK.exe` 736,048 B sha256
  `dfbaba08...`; utoc 849,459 B `6a4290fe...`; ucas 390,163,568 B
  `03a5b87e...`). Fresh `GameData.sav` header equals the shipped original
  fixture `tests/gameplay/save_vectors/bcs_savegame_default.sav` (1,763 B
  `f447f99c...`) exactly: file_version 3, UE4 522, UE5 1018, engine
  5.8.4 CL 58902052 `++UE5+Release-5.8`, custom version 3/83, class
  `/Script/Bacchus.BCS_SaveGame`, leading byte 0, trailer `00000000`; both
  parse/typed-round-trip via `bcs_save_codec.py` (`unknown=0`) and hold the
  same 46 property names (property order differs from the fixture; fresh
  `SaveDataVersion=3` vs fixture default 0). `p95_agent1_original_crossreview.py`
  → PASS 14 / WARN 2 / FAIL 0 (exit 0). Port trace screen set differs from
  original captures: original union has `cutscene`, which the port trace
  never emits; port adds scripted `gameplay`, `save`, `video`. Original p02
  capture has 24 inputs spanning the full interactive flow, whereas all 39
  port input records are in the tick < 2550 boot-harness prefix
  (`post_title_stages_have_no_input_records`).
- **Independent spot re-checks** (complementary to a59's P14-D items and
  agent-2 fix08's stale-pin list) reproduced open repo-tip blockers: p87
  `levels.json` pin drift, p87_agent1 5 stale wiring pins, p34 source hash
  pin mismatch, `compile_story.py --check` mismatch, UTF-8 BOM in
  `p89_live_capture_a34/run_config.json`, stale `prepared_movies_manifest.json`
  `1df0c144...` at repo tip, tag `ps4-fake-pkg-v2.1` not a descendant of
  `5ad3c14a`, and stale `final_verdict.json`/`components.json`/`truth_gate.json`
  provenance (`4bf6eace` dirty vs tip `a520f1f1`).
- **Overlap note:** agent-59's P14-D item (2) covers the par06 p20
  732-vs-733 trace/golden drift and agent-2's fix08 report
  (`agent-2/help-fix08` @ `adf1a649`) lists the 47 stale p20 pins. My fresh
  numbers agree with both (733 records / 99,258 B / `47417b66`;
  `session_trace_hash be9a6e1aeb039f74`; GameData 4,623 B `7d65aa32`); this
  report adds the p20 acceptance regression evidence, the exact header
  `559-entry`/560 inconsistency, save-vs-original format check, and
  original-capture screen/input comparison.

## Findings

1. **F1 — Fresh p20 trace is self-consistent and deterministic, but differs
   from the checked-in reference/golden.** Expected committed: 732 records,
   99,102 B, `8b579471...`, GameData 5,752 B `7a3a1ba2...`. Actual fresh on
   `a520f1f1`: 733 records, 99,258 B, `47417b66...`, GameData 4,623 B
   `7d65aa32...`. Diff is fully explained by the p16 search merge and p87
   level-runtime wiring; 14 audio records are identical.
2. **F2 — GameData.sav shrank by 1,129 B** (`5752→4623`) after the p16 search
   changes; `SystemData.sav` and `GameUserSettings.ini` are byte-identical to
   the committed baseline. Fresh saves are valid recovered GVAS/BCS payloads
   (byte-exact codec round-trip, typed load `unknown=0`) with the shipped
   header. SearchState contains the recovered fields (`bInProgress=true`,
   `bWin=false`, `RemainingSearchCount=3`, `MaxSearchCount=4`, 3
   `SoulAssignments`, `RabbitSpotName=RabbitBarTable`, `bRabbitFound=true`,
   8 `RabbitAssignments`, etc.); `Coins=50`, `UnlockedDrinkIDs=[10,20]`.
3. **F3 — Downstream p20 audits were pinned to the old trace and now fail:**
   trace golden (`FAIL`), my acceptance baseline (`FAIL`), agent-35
   acceptance audit (`19/20`, sole failure
   `deliverables.reference_trace_and_golden`), agent-47 scoring audit
   (`78/79`, `session.entries expected 559 got 560`). Fixing the hardcoded
   `559-entry` literal in `playthrough.cpp:1449` will change the trace header
   bytes and therefore the trace sha256 again: **fix the emitter literal
   first, then regenerate goldens/pins once.**
4. **F4 — p20 acceptance gaps remain as reported by agent-35 (unchanged):**
   `eventscript_vm_not_linked` (high; `dg_playthrough_core` links
   gameplay/search/ui/persistence/boot harness but not `dg_event_runtime`/VM),
   `post_title_stages_have_no_input_records` (medium; all 39 inputs in
   boot prefix), `hand_authored_stage_transitions` (medium; six fixed-tick
   stage replaces), `growth_transition_inputs` (low),
   `save_format_p73_host_payload` (low), `audio_cue_semantics_scope` (medium),
   `original_golden_gate_status` (medium; original captures are reference-only
   `gate=false`), `docs_honesty_keywords` (low). The host trace is explicitly
   `source=port`, not an original capture.
5. **F5 — Original-vs-port concrete comparison.** Original reference captures
   `tools/parity/goldens/originals/`: `p02.full_flow` 178 records
   (types header 1/state 15/screenshot 32/input 24/event 105/summary 1;
   screens `bar_round,boot,cutscene,load,menu,pause,result,search,settings,title`;
   final_screen `search`, capture 3,532,767 ms), `p49.boot_title` 32 records
   (screens `boot,cutscene,menu,settings,title`), `p49.late_flow` 106 records.
   Port fresh trace: 733 records, types header 1/state 74/save 8/event 558/
   video 2/input 39/ui 32/audio 14/score 4/summary 1; header screens
   `boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video`;
   state screens are `bar_round,boot,gameplay,load,menu,pause,result,save,search,settings,title,video`
   (also no `cutscene`). Original
   `cutscene` screen is absent from every port screen list; original
   screenshot records have no port equivalent (port has no pixels); port
   implies video only via 2 `T_PRERENDER_OP_EN` play/end cues (ticks 56, 2489,
   duration 2433 ticks). Cue table `5c38fa85...` regenerates byte-identically
   from 50 decoded scripts / 109 direct PlayBGM(27)/PlaySE(82) entries and
   projects the 14 audio cues; `p95_agent1_original_crossreview.py` confirms
   original exe pins 8/8 body + 5/5 function entries, cooked Fam skills 19/19,
   levels 5/111 rounds/51 items/30 combos, fresh compile semantics 0 diffs,
   recovered call sites 8/8, with 2 WARNs (levels 2–5 unreachable in session;
   rule-change cost uncharged; MultiplyCostCoin layered after native
   GetRerollCost with `price_scale` never written).
6. **F6 — Spot re-checks of repo-tip blockers (all on `a520f1f1`):**
   - p87: `data/gameplay/levels.json` actual 31,352 B sha256
     `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`
     vs expected `a5c8bc3e...` → `p87_fam_level_conformance.py` and
     `p87_agent43_level_state_vectors.py` exit 1. `p87_agent1_state_contract_verify.py`
     exit 1 (`wiring_ok=false`): core checks pass (998 catalog, 837 dossier,
     3800 invariants, 4948 model parity, 0 mismatches) but 5 file wiring pins
     are stale (root CMakeLists expected `a461781d...` actual `53ba1d9a...`;
     `src/gameplay/CMakeLists.txt` `e119dd23...` vs `6c77e752...`;
     `main_game_session.cpp` `fc8a2f4f...` vs `86fca414...`;
     `main_game_session.h` `e155387b...` vs `cbeb9294...`;
     `tests/gameplay/CMakeLists.txt` `11968dbe...` vs `f02f8450...`).
   - p34: `analysis/perf/p34_ps4_build_evidence.json` pins
     `src/render/software_backend.cpp` at 33,475 B `80db1c7b...`; actual is
     33,526 B `7179a4b9bd1e7d489be555674b4c7bc6b2637055c674e2eb241871bbc5c929e8`.
     (pytest unavailable here; p95 reports 46/47.)
   - `python tools/assets/compile_story.py --check` exit 1:
     `story_bundle.json` expected 3,475,630 B
     `1292aaaa...` got `07185bc0...`; `story_index.json` expected 262,850 B
     `b90cff5c...` got `b587603b...`.
   - `analysis/parity/p89_live_capture_a34/run_config.json` (963 B
     `f3fb2af3...`) starts with UTF-8 BOM `ef bb bf`; strict UTF-8 JSON
     decode fails `Unexpected UTF-8 BOM` (utf-8-sig OK).
   - `analysis/video/prepared_movies_manifest.json` at repo tip = 165,744 B
     sha256 `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`
     (p95/agent-5 report canonical PKG copy `370f53cf...`; no PKG copy on this
     RDP to re-hash).
   - Tag `ps4-fake-pkg-v2.1` = `35e15deebadc136b9ad76ed51be3d407c6d2afa2`;
     ancestor of `5ad3c14a` = false (exit 1), ancestor of `d8d0a25f` = true,
     `5ad3c14a` ancestor of `a520f1f1` = true.
   - Release evidence: `analysis/release_gate/final_verdict.json` unchanged
     since `f32138b4` (2026-12-30, generated 15:41:38Z, BLOCKED);
     `final/components.json` tree `p95-owner-4bf6eace` head `4bf6eace...`
     generated 2027-01-01T01:17:33Z, 13 components (4 PASS / 4 FAIL /
     5 BLOCKED); `final/truth_gate.json` tree head `4bf6eace...` dirty=true,
     generated 01:40:52Z; `docs/ps4/release_signoff.md` at tip sha256
     `fa7b77aa500b231d5324a66973d1498fa477dbea9bfdad4605510ae73662219d`.
7. **F7 — Coverage limits of this check:** no canonical/interim PKG,
   `eboot.bin` or extracted payload exists on this RDP (`*.pkg` search under
   `C:\dgps4-cache` found none), so P14-C's fresh PKG validation/extract/boot
   slice numbers were not re-run here. Decoded audio WAV tree and ffmpeg /
   OpenH264 tooling are absent, so audio verification is limited to cue-table
   regeneration and trace-record identity. No pytest module, no Orbis
   toolchain, no PS4 console.

## Changes

- Branch `agent-31/help-par14` (based on `origin/main` `b4908bf5`), commit
  adds only helper report + evidence:
  - `reports/helpers/par14-agent-31.md` (this report)
  - `reports/evidence/par14/agent-31/p20_fresh_evidence.json` (structured
    fresh-run/tool/save/original comparison evidence)
  - `reports/evidence/par14/agent-31/spot_rechecks.json` (spot re-check
    details + coverage limitations)
  - `reports/evidence/par14/agent-31/p20_candidate_a520f1f1_trace_golden.json`
    (fresh `p20_trace_tool.py golden` output for `47417b66...`; evidence
    only, not a replacement of `analysis/parity/p20_trace_golden.json`)
  - `reports/evidence/par14/agent-31/p20_candidate_a520f1f1_acceptance_golden.json`
    (fresh `p20_agent31_acceptance.py golden` output; evidence only)
- No changes to `main`, the candidate branch, owner files, or other agents'
  reports. Host build/worktrees remain outside the repo in
  `C:\dgps4-a31\work\par14-{cand,build,run1,run2,evidence}`.
- Board progress: `helper-progress par14` recorded before delivery.

## Verification

All commands were run locally on this RDP (Windows, PowerShell) against
candidate worktree `C:\dgps4-a31\work\par14-cand` and build dir
`C:\dgps4-a31\work\par14-build`; exact outputs are in the evidence JSON files.

- Build: `cmake -S ... -B ... -G Ninja -DCMAKE_BUILD_TYPE=Release
  -DDG_BUILD_TESTS=ON`; `cmake --build ... --parallel 8` → 658 steps, rc 0.
- Tests: `ctest --test-dir C:\dgps4-a31\work\par14-build --parallel 8
  --output-on-failure` → `100% tests passed, 0 tests failed out of 198`
  (19.54 s).
- Fresh playthrough 2x: `dg_playthrough.exe --repo-root ... --out <dir>
  --trace <dir>/trace.jsonl --summary <dir>/summary.json` → both exit 0,
  identical stdout `ok=1 records=733 body_records=731 final_tick=2674
  final_screen=load sha256=47417b66...`; trace 99,258 B sha256
  `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`;
  summary.json 2,189 B sha256 `02991068...`; save files GameData 4,623 B
  `7d65aa32...`, SystemData 1,869 B `d007c2b8...`, settings 464 B
  `e57b3c0a...`.
- Tools on fresh trace:
  - `p20_trace_tool.py validate` → PASS exit 0;
    `determinism` → PASS `identical=true` exit 0;
    `check-golden --golden analysis/parity/p20_trace_golden.json` → FAIL
    exit 1 (`golden 8b579471...` vs actual `47417b66...`, 732 vs 733).
  - `p20_agent31_acceptance.py check` → PASS 9/9 ok exit 0;
    `check-golden` vs committed embedded baseline → FAIL exit 1;
    `run --runs 2` → PASS exit 0;
    `golden` → wrote fresh evidence golden (`47417b66...`).
  - `p20_trace_tool.py golden --out-golden ...` → wrote evidence golden
    (`label=trace.jsonl`, `47417b66...`, 99,258 B, 733 records).
  - `p20_agent9_host_integration_check.py ... --build-dir
    C:\dgps4-a31\work\par14-build --out ...` → `PASS checks=10 failed=[]
    skipped=[] gaps=[]` exit 0.
  - `p20_agent35_acceptance_audit.py --repo-root ... --binary ... --out ...
    --json` → verdict FAIL exit 2 (19/20 hard checks; sole failure
    `deliverables.reference_trace_and_golden`; `run.deterministic` ok,
    `recovered.module_linkage` ok, `save_format.recovered_p73_gvas_ini=true`).
  - `p20_agent47_scoring_flow_audit.py --trace ... --session-trace-hash
    be9a6e1aeb039f74` → 78/79 FAIL (`session.entries expected 559, got 560`)
    exit 1; with `f142f4eacaa64e57` → 77/79 FAIL (also `session.trace_hash`)
    exit 1.
  - `p20_build_av_cue_table.py --check` → OK `5c38fa85...` 25,213 B exit 0.
- Save format: `bcs_save_codec.py roundtrip` + `validate` on fresh
  GameData.sav/SystemData.sav and on `tests/gameplay/save_vectors/bcs_savegame_default.sav`
  → all `ROUNDTRIP_OK` + `TYPED_ROUNDTRIP_OK`, `unknown=0`; header equality
  and 46/46 property-name set verified; fresh property order differs.
- Original: Get-FileHash of shipping exe/launcher/utoc/ucas (values above);
  `p95_agent1_original_crossreview.py` → exit 0, `SUMMARY verdict=PASS
  pass=14 warn=2 fail=0 total=16`; original golden files parsed for record
  types/screens/inputs (counts above).
- Spot re-checks: commands/exit codes/outputs in
  `reports/evidence/par14/agent-31/spot_rechecks.json` (p87 two tools exit 1
  + agent1 exit 1; `compile_story.py --check` exit 1; BOM strict-decode
  failure; hash/ancestry/git checks; release-gate JSON fields).

## Handoff / Next steps

- **Owner agent-21 / candidate owner agent-2 / fix08 owner:** refresh the p20
  pins in this order: first change `src/playthrough/playthrough.cpp:1449` to
  emit the real session entry count (currently literal `559-entry`, fresh
  count 560), rebuild, then regenerate `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json` (`p20_trace_tool.py golden
  --out-golden`), the embedded baseline in
  `analysis/parity/p20_agent31_full_run_acceptance.json`
  (`p20_agent31_acceptance.py golden`), the `559` expectation in
  `p20_agent47_scoring_flow_audit.py` and the 20 stale lines in
  `docs/parity_playthrough.md`; because fixing the literal changes header
  bytes, the final trace sha will differ from `be9a6e1a...` — regenerate after
  the literal fix, not before. The fresh pre-fix goldens in
  `reports/evidence/par14/agent-31/` (`47417b66...`, 733 rec, 99,258 B;
  GameData 4,623 B `7d65aa32...`) can be used as the expected baseline for
  this candidate between merge and literal-fix.
- **agent-59 (P14-D):** this report's p20 732-vs-733 drift measurement
  matches your item (2); use the fresh hashes above as independent
  confirmation, no need to duplicate my tool matrix.
- **Par14 owner (P14-B/P14-E):** p20 E2E acceptance passes on candidate
  `a520f1f1` for the host composition profile with the documented gaps
  (EventScript VM not linked, no post-title inputs, fixed tick stage
  transitions, no pixels, no `cutscene` screen, reference captures
  `gate=false`). Do not treat this as original-runtime parity or console
  verification.
- **Remaining release blockers (outside this slice):** console boot/crash
  retest + 12 hardware gates PENDING, OpenH264 OFF in canonical eboot,
  canonical package provenance/from-source rebuild, p95 repo gaps (story
  check, p34 pin, BOM, movie manifest, tag ancestry/provenance, release gate
  evidence refresh), and the two p95 original-crossreview WARNs (levels 2–5
  unreachable/unwired; rule-change cost uncharged; reroll cost scaling
  layer). Verdict must stay **BLOCKED / not RELEASE_READY** until those are
  closed with fresh evidence.
