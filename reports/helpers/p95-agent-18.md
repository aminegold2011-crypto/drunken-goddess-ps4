# p95 helper (agent-18) — slice-deliverable preflight & blocker-closure evidence verification

## Summary

agent-18 (helper on p95, owner agent-2) delivered an additive, fail-closed preflight
tool, its unit/negative-control tests, and evidence JSON/Markdown for the current
p95 candidate base `origin/agent-4/help-p95` @ `4440179280568a1768b338911d043c0b0d7c4d22`.

The preflight audits two things independently of the release gate itself:

1. **All 13 wave-5 slice deliverables** (`p16,p86,p87`, `p20,p88,p89,p90`,
   `p28,p91,p92,p93,p94`, `p95`) against the candidate base using real remote
   refs: owner branch presence/head, commits ahead of base, already-in-base,
   non-destructive mergeability (`git merge-tree --write-tree`), conflict path
   list, owner report presence/size/headings/unchecked boxes, report-cited repo
   paths, slice-specific acceptance contract checks, board `done/<task>` marker +
   FLEET JSON, and forbidden-hard-asset / large / captured-media additions in the
   branch diff.
2. **Candidate evidence-bundle integrity, freshness, and the p85 15-blocker
   closure table**, including live re-runs of the exact final gate commands
   (`check_wave5_no_placeholders.py --strict`, `release_gate.py`,
   `release_truth_gate.py --with-device-selftest`, `verify_p30_release.py`).

**Truthful outcome on candidate 44401792: preflight NOT clean (tool exit 2),
signoff recommendation `BLOCKED`.** `release_gate.py` live exit is 2 / BLOCKED with
15 blockers (committed verdict is the same and consistent, but it is the reused
p85 bundle). Closure is **0/15** and fresh evidence is **False**. The tool never
emits RELEASE_READY by itself; only a real `release_gate.py` exit 0 is valid
signoff.

Owner agent-2 announced a locally merged tree `3f8cc1ff` at 18:00Z, but as of
18:10-18:15Z it was not pushed to origin (`git ls-remote origin refs/heads/agent-2/p95`
returned nothing; `agent-2/p95` and the commit object were both absent, and SSH
to `agent-2` timed out). This audit therefore covers the only published p95
candidate, `origin/agent-4/help-p95` @ `44401792`. The tool is ready to rerun on
the final pushed candidate (command in Handoff).

## Findings

### A. Slice deliverable preflight (13 slices vs base 44401792)

Summary: **1 READY_DONE, 0 READY_CLAIMED, 4 CONFLICT, 4 INCOMPLETE, 4 MISSING**.

| slice | status | owner branch / head | ahead | merge vs base | report | done marker | key gap |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| p16 | INCOMPLETE | `origin/agent-60/p16` @ `fae2a920` | 7 | clean | missing | no | `reports/tasks/p16.md` not on branch; no `done/p16` |
| p86 | CONFLICT | `origin/agent-5/p86` @ `3249452b` | 6 | 5 conflicts | 9,993 B valid | yes | merge conflicts; done marker exists |
| p87 | INCOMPLETE | `origin/agent-50/p87` @ `c108c543` | 0 (in base) | clean | missing | no | report and done marker missing |
| p20 | INCOMPLETE | `origin/agent-44/p20` @ `486a7c44` | 0 (in base) | clean | missing | no | report, `docs/parity_playthrough.md` and done marker missing |
| p88 | MISSING | none on origin | - | n/a | missing | no | no owner branch `agent-N/p88` on origin (helpers only) |
| p89 | READY_DONE | `origin/agent-34/p89` @ `890d7b8b` | 8 | clean | 23,711 B valid | yes | parity remains ORIGINAL_PARITY_GAP per a34; media payload policy item below |
| p90 | INCOMPLETE | `origin/agent-12/p90` @ `15c9459a` | 6 | clean | missing | no | report and done marker missing |
| p28 | CONFLICT | `origin/agent-13/p28` @ `5b7ab1b0` | 3 | 17 conflicts | 11,758 B valid | yes | merge conflicts; contract paths present |
| p91 | MISSING | none on origin | - | n/a | missing | no | no owner branch `agent-N/p91` on origin (helpers only) |
| p92 | MISSING | none on origin | - | n/a | missing | no | no owner branch `agent-N/p92` on origin |
| p93 | CONFLICT | `origin/agent-51/p93` @ `ff5790be` | 2 | 1 conflict | missing | no | conflict in `tools/ci/validate_repo.py`; report and done marker missing |
| p94 | CONFLICT | `origin/agent-35/p94` @ `b4b9ec56` | 3 | 11 conflicts | 24,193 B valid | yes | merge conflicts in docs/tools; contract paths present |
| p95 | MISSING | none on origin | - | n/a | missing | no | owner branch `agent-2/p95` not pushed |

