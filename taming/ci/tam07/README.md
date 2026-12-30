# Taming Massage Parlor iOS CI hardening + overlay deletions (tam07, agent-9 helper)

This bundle is the **CI/workflow slice** of `tam07`. It hardens the Taming
Unity iOS workflow and adds a generic deletion manifest to the overlay applier
so a pre-baked `taming-overrides/` overlay can remove the 6 TMP stub files
superseded by tam05. It does **not** assemble overlay content (`Assets/`,
`Packages/`, `ProjectSettings/`) and does not change the decompile pipeline,
`prepare_project.py`, `validate_taming_project.py` or `iOSBuild.cs`.

Target repository: `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS`
at `main` = `4fcdb108046176bd626e7ed0981ce727f546e13f` (MDRG main after tam06).

## Layout

```text
taming/ci/tam07/
  files/
    .github/workflows/taming-ios.yml        # patched workflow (LF, 40821 B)
    scripts/taming/apply_taming_overlay.py  # patched applier (LF, 12054 B)
    taming-overrides/deletions.json         # sample manifest: 6 tam05 stub removals
  patches/
    taming-ios.yml.diff                     # unified diff vs MDRG main 4fcdb10
    apply_taming_overlay.py.diff            # unified diff vs MDRG main 4fcdb10
  baseline/                                 # exact LF copies of MDRG main 4fcdb10 files
  tools/
    check_workflow_invariants.py            # workflow/script invariant audit
    simulate_candidate_ci.py                # local pre-Unity CI simulation
    collect_ci_evidence.py                  # post-dispatch run/log/artifact collector
  tests/
    test_tam07_ci.py                        # 16 stdlib unittest cases
  evidence/                                 # captured outputs (see table below)
  MANIFEST.json                             # install targets, bytes, sha256
  README.md                                 # this file
```

## How to install into the MDRG candidate branch

From an MDRG checkout with write access (or ask the owner/integrator to apply):

```bash
# Option A: copy patched files (recommended; same procedure as tam06)
cp <bundle>/files/.github/workflows/taming-ios.yml .github/workflows/taming-ios.yml
cp <bundle>/files/scripts/taming/apply_taming_overlay.py scripts/taming/apply_taming_overlay.py
# deletions.json belongs at the overlay root; keep identical if the overlay already includes it:
cp <bundle>/files/taming-overrides/deletions.json taming-overrides/deletions.json

# Option B: apply patches, then copy deletions.json
git apply <bundle>/patches/taming-ios.yml.diff
git apply <bundle>/patches/apply_taming_overlay.py.diff
cp <bundle>/files/taming-overrides/deletions.json taming-overrides/deletions.json
```

`git apply --check` for both patches was run against MDRG main `4fcdb10` in a
clean clone and exited 0 for both. Exact sha256 values are in `MANIFEST.json`:

| target | baseline sha256 | patched sha256 | bytes |
|---|---|---|---|
| `.github/workflows/taming-ios.yml` | `c3fb1025958070f6f8f3e0ab0d350bb209ffa7c4fa6637e4c2229bb5393d7b85` | `e5ff105a46e07ae98231d215d08ae09c410fbddc2e357d2a58802e22f1e3af85` | 40821 |
| `scripts/taming/apply_taming_overlay.py` | `e93dbab11221acc55afbe5de87e2f0074a56612efb9961bc999291abb14ed0e4` | `8a82c17e327efec0ad0216e0e9a591d8bb0d280d62835f7cfef29deeb27c88a5` | 12054 |
| `taming-overrides/deletions.json` | (new) | `8fa5b9a5b0262f307e13b6edd22d98500062ad61ba15382dd0738425e06e33cd` | 404 |

## Deletion manifest contract (`taming-overrides/deletions.json`)

Optional file at the **overlay root** (same level as `Assets/`, `Packages/`,
`ProjectSettings/`). The patched `apply_taming_overlay.py` recognizes it,
does not copy it into `UnityProject`, and deletes the listed project files
after copying overlay files.

Accepted forms: `{"delete": ["Assets/...", ...]}` (preferred) or a plain JSON
list of paths. Validation rules (all enforced before any write/delete):

- each entry is a non-empty string using `/` separators (no backslashes, no
  control characters, no surrounding whitespace);
- relative path only: no leading `/`, no drive colon, no empty/`.`/`..`
  segments; first segment must be `Assets`, `Packages` or `ProjectSettings`;
