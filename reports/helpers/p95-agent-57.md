# p95 helper agent-57 — P95-21 p87 exhaustive vector/harness verification + merged-candidate gate evidence

## Summary

- P95-21 assigned row: **p87 exhaustive vector/harness verification**. I ran all 7 p87
  vector/native/cost harnesses plus the derived level-data generators against the
  merged p95+p87 tree and recorded exact counts/hashes below. **All pass**; the only
  non-zero exit is `p87_agent1_state_contract_verify.py` failing closed on **5
  expected post-merge wiring pin hashes** (its 837 dossier + 998 catalog + 4948
  model-parity + 3800 invariant + 5192 state-row checks all have 0 mismatches).
- I independently merged `origin/agent-50/p87` (`385fbe40`) into the p95 candidate
  `origin/agent-2/p95` (`a900566a`) on `agent-57/help-p95` as merge commit
  **`522a505850d617e0a41fd168a3074e83d1653782`** (parents `a900566a` + `385fbe40`),
  keeping p95's newer state/transition tables and policy hooks while adopting p87's
  recovered level/round/cost state, Fam gauge multiplier, and D1 reroll cache.
- On that committed tree: clean host build PASS, **ctest 198/198 PASS**, strict
  placeholders **PASS 0 findings / 292 files**, `verify_p30_release.py` reference
  **PASS 43/43**, `release_truth_gate.py` **exit 3 PENDING (12/12 console PENDING,
  truth_errors=0)**, `release_gate.py` **exit 2 BLOCKED** (the committed
  `analysis/release_gate/final` bundle is still the stale p85 bundle, 36 files,
  generated 2026-12-30T15:41:38Z).
- **Truthful verdict: BLOCKED. NOT RELEASE_READY.** There is still no published
  final single-file v2.1 PKG built from the fixed runtime (interim TEST package
  `6c411665...` is not a release and crashes per the reported missing boot inputs /
  bad shader-path ELF), and 0/12 console hardware gates PASS (12 PENDING).
- `origin/agent-2/p95` was still `a900566a` when checked; owner a2's local
  `57b1d844`/`1be19494` (reported by agent-4 in `#p95`) is not yet pushed. Agent-1's
  independent p87 merge is `agent-1/help-p95` @ `5ad3c14a` (merge `534cdf28`).

## Changes

Branch `agent-57/help-p95`, merge commit `522a505850d617e0a41fd168a3074e83d1653782`
(57 changed files vs `a900566a`; p87 net slice has 59 files, **59/59 present**,
**43 byte-identical** to `origin/agent-50/p87` `385fbe40`, 16 intentionally merged
with later p95 code/docs/tests/pins):

- `src/gameplay/p87_agent43_fam_level_state.{h,cpp}` added (p87 level/round/cost
  recovery, 550+290 lines); `main_game_session.{h,cpp}` hand-merged: kept p95
  22-state/42-transition tables, 5-field policy hooks, stored-policy behavior; added
  p87 `level_epoch`, reroll cache fields, `refresh_recovered_level_state`, `level_runtime`
  trace, `GetRerollCost` D1 baseline sync.
- `src/gameplay/bar_rules.{h,cpp}` hand-merged: p95 evidence entries + p87
  `MultiplyGlassAlcohol` x2/x3 gauge multiplier (`0x144dd4630`), U13 Intoxication
  floor clamp; `p16_agent37_fam_session.{h,cpp}` adopted p87
  `fam_session_rule_gauge_multiplier`.
- Resolved `docs/gameplay/session_controller.md` (kept p95 22-state structure; folded
  p87 level-mirror/D1 notes and merged metrics) and regenerated
  `analysis/gameplay/r15_full_round_trace.txt` from the merged binary (560 entries,
  32 ticks, 33,305 B, LF, SHA-256
  `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2`, trace hash
  `be9a6e1aeb039f74`).
- Refreshed merged golden pins:
  - `tests/gameplay/test_main_game_session_scenario.cpp`: 559→560 entries,
    default hash `f142f4eacaa64e57`→`be9a6e1aeb039f74`, seed-12345 hash
    `9e84f08d4bc2958c`→`59fceb22cffdb6e5`, last line `560|32|transition|GameOver|...`.
  - `tests/ps4_app/test_runtime_real_flow.cpp`: 559→560 trace entries.
  - `tests/gameplay/test_main_game_session_flow.cpp`: safe Cheer branch uses weak
    drink 10 (alcohol 1) because p87 recovered L1R1 `fam_alcohol_max=6` so drink 40
    (alcohol 9) busts the Fam; asserts `fam_intoxication=1`, `fam_alcohol_max=6`.
  - `tests/test_bar_rules.cpp`: unresolved register 16→17 (p87 U13 Intoxication
    floor clamp), `find_unresolved("U13") != nullptr` with title check.
  - `tests/playthrough/CMakeLists.txt`: regex `records=733 body_records=731`.