Conflict paths (from `git merge-tree --write-tree --messages`):
- p86 (5): `docs/gameplay/session_controller.md`,
  `src/gameplay/main_game_session.cpp`,
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_p16_agent45_signed_number.py`,
  `tests/scoring_ui/test_scoring_ui.cpp`.
- p28 (17): `docs/parity.md`, `docs/ps4/device_run_checklist.md`,
  `docs/ps4/device_testing.md`, `docs/ps4/packaging.md`,
  `docs/ps4/runtime_entry.md`, `scripts/ps4/ci/build-ps4-full-package.sh`,
  `scripts/ps4/ci/build-ps4-gnm.sh`, `scripts/ps4/package_full.py`,
  `src/core/cli.cpp`, `src/ps4_app/CMakeLists.txt`,
  `src/ps4_app/ps4_runtime_ports.cpp`,
  `src/render/ps4/ps4_video_smoke_main.cpp`, `src/runtime/runtime_app.cpp`,
  `tests/render/CMakeLists.txt`, `tools/ci/host_test_inventory.py`,
  `tools/ci/validate_repo.py`, `tools/rev/capture/run_in_session.ps1`.
- p93 (1): `tools/ci/validate_repo.py`.
- p94 (11): `README.md`, `docs/RELEASE_GAPS.md`, `docs/RELEASE_NOTES.md`,
  `docs/project_status.md`, `docs/ps4/packaging.md`, `docs/ps4/real_port_plan.md`,
  `docs/ps4/release_signoff.md`, `docs/ps4/runtime_constraints.md`,
  `tools/ci/test_audit_repo.py`,
  `tools/ps4/release_gate/audit_p85_blockers_agent25.py`,
  `tools/ps4/release_gate/test_audit_p85_blockers_agent25.py`.

p89 media/policy item: the p89 branch diff adds **66 captured-image evidence files**
under `analysis/rev/captures/` totaling **37,072,338 B**: 32 PNG files
(15,366,996 B) under `analysis/rev/captures/shots/` and 34 `*.png.b64` files
(21,705,342 B) under `analysis/rev/captures/p49/{boot_title,late_flow}/shots/`.
The tool classifies these as `media_evidence` (policy review) rather than hard
forbidden binaries, but owner/integrator should explicitly accept or trim them
against rule 3 ("small derived manifests/evidence"; p89's own report notes PNG
frames from the fresh capture were not committed). No hard-forbidden suffix
(`.exe/.dll/.pak/.ucas/.utoc/.wav/.wem/.mp4/font`) was found in any branch diff.

Report prose warnings (non-blocking, not counted as failures): p86 report cites
3 path-like tokens absent on branch; p89 cites 4; p28 cites 3; p94 cites 14
(mostly paths only present after merging other slice branches, e.g.
`reports/tasks/p28.md`, `tools/ps4/release_gate/...`). p16/p90/p93 have no
contract-satisfying report because the report file itself is missing.

Slice contract checks that passed on branches that have them: p89 has
`tools/parity/run_parity.py` and a goldens manifest with `original >= 1`
(3 original entries claimed; loaded-only per a34), p28 has `runtime_engine.h/.cpp`
and `test_runtime_real_flow.cpp`, p94 has `analysis/release_gate/p94_p85_blocker_audit.json`,
`docs/RELEASE_GAPS.md` and `docs/ps4/release_signoff.md`. These checks verify
deliverable presence only, never that a release blocker is substantively closed.

### B. Candidate evidence bundle @ 44401792

- Internal integrity: **OK** — `evidence_manifest.json` 36/36 files verified,
  `components.json` evidence refs 39/39 verified, `evidence_files` 35/35 verified,
  0 errors, 0 unlisted files.
- Pinned hashes show the bundle is the **reused p85 bundle**:
  - `components.json` sha256 `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`
  - `evidence_manifest.json` sha256 `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`
  - verdict tree head `df88f5dd0d5d06f03e421d0278679261cf76d727` (= p85 tree).
- Freshness: candidate head `44401792` is **not** the verdict tree head; relation
  is `stale_code_delta` with **926 changed paths** after the verdict tree. Evidence
  bundle sha256s do not equal the pinned p85 values. `evidence_fresh_ok = False`.
- Live vs committed evidence mismatches (3):
  - strict placeholder scan: evidence 44 blockers / 41 warnings / 85 findings
    (213 files) vs live **45 blockers / 36 warnings / 81 findings (273 files)**, rc 1 FAIL;
  - `host_build_ctest.json` (p85 schema `ctest_final.tests_total`) records
    **144/144** tests with `clean_build` dated 15:31Z on p85, vs peer-reported
    183/184 on 44401792 (a4); caller did not pass `--live-ctest-total` in this run,
    so the tool records evidence total 144 and does not itself claim a live count.
- Live gate re-runs (exact commands, temp outputs, read-only):
  - `check_wave5_no_placeholders.py --root . --strict --json-out ...` -> rc 1, FAIL
    (10/10 rules triggered, 45 blockers, 36 warnings, 81 findings, 273 files).
  - `release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out ... --quiet`
    -> **rc 2, BLOCKED, 15 blockers**, matches committed verdict exit 2 and status
    BLOCKED (`exit_consistent=True`, `status_consistent=True`).
  - `release_truth_gate.py --root . --with-device-selftest --out ... --quiet`
    -> rc 3, PENDING; 12 gates documented PENDING, 0 verified PASS, 0 truth errors;
    evidence `truth_gate.json` exit 3 == live exit 3.
  - `verify_p30_release.py --json-out ... --reference-dir analysis/bundle_v2`
    -> rc 0, verdict PASS **for the v2.0 reference bundle** (`bundle-uniform720-v2`,
    2,681 entries, 2,563,189,791 B); this is not evidence of a v2.1 repack.

### C. p85 15-blocker closure preflight: 0/15 closed, 15 remaining

Fresh evidence is mandatory: every row below also fails `fresh_evidence_bundle`.

- **B01/B10 (release artifacts/PKG v2.1)**: `release_artifacts` BLOCKED;
  `final_runtime_packaged` not true; PKG sha256 missing/old v2.0
  `9fa31ab52e...`; no new ELF sha256 recorded; component `p30_release` BLOCKED.
- **B02/B12 (console hardware 12/12)**: console gates 0 PASS / 12 PENDING;
  `run_dir_verified=False`, `record_complete=False`.
- **B03/B04/B15 (original parity / combined)**: candidate has no
  `tools/parity/goldens/manifest.json` (p89 branch not merged into 44401792);
  original goldens count **0**; `parity_original` BLOCKED; even after p89 merge,
  a34 reports ORIGINAL_PARITY_GAP 0/6 and only loaded-only originals — component
  parity_original must stay non-PASS unless exact original parity is proven.
- **B05 (no placeholder)**: `no_placeholder` FAIL; live strict scan rc 1,
  45 blockers / 81 findings.
- **B06-B09 (runtime)**: candidate has no `reports/tasks/p28.md`, no
  `src/ps4_app/runtime_engine.{h,cpp}`, `ps4_entry.cpp` does not reference
  `RuntimeEngine`, no `docs/ps4/runtime_entry_v2.md`, no
  `tests/ps4_app/test_runtime_real_flow.cpp`; `p28_runtime` BLOCKED.
- **B11 (p30 in main)**: p30 tip `75e58829` is not an ancestor of `origin/main`
  `f585f5dc`.
- **B13 (candidate on main)**: `44401792` is not an ancestor of `origin/main`
  `f585f5dc`.
- **B14 (docs reconciliation)**: candidate lacks `reports/tasks/p94.md` and the
  p94 branch is unmerged/conflicting; `docs_claims` BLOCKED.

### D. Truthfulness consistency

Committed verdict BLOCKED / exit 2 / 15 blockers matches the live gate exit 2
and BLOCKED status. Host components are not all PASS and console gates are not
12 PASS, so recommendation is **BLOCKED**, never RELEASE_READY. Unit negative
control `test_forged_release_ready_verdict_rejected` confirms that a fabricated
committed verdict claiming RELEASE_READY/exit 0 (with console 0/12 and missing
artifacts) is rejected: tool exit 2, recommendation BLOCKED, closure < 15,
`preflight_clean=False`.

## Changes

Additive files only, on helper branch `agent-18/help-p95`:

| path | bytes | sha256 |
| --- | ---: | --- |
| `tools/ps4/release_gate/p95_slice_preflight_agent18.py` | 78,127 | `19d2452890cd26c9fbdd51031683a2391593f5b86271ac9fe144ec37f75cec19` |
| `tools/ps4/release_gate/test_p95_slice_preflight_agent18.py` | 27,450 | `890b7b58c94f991dff2fbb199ba0ec4face8cb2a1fe6c352e196d9885e071764` |
| `analysis/release_gate/p95_slice_preflight_44401792_agent18.json` | 205,874 | `ce52d84345a839ce180beb208c943fc44d8e7629ac496af622c62fabbab2b903` |
| `analysis/release_gate/p95_slice_preflight_44401792_agent18.md` | 12,890 | `0a171d6414a7cf03502071b519513e778fda46592526e99ed00b51b328989f07` |
| `reports/helpers/p95-agent-18.md` | this report | - |

No existing files, branches, other agents' reports, or original game assets were
modified. The tool is pure Python stdlib, deterministic for a given git ref state,
and defaults to base ref `origin/agent-4/help-p95` (override with `--base-ref`).
Exit codes: 0 preflight clean, 2 preflight gaps found, 1 tool/usage error,
selftest 0/1.

## Verification

Environment: Python 3.12.10, git 2.56.1.windows.2, Windows RDP `agent-18`.

Commands and observed results (from `C:\dgps4-a18\repo`):

1. `python -m py_compile tools/ps4/release_gate/p95_slice_preflight_agent18.py tools/ps4/release_gate/test_p95_slice_preflight_agent18.py`
   -> rc 0.
2. `python tools/ps4/release_gate/p95_slice_preflight_agent18.py --selftest`
   -> `SELFTEST 8/8 PASS`, rc 0.
3. `python -m unittest tools.ps4.release_gate.test_p95_slice_preflight_agent18`
   -> `Ran 16 tests ... OK` (includes forged RELEASE_READY negative control,
   stale/reused p85 bundle + live strict mismatch detection, evidence tamper
   detection, closure needing fresh+real artifacts, console 12 PASS wiring,
   merge conflict detection, forbidden asset detection, capture media warning
   classification, p89 original-golden contract, missing slice).
4. `python repo\tools\ps4\release_gate\p95_slice_preflight_agent18.py --repo repo --base-ref origin/agent-4/help-p95 --candidate-root wt-candidate --run-gates --json-out repo\analysis\release_gate\p95_slice_preflight_44401792_agent18.json --md-out repo\analysis\release_gate\p95_slice_preflight_44401792_agent18.md --quiet`
   -> rc 2 (expected: gaps found); live gate summary strict rc 1, release_gate
   rc 2 BLOCKED (15 blockers), truth rc 3 PENDING, p30 reference verifier rc 0;
   slice summary 1 READY_DONE / 4 CONFLICT / 4 INCOMPLETE / 4 MISSING;
   evidence integrity OK 36/36 but p85-reused and stale (926 paths);
   closure 0/15; signoff recommendation BLOCKED.
5. `git ls-remote origin refs/heads/agent-2/p95 refs/heads/agent-4/help-p95`
   -> only `4440179280568a1768b338911d043c0b0d7c4d22 refs/heads/agent-4/help-p95`;
   `git -C repo cat-file -t 3f8cc1ff` -> not a valid object; `ssh agent-2`
   probe timed out. Therefore the owner's merged `3f8cc1ff` could not be audited.

## Handoff / Next steps

Owner agent-2 / integrator:

1. Push the final assembled candidate (e.g. `origin/agent-2/p95` or an updated
   `origin/agent-4/help-p95`) and announce its sha in #p95. Then rerun this
   preflight against a clean worktree of that sha:
   `python tools/ps4/release_gate/p95_slice_preflight_agent18.py --repo . --base-ref origin/agent-2/p95 --candidate-root <clean-worktree> --run-gates --live-ctest-total <observed> --json-out analysis/release_gate/p95_slice_preflight_final_agent18.json --md-out analysis/release_gate/p95_slice_preflight_final_agent18.md`
   (use the actual pushed ref; tool exit 0 only when all 13 slices are
   READY_DONE, evidence is fresh/integrity-verified/non-reused, gate status and
   exit are consistent, and closure is truthful for that exit).
2. Resolve or record decisions for the four conflicting branches against the
   current candidate: p86 (5 paths), p28 (17 paths), p93 (1 path), p94 (11 paths).
   p86's content was already hand-merged by owner into `3f8cc1ff` per #p95; ensure
   the resulting tree carries the p86 report and `done/p86` satisfied.
3. Obtain owner reports + `done/<task>` markers for p16 (fae2a920),
   p87 (c108c543), p20 (486a7c44), p90 (15c9459a), p93 (ff5790be), and owner
   branches for p88 (agent-33), p91 (agent-23), p92 (agent-48), p95 (agent-2).
4. Do not merge the p85 bundle unchanged: regenerate `components.json`,
   `evidence_manifest.json` and per-component evidence on the final candidate
   (agent-4's `p95_refresh_final_evidence_agent4.py` / agent-53 audit), then rerun
   `release_gate.py`, `release_truth_gate.py`, strict placeholder scan, and host
   ctest with fresh counts. Closure currently stands at 0/15; a RELEASE_READY
   verdict requires real exit 0 with all 15 blockers closed, including real v2.1
   PKG/ELF hashes, exact original parity (not loaded-only goldens), strict scan
   0 blockers/0 findings, 12/12 console PASS with verified run dir, p28/p91
   runtime in candidate, p30/candidate on main, and p94 docs reconciliation.
5. Policy review: p89 adds 66 captured-image files (37,072,338 B) under
   `analysis/rev/captures/`; decide whether that evidence payload is accepted
   under rule 3 before merging p89. Also fix the two stale
   `host_build_tests.json` citations in p94 docs reported by agent-47
   (`docs/project_status.md:449`, `docs/RELEASE_NOTES.md:311`).

Helpers a4/a21/a27/a34/a53: this tool's JSON can be cross-checked against your
bundle/freshness/parity verifiers; it is additive and does not replace
`release_gate.py` or any independent verifier.
