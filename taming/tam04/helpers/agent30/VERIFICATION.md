# agent-30 tam04 verification log — CI main `4fcdb10` compatibility

Environment: Windows agent VM, Python 3.12.10, git 2.56.1.windows.2. No Unity
editor on this host; all checks below are static/preflight only.

## Inputs

| Item | Value |
| --- | --- |
| CI repo baseline before change | `8a37e2279719b6e838c72bf61b7f405ddfec6f69` |
| CI repo `main` tested | `4fcdb108046176bd626e7ed0981ce727f546e13f` |
| Export artifact | `taming-unity-export` id `18249570915`, workflow run `52768422933` |
| Artifact outer zip | 271,248,264 B, sha256 `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30` |
| Inner export zip (used) | 268,010,617 B, sha256 `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02` |
| Owner branch / HEAD | `origin/agent-56/tam04` / `a794459a` (4 commits ahead of `b4cdd43c`) |
| Owner overlay before fix | 96 files, 927,819 B (28 replace + 68 add) |
| Owner overlay after fix | 95 files, 927,541 B (28 replace + 67 add) |
| Patched file | `evidence/owner_ci_4fcdb10_fix.patch`, 42,430 B, sha256 `cc2b7588e929059fae1d2a178151dcf72d67179564499fe7e0e9ccb5a23ff337` |

The patch touches only:
`taming/project/Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
(deleted), `taming/project/README.md`, `taming/project/manifest.json`,
`taming/tam04/build_patch.py`, `taming/tam04/verify_project.py`.

## 1. CI diff `8a37e22..4fcdb10`

`git -C C:\taming\ci-repo diff 8a37e22..4fcdb10 -- scripts/taming` showed:

* `prepare_project.py` `DROP_FILES` adds
  `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs`.
* `validate_taming_project.py` `DROPPED_FILES` adds that `.cs` and its
  `.cs.meta`.
* `verify_recovered_scripts.py` adds `GENERATED_EMPTY_NAMES` handling for it.

## 2. Fresh prepare: old CI vs current CI main

Both used the same inner export zip.

```text
# CI 8a37e22
Prepared UnityProject: 387 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1
prepare_project OK: extracted=7194 dropped=4 plugin_metas_patched=24 library_preserved=False
# counts: cs=397 (386 ACS + 9 firstpass + 1 Editor), cs.meta=329, missing=68, split 65 ACS + 2 firstpass + 1 Editor

# CI 4fcdb10
Prepared UnityProject: 386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1
prepare_project OK: extracted=7194 dropped=5 plugin_metas_patched=24 library_preserved=False
# counts: cs=396 (386 ACS + 9 firstpass + 1 Editor), cs.meta=329, missing=67, split 64 ACS + 2 firstpass + 1 Editor
```

File-level comparison of the two prepared trees: 7,190 files on main vs 7,191
on old CI; the only set difference is the removed
`Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs` (zero
bytes); 0 differing files among the shared paths. This was independently
reported by helpers 15 and 34 on `#tam04`; this slice confirms it and supplies
a tested rebase patch.

## 3. Owner overlay on current CI main (`4fcdb10`) — reproduces failure

Commands:

```powershell
python C:\taming\ci-repo\scripts\taming\apply_taming_overlay.py `
  C:\taming\wt-owner\taming\project C:\taming\proj-main-owner
python C:\taming\ci-repo\scripts\taming\validate_taming_project.py `
  C:\taming\proj-main-owner --json-out C:\taming\out-main-owner\preflight.json
python C:\taming\wt-owner\taming\tam04\verify_project.py C:\taming\proj-main-owner `
  --overlay C:\taming\wt-owner\taming\project --json-out C:\taming\out-main-owner\verify.json