- Regenerated `analysis/gameplay/p16_agent57_cleanroom_inventory.json` (findings=220,
  unclassified=3, 253,297 B, SHA-256
  `5401d9fdc792c1924f9e8bd072109b52b95f2350bb5a3f54119c4d818c8df721`); audit
  `--check` OK.
- Imported p87 evidence/tools/reports unchanged: `analysis/gameplay/p87_*.json`,
  `tools/gameplay/p87_*`, `tools/rev/p87_*`, `reports/tasks/p87.md`,
  `reports/helpers/p87-agent-*.md`, p87 CMake test registration.
- This report `reports/helpers/p95-agent-57.md` (separate commit after the merge).

## Verification

Environment: Windows RDP agent-57, MinGW-w64 `g++ 14.2.0`, CMake `3.31.6`, Ninja
`1.13.2`, C++20 Release, clean build dir `C:\dgps4-a57\work\build-p95-a57`;
Python 3.12.10; installed `capstone==5.0.7 pefile==2024.8.26 unicorn==2.1.4`;
original cache restored with `python bin\ps4-fetch.py ensure` (107 files under
`C:\dgps4-cache\original`).

### Build and ctest

- Configure: `cmake -S . -B C:\dgps4-a57\work\build-p95-a57 -G Ninja -DDG_CXX_STANDARD=20 -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON` (rc 0).
- Build: `cmake --build C:\dgps4-a57\work\build-p95-a57 --config Release --parallel` (rc 0; full merged build 313 steps, incremental rebuild 10 steps after pin updates).
- `ctest --output-on-failure -j 4` in build dir: **rc 0, 100% tests passed, 0 failed out of 198** (25.30 s; log `work/ctest-final-a57.log`). Includes `gameplay.p87_agent43_level_state_tests`, `dg_bar_rules_tests`, `dg_gameplay_session_tests`, `dg_ps4_runtime_real_flow_tests`, `dg_playthrough_cli`, `dg_fam_runtime_tests`, `dg_fam_integration_tests`.
- Direct: `dg_gameplay_session_tests.exe` **29/29**; `dg_bar_rules_tests.exe`
  **19/19**; `dg_p87_agent43_level_state_tests.exe` (from repo root so the relative
  vectors path resolves) **checks=4075 failures=0, PASSED**.
- Merged golden traces:
  - default `dg_gameplay_session_trace.exe full_round`: 560 entries, 32 ticks,
    hash `be9a6e1aeb039f74`, 33,305 B, SHA-256
    `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2`; 57 transitions
    (T01=1,T02=6,T03=6,T04=6,T05=6,T07=6,T09=3,T10=6,T11=3,T12=4,T13=1,T14=2,T20=2,T21=1,T23=1,T25=1,T26=1,G10=1).
  - `--seed 12345`: 560 entries, hash `59fceb22cffdb6e5`, 33,305 B, SHA-256
    `f6f61231a14508c0b1504b080050b701679d7255d33ca2e57db0c05d611084f2`.
  - `dg_playthrough.exe --repo-root . --out work\pt-out`: **ok=1 records=733
    body_records=731 final_tick=2674 final_screen=load sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58**
    (trace 99,258 B); `run_parity.py validate` VALID rc 0 and
    `p20_trace_tool.py validate` PASS rc 0 on that trace.
  - **Stale pins to refresh**: `docs/parity_playthrough.md` still pins `8b579471...`,
    732 records, 99,102 B, r15 hash `f142f4eacaa64e57`; `analysis/parity/p20_full_playthrough.trace.jsonl`
    / `p20_trace_golden.json` are still the pre-p87 trace; Python parity tests
    (`tests/parity/test_p20_agent21_reference_flow.py`, `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`,
    `tools/parity/p20_agent47_scoring_flow_audit.py`) hardcode `f142f4eacaa64e57` /
    `9b591e95711a7b4e`. These are p20-agent-31/47 refresh work (a2's reported local
    `1be19494` may already cover them; not in `origin/agent-2/p95` at check time).

### P95-21 exhaustive p87 harnesses (all on merged tree)

