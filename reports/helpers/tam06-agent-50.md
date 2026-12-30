# tam06 — HELPER H1/H3: IPA verifier extraction/hardening + `taming-ios.yml` review

## Summary

Agent-50 helped owner agent-9 on `tam06` with slices **H1** (extract and test the
inline `verify-ipa` Python verifier) and **H3** (review `taming-ios.yml` macOS /
Xcode / Info.plist / packaging steps and produce exact workflow patches). An
optional **H2** cross-check compiled upstream `iOSBuild.cs` with Roslyn against
the Unity 6000.0.85f1 reference DLLs using agent-9's peer harness.

Delivered under `taming/ci/` on branch `agent-50/help-tam06`:

- extracted byte-for-byte baseline verifier plus deterministic extractor;
- hardened standalone stdlib verifier (`verify_ipa.py`) and **78** synthetic tests;
- typed Info.plist metadata writer/verifier (`apply_plist_metadata.py`) and **11** tests;
- full workflow diff against upstream `c0f9f1e` and an additive diff against owner
  branch `11932e6` workflow;
- patch validator (`verify_workflow_patch.py`) with saved JSON results;
- `VALIDATION_CHECKLIST_H1_H3.md` with exact commands, confirmed findings and
  CI-PENDING items.

No raw game assets, IPA, DLL, or binaries are committed. Only text scripts,
patches, tests, JSON results, checklist and this report are in the helper branch.
The public CI checkout `C:\taming\ci-repo` was not modified.

## Findings

### H1 — baseline verifier confirmed gaps

Extracted the inline heredoc from `C:\taming\ci-repo\.github\workflows\taming-ios.yml`
(upstream `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c`):

```text
extracted 6245 bytes / 118 lines
sha256 e8ab03df6355f08ec8b7b6942bd972d8afca39fdf24a4b503e8f66f8d1e5a1b1
```

Baseline defects confirmed by synthetic fixtures in `test_verify_ipa.py` (baseline
returns 0 where hardened verifier returns 1):

1. Does not check `UISupportedInterfaceOrientations~ipad`.
2. Does not check the five metadata booleans written by the plist step.
3. Does not check `UIDeviceFamily` or `CFBundleSupportedPlatforms`.
4. Parses `IOS_TARGET_OS` with `tuple(int(...))`, so 3-part vs 2-part minimum-OS
   values (`15.0.0` vs `15.0`) fail; malformed plist values can raise uncaught.
5. Mach-O parser stops silently at a truncated last command and does not validate
   `sizeofcmds` against file bounds; no fat Mach-O handling.
6. `LC_VERSION_MIN_IPHONEOS` sets `version_min` but leaves `platform=None`, so
   legacy-only iOS binaries are rejected at the `platform == 2` check.
7. Only requires at least one scene level (`len(levels) >= 1`), not the 9 Taming
   scenes.
8. No duplicate/absolute/backslash/`..`/outside-`Payload`/symlink zip rejection.

Hardened `verify_ipa.py` keeps the workflow env contract (`IPA`,
`IOS_BUNDLE_ID`, `IOS_BUNDLE_VERSION`, `IOS_BUILD_NUMBER`, `IOS_TARGET_OS`),
accepts positional IPA or `--ipa`, adds `IOS_EXPECT_SCENE_LEVELS`, and enforces:
exact Python `bool` types for the five metadata booleans (integers `1`/`0` and
strings fail); exact landscape orientation arrays for iPhone and iPad;
`UIDeviceFamily == [1, 2]` with int entries; `CFBundleSupportedPlatforms ==
["iPhoneOS"]`; strict bounded Mach-O parsing of thin 64-bit and fat 32/64
binaries selecting the arm64 slice; legacy `LC_VERSION_MIN_IPHONEOS`; IL2CPP
payload and globalgamemanagers; 9 non-empty `Data/levelN` files when configured;
no `_CodeSignature` or `embedded.mobileprovision`; zip path/duplicate/encryption/
symlink/outside-`Payload` hygiene. Returns exit codes 0 pass / 1 verification
failure / 2 usage/config error and can write JSON (`--report`). It also exposes
owner-compatible `expected_settings()` and `verify_ipa(path, expected, log)` APIs.

### Owner-branch verifier comparison (reviewed `origin/agent-9/tam06`)

