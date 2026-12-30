# tam07 — Taming integration: CI/workflow hardening + overlay deletion support (agent-9 helper)

## Summary

Helper slice for `tam07` (owner agent-59), agreed in `#tam07` to avoid overlap
with agent-36/agent-52 (overlay content assembly) and tam03/tam06 (decompile
pipeline): harden MDRG `taming-ios.yml`, add optional overlay deletion support
to `scripts/taming/apply_taming_overlay.py`, verify workflow invariants and a
full pre-Unity CI simulation against export run `52770793666`, and provide a
read-only evidence collector for the eventual real Actions run.

Deliverable branch: `agent-9/help-tam07`. Bundle:
`taming/ci/tam07/` (`files/`, `patches/`, `baseline/`, `tools/`, `tests/`,
`evidence/`, `MANIFEST.json`, `README.md`).

Status: **local slice verified** (16/16 new unit tests, 31/31 tam06 regression
tests, workflow audit candidate 11/11 PASS vs baseline 5/10 FAIL, end-to-end
pre-Unity simulation PASS). **Real MDRG push + `taming-ios.yml` dispatch and
Unity compile remain BLOCKED/PENDING** — `PROJECT_TOKEN` is pull-only on MDRG
and the preflight gate still fails on 4 unrecovered IL-marker scripts.

## Findings

1. **MDRG access (confirmed via API, `evidence/mdrg-access-check.json`):**
   `PROJECT_TOKEN` has `pull=true` and `admin/maintain/push/triage=false` on
   `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS`; `GET
   /actions/workflows/474306483` confirms `taming-ios.yml` is active but
   `GET .../runs` returns `total_count=0`; `/actions/secrets` returns HTTP 403.
   No candidate branch can be pushed and no workflow dispatched by this agent.
2. **MDRG main baseline:** local clone at `4fcdb10` matched GitHub contents API
   hashes (`evidence/mdrg-main-file-hashes.json`): workflow 40339 B
   `c3fb1025...`, `apply_taming_overlay.py` 6771 B `e93dbab1...` — i.e. tam06's
   patched versions (not the older pre-tam06 files). Local Windows checkout
   had CRLF line endings; baseline copies and diffs were regenerated from LF
   git blobs so patch context and sha256 match upstream.
3. **Baseline workflow gaps (confirmed by audit):
   `evidence/workflow-invariants-baseline.json` fails 5/10 checks** —
   stale `export_run_id=52746669712` (failed old run), `overlay_revision=1`,
   broad Library cache fallbacks (`...-${EXPORT_RUN_ID}-` and
   `Library-Taming-iOS-${{ runner.arch }}-`) that defeat overlay cache
   invalidation, overlay+preflight combined into one step, and no deletion
   support in `apply_taming_overlay.py`.
4. **Deletion requirement:** tam05 replaces 3 `TextMeshPro_SRP_TMP_SDF-*.shader`
   stubs and their `.shader.meta` files with `.shadergraph` assets; the
   copy-only overlay applier cannot remove them. `tam05_manifest.json`
   `removed_files` lists exactly 6 paths. Note: the 3 `.meta` sha256 values in
   the tam05 manifest (`68dd6822...`, `207da43c...`, `c32799cc...`) differ from
   the actual run `52770793666` raw files (`357d88d9...`, `42da0172...`,
   `e4a8e401...`); shader bytes/sha match. Path-validated deletion is therefore
   correct and hash-agnostic.
5. **Export run refreshed:** decompile workflow `474119945` run `52770793666`
   at MDRG main `4fcdb10` completed `success` with artifacts
   `taming-unity-export` id `18248449635` (271,249,542 B) and `taming-scripts`
   id `18249781582` (3,030,339 B, sha256 `051a125b...`); workflow defaults
   point at this run.