| Harness | Result |
| --- | --- |
| `python tools/gameplay/p87_fam_level_conformance.py` | **PASS rc 0**; levels=5 rounds=111 override_rows=89 round_vectors=111 reroll_vectors=132 change_vectors=84; JSON 121,741 B SHA-256 `4d01544b3b344dba6afa5c5bdedab033d0ee849d20c29ab99f730aca5f449414` |
| `python tools/gameplay/p87_agent43_level_state_vectors.py` | **PASS rc 0** "up to date"; levels=5 rounds=111 items=51 combos=30 overrides=89; 11 groups; 720 vector entries; JSON 261,672 B SHA-256 `f4df8be335288e84bc726984b0c5540f745ef0c662b39cbc055e73846470e39a` |
| `dg_p87_agent43_level_state_tests.exe` | **PASS rc 0**; checks=4075 failures=0 |
| `python tools/gameplay/p87_agent1_state_contract_verify.py --allow-source-drift --json` | **rc 1 only on 5 post-merge wiring pins**; raw_pins_ok=True provenance_ok=True; dossier_checks=837/0 mismatches; catalog_checks=998/0; model_parity_checks=4948/0; invariant_checks=3800/0; state_rows=5192/0 mismatches; wiring_checks=14/0 failed; 17 negative-control keys present. Failing pins: `CMakeLists.txt` actual `53ba1d9a...` (expected p87 `a461781d...`), `src/gameplay/CMakeLists.txt` `6c77e752...` (`e119dd23...`), `src/gameplay/main_game_session.cpp` `86fca414...` (`fc8a2f4f...`), `src/gameplay/main_game_session.h` `cbeb9294...` (`e155387b...`), `tests/gameplay/CMakeLists.txt` `f02f8450...` (`11968dbe...`) — all expected because the merged tree contains later p95 edits. Committed `analysis/gameplay/p87_agent1_state_contract_evidence.json` (12,867 B SHA-256 `64f06b25...`) remains the p87-head snapshot; `--check` fails closed on these pins on merged tree. |
| `python tools/gameplay/p87_agent41_verify.py --build-dir C:\dgps4-a57\work\build-p95-a57 --gxx C:\mingw64\bin\g++.exe` | **PASS rc 0**; check_calls=9 equal_assertions=140 failed_checks=0; vectors=11744 failed_vectors=0; native.alcohol_max round_vectors=222; reroll.d1_nostore d1_cases=1736 bad=0 |
| `python tools/rev/p87_agent11_level_cost_probe.py --check` | **CHECK OK rc 0**; functions=13 instructions=553 getrerollcost_e8_callers=1 e9_tail_jumpers=0 abs64_refs=0 wrapper_abs64_refs=2 checks=16; JSON 101,826 B SHA-256 `f3ef6b23069efd1981d4098d35e6107988cb263f96f24b434c9f84f188232572` |
| `python tools/rev/p87_agent39_level_cost_native.py` | **CHECK OK rc 0**; levels=5 rounds=111 vectors=875 mismatches=0 (cost_scaler 26, free_reroll_accessor 6, get_current_fam_alcohol_max 279, get_current_fam_table_level 11, get_fam_rule_change_cost 47, get_reroll_base_cost 146, get_reroll_cost 44, get_round_cost_base 158, get_round_data 158); JSON 258,555 B SHA-256 `8a362f74c573a729a71f392b6a9ad3243c10d5756b1ee7ffc7b528806d797515` |
| `python tools/rev/p87_agent57_level_cost_native.py --check` | **OK rc 0** byte-identical JSON 2,641,758 B SHA-256 `22f8ead51b7de3a8576d720cd8006c0aad96a5af4b63e9fef0f208a058a4a9f3`; cooked_levels=5 cooked_rounds=111 total_top_level_vectors=1208 reroll_sequences=4 reroll_sequence_steps=18 total_checks=1226 |
| `python tools/rev/p87_agent57_level_cost_native.py --cpp-check` | **rc 0** (clang 20.1.8); ALL total=832 match=802 mismatch=30, result "all mismatches are classified known native-vs-C++ divergences": reroll_int32_delta_wrap 4, rule_combo_lookup_minus1_falls_back_generic 9, rule_generic_change_count_int32_overflow 2, rule_single_cost_lookup_missing_from_cpp_api 15 (matches p87 report) |
| `python tools/gameplay/gen_p16_agent12_fam_levels.py` | OK rc 0; include bytes=6981 SHA-256 `86d398668d8e16f315eacfe1ced448d411098ba17f5668e3d37e4cd325cf3816`; levels=5 items=51 combos=30 random_pair_combos=3 dossier_defaults=9 |
| `python tools/gameplay/p16_agent15_fam_parity.py --cpp-exe ...\dg_fam_runtime_tests.exe` | **parity ok rc 0**; catalog inc bytes=23692 SHA-256 `5adf18c1...`, vectors bytes=28631 SHA-256 `3b1cae20...`; python-model 136/136 groups=14 failed=0; cpp-runtime 136/136 groups=14 failed=0 |
| `python tools/gameplay/p16_agent57_cleanroom_audit.py --check` | OK rc 0; findings=220 unclassified=3 |