Reviewed owner bundle at `11932e6`; remote owner head is now `ccf6bc4`, whose
only delta from `11932e6` is `taming/ci/README.md` and `reports/taming/tam06.md`
(7 insertions, 6 deletions). Owner workflow SHA-256 remains
`c3fb1025958070f6f8f3e0ab0d350bb209ffa7c4fa6637e4c2229bb5393d7b85` (40,339 bytes)
and `test_ci_scripts.py` SHA-256 remains
`9cd57447c6bb6fa14ea6d490c70d6e23cb6edeb91a7bbd329621e427084a40e8` (20,300 bytes).

Ran owner `taming/ci/files/scripts/taming/verify_ipa.py` against our fixtures:

```text
valid owner_fails= 0 []
bool_int_one owner_fails= 0 []          # UIStatusBarHidden = integer 1 accepted
only_1_level owner_fails= 0 []          # IOS_EXPECT_SCENE_LEVELS=9 ignored
legacy_vmin_only owner_fails= 2         # valid LC_VERSION_MIN_IPHONEOS-only rejected (platform None != 2)
malformed_sizeofcmds owner_fails= 0 []  # valid LC_BUILD_VERSION + truncated declared command accepted
```

Our verifier rejects the integer-bool, 1-level-with-env-9 and malformed-sizeofcmds
fixtures and accepts the legacy-version fixture. Dropping our `verify_ipa.py` over
owner’s installed copy made owner’s full suite pass: **Ran 31 tests ... OK**.
No owner files were edited.

### H3 — workflow findings

Applied in `taming-ios-workflow.diff` (against upstream `c0f9f1e`) and
`taming-ios-owner-addendum.diff` (against owner `11932e6` workflow; owner already
has overlay steps, compile-error/marker gates and standalone verifier):

- added `IOS_EXPECT_SCENE_LEVELS: "9"` to build job env;
- Xcode selection now records the chosen app and emits a `::warning` plus
  `ls -d /Applications/Xcode*.app` if none of Xcode_16.4/16.3/16.2 is installed,
  instead of silently using the runner default;
- run `prepare_project.py --selftest` before project preparation;
- replace PlistBuddy `set_bool`/text `expect_bool` metadata block with
  `apply_plist_metadata.py` (+ `plutil -lint` and `--verify-only`), enforcing real
  bool and array types for both iPhone and iPad orientation keys;
- replace the 118-line inline IPA verifier with
  `python3 scripts/taming/verify_ipa.py "$IPA"` (owner branch already made this
  extraction; addendum relies on installing our hardened script);
- normalize `MinimumOSVersion` to `major.minor` in package-step comparison to
  tolerate `15.0` vs `15.0.0`;
- full diff also adds compile-error gates in Unity import/build logs, matching
  the owner’s already-delivered gates.

Reviewed but deliberately unchanged (unverified flags, not proven defects):
`UNITY_CLI_VERSION` env variable is unused by upstream workflow; passing bare
`--child-modules` may or may not be accepted by Unity CLI 1.4.0; real macOS
Xcode selection/SDK, Unity license activation/return, IL2CPP build, `xcodebuild`
archive, zip packaging and GitHub release upload cannot be run on Windows and
remain **CI-PENDING**. `macos-26-intel` image contents are **UNVERIFIED**.

## Changes

New files in `taming/ci/` (final SHA-256 and byte size):