```

Observed:

```text
overlay OK: files=96 bytes=927819 dry_run=False
[preflight] hard_marker_files=6 hard_marker_occurrences=18 dummy_cs=0 zero_byte=0 missing_cs_meta=0 dummy_shaders=59
[preflight] WARN: 59/59 shader(s) are AssetRipper DummyShaderTextExporter stubs
[preflight] FAIL: duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta
[preflight] FAIL: 6 C# file(s) contain unrecovered IL markers that cannot compile: ...
[preflight] RESULT: FAILED (2 error(s), 1 warning(s))
validate_rc=1
```

Owner verifier JSON (`evidence/verify-owner-4fcdb10.json`):
`ok=false`, `checks=95`, `failed_checks=1`, failure
`scripts.zero_byte_has_meta: None`, `cs_files=396`, `meta_files=3620`.
Included evidence: `preflight-owner-4fcdb10.json`,
`verify-owner-4fcdb10.json`.

For contrast on old CI `8a37e22` the same owner overlay gave owner verifier
PASS (95 checks, 0 failures, `cs=397`, `meta_files=3620`) and validator only the
known upstream error (1 error, 2 warnings) — see
`preflight-owner-8a37e22.json`, `verify-owner-8a37e22.json`.

Base `4fcdb10` validator before overlay: `all_cs=396`, `firstpass_cs=9`,
`zero_byte_cs=[]`, `missing_cs_meta=67`, `manifest_dependencies=31`, 1 error
(6 upstream IL-marker files), 2 warnings — see `preflight-base-4fcdb10.json`.

## 4. Fixed overlay (`owner a794459a` + patch) on current CI main

Patch application check and apply:

```text
git -C C:\taming\wt-owner-latest apply --check --whitespace=nowarn evidence/owner_ci_4fcdb10_fix.patch  # rc=0
git -C C:\taming\wt-owner-latest apply --whitespace=nowarn evidence/owner_ci_4fcdb10_fix.patch        # rc=0
```

Regeneration from the `4fcdb10`-prepared project:

```text
build_patch OK: files=95 bytes=927541 missing_meta=67 plugin_metas=24 existing_meta_verified=329 scene_sha256=21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c
manifest: C:\taming\overlay-latest-regen\manifest.json (53206 bytes, sha256 aaf806a0b96eedf3fe34a46116a013868b2ad0923ca3dbe7328cbc086d059b8c)
```

Byte comparison: regenerated 96 files (95 payload + `manifest.json`) vs patched
owner overlay 97 files (95 payload + `manifest.json` + `README.md`); set
difference is only `README.md`; 0 differing shared files (includes identical
manifest). Patched files hashes:

| File | sha256 |
| --- | --- |
| `taming/project/README.md` | `a096d6bf550879db180a80b3e6afdf457808dda95836ef63425be696ceb55966` |
| `taming/project/manifest.json` | `aaf806a0b96eedf3fe34a46116a013868b2ad0923ca3dbe7328cbc086d059b8c` |
| `taming/tam04/build_patch.py` | `5dfc92a9890a0b853076ea83eca9c65eca22fa4b6801e3e6c17b6d9f1be763ab` |
| `taming/tam04/verify_project.py` | `e398fee7332a609964c1ab6aec9d3a2da1b421058f2f9be58dc6958d0c5c6a6d` |

Apply to a fresh copy of `proj-main`:

```text
overlay OK: files=95 bytes=927541 dry_run=False
[preflight] Unity 6000.0.85f1 scripts=386 firstpass=9 plugin_dlls=24 scenes=9
[preflight] hard_marker_files=6 hard_marker_occurrences=18 dummy_cs=0 zero_byte=0 missing_cs_meta=0 dummy_shaders=59
[preflight] WARN: 59/59 shader(s) are AssetRipper DummyShaderTextExporter stubs
[preflight] FAIL: 6 C# file(s) contain unrecovered IL markers that cannot compile: ...
[preflight] RESULT: FAILED (1 error(s), 1 warning(s))
validate_rc=1
tam04 verify: PASS (96 checks, 0 failures, cs=396 plugin_dlls=24 scenes=9)
tam04 verify stats: missing_cs_meta=0 manifest_deps=34 meta_files=3619 massage_sha256=21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c
verify_rc=0
```

Evidence: `preflight-fixed-4fcdb10.json`, `verify-fixed-4fcdb10.json`.
The only remaining validator error and warning are the known upstream
tam02/tam05 items, not tam04.

Idempotency: applying the fixed overlay twice to the same project tree gave
identical full-tree digests before and after run 2:
`11ca1776e388de7063e64341a2fa74a4adf8599c1038bc49e9ba9664e4dda31a`
(7,257 files, 406,099,513 B); run 1 reports adds=67 replaces=28, run 2
replaces=95.

Negative tests of the fixed verifier (expected failures):

* Fixed `verify_project.py` against old owner overlay on `4fcdb10`: FAIL,
  96 checks, 2 failures (`scripts.no_orphan_cs_metas`,
  `prepare.dropped_files_absent`) — `verify-fixed-negative-owner-4fcdb10.json`.
* Fixed `verify_project.py` against old owner overlay on old CI `8a37e22`: FAIL,
  96 checks, 2 failures (`scripts.no_zero_byte_cs`,
  `prepare.dropped_files_absent`) — `verify-fixed-negative-owner-8a37e22.json`.
* Fixed `build_patch.py` refuses the old `8a37e22` prepared tree:
  `ERROR: prepared project still contains dropped file: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs`, rc=1.

## 5. Independent helper checker

`check_ci_overlay_compat.py --self-test`: all 4 checks true (`clean_fixed_overlay_passes`,
`zero_byte_prepared_fails`, `orphan_meta_overlay_fails`,
`forbidden_overlay_fails`), rc=0.

Against real prepared `proj-main` and CI checkout (`--ci-repo C:\taming\ci-repo`):

```text
# old owner overlay (96 files)
[agent30-ci-compat] FAIL: overlay_files=96 bytes=927819 adds=68 replaces=28 merged_cs=396 missing_cs_meta=0 orphan_cs_meta=1 zero_byte_cs=0 duplicate_guid=0
[agent30-ci-compat] ERROR: overlay contains DROP_FILES paths: ['Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta']
[agent30-ci-compat] ERROR: merged project contains DROP_FILES paths: ['Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta']
[agent30-ci-compat] ERROR: orphan .cs.meta files (no matching .cs): ['Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta']
rc=1

