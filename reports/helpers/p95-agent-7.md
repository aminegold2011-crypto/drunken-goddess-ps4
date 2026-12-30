# p95 — Final release-gate rerun & truthful signoff refresh (helper agent-7)

## Summary

**Verdict: BLOCKED (NOT release-ready).** I independently verified the latest pushed
candidate `origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b`
(2026-12-30 19:30:02 +0000) on a clean disposable worktree (`wt/cand4`). The candidate
now merges p90 `ca30da087e361b2885922a10c123b893b5d30627`, p20
`4838870172f38f0925c02722a5799bccef1c88cc`, p93
`a8fc9f2a99a2a44a6eb0f12235395ec40e551abf` and p88
`b9c4a2427139fa1deb8a254f97e8cb8e217a3a86`. The strict placeholder gate now passes
(0 blockers / 0 warnings / 0 findings), but a fresh final evidence refresh still gives
`release_gate.py` **exit 2, status BLOCKED, 19 blockers**, with **0/12 console hardware
gates PASS (12 PENDING, 0 FAIL)**.

Two additional material gaps were found beyond the owner's previous bundle:

- A fresh deterministic `dg_playthrough` run on `a900566a` produces trace sha256
  `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`, which **FAILS**
  `p20_trace_tool.py check-golden` against the committed golden `8b579471...`
  (`GameData.sav` shrinks 5,752 -> 4,623 bytes; three trace lines differ). The committed
  p20 trace/golden and `docs/parity_playthrough.md` are stale for the merged candidate.
- The p93 final ELF/PKG evidence still names an ELF built from old base `6d4211a6` +
  integration `ef7b95f4` (p95 base `44401792`), not from `a900566a`; no remote v2.1 tag
  exists, `reports/tasks/p93.md` and `reports/tasks/p95.md` are absent on the candidate,
  and the committed `analysis/release_gate/final/` bundle is still the stale
  `2026-12-30T15:41:38Z` bundle.

Release truth therefore remains **BLOCKED / console-PENDING**; only an exit 0 from
`release_gate.py` would permit `RELEASE_READY`.

## Findings

1. **Candidate integration state (`a900566a`).**
   - First-parent recent commits: `a900566a` (import helper-a4 refresh tool + tests),
     `dc1c4bb4` (route frames through unified GNM presenter after p90 cleanup),
     `db92c2aa` (drop removed placeholder_quads assertions), `05d60a80` (merge p90
     `ca30da08`), `3edcbbbf` (merge p20 `4838870`), `7ffbe084` (merge p93 `a8fc9f2`),
     `a87c2015` (merge p88 `b9c4a242`).
   - `reports/tasks/p95.md` is **ABSENT**; `reports/tasks/p93.md` is **ABSENT**;
     `reports/tasks/p20.md` and `reports/tasks/p90.md` are present.
   - The candidate's committed `analysis/release_gate/final/components.json` is stale
     (`generated_utc=2026-12-30T15:41:38Z`) and still lists `no_placeholder FAIL` and
     `p28_runtime BLOCKED (4 blockers)`; it was not refreshed on `a900566a`.

