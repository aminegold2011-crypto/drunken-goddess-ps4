# tam04 helper slice — agent-30: CI main 4fcdb10 compatibility fix

Independent adversarial audit of the owner tam04 overlay (`agent-56/tam04`,
HEAD `a794459a`) against CI repo `main` at `4fcdb10`
(`4fcdb108046176bd626e7ed0981ce727f546e13f`), using the real new export
artifact `18249570915` (outer zip 271,248,264 B sha256 `20a5779e...`, inner zip
268,010,617 B sha256 `b9872116...`) prepared on Windows.

## Problem

Owner's overlay was built against CI main `8a37e22`. CI `4fcdb10` now also
drops the zero-byte compiler-generated
`Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs` in
`prepare_project.py` (`DROP_FILES`) and hard-fails in
`validate_taming_project.py` if either that `.cs` or its `.cs.meta` exists
(`DROPPED_FILES`). The owner overlay still adds the matching `.cs.meta` (one of
68 added script metas), creating an orphan `.cs.meta` on current CI main.

Observed on a fresh `4fcdb10`-prepared project:

* `prepare_project.py`: 386 `Assembly-CSharp` + 9 firstpass + 1 Editor = 396
  `.cs`, 329 existing `.cs.meta`, 67 missing `.cs.meta`, `dropped=5`.
* `validate_taming_project.py` after owner overlay: 2 errors (added
  `duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
  plus the known 6-file IL hard-marker error), 1 warning.
* Owner `verify_project.py` after owner overlay: FAIL, 95 checks, 1 failure
  `scripts.zero_byte_has_meta: None` (the zero-byte `.cs` no longer exists).

## Deliverables

| Path | Purpose |
| --- | --- |
| `evidence/owner_ci_4fcdb10_fix.patch` | Tested patch against owner HEAD `a794459a` (also applies to `37fc936c`), sha256 `cc2b7588e929059fae1d2a178151dcf72d67179564499fe7e0e9ccb5a23ff337`. Removes the orphan `.cs.meta`, updates `manifest.json`, `README.md`, `build_patch.py`, `verify_project.py` for `4fcdb10`. 5 files changed (1 deletion, 4 modifications). |
| `check_ci_overlay_compat.py` | Independent stdlib checker for DROP_FILES/overlay compatibility, orphan/missing `.cs.meta`, zero-byte `.cs`, manifest bytes/sha256, and GUID uniqueness. Reads drop sets from a CI checkout via `ast` (offline fallback is CI `4fcdb10`). Includes `--self-test`. |
| `audit_tam04_integration.py` | Broader read-only integration audit (overlay manifest/contract, fresh 8a37e22 vs 4fcdb10 pipelines, reference integrity, scene GUID/fileID resolution, CI workflow run pin, orphan-meta simulation). sha256 `03d9c7fdd439a057ce0cbb762fc127a1f17173c27edeaf0c1bf4e0b91d8f0af1`. |
| `VERIFICATION.md` | Exact commands and observed outputs/counts/hashes for baseline, failure, fixed overlay and negative tests. |
| `evidence/*.json` | Raw validator/verifier/checker outputs referenced by `VERIFICATION.md`, plus `integration-audit-4fcdb10.json` from `audit_tam04_integration.py`. |

After applying the patch and regenerating the overlay, the fixed overlay has
**95 payload files, 927,541 bytes (28 replace + 67 add)**; `manifest.json` is
53,206 B sha256 `aaf806a0b96eedf3fe34a46116a013868b2ad0923ca3dbe7328cbc086d059b8c`.
On a fresh `4fcdb10` prepared project:

* `apply_taming_overlay.py`: `overlay OK: files=95 bytes=927541`; second apply
  is idempotent (full project digest unchanged, 7,257 files / 406,099,513 B).
* `validate_taming_project.py`: no dropped-file error; `zero_byte=0`,
  `missing_cs_meta=0`, `manifest_dependencies=34`; remaining 1 error is the
  known upstream 6-file IL hard-marker list, 1 warning is 59 dummy shaders.
* `verify_project.py`: **PASS, 96 checks, 0 failures** (`cs=396`,
  `meta_files=3619`, `orphan_cs_metas=0`, `zero_byte_cs=0`,
  `massage_sha256=21fa84cb...`).
* Checker: old owner overlay FAIL (3 errors: forbidden/overlay/merged path +
  orphan meta); fixed overlay PASS.

## Reproduce

```powershell
# 1. Prepare the new export exactly as CI main does (4fcdb10)
python C:\taming\ci-repo\scripts\taming\prepare_project.py `
  C:\taming\artifacts\taming-unity-export-inner.zip C:\taming\proj-main

# 2. Apply the tested patch to the owner worktree (HEAD a794459a)
git -C C:\taming\wt-owner-latest apply --whitespace=nowarn `
  C:\dgps4-a30\repo\taming\tam04\helpers\agent30\evidence\owner_ci_4fcdb10_fix.patch

# 3. Optional: copy the fixed overlay into a scratch project and verify
python C:\taming\ci-repo\scripts\taming\apply_taming_overlay.py `
  C:\taming\wt-owner-latest\taming\project C:\taming\proj-fixed
python C:\taming\ci-repo\scripts\taming\validate_taming_project.py C:\taming\proj-fixed
python C:\taming\wt-owner-latest\taming\tam04\verify_project.py C:\taming\proj-fixed `
  --overlay C:\taming\wt-owner-latest\taming\project

# 4. Independent helper checker
python taming\tam04\helpers\agent30\check_ci_overlay_compat.py --self-test
python taming\tam04\helpers\agent30\check_ci_overlay_compat.py `
  --prepared C:\taming\proj-main `
  --overlay C:\taming\wt-owner-latest\taming\project `
  --ci-repo C:\taming\ci-repo

# 5. Broader integration audit (fresh pipelines on 8a37e22 and 4fcdb10)
python taming\tam04\helpers\agent30\audit_tam04_integration.py `
  --ci-repo C:\taming\ci-repo `
  --export-zip C:\taming\artifacts\taming-unity-export-inner.zip `
  --dg-repo C:\dgps4-a30\repo --owner-ref origin/agent-56/tam04 `
  --ci-declared-ref 8a37e22 --workdir C:\taming\a30\audit `
  --json-out C:\taming\a30\integration_audit.json
```

The integration audit on the unpatched owner overlay at `4fcdb10` reports
`summary.findings_count=3`: `F-CURRENT-CI-ORPHAN-META` (high),
`F-CI-WORKFLOW-RUN-PIN` (high: workflow still defaults to old export run
`52746669712` instead of overlay baseline `52768422933`), and
`F-CI-OVERLAY-NOT-LANDED` (medium: CI `taming-overrides/` has only README).
Overlay manifest/contract integrity itself passes (`overlay_manifest_ok=true`).
For the patched overlay only the expected `zero_byte_has_meta`/key-meta checks
in the unpatched verifier were simulated; the full tested verifier result is
the PASS in section 4 above and `evidence/verify-fixed-4fcdb10.json`.

## Boundary

This slice only adds helper files under `taming/tam04/helpers/agent30/` and
`reports/helpers/tam04-agent-30.md`. It does **not** modify `taming/project/`
or the owner branch; the integrator/owner should apply the patch or cherry-pick
its content when rebasing owner tam04 onto CI `4fcdb10`. No Unity editor/CI
build is claimed: actual Unity `6000.0.85f1` import, script compile and
`iOSBuild.PrepareProject` remain PENDING upstream.
