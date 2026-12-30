# tam06 H1/H3 validation checklist — IPA verifier + `taming-ios.yml` review

Status legend: **CONFIRMED** = reproduced on this VM with command/output;
**HYPOTHESIS / UNVERIFIED** = code-reading risk not executable here (macOS/Xcode);
**CI-PENDING** = must be observed on the GitHub Actions macOS runner.

Reference public repo checkout: `C:\taming\ci-repo` at
`c0f9f1e38e36bbff98a52f58dc1d636683dffc9c` (read-only during review).
Owner branch reviewed: `origin/agent-9/tam06` at
`11932e6b0b1bea4b850108a31ef34d410d507949`; remote head later advanced to
`ccf6bc4627f610959aff2536a70b8dd0d4de021d`, which only changes
`taming/ci/README.md` and `reports/taming/tam06.md`. Owner workflow and test
files are byte-identical between those commits (workflow SHA-256
`c3fb1025958070f6f8f3e0ab0d350bb209ffa7c4fa6637e4c2229bb5393d7b85`, 40,339 bytes;
tests SHA-256 `9cd57447c6bb6fa14ea6d490c70d6e23cb6edeb91a7bbd329621e427084a40e8`).

## Delivered files (`taming/ci/`)

| File | Purpose |
| --- | --- |
| `verify_ipa_baseline.py` | Exact inline Python extracted from `taming-ios.yml` lines 665–784; 6,245 bytes, SHA-256 `e8ab03df6355f08ec8b7b6942bd972d8afca39fdf24a4b503e8f66f8d1e5a1b1`. |
| `extract_inline_verify_ipa.py` | Deterministic extractor for the inline heredoc; test fixture for extraction. |
| `verify_ipa.py` | Hardened standalone stdlib verifier (CLI + owner-compatible `expected_settings`/`verify_ipa` API). |
| `test_verify_ipa.py` | 78 synthetic IPA tests (positive/negative/baseline-gap/fat Mach-O/zip hygiene). |
| `apply_plist_metadata.py` | Typed Info.plist metadata writer/verifier replacing the PlistBuddy `set_bool`/`expect_bool` block. |
| `test_apply_plist_metadata.py` | 11 synthetic plist tests (XML/binary, wrong types, atomic write, verify-only). |
| `taming-ios-workflow.diff` | Full H1/H3 patch against upstream `c0f9f1e` `.github/workflows/taming-ios.yml`. |
| `taming-ios-owner-addendum.diff` | Additive patch against owner `11932e6` workflow (keeps owner overlay/overlay-revision/gates). |
| `verify_workflow_patch.py` | Applies a patch to a temp baseline, parses YAML, runs `bash -n` on all `run:` blocks, asserts 8 invariants. |
| `results_workflow_full.json`, `results_workflow_owner_addendum.json` | Machine-readable results of the two patch validations. |

## H1 — embedded verifier gaps (CONFIRMED)

Baseline extraction command and output:

```powershell
python taming/ci/extract_inline_verify_ipa.py C:\taming\ci-repo\.github\workflows\taming-ios.yml taming/ci/verify_ipa_baseline.py
# extracted 6245 bytes / 118 lines
```

Baseline defects confirmed by fixtures in `test_verify_ipa.py` (the baseline
test returns exit 0 while the hardened verifier returns exit 1):

1. Does not check `UISupportedInterfaceOrientations~ipad`; iPad portrait
   orientations pass the baseline (`test_previous_workflow_gap_ipad_orientation_not_checked_by_baseline`).
2. Does not check the four metadata booleans (`ITSAppUsesNonExemptEncryption`,
   `UIStatusBarHidden`, `UIViewControllerBasedStatusBarAppearance`,
   `UIRequiresFullScreen`, `CADisableMinimumFrameDurationOnPhone`); missing keys
   pass the baseline (`test_previous_workflow_gap_metadata_not_checked_by_baseline`).