2. **Fresh final evidence refresh on clean `a900566a` (helper-a4 tool).**
   Command run in `wt/cand4` (tree clean at start):
   `python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py --repo-root C:\dgps4-a7\wt\cand4 --out-dir analysis/release_gate/final --tree-label "p95-a900566a" --build-dir C:\dgps4-a7\build_a7_cand4 --run-gate --verdict-out C:\dgps4-a7\a7_cand4_fresh_verdict.json`
   - `tree head=a900566a... dirty_at_start=False`; build `rc=0`, 655 steps;
     **ctest 197/197 passed** (`failed=0`, `rc=0`, 585.281 s).
   - `host_build_tests` **FAIL** (2 blockers): `p34_python_tests 46/47` (failing
     `test_source_hash_matches_current_source`: hash mismatch `80db1c7b...` vs
     `7179a4b9...`), and `validate_repo.py --quick` rc=1 (25 passed / 7 failed /
     13 skipped / 45 total; failed ids: `json-files`, `asset-pipeline-gate`,
     `asset-pipeline-unittest`, `repo-hygiene-tests`, `repo-hygiene-audit`,
     `parity-harness-tests`, `placeholder-gate`; 5 unexpected after excluding the two
     known hygiene ids).
   - Component statuses: `evidence_integrity PASS` (43 files anchored),
     `host_build_tests FAIL`, `release_artifacts BLOCKED` (2), `parity_original BLOCKED`
     (2), `no_placeholder PASS` (0 findings, 290 files), `device_evaluator_machinery PASS`,
     `signoff_truth PASS`, `release_pipeline PASS`, `p28_runtime BLOCKED` (1),
     `p29_device_markers FAIL` (1), `p30_release BLOCKED` (3),
     `p31_hardware_attempt PASS`, `p34_performance FAIL` (1), `docs_claims BLOCKED` (7).
   - **Verdict: BLOCKED, exit 2, 19 blockers**, `release_ready=False`,
     `host_checks_passed=False`, console gates **pass=0 / pending=12 / fail=0**.
   - Specific blockers include: all 12 hardware gates pending; no independently
     re-verified published v2.1 PKG/bundle with final candidate runtime; parity gate
     `rc=1 pass=False` with `ORIGINAL_PARITY_GAP`; p28 `entry_has_console_command_support`
     (ps4_entry.cpp lacks `console-commands-check`/`simulate-fatal` tokens); p29
     `verify_p29.py` FAIL (`docs_stale_contract`: STALE-10 and STALE-11 in
     `docs/ps4/release_signoff.md:71,50`, STALE-13 in `docs/ps4/runtime_constraints.md:10`,
     shared-owner STALE-16 PENDING); docs_claims `WAVE5_NOT_ON_TREE`,
     `OPEN_GAPS_ON_MAIN` (66 placeholder/unknown items, 11 partial subsystems),
     `HARDWARE_PENDING`, release-gaps reconciliation baseline drift, parity criterion
     unmet, `wave5_deliverables_merged_on_tree=false`.
   - Fresh verdict JSON: `C:\dgps4-a7\a7_cand4_fresh_verdict.json`, sha256
     `a1f6a65d5450599f20631cabf4b485f7e3f557c4c808a9edc442abe4e365ddc8`. Refreshed
     `components.json` sha256 `787a818714acb01a328441f7aef8268782ea6291b7083f162805345248809529`;
     `evidence_manifest.json` sha256
     `0275d71165d283c109205ca5141f256c221673926413fd045906e5edc5acd033`.
   - The refresh wrote only `analysis/release_gate/final/*` inside the disposable local
     worktree; no tracked source files were changed (the gate's `tree.dirty=true` reflects
     that generated bundle, with `dirty_at_start=False`).