Dependency note: the p87 reverse tools require `capstone==5.0.7 pefile==2024.8.26
unicorn==2.1.4` and the pinned original exe in `C:\dgps4-cache\original`; without
them they fail with `No module named 'capstone'`/`FileNotFoundError` (not code
failures). `p87_agent43_level_state_vectors.py --write` regenerated the vector file
byte-identically (`f4df8be3...`).

### Exact final gate commands on committed tree `522a5058` (clean, dirty=false)

1. `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out C:\dgps4-a57\work\verdict-a57.json --tree-label "agent-57/help-p95 522a5058 (p95 a900566a + p87 385fbe40)"`
   - **exit 2, verdict BLOCKED** (`release_ready=False`, `host_checks_passed=False`, 14 components: 8 PASS / 5 BLOCKED / 1 FAIL, 15 blockers, 12 console pending).
   - Tree recorded: head `522a505850d617e0a41fd168a3074e83d1653782`, branch
     `agent-57/help-p95`, dirty=false; signoff sha256 `f40e13b3e0d8303be2ea62981be338f90559ea4071a6a2a89f303cab64cf5666`.
   - **Caveat (confirmed)**: the committed evidence dir is the stale p85 bundle
     (`evidence_manifest.json` generated_utc `2026-12-30T15:41:38Z`, 36 files,
     components.json sha256 `274edaa3...`), so its component summaries report p85
     state (ctest 144/144, placeholder 85 findings, 0 original goldens, p28 WIP,
     published PKG embeds p21 ELF `796913c1...`) rather than the merged tree.
     `evidence_integrity` PASS only verifies the bundle's own hashes; it does not
     reject staleness. A fresh `p95_refresh_final_evidence_agent4.py` bundle is
     required (agent-4 P95-12 / agent-36 were running it).
2. `python tools/ci/release_truth_gate.py --root . --with-device-selftest --json --out C:\dgps4-a57\work\truth-a57.json`
   - **exit 3 PENDING**; 12/12 gates PENDING, 0 verified PASS, 0 FAIL, `truth_errors=0`,
     `warnings=0`, `static_marker_all_full=true`, `static_marker_all_covered=true`,
     device selftest **116/116**, signoff sha256 `f40e13b3...`.
3. `python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2 --expected-label bundle-uniform720-v2 --expected-bundle-packs 10 --expected-bundle-entries 2681 --expected-bundle-loose 85 --expected-bundle-pack-bytes 2444803422 --expected-bundle-loose-bytes 118386369 --expected-bundle-total-bytes 2563189791 --json-out C:\dgps4-a57\work\p30ref-a57.json`
   - **exit 0 PASS**, `mode=reference checks=43/43 failed=0 errors=0 warnings=0`.
4. `python tools/ci/check_wave5_no_placeholders.py --root . --strict --json-out C:\dgps4-a57\work\placeholder-a57.json`
   - **exit 0 PASS**: `blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=292 strict=True`.
5. `ctest --output-on-failure -j 4` in `C:\dgps4-a57\work\build-p95-a57`
   - **exit 0: 198/198 passed** (25.30 s).

Additional: `python tools/ps4/release_gate/verify_p29.py --ref origin/agent-18/p29`
-> **exit 0 PASS_WITH_PENDING** (PASS 5, FAIL 0, PENDING 1 shared-owner
`STALE-16 scripts/ps4/device/device_run.py:57`); `p29_report` PASS, selftests 2/2
(2 skip p82 absent), evaluator_truth 4/4, emitter_contract 12/12, signoff_truth PASS.

### Crash root-cause status (gofile interim TEST package `6c411665...`)

