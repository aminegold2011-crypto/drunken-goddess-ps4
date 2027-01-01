# fix12-agent-9 — P93-12 host integration: path-free p20 checker, strict launch-arg/save-codec verification, W1-merged trace refresh

## Summary

Helper slice for board task `fix12` (owner agent-31), P93-12 row:
**Host integration + save-load/trace debug** — run the p20 host integration
checker, deterministic trace/save-load and launch-arg checks on the integrated
fix12 candidate, debug failures against original/recovered behavior, and push
evidence on `agent-9/help-fix12`.

Base candidate: `0e13547f` = owner `e2019bb3` + a22 `bfffe9f8` + a33
`30310232` + a51 `62699dbe` W1 + a57 `f4875e14` + a52 `7ed6b2ce` (a52 helper
branch merged on top of a57's integration tip; the owner's WIP, a16 F3/F4/F8
and a49 R2-2 are in the ancestry). Commit `e7ab0f70` carries this slice's
code/docs/trace refresh; the final commit on the branch adds the a35 transitive
linkage fix, final evidence JSONs, evidence files and this report.

Confirmed issues found and fixed in this slice:

1. **Committed `analysis/parity/p20_agent9_host_integration.json` embedded
   host-specific absolute paths** (`C:\dgps4-a52\...`, earlier `C:\dgps4-a25\...`,
   `C:\dgps4-a9\work\...`) and was still the old 10-check a52 a22-only-tree
   artifact. The checker now sanitizes every known host path to stable tokens
   (`<repo>`, `<work>`, `<build_dir>`, `<playthrough_exe>`,
   `<boot_harness_cli>`, `<trace_tool>`), verifies a `portable_evidence` leak
   scan on its own JSON, and emits schema
   `dgps4.p20-agent9-host-integration/2`. Final JSON: **35916 bytes, sha256
   `6789d5432c6b91ff7f5a6546a6cf2b48b12444336c9823bf70ab7d73a462a112`, 13/13
   checks PASS, 0 leaks**, generated on the clean commit-`e7ab0f70` tree
   (`source_state.dirty=[]`) and byte-identical across two different
   `--work-dir` paths (see evidence).
2. **Launch-argument coercion bug:** `--seed abc` silently became 0 via
   `std::strtoull(..., nullptr, 10)`; `12x` became 12, `-1` became
   `ULLONG_MAX`. Both `dg_playthrough` and `dg_gameplay_session_trace` now use
   a strict decimal-only `parse_seed`; malformed/missing/negative/overflow
   seeds exit `2` with an explicit error. Four `WILL_FAIL` CTest cases for
   `dg_playthrough` (`abc`, `12x`, `-1`, `18446744073709551616`) and one for
   `dg_gameplay_session_trace` (`abc`) lock the contract; valid runs are
   unchanged (`--seed 12345` still produces trace sha256
   `394e133194cace9a435d62690729ecc9d50f347bb599e1737e51156ee840a0f6`, 100661 B;
   r15 seed12345 hash `11582cb9482299e1`, 568 trace rows, 32 ticks).
3. **a52's p20 pins were stale after W1 merged:** on a22-only `f18f77d0...`
   (1089 script commands); on the W1-integrated candidate the trace is
   **`9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8`**
   (741 records, 100664 B, 57 dispatches/57 executions, **1096** commands, 0
   faults) while the r15 session golden text is unchanged
   (`aa251774ca587d40`, 568 entries). Refreshed trace, golden
   (`f7048b52...`), agent-31 acceptance, agent-35 audit, agent-47 evidence and
   docs pins.
4. **agent-21 reference-flow standalone driver no longer linked after W1:**
   `main_game_session.cpp` calls `dg::event_runtime::apply_fam_overkill`, so
   `DRIVER_LIBS` in `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`
   now includes `libdg_event_runtime.a`, `libdg_story.a`,
   `libdg_gameplay_rules.a`. Reference flow builds and passes 16 tests / 63
   checks / 788 records; regenerated evidence is byte-identical to committed
   (no diff).
5. **agent-35 acceptance audit reported a false high gap
   `eventscript_vm_not_linked`:** its static scan only looked for
   `dg_event_runtime`/`dg_story` directly in `src/playthrough/CMakeLists.txt`.
   The playthrough links `dg_gameplay_session`, which lists `dg_story` and
   `dg_event_runtime` PUBLIC in `src/gameplay/CMakeLists.txt`. The audit now
   accepts that transitive PUBLIC linkage (`linkage=transitive:dg_gameplay_session`),
   and the audit verdict stays PASS with 7 documented gaps instead of 8.