3. **Fresh p20 golden reproducibility failure on `a900566a`.**
   - Committed `analysis/parity/p20_full_playthrough.trace.jsonl` is 99,102 bytes / 732
     records, sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`;
     committed `p20_trace_golden.json` is 2,595 bytes, sha256
     `48d7869389cc875c0ee6634ab586535c903063040b4636927e3c3acf165bee76`. Both
     `p20_trace_tool.py validate` and `check-golden` PASS on the committed files.
   - Fresh runs of the candidate-built `build_a7_cand4\bin\dg_playthrough.exe`
     (`--repo-root C:\dgps4-a7\wt\cand4 --out ... --trace ... --summary ...`) were run
     twice and were byte-identical: exit 0, `ok=1 records=732 body_records=730
     final_tick=2674 final_screen=load`, sha256
     `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`, 99,102 bytes.
   - `p20_trace_tool.py check-golden --trace <fresh> --golden analysis\parity\p20_trace_golden.json`
     **FAILS exit 1**:
     `ERROR trace_sha256: golden='8b579471...' actual='3dc12fa8...'` and
     `ERROR save_load: digest/matches differ from golden`.
   - Diff vs committed trace: lines **724, 728, 732** only. Save records change
     `7a3a1ba2acc0... / 5752 B` -> `7d65aa3294a2... / 4623 B`; summary
     `save_profile_bytes 5752 -> 4623`, `save_profile_sha256 7a3a1ba2... -> 7d65aa32...`.
   - Cause: the candidate's p95 lineage (commit `ed674676`, "p16 search") retains the
     recovered placement path in `src/gameplay/search_runtime.cpp` /
     `src/gameplay/search_native_placement.*`, while p20's committed golden was generated
     on p20 tip `4838870` before merging with that newer search runtime. The merge kept
     the newer search code but not a regenerated trace/golden/docs.
   - `tests/playthrough/CMakeLists.txt` `dg_playthrough_cli` only checks
     `PASS_REGULAR_EXPRESSION "ok=1 records=732 body_records=730 .* final_screen=load"`
     and does not run `check-golden`, so ctest 197/197 passes despite the stale golden.
     `docs/parity_playthrough.md` still documents 5752 bytes / `7a3a1ba2...` / `8b579471...`.

4. **p93 release artifacts are not from the candidate tree.**
   - `reports/evidence/p93/final_elf_build_info.json`: ELF
     `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`, 8,424,520 bytes;
     `source_tree.base_commit = 6d4211a677f80b335d576c0be6a12a5e36df1bd3`,
     `integration_commit = ef7b95f43dca79f0469ef2de3903aa1245cfa03c`, upstream p95 base
     `44401792`, plus `reports/evidence/p93/input_driven_entry_patch.diff`. This is not
     `a900566a` and does not include the p90/p20/p88 merges.
   - `reports/evidence/p93/verify_p30_release_v21_artifact.json`: PASS 161/161 for local
     PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,578,644,992 bytes, sha256
     `50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e` (local path
     `C:/dgps4-a51/v21/...`).
   - `git ls-remote --tags origin` shows only `ps4-fake-pkg-v1.0`, `ps4-fake-pkg-v2.0`,
     `bundle-uniform720-v1/v2`, `agent-state`, `originals` — no v2.1 tag. The gate's
     release_artifacts/p30 components remain BLOCKED because no published final-runtime
     v2.1 artifact was independently re-verified.

5. **Parity and hardware truth.**
   - `analysis/parity/p89_port_vs_original.json`: verdict `ORIGINAL_PARITY_GAP`;
     2 port replays vs 3 source=original goldens; exact-profile diffs 0/6 pass,
     runtime-profile diffs 0/6 pass, semantic matches 0/6, port screenshots 0 vs original
     66; original screens absent from port replays: `bar_round`, `cutscene`, `load`,
     `menu`, `pause`, `result`, `search`, `settings`.
   - `analysis/ui/runtime/p88_parity.json`: entries_total 66, entries_compared 57,
     full_frame_pass_entries 0, full_frame_fail_entries 57, ui_near_match_entries 4
     (`p49_boot_05_title`, `p49_late_03_probe_title2`, `p02_006_video_05`,
     `p02_139_title_after_save_b`).
   - Independent `release_truth_gate.py --root .` exits 3 with 12/12 console gates
     PENDING (0 PASS / 0 FAIL). No PS4 hardware run exists in this refresh.

6. **Delta from earlier candidate snapshots.** `7ffbe084` refreshed to BLOCKED with 20
   blockers (ctest 194/194, strict 44 blockers/36 warnings); `3edcbbbf` (p20 merge) ran
   ctest 197/197 and exposed the fresh-trace mismatch; `a900566a` (p90/p20/p88/p93 plus
   GNM presenter route and helper-a4 tool import) refreshes to BLOCKED with 19 blockers
   and strict PASS 0 findings. The imported refresh/final-gate Python tests pass
   (33 tests, `unittest`).

## Changes

- Added `reports/helpers/p95-agent-7.md` (this report) and
  `analysis/release_gate/p95_agent7/independent_audit.json` with the structured
  independent audit facts.
- No owner source, docs, tests, or reports were edited. Verification used clean local
  worktrees `C:\dgps4-a7\wt\cand4` and build directory `C:\dgps4-a7\build_a7_cand4`;
  the refreshed evidence bundle exists only uncommitted in that local worktree.

## Verification

Commands executed (PowerShell, `PYTHONIOENCODING=utf-8`):

```text
# clean checkout of candidate
git worktree add --detach C:\dgps4-a7\wt\cand4 origin/agent-2/p95
# static gates in wt/cand4
python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out "$env:TEMP\a7_cand4_placeholders.json"
  -> Summary: status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=290 strict=True
  -> RESULT: PASS (no wave-5 placeholder blockers)
python tools\ci\release_truth_gate.py --root .
  -> exit 3; 12 gates PENDING (0 PASS / 0 FAIL)
python tools\parity\run_parity.py validate-manifest
  -> VALID manifest=tools/parity/goldens/manifest.json entries=9 gate=6 sources={'original': 3, 'synthetic': 6} records=446 coverage_gaps=[]
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json
  -> PASS golden=p20.full_playthrough trace_sha256=8b579471... bytes=99102 records=732 (exit 0)
python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
  -> PASS trace=... sha256=8b579471... bytes=99102 records=732 source=port scenario=p20.full_playthrough