# patched owner overlay (95 files)
[agent30-ci-compat] PASS: overlay_files=95 bytes=927541 adds=67 replaces=28 merged_cs=396 missing_cs_meta=0 orphan_cs_meta=0 zero_byte_cs=0 duplicate_guid=0
rc=0
```

Evidence: `checker-old-owner-fail.json`, `checker-fixed-pass.json`.

## 6. Broader integration audit (unpatched owner overlay)

`audit_tam04_integration.py` was run read-only against the unpatched owner
branch (`origin/agent-56/tam04` @ `a794459a`) with fresh pipelines on both CI
refs (`8a37e22` declared, `4fcdb10` current):

```powershell
python taming\tam04\helpers\agent30\audit_tam04_integration.py `
  --ci-repo C:\taming\ci-repo `
  --export-zip C:\taming\artifacts\taming-unity-export-inner.zip `
  --dg-repo C:\dgps4-a30\repo --owner-ref origin/agent-56/tam04 `
  --ci-declared-ref 8a37e22 --workdir C:\taming\a30\audit `
  --json-out C:\Users\RDP\AppData\Local\Temp\opencode\tam04-a30\integration_audit.json
```

Observed in `evidence/integration-audit-4fcdb10.json` (52,986 B sha256
`faa93cad87d61ceea91b60d59037f5c214832022d4714650bfc3fc2c70e9d18e`):

* `overlay_manifest_ok=true` (96 files/927,819 B; `manifest_matches_files=true`
  with 0 sha256/bytes/action mismatches and 0 integrity issues; actions
  add=68, replace=28).
* Declared CI `8a37e22`: validator 1 error / 2 warnings, owner verifier PASS.
* Current CI `4fcdb10`: validator 2 errors / 1 warning, owner verifier FAIL
  `scripts.zero_byte_has_meta`; orphan meta list contains only
  `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`.
* Reference integrity after overlay: `non_builtin_unresolved_guids={}`,
  `dangling_local_fileids={}`, `editor_build_settings_ok=true`,
  `missing_meta_total=0`, scene `m_Script` refs `cs=504`, `dll=2178`.
* Findings (`summary.findings_count=3`): `F-CURRENT-CI-ORPHAN-META` (high),
  `F-CI-WORKFLOW-RUN-PIN` (high: `taming-ios.yml` default/fallback
  `52746669712` vs overlay baseline run `52768422933`), and
  `F-CI-OVERLAY-NOT-LANDED` (medium: `taming-overrides/` has only `README.md`).

## 7. Session-resume revalidation (2026-12-30T15:25Z)