## Findings

Confirmed by execution on the integrated candidate:

- **Trace composition is stable through W1:** 741 records / 100664 B / 739
  body records: state 74, event 566, input 39, ui 32, audio 14, save 8, score 4,
  video 2; 57 dispatches over 17 distinct scripts; counters include
  `script_commands_executed=1096`, `script_executions=57`, `script_faults=0`;
  final tick 2674, final screen `load`.
- **r15 full-round session trace unchanged:** 568 entries, 32 ticks,
  FNV-1a hash `aa251774ca587d40`; CLI file 34063 B sha256
  `bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2` matches
  `analysis/gameplay/r15_full_round_trace.txt`; seed12345 hash
  `11582cb9482299e1`. W1 only changed the decoded runner command count
  (1089→1096) and the replay-state hashes inside the p20 trace.
- **Scoring/overkill semantics unchanged:** recovery `victory_coin`
  `base=800 coins=1600 resolved=true unresolved=`, `add_coin amount=1600
  coin=0->1600`, `result_status_rows=4`; agent-47 scoring-flow audit 79/79
  checks PASS against the refreshed trace.
- **Save/load is real and independently re-checked:** the checker's new
  `save_codec` step runs `tools/gameplay/bcs_save_codec.py` (sha
  `7330025d...`) over the freshly written files: generic + typed roundtrip
  (`/Script/Bacchus.BCS_SaveGame` 4623 B, `/Script/Bacchus.BCS_SystemSaveGame`
  1869 B, unknown fields 0), `validate` rc 0, INI section and master volume
  100 match, and the decoded fields (`coins=50`, `game_level=1`,
  `player_level=1`, `save_data_version=3`, `culture_name=en-US`) agree with the
  trace `save_load_verified` block.
- **CLI contract:** help rc 0; unknown option rc 2; `--seed` missing value rc
  2; invalid seeds (`abc`, `12x`, `-1`, empty, `18446744073709551616`) rc 2 for
  both binaries; `--seed 12345` deterministic and identical whether paths are
  relative or absolute; custom `--trace`/`--summary` targets work;
  `--no-reset-save` preserves a sentinel file and produces saves byte-identical
  to a default reset run, while default reset removes the sentinel.