# fresh final evidence refresh (candidate helper-a4 tool)
python tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py --repo-root C:\dgps4-a7\wt\cand4 --out-dir analysis/release_gate/final --tree-label "p95-a900566a" --build-dir C:\dgps4-a7\build_a7_cand4 --run-gate --verdict-out C:\dgps4-a7\a7_cand4_fresh_verdict.json
  -> tree head=a900566a... dirty_at_start=False; build rc=0 steps=655
  -> ctest 197/197 passed failed=0 rc=0 duration=585.281s
  -> host_build_tests FAIL (p34 python 46/47; validate_repo.py --quick rc=1 25/7/13/45)
  -> evidence files=43; blockers=19; RELEASE GATE VERDICT: BLOCKED (exit 2)
  -> console gates: pass=0 pending=12 fail=0; release_ready=False host_checks_passed=False
  -> component statuses: evidence_integrity PASS; host_build_tests FAIL; release_artifacts BLOCKED; parity_original BLOCKED; no_placeholder PASS; device_evaluator_machinery PASS; signoff_truth PASS; release_pipeline PASS; p28_runtime BLOCKED; p29_device_markers FAIL; p30_release BLOCKED; p31_hardware_attempt PASS; p34_performance FAIL; docs_claims BLOCKED

# fresh playthrough on candidate build (two identical runs)
build_a7_cand4\bin\dg_playthrough.exe --repo-root C:\dgps4-a7\wt\cand4 --out C:\Users\RDP\AppData\Local\Temp\a7_cand4_run1 --trace ...\trace.jsonl --summary ...\summary.json
  -> ok=1 records=732 body_records=730 final_tick=2674 final_screen=load sha256=3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708 (exit 0, identical on run2)
python tools\parity\p20_trace_tool.py validate --trace C:\Users\RDP\AppData\Local\Temp\a7_cand4_run1\trace.jsonl
  -> PASS trace=trace.jsonl sha256=3dc12fa8... bytes=99102 records=732 source=port
python tools\parity\p20_trace_tool.py check-golden --trace C:\Users\RDP\AppData\Local\Temp\a7_cand4_run1\trace.jsonl --golden analysis\parity\p20_trace_golden.json
  -> FAIL exit 1: trace_sha256 golden=8b579471... actual=3dc12fa8...; save_load: digest/matches differ from golden

# imported helper tool tests
python -m unittest tests.ps4.test_p95_refresh_final_evidence_agent4 tests.ps4.test_p95_final_gate_rerun_agent4
  -> Ran 33 tests ... OK
```

Key hashes/artifacts:
- Candidate `a900566a502579624460917ada274978ec62195b`; p95 branch head checked at
  2026-12-30 19:53Z (no newer push during final verification).
- Fresh verdict JSON sha256 `a1f6a65d5450599f20631cabf4b485f7e3f557c4c808a9edc442abe4e365ddc8` (19 blockers).
- Committed p20 trace `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`;
  fresh candidate trace `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`.
- p93 ELF `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` (8,424,520 B);
  PKG v2.1 `50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e` (2,578,644,992 B).

## Handoff / Next steps

1. **p95 owner:** regenerate the p20 full playthrough trace/golden/docs from the final
   candidate build (two deterministic runs), update
   `analysis/parity/p20_full_playthrough.trace.jsonl`, `p20_trace_golden.json`, evidence
   hashes and `docs/parity_playthrough.md`, and add a `check-golden` ctest so a stale
   golden cannot pass via the CLI regex alone.
2. **p95 owner:** commit a fresh, clean-tree evidence bundle from the final candidate
   (not the stale 15:41:38Z bundle) and deliver `reports/tasks/p95.md`; fix
   `host_build_tests` (p34 source-hash evidence test and `validate_repo.py --quick`
   failures incl. json/asset-pipeline/parity-harness/placeholder-gate), p29 stale docs
   STALE-10/11/13 and shared STALE-16, p28 console-command tokens, and docs_claims
   reconciliation/baseline drift.
3. **p93 / p30:** rebuild the final ELF from the actual final candidate tree, add
   `reports/tasks/p93.md`, create/verify the final-runtime v2.1 package from that ELF,
   publish/tag it, and refresh `reports/evidence/p93/*` provenance so
   `release_artifacts`/`p30_release` can be evaluated honestly.
4. **Parity/original evidence:** close the `ORIGINAL_PARITY_GAP` (currently 0/6
   exact/runtime/semantic matches, 0 port screenshots vs 66 original) and replace the
   stale p20/p89 parity claims with candidate-reproducible evidence.
5. **Console:** obtain real on-device PS4 runs for all 12 PENDING hardware gates; until
   then every signoff must stay **BLOCKED / console-PENDING**. Only `release_gate.py`
   exiting 0 permits `RELEASE_READY`.