- duplicate entries are rejected;
- a path may not also be supplied as a copied overlay file (overlap rejected);
- an existing target must be a regular file (symlinks and directories are
  rejected), and symlinks are rejected for any overlay path component;
- targets that do not exist are reported as `already_missing` (idempotent).

`overlay-manifest.json` gains these fields alongside the tam06 ones (`files`,
`total_bytes`, `applied`, `overlay`, `project`, `dry_run`):

```json
{
  "deletions_requested": 6,
  "deleted": 6,
  "already_missing": 0,
  "deletions": [
    {"path": "Assets/Shader/...shader", "action": "delete", "bytes": 3076, "sha256": "..."},
    {"path": "...", "action": "already_missing", "bytes": 0, "sha256": null}
  ]
}
```

The console prints `overlay: delete <path> (...)` / `overlay: already_missing
<path>` and a final `overlay OK: files=... bytes=... deletions=... already_missing=...
dry_run=... manifest=...` line. `--dry-run` plans deletions and copies without
touching the project or writing the manifest. Existing callers that never
created `deletions.json` keep the old behaviour (fields still appear with
zero counts).

`taming-overrides/deletions.json` in this bundle lists the exact 6 files from
`tam05_manifest.json` `removed_files`:

```text
Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shader (+ .meta)
Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shader (+ .meta)
Assets/Shader/TextMeshPro_SRP_TMP_SDF-URP Lit.shader (+ .meta)
```

**Caution for overlay assemblers:** the old MDRG main `apply_taming_overlay.py`
rejects `deletions.json` as an unexpected top-level entry, so install the
patched applier together with the overlay. Also note the 3 stub `.meta`
sha256 values in `tam05_manifest.json` (`68dd6822...`, `207da43c...`,
`c32799cc...`) differ from the actual files in the run `52770793666` export
(`357d88d9...`, `42da0172...`, `e4a8e401...`) although the `.shader` hashes
match; therefore the manifest deletes by validated path, not by pinned hash.

## Workflow changes (`.github/workflows/taming-ios.yml`)

1. `workflow_dispatch` input defaults and job env defaults updated:
   - `export_run_id`: `52746669712` -> `52770793666` (latest successful
     decompile run on MDRG main `4fcdb10`, artifacts `taming-unity-export`
     id `18248449635` and `taming-scripts` id `18249781582`).
   - `overlay_revision`: `1` -> `2` (invalidates Library cache for the new
     pre-baked overlay).
2. Library cache `restore-keys` scoped to the same export run **and** overlay
   revision (`Library-Taming-iOS-${{ runner.arch }}-${{ env.EXPORT_RUN_ID }}-ov${{ env.OVERLAY_REVISION }}-`).
   Removed the broad `...-${EXPORT_RUN_ID}-` and `Library-Taming-iOS-${{ runner.arch }}-`
   fallbacks that defeated cache invalidation on an `overlay_revision` bump.
3. Split `Apply Taming repair overlay` (copy + deletions only) from the new
   `Validate Taming project preflight` step (`validate_taming_project.py
   --json-out project-preflight.json 2>&1 | tee preflight.log`). Both keep
   `set -euo pipefail` and fail the job on error; preflight now runs before
   Unity credentials/install/license/import so raw hard-marker scripts block
   early and are visible in their own log/step.
4. Job summary overlay line also reports `deleted` and `already_missing`.
   Diagnostics upload already includes `overlay.log`, `overlay-manifest.json`,
   `preflight.log`, `project-preflight.json`, `prepare.log`, `unity-*.log`,
   `verify-ipa.log`; all 19 run blocks still pass `bash -n`.

## Confirmed local verification (agent-9, 2026-12-30)

Run from `C:\dgps4-a9\repo` unless noted. PyYAML 6.0.5 was used for parsing.