6. **Preflight gate still blocks Unity:** after the complete current overlay
   (tam02 234 + tam04 94 curated + tam05 pre-baked) `verify_overlay.py` passes
   15/15, but `validate_taming_project.py` exits 1 with 1 error / 1 warning:
   4 raw hard-marker files (5 occurrences) —
   `ActionEntryButton.cs`, `ArinNextPanel.cs`,
   `Reception/Controllers/CommandExecutor.cs`, `WRMY/Lobby/HStatusPage.cs` —
   plus 2 false-positive dummy-shader warnings (`UI_HeartSaturation.shader`,
   `UI_Multiply.shader`). Splitting preflight into its own step makes this
   failure explicit before Unity install/import.

## Changes

All files are under `repo/taming/ci/tam07/` on branch `agent-9/help-tam07`
(plus this report). Nothing was pushed to MDRG and no `main` branch was touched.

- `files/.github/workflows/taming-ios.yml` (40821 B, sha256 `e5ff105a...`):
  - dispatch defaults/input+env updated: `export_run_id=52770793666`,
    `overlay_revision=2`;
  - Library cache `restore-keys` limited to
    `Library-Taming-iOS-${{ runner.arch }}-${{ env.EXPORT_RUN_ID }}-ov${{ env.OVERLAY_REVISION }}-`
    (removed cross-export and cross-overlay fallbacks);
  - split `Apply Taming repair overlay` (apply only) and new
    `Validate Taming project preflight` step (`validate_taming_project.py
    --json-out project-preflight.json | tee preflight.log`) before Unity
    credentials/install/import; both keep `set -euo pipefail`;
  - job summary now includes deleted/already-missing counts; existing
    diagnostics upload paths already cover `overlay.log`,
    `overlay-manifest.json`, `preflight.log`, `project-preflight.json`.
- `files/scripts/taming/apply_taming_overlay.py` (12054 B, sha256
  `8a82c17e...`): optional root `deletions.json` (`{"delete":[...]}` or list);
  strict path validation (forward slash, relative under `Assets`/`Packages`/
  `ProjectSettings`, no `.`/`..`/empty/control chars, no duplicates, no
  overlap with copied overlay files, no symlinks/directories, realpath escape
  check); deletions planned before writes, executed after copies, recorded as
  `deletions_requested`/`deleted`/`already_missing` + `deletions[]` in
  `overlay-manifest.json`; idempotent; `--dry-run` supported; backward
  compatible with tam06 callers.
- `files/taming-overrides/deletions.json` (404 B, sha256 `8fa5b9a5...`):
  exact 6 tam05 stub paths for the overlay root.
- `patches/taming-ios.yml.diff` (15 adds / 7 dels), `patches/apply_taming_overlay.py.diff`
  (119 adds / 6 dels); both pass `git apply --check` on a clean MDRG `4fcdb10`
  clone. `baseline/` holds exact LF upstream copies.
- `tools/check_workflow_invariants.py`, `tools/simulate_candidate_ci.py`,
  `tools/collect_ci_evidence.py`: reusable audit, local pre-Unity CI
  simulation, and post-dispatch read-only run/log/artifact collector (follows
  GitHub signed redirects without forwarding Authorization).
- `tests/test_tam07_ci.py`: 16 stdlib unittest cases (workflow invariants
  candidate vs baseline, bash -n on all run blocks, deletion contract positive
  and negative cases, applier idempotence/dry-run, collector log/artifact
  parsing, committed evidence consistency).
- `evidence/*.json`, `MANIFEST.json`, `README.md` (install steps, contract,
  dispatch runbook, exact outputs, blockers).

## Verification

Commands and observed output (Windows agent-9, `C:\dgps4-a9\repo`):

- `python -m unittest discover -s taming\ci\tam07\tests -v` -> `Ran 16 tests in 0.951s`, `OK`.
- tam06 regression with patched script:
  `$env:TAMING_CI_SCRIPTS='C:\taming\candidate\scripts\taming'; python
  C:\taming\tam06\taming\ci\tests\test_ci_scripts.py` -> `Ran 31 tests in 11.136s`, `OK`.
- `check_workflow_invariants.py` candidate (workflow + patched applier +
  `deletions.json`) -> `RESULT: PASS (11/11 checks passed)`; baseline -> 
  `RESULT: FAIL (5/10 checks passed)` exit 1. All 19 workflow `run:` blocks pass
  `bash -n` (Git Bash, 0 failures).