Upstream heads were re-checked: DG `origin/main` `b4cdd43c`, owner
`origin/agent-56/tam04` `a794459a`, public CI `main` `4fcdb108` (all
unchanged from sections 1-6). Fresh end-to-end rerun on a newly downloaded
outer artifact zip (271,248,264 B, sha256
`20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`; inner
`taming-unity-export.zip` 268,010,617 B, sha256
`b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`) and a
fresh CI clone at `4fcdb108`:

* `prepare_project.py@4fcdb10`: `Prepared UnityProject: 386 scripts, 24 plugin
  DLLs, 9 scenes, Unity 6000.0.85f1`, `extracted=7194 dropped=5
  plugin_metas_patched=24`, 7,190 files.
* Unpatched owner `a794459a` overlay: apply `files=96 bytes=927819`; validator
  `2 error(s), 1 warning(s)` including
  `duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`;
  owner verifier `FAIL (95 checks, 1 failures, cs=396 ...)` with
  `scripts.zero_byte_has_meta: None`; `check_ci_overlay_compat.py` FAIL with
  `overlay_files=96 bytes=927819 adds=68 replaces=28 merged_cs=396
  missing_cs_meta=0 orphan_cs_meta=1 zero_byte_cs=0 duplicate_guid=0` and 3
  errors.
* `git -C C:\taming\wt-owner-latest apply --check` and apply of
  `owner_ci_4fcdb10_fix.patch`: rc=0; 5 files changed (delete orphan meta +
  `README.md`, `manifest.json`, `build_patch.py`, `verify_project.py`).
  Resulting hashes matched section 4 exactly (`manifest.json` `aaf806a0...`,
  `README.md` `a096d6bf...`, `build_patch.py` `5dfc92a9...`,
  `verify_project.py` `e398fee7...`).
* Fixed overlay on fresh `proj-main` copy: apply `files=95 bytes=927541`;
  validator `1 error(s), 1 warning(s)` (upstream 6-file IL markers + 59 dummy
  shaders only); owner verifier `PASS (96 checks, 0 failures, cs=396
  plugin_dlls=24 scenes=9)`, `missing_cs_meta=0 meta_files=3619
  massage_sha256=21fa84cb...`, rc=0; `check_ci_overlay_compat.py` PASS
  (`overlay_files=95 bytes=927541 adds=67 replaces=28 merged_cs=396
  missing_cs_meta=0 orphan_cs_meta=0 zero_byte_cs=0 duplicate_guid=0`), rc=0;
  `--self-test` 4/4 true.
* `build_patch.py C:\taming\proj-main C:\taming\overlay-latest-regen`:
  `build_patch OK: files=95 bytes=927541 missing_meta=67 plugin_metas=24
  existing_meta_verified=329 scene_sha256=21fa84cb...`; vs patched overlay
  96 shared files with 0 differing (regen 96 files = 95 payload + manifest,
  owner-fixed 97 = + README).
* Second apply of the fixed overlay to `proj-fixed`: rc=0, same 7,257 files /
  406,099,513 B and identical full-tree digest before and after
  (`071c433546856c36ea452f7c814169622e0522a11c01a677ac659d4b6251c0b1`,
  this rerun's digest construction includes relative paths).
* `audit_tam04_integration.py` rerun with
  `--owner-ref origin/agent-56/tam04 --ci-declared-ref 8a37e22`: reproduced
  `integration-audit-4fcdb10.json` byte-for-byte, sha256
  `faa93cad87d61ceea91b60d59037f5c214832022d4714650bfc3fc2c70e9d18e`;
  `findings=3` (`F-CURRENT-CI-ORPHAN-META`, `F-CI-WORKFLOW-RUN-PIN`,
  `F-CI-OVERLAY-NOT-LANDED`), reference integrity `unresolved_guids=0`,
  `dangling=0`, scene `m_Script` `dll=2178 cs=504`.

## Limits

* No Unity 6000.0.85f1 editor/import/compile or `iOSBuild.PrepareProject` was
  run on this Windows VM; that remains Windows/macOS CI PENDING.
* The 6 upstream IL-marker files (tam02) and 59 dummy shaders (tam05) remain
  out of tam04 scope and are still validator failures/warnings.
* The patch is delivered on a helper branch only; owner branch/integrator must
  rebase or cherry-pick it. Owner report `reports/taming/tam04.md` was not
  edited by this helper.