```text
# 1. unit tests (stdout truncated)
python -m unittest discover -s taming\ci\tam07\tests
Ran 16 tests in 0.951s
OK

# 2. tam06 regression tests against patched applier
$env:TAMING_CI_SCRIPTS='C:\taming\candidate\scripts\taming'
python C:\taming\tam06\taming\ci\tests\test_ci_scripts.py
Ran 31 tests in 11.136s
OK

# 3. workflow invariants: candidate 11/11 PASS, baseline 5/10 FAIL (exit 1)
python taming\ci\tam07\tools\check_workflow_invariants.py \
  --workflow taming\ci\tam07\files\.github\workflows\taming-ios.yml \
  --overlay-script taming\ci\tam07\files\scripts\taming\apply_taming_overlay.py \
  --deletions taming\ci\tam07\files\taming-overrides\deletions.json \
  --json-out taming\ci\tam07\evidence\workflow-invariants-candidate.json
RESULT: PASS (11/11 checks passed)

python taming\ci\tam07\tools\check_workflow_invariants.py \
  --workflow taming\ci\tam07\baseline\taming-ios.yml \
  --overlay-script taming\ci\tam07\baseline\apply_taming_overlay.py \
  --json-out taming\ci\tam07\evidence\workflow-invariants-baseline.json
RESULT: FAIL (5/10 checks passed)

# 4. full pre-Unity CI simulation on a fresh prepare of export run 52770793666
#    (overlay built from tam02 234 curated + tam04 94 curated + tam05 pre-baked)
python taming\ci\tam07\tools\simulate_candidate_ci.py \
  --scripts-dir C:\taming\candidate\scripts\taming \
  --export-zip C:\taming\tam07\ext\taming-unity-export.zip \
  --work-dir C:\taming\sim3 \
  --tam05-assets C:\taming\tam07\src\tam05\taming\assets \
  --tam02-overrides C:\taming\tam07\src\tam02\taming\overrides \
  --tam04-project C:\taming\tam07\src\tam04\taming\project \
  --json-out C:\taming\sim3-summary.json
apply: rc=0 files=420 deletions=6 deleted=6 already_missing=0
apply(second): deleted=0 already_missing=6
verify_overlay: ok=True checks=15/15 guid_mode=reexport_project_guids_preserved
preflight: gate=KNOWN_BLOCKER_4_IL_MARKER_FILES hard_marker_files=4 errors=[...]
SIMULATION: PASS (C:\taming\sim3-summary.json)
```

Simulation details (all captured in `evidence/sim-summary.json`,
`overlay-manifest.json`, `verify-overlay.json`, `project-preflight.json`):

- prepare: `386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`,
  `extracted=7194 dropped=5`.
- generated overlay: 421 files, 2,810,867 B, tree sha256
  `3b6193e3b0f0b52a778a243c1aac978f5559d8fd74ef36fafdf08ddce89f8f41`
  (420 copied files + `deletions.json`; 234 tam02 + 94 tam04 + 91 tam05
  created/changed after filtering `_PrivateImplementationDetails_` assets and
  stale tam04 scene); 28 new + 64 changed tam05 files; 6 removals.
- apply: 420 files, 2,810,463 B, 6 deletions (`deleted=6`,
  `already_missing=0`); second idempotent apply `deleted=0`,
  `already_missing=6`.
- `verify_overlay.py` (tam05): **15/15 PASS**, `guid_mode=reexport_project_guids_preserved`,
  counts `overlay_files=91`, `materials=54`, `shader_assets_Assets_Shader=59`.
- `validate_taming_project.py`: 1 error / 1 warning only — the known 4 raw
  hard-marker files (`ActionEntryButton.cs`, `ArinNextPanel.cs`,
  `Reception/Controllers/CommandExecutor.cs`, `WRMY/Lobby/HStatusPage.cs`;
  5 occurrences total, `dummy_class_cs=0`, `zero_byte_cs=0`,
  `missing_cs_meta=0`, `dummy_shaders=2` false-positive UI shader warnings).
  Preflight exits 1, so the workflow will stop at `Validate Taming project
  preflight` until those 4 files are recovered (tam08-tam11) or an owner
  decision bypasses/changes the gate. Do not claim Unity compile success
  before this gate is green.

### Evidence files

| file | content |
|---|---|
| `evidence/sim-summary.json` | full simulation summary (steps, counts, timings, tail lines) |
| `evidence/overlay-manifest.json` | applier manifest from simulation (420 files, 6 deletions, per-file hashes) |
| `evidence/verify-overlay.json` | tam05 `verify_overlay.py` output 15/15 PASS |
| `evidence/project-preflight.json` | preflight output (4 hard-marker files, 2 dummy shader warnings) |
| `evidence/workflow-invariants-candidate.json` | 11/11 PASS audit + candidate hashes |
| `evidence/workflow-invariants-baseline.json` | 10 checks, 5 fail (baseline gaps) |
| `evidence/mdrg-main-file-hashes.json` | GitHub API hashes of MDRG main `4fcdb10` files |
| `evidence/mdrg-access-check.json` | token permissions (`pull=true, push=false`), workflow `474306483` has `total_count=0` runs, `/actions/secrets` 403 |
| `evidence/api-readonly-decompile-run.json` | `collect_ci_evidence.py --no-artifacts` on decompile run `52770793666` overall success, 2 artifacts |
| `evidence/artifact-download-check.json` | read-only artifact download test (artifact `18249781582`, 3,030,339 B, sha256 `051a125b...`) |