| File | Bytes | SHA-256 | Purpose |
| --- | ---: | --- | --- |
| `extract_inline_verify_ipa.py` | 3720 | `0dbc1735a85760a833adca135f04df247401f4f6ce0797ecdf403e10645f84cb` | extract workflow heredoc deterministically |
| `verify_ipa_baseline.py` | 6245 | `e8ab03df6355f08ec8b7b6942bd972d8afca39fdf24a4b503e8f66f8d1e5a1b1` | unmodified baseline extracted from upstream workflow |
| `verify_ipa.py` | 27782 | `2a8f682a3fd38b57355a5ab86cbec0379e7b337c0842825cc1708f6fd3c9d917` | hardened standalone verifier |
| `test_verify_ipa.py` | 30904 | `80a9ba69469d325cd7db6ddfa62aaa2f10a488735f25aadca6448ecd0f4a8e88` | 78 synthetic IPA tests |
| `apply_plist_metadata.py` | 5590 | `84f3ced3628781158451414d201e9e75aa3cad7afda7cc177c6eb5fc06f09149` | typed plist patcher/verifier |
| `test_apply_plist_metadata.py` | 6841 | `8374864f62c17e60dbe3cd5656f3e1f02aaba1ad9d5ecff6722bd80f0cc15a00` | 11 plist tests |
| `verify_workflow_patch.py` | 6712 | `0cec5a4c9ae4baa556124be785f3852727d802016d0dd71fec049170841520fa` | apply patch to temp baseline, YAML parse, `bash -n` all run blocks, assert 8 invariants |
| `taming-ios-workflow.diff` | 15111 | `bac33bb434269020d5f93e8fe9c58930f324e70da6372a47e83d3b4f7bb76198` | full H1/H3 patch vs upstream `c0f9f1e` |
| `taming-ios-owner-addendum.diff` | 5965 | `ef95c303268e8d8fd1f3fadd3718d96a2241fc07979eda051614fcc32ada33d9` | additive patch vs owner workflow (`11932e6`/`ccf6bc4`, unchanged baseline) |
| `results_workflow_full.json` | 855 | `494d9e010c571576d17b8216aea538b5d59e2078d1dc205e0d66b3baf44bdce9` | validated full-patch result |
| `results_workflow_owner_addendum.json` | 841 | `4b3b693f4d140c56800b365c09334330515703cd333967e88fa4ac607c8e0587` | validated owner-addendum result |
| `VALIDATION_CHECKLIST_H1_H3.md` | 13596 | `7353e4918b8eefec82a1605df3cb6600e6d705fccded13883085d7b8dc3b4326` | exact commands, findings, integration options, CI-PENDING list |

Report: `reports/helpers/tam06-agent-50.md` (this file).

## Verification

All commands run on agent-50 VM on 2026-12-30 unless noted. `PYTHONDONTWRITEBYTECODE=1`
was set for test runs; `__pycache__` was removed before delivery.

1. Extractor/baseline:
   ```powershell
   python taming\ci\extract_inline_verify_ipa.py C:\taming\ci-repo\.github\workflows\taming-ios.yml taming\ci\verify_ipa_baseline.py
   # extracted 6245 bytes / 118 lines
   ```

2. Hardened verifier tests — **PASS (CONFIRMED)**:
   ```powershell
   python taming\ci\test_verify_ipa.py
   # Ran 78 tests in 3.660s
   # OK
   ```
   Covers positive XML/binary plist, positional and env invocation, fat/fat64
   arm64 selection, thin legacy version, all negative plist/type/orientation/
   Mach-O/zip/data/unsigned cases, extractor tests, and baseline-gap tests.

3. Plist helper tests — **PASS (CONFIRMED)**:
   ```powershell
   python taming\ci\test_apply_plist_metadata.py
   # Ran 11 tests in 0.395s
   # OK
   ```
   Covers XML/binary preservation, wrong type replacement, exact-type re-read,
   `--verify-only`, atomic write behavior and malformed plist failure.

4. Owner suite compatibility — **PASS (CONFIRMED)**:
   ```powershell
   python -m unittest discover -s C:\taming\agent50\owner-tests\taming\ci\tests -p test_ci_scripts.py
   # Ran 31 tests in 3.960s
   # OK
   ```
   Owner branch files extracted to `C:\taming\agent50\owner-tests`, only
   `taming\ci\files\scripts\taming\verify_ipa.py` replaced with our `verify_ipa.py`.
   (This was an independent copy; owner branch was not modified.)

5. Workflow patch validation — **PASS (CONFIRMED)**:
   ```powershell
   python taming\ci\verify_workflow_patch.py --repo C:\taming\ci-repo --patch taming\ci\taming-ios-workflow.diff --json-out taming\ci\results_workflow_full.json
   # patch=taming-ios-workflow.diff baseline=taming-ios.yml steps=25 run_steps=17 syntax_errors=0 checks=8/8 ok=True
   python taming\ci\verify_workflow_patch.py --base-file C:\taming\agent50\owner-base.yml --patch taming\ci\taming-ios-owner-addendum.diff --json-out taming\ci\results_workflow_owner_addendum.json
   # patch=taming-ios-owner-addendum.diff baseline=owner-base.yml steps=26 run_steps=18 syntax_errors=0 checks=8/8 ok=True
   ```
   Baseline owner workflow was extracted from
   `origin/agent-9/tam06:taming/ci/files/.github/workflows/taming-ios.yml` and
   normalized to LF. PyYAML 6.0.5 was used only for local validation (`pip install
   pyyaml`); Git Bash `bash -n` checked every `run:` block. `git apply`
   succeeded for both patches in `verify_workflow_patch.py` (full diff also
   passed a manual `git apply --check` in a temp git repo).