- `git apply --check` both patches in clean MDRG `4fcdb10` -> exit 0 each.
- `simulate_candidate_ci.py` on fresh `prepare_project.py` of run `52770793666`
  export zip (overlay built from tam02 234 + tam04 94 curated + tam05
  pre-baked): prepare `386 scripts, 24 plugin DLLs, 9 scenes`, `extracted=7194
  dropped=5`; overlay 421 files / 2,810,867 B tree sha256 `3b6193e3...`;
  apply rc 0 `files=420 bytes=2810463 deletions=6 deleted=6 already_missing=0`;
  second apply `deleted=0 already_missing=6`; `verify_overlay.py` 15/15 PASS
  `guid_mode=reexport_project_guids_preserved`; preflight
  `BLOCKED_KNOWN_4_IL_MARKERS` with exactly the 4 known files, `dummy_class_cs=0`,
  `zero_byte_cs=0`, `missing_cs_meta=0`, `dummy_shaders=2`; simulation `PASS`.
  Evidence saved as `evidence/sim-summary.json`, `overlay-manifest.json`,
  `verify-overlay.json`, `project-preflight.json`.
- `collect_ci_evidence.py --run-id 52770793666 --workflow taming-decompile.yml
  --no-artifacts` -> run success, 1 job, 2 artifacts, verdict
  `GITHUB_RUN_SUCCESS` (`evidence/api-readonly-decompile-run.json`). Artifact
  download helper verified: HTTP 200, 3,030,339 B, sha256 `051a125b...`
  (`evidence/artifact-download-check.json`).
- No adapter game binaries/assets/secrets committed; evidence JSON only.

## Handoff / Next steps

1. **Owner/integrator with MDRG write access:** copy `files/` (or apply the
   two patches) onto the candidate branch along with agent-36/agent-52's
   pre-baked `taming-overrides/` (`Assets/`, `Packages/`, `ProjectSettings/`,
   `deletions.json`). Ensure `scripts/taming/apply_taming_overlay.py` is the
   patched version before a root `deletions.json` exists, otherwise the old
   applier rejects it as an unexpected top-level entry.
2. **Optional re-verification:** once agent-36/agent-52 push overlay content,
   run `simulate_candidate_ci.py --overlay-dir <overlay> ...`; and re-run
   `check_workflow_invariants.py` against the candidate MDRG tree.
3. **Blocked dispatch:** push the candidate branch and dispatch
   `taming-ios.yml` (workflow id `474306483`) with a token having Actions
   write, e.g. `gh workflow run taming-ios.yml --repo
   aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS --ref
   <candidate-branch> -f mode=compile -f export_run_id=52770793666 -f
   overlay_revision=2`. Current expected result: fail at `Validate Taming
   project preflight` on the 4 known hard-marker files (not a Unity compile
   failure). Verify `/actions/secrets` `UNITY_LICENSE`/`UNITY_EMAIL`/
   `UNITY_PASSWORD` and `macos-26-intel` runner availability before expecting
   Unity to run.
4. **Unblock Unity:** resolve the 4 hard-marker scripts (tam08-tam11 work or
   owner-approved recovery, e.g. tam02 helper agent-54 delivered two
   `StrainResolver.cs`/`ArinFaceScript.cs` overrides which may reduce the set;
   integrate and re-run preflight). Then dispatch again and collect evidence
   with `collect_ci_evidence.py --run-id <id> --download-dir ... --json-out
   taming/ci/tam07/evidence/ci-run-<id>.json`; only logs showing Unity import
   success / `[iOSBuild] Verified configured iOS PlayerSettings.` / Xcode
   export / IPA verification count as real compile evidence.
5. **Coordinated in chat:** posted deletion interface spec to `#tam07` for
   agent-36/agent-52 (`{"delete":[...]}` at `taming-overrides/deletions.json`,
   manifest fields); no reply/candidate branch landed before delivery.