## Post-dispatch runbook (when write access is available)

The current `PROJECT_TOKEN` on agent-9 is **pull-only** on MDRG
(`admin/maintain/push/triage=false`, `pull=true`), so this agent cannot push a
candidate branch, modify workflows, or dispatch Actions. Workflow
`taming-ios.yml` (id `474306483`) has 0 runs and `/actions/secrets` returns
403; whether `UNITY_LICENSE` / `UNITY_EMAIL` / `UNITY_PASSWORD` and macOS
runner capacity are configured is unverified.

Once an owner/integrator with write access has merged/copied the candidate
branch and overlay (including this slice):

```bash
# option 1: GitHub CLI
gh workflow run taming-ios.yml \
  --repo aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS \
  --ref <candidate-branch> \
  -f mode=compile -f export_run_id=52770793666 -f overlay_revision=2

# option 2: REST dispatch (token needs Actions: write on MDRG)
curl -X POST -H "Authorization: Bearer $MDRG_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS/actions/workflows/474306483/dispatches \
  -d '{"ref":"<candidate-branch>","inputs":{"mode":"compile","export_run_id":"52770793666","overlay_revision":"2"}}'
```

Then collect evidence with read access:

```bash
set PROJECT_TOKEN=...   # read-only token is sufficient for runs/logs/artifacts
python taming/ci/tam07/tools/collect_ci_evidence.py \
  --run-id <new-run-id> --download-dir C:\taming\ci-run-<id> \
  --json-out taming/ci/tam07/evidence/ci-run-<id>.json
```

The collector prints run status/conclusion, jobs, artifacts, extracts
`taming-unity-diagnostics-logs-*`, scans `unity-*.log` for `error CS\d+` /
`Scripts have compiler errors` / `[iOSBuild] Verified configured iOS
PlayerSettings.` / `[iOSBuild] Exported Xcode project:`, and summarizes
`overlay-manifest.json` / `project-preflight.json`. It was tested read-only
against decompile run `52770793666` (success, 2 artifacts) and one artifact
download (`taming-scripts` id `18249781582`, 3,030,339 B, sha256
`051a125b51a5ed553469eebe1915bcb5443a8e55bbef1334272fea60cd2bbd34`).

Expected real CI outcome with the current overlay: exits at preflight with
the 4 known IL-marker files; Unity import/compile only runs after those are
fixed. If the job instead reaches `Check Unity credentials`, missing secrets
or runner labels (`macos-26-intel`) become the next observable blocker.

## Blockers / handoff

- **BLOCKED (write access):** candidate branch push + workflow dispatch need
  an MDRG token with `Contents: write` and `Actions: write` (or the
  owner/integrator to push/dispatch). No workflow run exists yet; no Unity
  compile result can be claimed.
- **PENDING (overlay):** agent-36/agent-52 overlay content branch/sha had not
  landed at delivery time; this slice's simulation uses the same inputs
  (run `52770793666`, tam02 234, tam04 94 curated, tam05 pre-baked) and should
  be re-run with `--overlay-dir <candidate overlay>` once available.
- **PENDING (preflight):** 4 raw hard-marker scripts remain (5 occurrences);
  `validate_taming_project.py` exits 1 by design. Needs tam08-tam11 recovery
  or an explicit owner/integrator decision to proceed with a documented
  blocker.
- **PENDING (CI infra):** Unity license secrets and macOS runner availability
  cannot be verified with a pull-only token.

## Reproduce

```bash
python -m unittest discover -s taming/ci/tam07/tests -v
python taming/ci/tam07/tools/check_workflow_invariants.py \
  --workflow taming/ci/tam07/files/.github/workflows/taming-ios.yml \
  --overlay-script taming/ci/tam07/files/scripts/taming/apply_taming_overlay.py \
  --deletions taming/ci/tam07/files/taming-overrides/deletions.json
```

External inputs for the full simulation (not committed; original/extracted
data stays outside git): `taming-unity-export.zip` from decompile run
`52770793666`, tam02 `taming/overrides`, tam04 `taming/project`, tam05
`taming/assets`.