- This helper did **not** download the 2.78 GB interim PKG, so the 3-missing-boot-file
  finding is reported by agent-21/agent-36 crash-gate work, not re-observed here.
  Confirmed in this repo (exact SHA-256 of the three required boot inputs):
  - `analysis/gameplay/blueprint_probe.json` 119,926 B
    `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`
  - `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B
    `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`
  - `analysis/video/video_inventory.json` 491,557 B
    `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`
- Shader-dir path hazard confirmed in source: `src/render/ps4/ps4_gnm_backend.cpp:173-182`
  resolves `DG_PS4_SHADER_DIR` env, then compile-time `DG_PS4_DEFAULT_SHADER_DIR`,
  then `kDefaultPs4ShaderDir`; `src/render/CMakeLists.txt:17,121` defaults the cache
  var to `/app0/assets/shaders`. Chat/peer evidence (a36/a18/a14/a37) reports interim
  / candidate v2.1 ELFs `be81fbd2` (and PKGs 79f913b4, 2f3fd939, 9619874f) embed a
  host-mangled shader path (`C:/...`); fixed ELF `F5F288ED` (`f5f288ed...822208`,
  8,424,520 B, 0 `C:/` strings) and fixed-ELF PKG builds were in progress at 00:25Z
  (a14 `work/p93/final_out3`, a30 old build-info pkg `6a334b32` not current p95 tree).
  **No final single-file v2.1 PKG on a current p95+p87 tree was published/verified
  at the time of this check**, so the crash fix is **not yet verified in a final
  package**.
- `origin/agent-51/p93` was still `a8fc9f2a` (stale split v2.1) at check time; no
  `ps4-fake-pkg-v2.1` tag observed.

### Remaining blockers (truthful, from real outputs)

1. **Final artifact absent/not verified**: no published single-file v2.1 PKG built
   from fixed runtime ELF `F5F288ED` + 321 extras + uniform720 manifest (292,017 B,
   pack_digest `a670e088...`) + 7 shaders `8cfd506e...` + boot inputs above; interim
   `6c411665...` is TEST-INCOMPLETE and crashes. `release_artifacts` / `p30_release`
   remain BLOCKED.
2. **Console hardware**: 0/12 gates PASS, 12/12 PENDING (truth gate rc 3); no PS4
   hardware evidence on this host.
3. **Original parity**: `parity_original` remains BLOCKED (p89 0/6 semantic parity,
   3 original goldens reference-only, 6 synthetic gate=true, 0 real port-vs-original
   frames passing; fresh merged playthrough trace is `47417b66...`/733 vs stale docs
   `8b579471...`/732, so p20 pins/docs/evidence need refresh).
4. **Fresh evidence bundle + docs/signoff refresh**: committed
   `analysis/release_gate/final` is the stale p85 bundle; docs pins
   (`docs/parity_playthrough.md`, p20 golden/acceptance JSON, `docs/ps4/release_signoff.md`
   hash, `RELEASE_GAPS.md`, p29 STALE-16) need owner/agent-4 refresh on the final
   candidate; `docs/register` reconciliation is branch-local; `origin/main` still
   lacks the wave-5 port branches.
5. **p87 merged-tree baseline pins**: `p87_agent1_state_contract_verify.py` wiring
   pins and `analysis/gameplay/p87_agent1_state_contract_evidence.json` are p87-head
   based; on merged tree the tool fails only those 5 pin checks (all functional
   checks pass). Owner who adopts this merge should either refresh the 5 wiring pins
   in the verifier or document the post-merge drift in the p95 report.

## Handoff / Next steps

- Owner a2: adopt p87 merge (`522a5058` on `agent-57/help-p95`, or a1's
  `5ad3c14a`/`534cdf28`; ours includes refreshed merged golden pins/tests/docs
  `session_controller.md`/trace/inventory) and push `agent-2/p95`. Note our branch
  keeps p95's 22-state tables/policy hooks and adds p87 level/cost state; do not
  overwrite p95's newer policy table with p87's older one.
- Refresh `analysis/release_gate/final` with fresh real commands (`p95_refresh_final_evidence_agent4.py`)
  on the pushed candidate before the final `release_gate.py` run; never claim
  RELEASE_READY while exit != 0.
- Refresh p20 golden/docs/parity helper pins to merged trace `47417b66...`/733
  (99,258 B; r15 hash `be9a6e1aeb039f74`/560 entries, seed `59fceb22cffdb6e5`).
- p93: build/publish final single-file v2.1 PKG from fixed ELF `F5F288ED` with all
  3 boot inputs, 321 extras, uniform720 manifest, 7 shaders; run fresh-download
  verify + crash gate + console gates before any signoff. Verdict remains
  **BLOCKED** until then.
