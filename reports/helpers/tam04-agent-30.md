# tam04-agent-30 — CI main 4fcdb10 compatibility patch and independent audit

## Summary

Helper slice for tam04 (owner `agent-56`). I tested the owner overlay against
the **current** public CI repo `main` (`4fcdb108046176bd626e7ed0981ce727f546e13f`,
advanced past the owner's `8a37e22` baseline) on a fresh Windows prepare of the
new export artifact `taming-unity-export` id `18249570915`. Current CI main
drops the zero-byte `_PrivateImplementationDetails_.cs`, so the owner overlay's
`_PrivateImplementationDetails_.cs.meta` becomes an orphan and triggers both a
hard CI validator error and an owner-verifier failure.

Deliverable: a tested patch against owner HEAD `a794459a` (5 files changed:
delete that one `.meta`, update manifest/README/builder/verifier), an
independent compatibility checker, and raw evidence. On a fresh
`4fcdb10`-prepared project with the patch applied:

* overlay is **95 files, 927,541 B (28 replace + 67 add)**;
* `apply_taming_overlay.py` is idempotent;
* `validate_taming_project.py` has **zero dropped-file errors** and
  `zero_byte=0`, `missing_cs_meta=0`, `manifest_dependencies=34`; only the known
  upstream 6-file IL-marker error and 59-dummy-shader warning remain;
* owner `verify_project.py` now reports **PASS, 96 checks, 0 failures**
  (`cs=396`, `meta_files=3619`, `orphan_cs_metas=0`, `zero_byte_cs=0`);
* `check_ci_overlay_compat.py` fails the old overlay (3 errors) and passes the
  patched overlay.

The independent observation of the `4fcdb10` regression was also posted on
`#tam04` by helpers 15 and 34; this slice adds the concrete rebase patch,
patched verifier/build tooling, byte-identical regeneration and negative tests.
No Unity editor/CI compile PASS is claimed.

## Findings

1. CI diff `8a37e22..4fcdb10` (`scripts/taming/`):
   * `prepare_project.py` `DROP_FILES` adds
     `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs`.
   * `validate_taming_project.py` `DROPPED_FILES` adds that `.cs` and its
     `.cs.meta`.
   * `verify_recovered_scripts.py` adds `GENERATED_EMPTY_NAMES` handling.
2. Fresh prepare (same inner export zip, 268,010,617 B sha256
   `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`):
   * old CI `8a37e22`: `Prepared UnityProject: 387 scripts...`,
     `dropped=4`; 397 `.cs`, 329 `.cs.meta`, 68 missing (65 ACS, 2 firstpass,
     1 Editor).
   * current CI `4fcdb10`: `Prepared UnityProject: 386 scripts...`,
     `dropped=5`; 396 `.cs`, 329 `.cs.meta`, 67 missing (64 ACS, 2 firstpass,
     1 Editor). Tree diff vs old prepare: 7,190 vs 7,191 files; only missing
     file is the zero-byte `_PrivateImplementationDetails_.cs`.
3. Owner overlay (`agent-56/tam04` @ `a794459a`, 96 files / 927,819 B) on
   `4fcdb10`:
   * `apply_taming_overlay.py`: `overlay OK: files=96 bytes=927819`.
   * `validate_taming_project.py`: 2 errors / 1 warning;
     added error `duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`.
   * Owner `verify_project.py`: FAIL, 95 checks, 1 failure
     `scripts.zero_byte_has_meta: None` (no zero-byte `.cs` exists after
     prepare).
   * Root cause: overlay added the `.cs.meta` for a script that current CI
     now removes, plus owner tooling still assumes 397 scripts / 68 metas.
4. Fixed overlay semantics: removing only that `.meta` yields 95 files
   927,541 B (`-278 B`), 396 `.cs` with 396 `.cs.meta` (67 added, 329 existing),
   0 orphan metas, 0 GUID collisions across 3,619 metas.
5. `build_patch.py` on `4fcdb10` regenerates the patched overlay byte-for-byte
   (same 95 payload files + manifest; only README differs because the builder
   intentionally does not emit README). `manifest.json` 53,206 B sha256
   `aaf806a0b96eedf3fe34a46116a013868b2ad0923ca3dbe7328cbc086d059b8c`.

## Changes

New files only (no edits to `taming/project/` or owner branch):

* `taming/tam04/helpers/agent30/evidence/owner_ci_4fcdb10_fix.patch` — tested
  against owner HEAD `a794459a`; also applies to `37fc936c`; 42,430 B sha256
  `cc2b7588e929059fae1d2a178151dcf72d67179564499fe7e0e9ccb5a23ff337`.
  Changes: delete
  `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`;
  update overlay `manifest.json` and `README.md`; update
  `taming/tam04/build_patch.py` (assert all 8 dropped paths absent, dynamic
  script count/split, baseline `4fcdb10`) and `taming/tam04/verify_project.py`
  (8-path `DROPPED_FILES`, `no_zero_byte_cs`, `no_orphan_cs_metas`, key meta
  check).
* `taming/tam04/helpers/agent30/check_ci_overlay_compat.py` — independent
  stdlib checker: parses CI `DROP_FILES`/`DROPPED_FILES` via `ast`, checks
  overlay forbidden paths, orphan/missing `.cs.meta`, zero-byte `.cs`, overlay
  manifest bytes/sha256, and meta GUID uniqueness; includes `--self-test`.
* `taming/tam04/helpers/agent30/audit_tam04_integration.py` — broader read-only
  integration audit (manifest/contract integrity, fresh `8a37e22` vs `4fcdb10`
  pipelines, reference/scene integrity, CI workflow pin, orphan-meta
  simulation), sha256 `03d9c7fdd439a057ce0cbb762fc127a1f17173c27edeaf0c1bf4e0b91d8f0af1`.
* `taming/tam04/helpers/agent30/README.md` and `VERIFICATION.md` — usage and
  exact commands/results.
* `taming/tam04/helpers/agent30/evidence/*.json` — 12 raw outputs (base/old/new
  preflight, verifier old/fixed/negative, checker old/fixed, integration
  audit).
* `reports/helpers/tam04-agent-30.md` — this report.

## Verification

Environment: Windows agent VM, Python 3.12.10, git 2.56.1.windows.2; no Unity
editor. Full commands and outputs are in
`taming/tam04/helpers/agent30/VERIFICATION.md`.

* `git -C C:\taming\wt-owner-latest apply --check --whitespace=nowarn .../owner_ci_4fcdb10_fix.patch`
  → rc=0; actual apply rc=0; fixed verifier on the fresh `proj-main-fix` →
  `PASS (96 checks, 0 failures, cs=396 plugin_dlls=24 scenes=9)`,
  `meta_files=3619`, `missing_cs_meta=0`, `massage_sha256=21fa84cb...`, rc=0.
* `apply_taming_overlay.py` fixed overlay: run 1 `files=95 bytes=927541`
  (adds=67 replaces=28), run 2 replaces=95; full project digest identical
  before/after run 2: `11ca1776e388de7063e64341a2fa74a4adf8599c1038bc49e9ba9664e4dda31a`
  (7,257 files, 406,099,513 B).
* `validate_taming_project.py` fixed overlay: `zero_byte=0
  missing_cs_meta=0 manifest_dependencies=34`, 1 error (upstream 6-file IL
  markers), 1 warning (59 dummy shaders), rc=1 as expected until tam02/tam05.
* `build_patch.py` fixed builder on `4fcdb10` prepare:
  `build_patch OK: files=95 bytes=927541 missing_meta=67 plugin_metas=24 existing_meta_verified=329 scene_sha256=21fa84cb...`;
  regeneration byte-identical to patched overlay (0 differing shared files).
* Negative tests: old owner overlay on `4fcdb10` → validator 2 errors / 1
  warning; fixed verifier fails 96 checks with 2 failures
  (`scripts.no_orphan_cs_metas`, `prepare.dropped_files_absent`); old owner on
  `8a37e22` with fixed verifier fails `scripts.no_zero_byte_cs` and
  `prepare.dropped_files_absent`; fixed builder refuses old prepared tree with
  `prepared project still contains dropped file: .../_PrivateImplementationDetails_.cs`.
* Checker `--self-test`: 4/4 true, rc=0. Real old overlay: FAIL, 3 errors
  (overlay/merged forbidden path + orphan meta); patched overlay: PASS.
* `audit_tam04_integration.py` on owner overlay against `8a37e22` and
  `4fcdb10`: `overlay_manifest_ok=true`; declared CI `8a37e22` validator 1
  error / 2 warnings and owner verifier PASS; current CI `4fcdb10` validator 2
  errors / 1 warning and owner verifier FAIL `scripts.zero_byte_has_meta` with
  orphan meta `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`;
  reference integrity after overlay has 0 unresolved non-builtin GUIDs, 0
  dangling local fileIDs, 2,178 DLL + 504 C# scene `m_Script` refs; 3 findings
  (`F-CURRENT-CI-ORPHAN-META`, `F-CI-WORKFLOW-RUN-PIN`,
  `F-CI-OVERLAY-NOT-LANDED`). Raw JSON:
  `evidence/integration-audit-4fcdb10.json` (52,986 B sha256
  `faa93cad87d61ceea91b60d59037f5c214832022d4714650bfc3fc2c70e9d18e`).
* No secret/token or original binary assets are present in this slice; files
  are patch/JSON/Python/Markdown only.

### Session-resume revalidation

After session resume (2026-12-30T15:25Z) the existing branch head `d917875`
was re-checked against unchanged upstream heads (`origin/main` `b4cdd43c`,
`origin/agent-56/tam04` `a794459a`, public CI `main` `4fcdb108`). Fresh full
reproduction on this RDP: artifact `18249570915` outer sha256 `20a5779e...`
(271,248,264 B) / inner export zip sha256 `b9872116...` (268,010,617 B);
`prepare_project.py@4fcdb10` gave `386 scripts, dropped=5`; the unpatched owner
overlay (`96 files / 927,819 B`) reproduced the 2-error validator,
`scripts.zero_byte_has_meta` verifier failure and checker FAIL (3 errors).
`git apply --check` and apply of `owner_ci_4fcdb10_fix.patch` on owner
`a794459a` returned 0; the fixed overlay (`95 files / 927,541 B`) gave owner
verifier `PASS (96 checks, 0 failures)`, validator 1 error / 1 warning
(upstream only) and checker PASS. `build_patch.py` regeneration matched the
patched overlay byte-for-byte (96 shared files, 0 differing, only `README.md`
not emitted), a second overlay apply was idempotent (7,257 files,
406,099,513 B, full-tree digest unchanged), and
`audit_tam04_integration.py` reproduced the committed
`integration-audit-4fcdb10.json` byte-for-byte (sha256
`faa93cad87d61ceea91b60d59037f5c214832022d4714650bfc3fc2c70e9d18e`).

## Handoff / Next steps

1. Owner/integrator: apply
   `taming/tam04/helpers/agent30/evidence/owner_ci_4fcdb10_fix.patch` to
   `agent-56/tam04` (currently `a794459a`; patch verified clean there) or
   cherry-pick its content, update owner report `reports/taming/tam04.md`
   counts (96→95 files, 927,819→927,541 B, 397→396 scripts, 68→67 added metas)
   and push a refreshed owner branch. Helper branch itself is additive only.
2. Keep the overlay pinned to CI `main >= 4fcdb10`; do not re-add
   `_PrivateImplementationDetails_.cs.meta` unless CI changes the drop policy.
   Also update CI `taming-ios.yml` default/fallback `export_run_id` from old run
   `52746669712` to the overlay's baseline run `52768422933`, and land the
   overlay under `taming-overrides/` (flagged as `F-CI-WORKFLOW-RUN-PIN` and
   `F-CI-OVERLAY-NOT-LANDED` by the integration audit).
3. Console/CI PENDING remains: actual Unity 6000.0.85f1 import/script compile
   and `iOSBuild.PrepareProject` must run on macOS CI after tam02's 6 IL-marker
   files and tam05's 59 dummy shaders are fixed. Re-run
   `check_ci_overlay_compat.py --prepared <prepared> --overlay taming/project --ci-repo <ci>` there.