3. No `UIDeviceFamily` or `CFBundleSupportedPlatforms` check.
4. `WANT_MIN_OS` is `tuple(int(...))` directly from `IOS_TARGET_OS`; a
   two-part target (`15.0`) never equals a one-part plist/exe value (`15`) and
   an exception on malformed `MinimumOSVersion` is uncaught.
5. `macho_info` silently breaks on truncated load commands and does not check
   `sizeofcmds` bounds; it also has no fat Mach-O support.
6. `LC_VERSION_MIN_IPHONEOS` sets `version_min` but leaves `platform=None`, so
   the baseline rejects legacy-only iOS binaries at `platform == 2`.
7. Only `len(levels) >= 1`; no way to require the 9 Taming scene levels.
8. No zip-slip/absolute/backslash/duplicate/symlink/outside-Payload rejection.

Hardened `verify_ipa.py` behavior (CONFIRMED — `python taming/ci/test_verify_ipa.py -v` →
`Ran 78 tests ... OK`):

- Keeps workflow env contract `IPA`, `IOS_BUNDLE_ID`, `IOS_BUNDLE_VERSION`,
  `IOS_BUILD_NUMBER`, `IOS_TARGET_OS`; adds `IOS_EXPECT_SCENE_LEVELS`
  (default 1; workflow sets 9).
- Accepts positional IPA, `--ipa`, or `$IPA`; strict exit codes 0/1/2.
- Checks exact Python types for the five metadata booleans (`type(x) is bool`,
  so integer `1`/`0` do **not** pass), exact landscape orientation arrays for
  iPhone and iPad, `UIDeviceFamily == [1, 2]` (int types), and
  `CFBundleSupportedPlatforms == ["iPhoneOS"]`.
- Parses thin 64-bit and fat 32/64 Mach-O, selecting the arm64 slice; checks
  bounds on header, `sizeofcmds`, every load command, and `LC_BUILD_VERSION`
  `ntools`; accepts legacy `LC_VERSION_MIN_IPHONEOS` without requiring a
  `platform` field.
- Rejects unsafe/duplicate/encrypted/outside-`Payload`/symlink zip members,
  missing/empty `global-metadata.dat`, missing globalgamemanagers, non-`levelN`
  files, zero-byte levels, fewer than `expect_scenes`, `_CodeSignature`, and
  `embedded.mobileprovision`.
- Optional `--report report.json` and `--no-require-plist-metadata` (diagnostic
  only).
- `apply_plist_metadata.py`: 11 tests pass; writes typed booleans and both
  orientation arrays while preserving XML/binary encoding and unrelated keys,
  atomic replace, re-reads persisted file. PlistBuddy’s existing-type coercion
  behavior itself is **UNVERIFIED** here (no macOS); the helper avoids relying
  on it, and the old `expect_bool` text compare is confirmed unable to
  distinguish `1` from `True`/`"true"` (code reading + owner verifier fixture).

## H3 — workflow review findings

### Applied in `taming-ios-workflow.diff` (upstream baseline) and `taming-ios-owner-addendum.diff` (owner branch)

| Change | Why | Evidence |
| --- | --- | --- |
| `IOS_EXPECT_SCENE_LEVELS: "9"` env | Require all 9 `EditorBuildSettings` scenes in the packaged IPA | `prepare_project.py` `EXPECTED_SCENES` has 9 entries; workflow verifier previously accepted 1 |
| Xcode selection fallback warning + `ls -d /Applications/Xcode*.app` | Silent fall-through to runner default when Xcode 16.4/16.3/16.2 absent | Upstream loop has no `else`; `macos-26-intel` image contents **UNVERIFIED** |
| `prepare_project.py --selftest` before prepare | Catch selftest regression before Unity import | Owner patch fixes Windows selftest; on macOS POSIX also expected to pass |
| Replace PlistBuddy metadata block with `apply_plist_metadata.py` (+ `plutil -lint`, `--verify-only`) | Enforce exact bool/array types and both iPhone/iPad orientation arrays; old text equality on `Print` output cannot check type | 11 plist tests pass; original block had no `~ipad` verify and text-only `expect_bool` |
| Standalone `scripts/taming/verify_ipa.py "$IPA"` | Remove 118-line inline Python; reuse tested hardened verifier | `test_verify_ipa.py` + YAML/bash check |
| Normalize `MinimumOSVersion` major.minor (`GOT_MIN_OS_MM`/`WANT_MIN_OS_MM`) | `15.0` vs `15.0.0` exact-string compare would fail a valid archive | Python normalization tested in workflow patch invariant; macOS plist serialization remains **CI-PENDING** |
| Compile-error gates in import/build steps (full diff; owner already has) | Unity batchmode exit code alone may not reflect log compiler errors | `grep -nE 'error CS...'` in logs; owner independently added same gates |