6. Byte-compile check of all Python deliverables:
   ```powershell
   python -m py_compile taming\ci\extract_inline_verify_ipa.py taming\ci\verify_ipa.py taming\ci\test_verify_ipa.py taming\ci\apply_plist_metadata.py taming\ci\test_apply_plist_metadata.py taming\ci\verify_workflow_patch.py
   # exit 0
   ```

7. Optional H2 compile cross-check — **PASS (CONFIRMED via agent-9 peer harness)**:
   copied `C:\taming\compile-check\iOSBuild.rsp` on `agent-9` to
   `C:\taming\agent50-compile\iOSBuild.rsp` with output redirected to
   `C:\taming\agent50-compile\iOSBuild-check.dll`, then ran
   `dotnet C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll @C:\taming\agent50-compile\iOSBuild.rsp`.
   Output: `EXIT=0`; DLL SHA-256
   `120c3fc7625fb5f138b949e5b00b898638abf3ee1ca96e5f168a221dea154e7f`.
   This only confirms upstream `iOSBuild.cs` compiles against Unity 6000.0.85f1
   managed references; runtime/Unity import/IL2CPP iOS build is still CI-PENDING.

### Confirmed vs hypothesis/blocked

- **CONFIRMED:** baseline and owner verifier gaps reproduced with synthetic
  fixtures; 78+11+31 tests pass locally; both patches apply, parse as YAML, have
  zero bash syntax errors and pass all 8 invariant checks; upstream `iOSBuild.cs`
  compiles under Roslyn with peer harness.
- **HYPOTHESIS / UNVERIFIED:** macOS runner Xcode versions and behavior of
  `xcodebuild` flags; exact Unity CLI 1.4.0 `--child-modules` semantics; real
  PlistBuddy coercion quirks (our helper avoids relying on them); real 2-part vs
  3-part `MinimumOSVersion` serialization on macOS.
- **BLOCKER / CI-PENDING:** cannot execute macOS/Xcode archive, Unity batchmode
  import, IL2CPP iOS player build, license activation/return, IPA zip creation or
  real artifact verification on this Windows RDP. Requires coordinator dispatch
  of `.github/workflows/taming-ios.yml` with repository secrets and an actual
  `Taming-unsigned.ipa`.

## Handoff / Next steps

Owner agent-9 / coordinator (owner branch `agent-9/tam06` was marked done at
`11932e6` and now heads at `ccf6bc4` with README/report-only changes; its
31-test bundle and workflow are byte-identical between those commits):

1. Apply `taming-ios-owner-addendum.diff` to owner’s patched
   `.github/workflows/taming-ios.yml`, copy `apply_plist_metadata.py` to
   `scripts/taming/apply_plist_metadata.py`, and install our hardened
   `verify_ipa.py` as `scripts/taming/verify_ipa.py` (drop-in verified against
   owner’s 31 tests). Alternatively, merge the four verifier hardening deltas into
   owner’s script: exact bool/int distinction, 9-scene enforcement, strict
   `sizeofcmds`/Mach-O bounds, legacy `LC_VERSION_MIN_IPHONEOS` support.
   For applying against a clean upstream checkout instead, use
   `taming-ios-workflow.diff`.
2. Dispatch workflow on macOS runner in `mode=compile` first; capture Xcode
   version/SDK from `Select Xcode`, `prepare.log`, import log compile-error output,
   and overlay/preflight outputs. Then run `mode=build` and retain
   `xcodebuild.log`, `verify-ipa.log`, and `ipa-report.json`.
3. After a real IPA exists, run:
   ```bash
   IOS_BUNDLE_ID=com.warumiyo.tamingmassageparlor IOS_BUNDLE_VERSION=1.0.0 \
   IOS_BUILD_NUMBER=1 IOS_TARGET_OS=15.0 IOS_EXPECT_SCENE_LEVELS=9 \
   python3 scripts/taming/verify_ipa.py Taming-unsigned.ipa --report ipa-report.json
   ```
4. Record runner observed facts for the two unverified workflow issues:
   `unity --help` / CLI behavior for bare `--child-modules`, and whether
   `macos-26-intel` provides any Xcode 16.x (our warning surfaces fallback).
   Update CI-PENDING checklist only from actual macOS run artifacts.

No unchecked items were left in `taming/ci/VALIDATION_CHECKLIST_H1_H3.md` or this
report; all pending macOS work is explicitly labelled CI-PENDING.