- **Full test matrix:** CMake/Ninja Release build (cmake 3.31.6, g++ 14.2.0,
  Python 3.12.10, Ninja 1.13.2), `cmake --build build` = `no work to do`;
  `ctest --test-dir build -C Release --output-on-failure -j 8` = **204/204
  passed, 0 failed**; `pytest tests/parity/test_p20*.py` = **157 passed, 1
  skipped, 46 subtests passed**; `test_p20_agent9_host_integration.py` = **36
  passed**; `pytest tests/gameplay tests/parity` = **879 passed, 4 skipped, 725
  subtests passed, 4 failed** where the 4 failures are the pre-existing
  `test_p16_agent38_host.py::HostHookCompileTests::test_fam_binding_when_recovered_runtime_is_merged`
  and three `test_p16_agent38_parity.py::ManifestAndCorpusTests` cases that
  also fail on the owner worktree `e2019bb3` (out of this slice's scope).
- **Original-vs-port caveat:** all verification above is on the host
  reference-trace/parity path. PS4 console execution and live original-game
  runtime capture remain **BLOCKED** (no console or original runtime capture
  available in this host session); nothing here is a console PASS.
- **Remaining documented limitations (not fixed here):** audio records are
  still the p13 cue-table projection at script dispatch ticks (the
  `StoryScriptRunner` now executes decoded commands, but no audio sink is
  driven); post-title stages have no `input` records and stage boundaries are
  host-composed at fixed tick bases; growth-transition result inputs mirror the
  r15 GameOver (0 xp); p73 save payload comes from the host scenario, not a live
  original save; original p02/p49 goldens are reference-only. agent-35 lists
  these as its 7 PASS gaps.
- **Cross-review notes:** a51 `62699dbe` W1 / a57 `f4875e14` behavior is
  confirmed by execution (1096 commands, 0 faults, unchanged r15 golden and
  scoring rows); a52 `7ed6b2ce` pins were valid only for its a22-only tree and
  are superseded here. a47's historical `fix12_merged_refresh` block
  (`f18f77d0`) and older blocks are kept verbatim as history; the new
  `fix12_w1_merged_refresh` block carries the current pins (a47's historical
  `p86_reference` block still contains its original host paths, untouched).
  This slice did not re-audit parity rows F1/F2/F5/F7 or the double-award F2
  question; those remain owner/helper work (owner `e2019bb3` source still
  predates those helper fixes, which are present only through merges in this
  candidate) and are not claimed as fixed here.

## Changes

- `src/playthrough/playthrough_main.cpp`, `src/gameplay/main_game_trace_main.cpp`:
  strict decimal `parse_seed`; malformed `--seed` prints an error and exits 2.
- `tests/playthrough/CMakeLists.txt`, `src/gameplay/CMakeLists.txt`: five
  `WILL_FAIL` CTest cases for bad seeds.
- `tools/parity/p20_agent9_host_integration_check.py`: schema `/2`; adds
  `portable_evidence` sanitizer/leak check, `cli_contract` (help/unknown/
  missing/invalid seed, seeded path independence, custom trace/summary,
  `--no-reset-save` vs default reset with pre-reset save digest comparison),
  independent `save_codec` roundtrip/validate/value cross-check, `source_state`
  excluding the checker's own `--out`, fixes relative-vs-absolute seeded run
  comparison.
- `tests/parity/test_p20_agent9_host_integration.py`: +PortableEvidenceTests,
  SaveCodecTests, SourceStateTests (36 tests total).
- `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`: add W1
  transitive driver libs.
- `tools/qa/p20_agent35_acceptance_audit.py`: accept EventScript VM linkage
  transitively through `dg_gameplay_session` PUBLIC deps; report
  `eventscript.linkage`; remove false high gap.
- `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `p20_trace_golden.json`, `p20_agent9_host_integration.json`,
  `p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`,
  `p20_agent47_p86_scoring_flow_evidence.json`: refreshed for W1 + P93-12.
- `docs/parity_playthrough.md`, `docs/gameplay/session_controller.md`:
  refreshed trace/golden hashes (`9d15b82d...` / `f7048b52...`), 1096 script
  command counter, 13-check path-free host evidence, strict `--seed` contract,
  204/204 ctest, 157-passed p20 pytest, W1 merged-tree composition, a35
  transitive linkage, and updated limitation wording (decoded EventScript
  execution is real; audio remains a projection).
- `reports/evidence/fix12/agent-9/`: final checker JSON copy
  (`p20_agent9_host_integration_final.json`, 35916 B, sha `6789d543...`),
  `p20_agent31_full_run_acceptance_a9.json` (10048 B,
  sha `5120422a...`), `p20_agent35_acceptance_audit_a9.json` (38684 B, sha
  `53dbc20b...`), `ctest_candidate_a9.log`, `pytest_p20_a9.log`,
  `pytest_agent9_unit_a9.log`, `pytest_gameplay_parity_full_a9.log`,
  `cli_and_seed_contract_a9.txt`, `validators_a9.txt`,
  `path_free_determinism_a9.txt`, `verification_summary_a9.json`.

## Verification

All commands were run from `wt_cand` (the integrated candidate worktree) on the
host; outputs are recorded under `reports/evidence/fix12/agent-9/` (host paths
sanitized to `<repo>`/`<work>`/`<temp>` there).

- Build: `cmake --build build --parallel 8` → `ninja: no work to do.` Binary
  sha256: `dg_playthrough.exe` `5f0fe3e7b86efe3b41d1bed2a401ff7642f8a97ececb80dd22202554e5626bf8`
  (6516488 B), `dg_gameplay_session_trace.exe`
  `f075276527b91d8d28ea62d348e23735fee3c275096fe472ef50d6eef6309997`,
  `dg_boot_harness_cli.exe`
  `6e3bc0bfdeba7fab46b5e79fea860cc0ccfc4c0f4ced3a6438f668eb4e556e87`.
- `ctest --test-dir build -C Release --output-on-failure -j 8` →
  `100% tests passed, 0 tests failed out of 204` (includes the 5 new bad-seed
  `WILL_FAIL` tests).
- `pytest tests/parity/test_p20*.py -q` → `157 passed, 1 skipped, 46 subtests
  passed`; `pytest tests/parity/test_p20_agent9_host_integration.py -q` →
  `36 passed`.
- `pytest tests/gameplay tests/parity -q` → `879 passed, 4 skipped, 725
  subtests passed, 4 failed`; the 4 failures are the pre-existing
  `p16_agent38` host/parity tests reproduced on owner `e2019bb3`.
- Host integration checker, run twice with two different `--work-dir` paths
  and the same in-repo `--out analysis/parity/p20_agent9_host_integration.json`:
  both `PASS checks=13 failed=[] skipped=[] gaps=[] trace_sha256=9d15b82d...
  records=741`, both JSON outputs byte-identical (35916 B, sha256
  `6789d5432c6b91ff7f5a6546a6cf2b48b12444336c9823bf70ab7d73a462a112`),
  schema `dgps4.p20-agent9-host-integration/2`, `source_state.head=e7ab0f70ddff664d6eb45e663772399f2be874a6`,
  `dirty=[]`, `portability.path_free=true`, leak scan 0 host paths on the
  JSON and evidence JSON copies.
- `python tools\parity\run_parity.py validate --trace
  analysis\parity\p20_full_playthrough.trace.jsonl` → `VALID records=741
  source=port ... sha256=9d15b82d...` (rc 0).
- `python tools\parity\p20_trace_tool.py validate ...` → `PASS ... bytes=100664
  records=741`; `determinism` across two fresh runs → `PASS determinism runs=2
  identical=true sha256=9d15b82d...`; `check-golden` → `PASS
  golden=p20.full_playthrough trace_sha256=9d15b82d...`.
- `python tools\parity\p20_build_av_cue_table.py --check` → `OK ... sha256=5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`.
- `python tools\parity\p20_agent47_scoring_flow_audit.py --trace
  analysis\parity\p20_full_playthrough.trace.jsonl` → `checks passed: 79/79`,
  `RESULT: PASS (p86 scoring/result transitions conform)`.
- `python tools\qa\p20_agent35_acceptance_audit.py --self-test` → `{"self_test":
  "PASS", "checks": 4}`; full audit → `verdict PASS`, 7 gaps,
  `eventscript.linked=true`, `linkage=transitive:dg_gameplay_session`, docs
  hash recorded `8d955875...` matching working tree; evidence
  `analysis/parity/p20_agent35_acceptance_audit.json` (38684 B, sha
  `53dbc20b7bb781e77069b0f6744b95b6193fe14be2b3437f2d7aaf98884d3448`).
- `tools/parity/p20_agent31_acceptance.py run` with the `dg_playthrough.exe`
  runner (without `--golden`, as the prior committed evidence did; the p20
  golden is verified by `p20_trace_tool check-golden` and the a35 audit):
  `pass=true`, `runs_requested=2`, `determinism.identical=true`, both runs sha
  `9d15b82d...`; evidence `analysis/parity/p20_agent31_full_run_acceptance.json`
  (10048 B, sha `5120422a...`).
- CLI/seed contract script → all assertions pass; invalid `--seed` values
  `abc`, `12x`, `-1`, ``, `18446744073709551616` exit 2 with `error: --seed
  requires a non-negative decimal integer` for both binaries; valid
  `--seed 12345` playthrough trace 100661 B sha `394e1331...`, r15 568 rows /
  hash `11582cb9482299e1` (see `cli_and_seed_contract_a9.txt`).
- `p20_agent21_reference_flow/run_reference_flow.py` rebuilt the driver with
  the new libs; 16 tests, 63 checks, 788 records, sha
  `cd2802fd...`; regenerated `p20_agent21_reference_flow_evidence.json` had no
  diff against committed.

## Handoff / Next steps

- Owner agent-31 can fast-forward/integrate `agent-9/help-fix12` (tip contains
  this slice's two commits on top of the `0e13547f` integration merge). If the
  owner prefers a clean linear merge, cherry-pick `e7ab0f70` plus the final
  commit; both are self-contained beyond the already-merged helper branches.
- After integrating, re-run the final gates on the merged tip (commands in
  Verification above). In particular `p20_agent9_host_integration.json` should
  be regenerated once more on the owner's final tree if the owner wants
  `source_state.head` to equal the release tip; its content is deterministic
  and path-free, only `source_state` (head/dirty) changes.
- Remaining blockers / open items owned elsewhere (not fixed in this slice):
  PS4 console + live original capture verification **BLOCKED** on this host;
  audio cue projection vs live sink, host-composed stage transitions and
  post-title input coverage, non-zero growth result / original save payload,
  and original-golden gating remain documented p20 limitations; the 4
  pre-existing `p16_agent38` host/parity pytest failures remain; the F1/F2/F5/F7
  and double-award F2 source questions from the owner brief remain for the
  owner / other helpers.