Patch validation (CONFIRMED, `verify_workflow_patch.py`):

```text
patch=taming-ios-workflow.diff baseline=taming-ios.yml steps=25 run_steps=17 syntax_errors=0 checks=8/8 ok=True
patch=taming-ios-owner-addendum.diff baseline=owner-base.yml steps=26 run_steps=18 syntax_errors=0 checks=8/8 ok=True
```

### Owner-branch verifier gaps found while reviewing `origin/agent-9/tam06` (CONFIRMED)

Executed owner `taming/ci/files/scripts/taming/verify_ipa.py` on our synthetic fixtures:

```text
valid owner_fails= 0 []
bool_int_one owner_fails= 0 []          # UIStatusBarHidden = integer 1 accepted (1 == True)
only_1_level owner_fails= 0 []          # IOS_EXPECT_SCENE_LEVELS=9 ignored; >=1 only
legacy_vmin_only owner_fails= 2         # rejects LC_VERSION_MIN_IPHONEOS-only as platform None != 2
malformed_sizeofcmds owner_fails= 0 []  # valid LC_BUILD_VERSION + truncated declared cmd accepted
```

Our `verify_ipa.py` fails the integer-bool, 1-level-with-env-9, and malformed
Mach-O fixtures and accepts the legacy-version fixture (covered by
`test_verify_ipa.py`). It also passes the owner’s full `test_ci_scripts.py`
suite as a drop-in replacement: **Ran 31 tests ... OK** (owner tests copied to
`C:\taming\agent50\owner-tests`, only `verify_ipa.py` swapped). Therefore
replacing the installed `scripts/taming/verify_ipa.py` with our version is
compatible with owner tests, and our owner-addendum sets
`IOS_EXPECT_SCENE_LEVELS=9` for it.

### Reviewed but intentionally not changed

- **`UNITY_CLI_VERSION` is unused** (CONFIRMED by grep: declared at upstream
  line 154, no later reference). `install.sh` and the CLI binary are SHA-256
  verified; the comment claims the CLI version pins a manifest but the variable
  is not passed. Left unchanged because CLI flag/env support is **UNVERIFIED**.
- **`--module ios ... --child-modules`** has no value after `--child-modules`.
  Whether the Unity CLI 1.4.0 treats this as a boolean modifier or expects a
  value is **UNVERIFIED**; do not change until `unity install --help` is
  captured on macOS/Linux. If the flag is wrong, the step fails loudly before
  Unity import, not silently.
- **Archive/package flags**: `CODE_SIGNING_ALLOWED=NO`, `CODE_SIGNING_REQUIRED=NO`,
  empty identity/team/profile, `zip -qry -X` (the `y` preserves framework
  symlinks) reviewed; owner’s added `ENABLE_USER_SCRIPT_SANDBOXING=NO` is a
  reasonable defensive setting but **CI-PENDING** until macOS archive runs.
- **Unity license activation / seat return**: `.ulf` fallback and failure
  paths reviewed; no proven defect, but real activation/return is **CI-PENDING**
  and requires repository secrets. No secrets were read/logged here.
- **Release upload**: `gh release view/upload --clobber/create` runs only on
  successful build mode and uses `GITHUB_TOKEN`; no local test possible
  (**CI-PENDING**).
- **Overlay application**: owner branch already adds overlay/preflight steps.
  Our upstream diff intentionally does not duplicate that work; use the owner
  addendum to combine.

## Exact integration commands

### Option A — owner branch (`agent-9/tam06`) plus H1/H3 addendum

```powershell
# In the public CI repo checkout containing owner's taming/ci/files applied:
git apply <DG-bundle>/taming/ci/taming-ios-owner-addendum.diff
copy <DG-bundle>\taming\ci\apply_plist_metadata.py scripts\taming\apply_plist_metadata.py
copy <DG-bundle>\taming\ci\verify_ipa.py scripts\taming\verify_ipa.py
python <DG-bundle>\taming\ci\verify_workflow_patch.py `
  --base-file <owner-workflow-baseline.yml> `
  --patch <DG-bundle>\taming\ci\taming-ios-owner-addendum.diff
```

(`--base-file` is only needed to re-run the local patch test; after applying,
the production file is already patched. Our verifier passes owner’s 31 tests.)

### Option B — upstream `c0f9f1e` plus standalone H1/H3 patch

```powershell
git -C <public-ci-repo> apply <DG-bundle>/taming/ci/taming-ios-workflow.diff
copy <DG-bundle>\taming\ci\apply_plist_metadata.py <public-ci-repo>\scripts\taming\apply_plist_metadata.py
copy <DG-bundle>\taming\ci\verify_ipa.py <public-ci-repo>\scripts\taming\verify_ipa.py
python <DG-bundle>\taming\ci\verify_workflow_patch.py --repo <public-ci-repo> `
  --patch <DG-bundle>\taming\ci\taming-ios-workflow.diff
```

## Local verification checklist

- [x] Baseline inline verifier extracted byte-for-byte (SHA-256 `e8ab03df...e5a1b1`).
- [x] `python taming/ci/test_verify_ipa.py -v` — 78 tests OK (exit 0).
- [x] `python taming/ci/test_apply_plist_metadata.py -v` — 11 tests OK (exit 0).
- [x] Our `verify_ipa.py` dropped into owner test tree — 31 tests OK (exit 0).
- [x] Full workflow diff applies to upstream `c0f9f1e`, YAML parses, 17 `run:` blocks pass `bash -n`, 8/8 invariants.
- [x] Owner addendum applies to `11932e6` workflow, YAML parses, 18 `run:` blocks pass `bash -n`, 8/8 invariants.
- [x] Independent Roslyn compile of upstream `scripts/taming/iOSBuild.cs` against Unity 6000.0.85f1 managed DLLs via agent-9 harness: exit 0 (DLL SHA-256 `120c3fc7625fb5f138b949e5b00b898638abf3ee1ca96e5f168a221dea154e7f`; helper output under `C:\taming\agent50-compile`).
- **CI-PENDING (macOS/GitHub Actions):** real Xcode selection/SDK, Unity install/license, overlay compile, Unity import (`iOSBuild.PrepareProject`), IL2CPP player build, `xcodebuild archive`, package, and real IPA verification.

## Next actions

1. Owner/coordinator: apply `taming-ios-owner-addendum.diff` to owner workflow and install `apply_plist_metadata.py`; replace `scripts/taming/verify_ipa.py` with our verified version (passes owner tests) or merge the four hardening differences.
2. Run `taming-ios.yml` in `mode=compile` first on macOS with real secrets; inspect `Prepare Unity project`, `Add Info.plist metadata` (only build mode), and compile logs.
3. Run `mode=build`; if archive fails, capture `xcodebuild.log`, Xcode version/SDK from `Select Xcode`, and whether `ENABLE_USER_SCRIPT_SANDBOXING=NO` was needed.
4. After first real IPA artifact, rerun:
   ```bash
   IOS_BUNDLE_ID=com.warumiyo.tamingmassageparlor IOS_BUNDLE_VERSION=1.0.0 \
   IOS_BUILD_NUMBER=1 IOS_TARGET_OS=15.0 IOS_EXPECT_SCENE_LEVELS=9 \
   python3 scripts/taming/verify_ipa.py Taming-unsigned.ipa --report ipa-report.json
   ```
