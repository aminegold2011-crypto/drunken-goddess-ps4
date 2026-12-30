# Taming Massage Parlor iOS CI repair slice (tam06)

Concrete CI patches, helper scripts, tests and baseline evidence for the public
recompile repository `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS`.
Everything here was developed against the read-only reference checkout at
commit `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c` (Unity `6000.0.85f1`,
AssetRipper export run `52746669712`). Original game binaries/assets are never
included; all deliverables are text files.

## Layout

```text
taming/ci/
  README.md                     this file
  MANIFEST.json                 target path, action, sha256 and verification per file
  VALIDATION_CHECKLIST.md       local PASS vs CI/macOS PENDING status
  patches/
    prepare_project.py.diff     fixes for scripts/taming/prepare_project.py
    iOSBuild.cs.diff            fixes for scripts/taming/iOSBuild.cs
    taming-ios.yml.diff         fixes for .github/workflows/taming-ios.yml
  files/                        full replacement files (mirror public CI repo paths)
    .github/workflows/taming-ios.yml
    scripts/taming/prepare_project.py
    scripts/taming/iOSBuild.cs
    scripts/taming/apply_taming_overlay.py     (new)
    scripts/taming/validate_taming_project.py  (new)
    scripts/taming/verify_ipa.py               (new)
    taming-overrides/README.md                 (new overlay dir placeholder)
  tests/
    test_ci_scripts.py          31 unittest cases (scripts, overlay, preflight, IPA, workflow)
    check_workflow_bash.py      `bash -n` syntax check for every workflow `run:` block
  tools/
    roslyn_compile_check.py     offline Roslyn compile harness against Unity 6000 DLLs
  baseline/
    upstream.json               reference commit/file hashes + export artifact hash
    project-preflight-raw.json  preflight result on raw export (expected FAIL)
    preflight-raw.log
    roslyn_baseline_raw.json    raw export compile baseline (expected FAIL)
    roslyn_baseline_raw.log
    roslyn_original_iosbuild_raw.json/.log
    roslyn_patched_iosbuild_raw.json/.log
    roslyn_firstpass_probe.json/.log  diagnostic probe (see below)
```

## How to install into the public CI repository

From the root of `MyDystopianRobotGirlfriend-Unity-iOS`:

```bash
# Option A: copy full patched files + new scripts
cp -R <this-bundle>/files/.github/workflows/taming-ios.yml .github/workflows/taming-ios.yml
cp <this-bundle>/files/scripts/taming/*.py <this-bundle>/files/scripts/taming/iOSBuild.cs scripts/taming/
mkdir -p taming-overrides && cp <this-bundle>/files/taming-overrides/README.md taming-overrides/README.md

# Option B: apply unified diffs for the three modified upstream files, then copy
# the three new scripts and taming-overrides/README.md as above
git apply <this-bundle>/patches/prepare_project.py.diff
git apply <this-bundle>/patches/iOSBuild.cs.diff
git apply <this-bundle>/patches/taming-ios.yml.diff
cp <this-bundle>/files/scripts/taming/apply_taming_overlay.py scripts/taming/
cp <this-bundle>/files/scripts/taming/validate_taming_project.py scripts/taming/
cp <this-bundle>/files/scripts/taming/verify_ipa.py scripts/taming/

git add .github/workflows/taming-ios.yml scripts/taming taming-overrides
```

The workflow expects `taming-overrides/` at the repository root. Keep the
`files/`, `tests/`, `tools/` and `baseline/` tree under `taming/ci/` if you want
to run the commands below in-repo; `tests/test_ci_scripts.py` resolves scripts
via `taming/ci/files/scripts/taming` (override with `TAMING_CI_SCRIPTS`).

## What is confirmed by local evidence

Reference hashes are in `baseline/upstream.json`; the export artifact used for
all tests is `taming-unity-export.zip`, 266,940,036 bytes, sha256
`af45c31ca0628933db5eff291edd0de1eefb25551ce207baf899e6fb274f4016`.

1. **The raw export does not compile.**
   `tools/roslyn_compile_check.py` compiled the prepared raw project against
   the exact Unity `6000.0.85f1` managed DLLs:
   - `Assembly-CSharp`: 331 sources, **142 errors in 15 files**
     (`CS1525` x72, `CS1547` x70), all from unrecovered IL markers such as
     `void objX = /*Error ... Stack underflow*/;`.
   - `Assembly-CSharp-firstpass`: 8 sources, **2 parse errors** in
     `DOTweenModuleUI.cs` at line 247 (`void obj4 = /*Error ...*/;`).
     A diagnostic probe that replaced only that line with `object obj4 = null;`
     (script left as-is, not a fix) exposed **236 semantic errors across 8
     DOTween files**: `CS0030` x100, `CS0246` x66, `CS0117` x17, `CS0019`
     x12, `CS1061` x8, `CS0122` x8, `CS0144` x6, `CS0023` x5, `CS0103` x4,
     `CS0426` x4, `CS0234` x4, `CS0123` x1, `CS1510` x1. That probe is stored
     as `roslyn_firstpass_probe.json` and is **not** an overlay fix.
   - `validate_taming_project.py` independently finds **16 C# files with 217
     marker matches**, 295 `Dummy class` stubs, 2 zero-byte C# files, 11
     missing `.cs.meta` files, and 59/59 `DummyShaderTextExporter` shaders on
     the raw export.
   - tam02 (and the other tam01-tam05 owners) must supply the overlay content;
     the workflow intentionally fails until `taming-overrides/` contains real
     text fixes.

2. **`iOSBuild.cs` scene validation used a cwd-relative path.**
   `File.Exists(scene)` checked `Assets/...` relative to the Unity process
   working directory. The workflow runs Unity from `$GITHUB_WORKSPACE` while
   the project is `$GITHUB_WORKSPACE/UnityProject`, so the check is wrong for
   batch mode. The patch resolves scenes with
   `AssetDatabase.LoadAssetAtPath<SceneAsset>(scene)` plus a path rooted at
   `Path.GetDirectoryName(Application.dataPath)`. The original and patched
   `iOSBuild.cs` both compile cleanly with Roslyn against Unity 6000 DLLs
   (`roslyn_original_iosbuild_raw.json`, `roslyn_patched_iosbuild_raw.json`),
   so this is a runtime/logic fix, not a compiler error fix. The patch also
   switches `BuildTargetGroup.iOS` calls to `NamedBuildTarget.iOS`, adds a
   post-configure `VerifyConfiguredPlayer(...)` assertion for every persisted
   iOS PlayerSetting, and logs the marker
   `[iOSBuild] Verified configured iOS PlayerSettings.` checked by the workflow.

3. **`prepare_project.py` had Windows/POSIX and CRLF fragility.**
   - `os.path.relpath` returned backslashes on Windows, breaking the upstream
     selftest and any path comparisons; fixed with `rel_posix()`.
   - Plugin `.dll.meta` patching only matched LF; CRLF metadata was missed and
     readers/writers converted line endings. The patch matches both LF and
     CRLF and preserves existing line endings using `newline=""`.
   - The drop postcondition only checked one file; now every `DROP_FILES`
     entry and its `.meta` is verified absent.
   - `--selftest` now covers LF + CRLF metadata.
   - Upstream selftest fails on Windows (`AssertionError: ['Assets\\Plugins\\Test.dll.meta']`);
     patched selftest prints `selftest OK`; real-export run prints
     `Prepared UnityProject: 331 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`
     and `prepare_project OK: extracted=7136 dropped=3 plugin_metas_patched=24 library_preserved=False`.

4. **The workflow embedded IPA verification was incomplete (inline Python).**
   It checked only iPhone orientations, not `UISupportedInterfaceOrientations~ipad`,
   did not require `UIDeviceFamily`/`CFBundleSupportedPlatforms` or the five
   Info.plist metadata keys, did not support fat Mach-O binaries and did not
   reject unsafe/unexpected zip members. `scripts/taming/verify_ipa.py` is a
   standalone stdlib-only replacement with those checks plus arm64 slice
   selection for fat binaries. Synthetic XML/binary-plist/fat-arm64 IPAs pass;
   wrong bundle id, portrait orientations, missing iPad orientations, signed
   IPA, non-arm64 executable, missing metadata keys, wrong `MinimumOSVersion`
   and unexpected root members are covered by tests.

5. **No overlay step existed.** The workflow prepared the raw export and went
   straight to Unity import; tam01-tam05 fixes had no path into CI. The new
   `overlay` step runs after `prepare_project.py` and before the Unity
   credentials check: it applies `taming-overrides/` via
   `apply_taming_overlay.py` (text-only, path-safe, sha256 manifest) and runs
   `validate_taming_project.py` to fail fast in seconds on remaining hard IL
   markers.

## Workflow changes

- New `workflow_dispatch` input `overlay_revision` (default `1`), env
  `OVERLAY_DIR=taming-overrides`, `OVERLAY_REVISION`; `UnityProject/Library`
  cache key is now
  `Library-Taming-iOS-${runner.arch}-${EXPORT_RUN_ID}-ov${OVERLAY_REVISION}-v2`
  so overlay changes invalidate the cache when the revision is bumped.
- New step `Apply Taming repair overlay` (`id: overlay`) between prepare and
  credentials; it fails with `::error` if the overlay dir is missing, applies
  files and writes `overlay-manifest.json` + `project-preflight.json`.
- `unity-import` step now fails if the Unity log contains `error CS...` /
  `Scripts have compiler errors` even when Unity exits 0, and requires the
  `[iOSBuild] Verified configured iOS PlayerSettings.` marker.
- `unity` build step now fails on compiler errors in the log and requires the
  `[iOSBuild] Exported Xcode project:` marker before proceeding.
- `Archive unsigned app` passes `ENABLE_USER_SCRIPT_SANDBOXING=NO` to
  `xcodebuild archive` (defensive for Xcode 15+ script sandboxing with Unity's
  framework build phase; **not yet exercised on macOS**).
- `Verify unsigned IPA package` now calls
  `python3 scripts/taming/verify_ipa.py "$IPA"` instead of embedded inline
  Python.
- Diagnostics artifact and job summary include `overlay.log`,
  `overlay-manifest.json`, `preflight.log`, `project-preflight.json`.

## Overlay usage

`taming-overrides/` must contain only `Assets/`, `Packages/` and/or
`ProjectSettings/` (root `README.md`/`manifest.json` are ignored). The overlay
tool rejects symlinks, unknown top-level entries, path traversal, binary
extensions and NUL-containing files, requires at least one file, verifies
sha256 after copy, and writes a manifest. See
`files/taming-overrides/README.md`.

Example:

```bash
python3 scripts/taming/prepare_project.py \
  artifacts/taming-unity-export/taming-unity-export.zip UnityProject
python3 scripts/taming/apply_taming_overlay.py taming-overrides UnityProject \
  --manifest overlay-manifest.json
python3 scripts/taming/validate_taming_project.py UnityProject \
  --json-out project-preflight.json
```

## Local validation commands and expected results

```bash
python -m unittest discover -s taming/ci/tests -v
# Ran 31 tests ... OK

python taming/ci/tests/check_workflow_bash.py
# workflow=taming-ios.yml steps=26 run_steps_checked=18 bad=0

python scripts/taming/prepare_project.py --selftest
# selftest OK

python taming/ci/tools/roslyn_compile_check.py \
  --unity-data /path/to/Unity/Editor/Data \
  --iosbuild scripts/taming/iOSBuild.cs \
  --project UnityProject --json-out roslyn.json
# iOSBuild ok=True errors=0; raw project fails until overlay is applied
```

`verify_ipa.py` on a real archive (CI-PENDING; no macOS/Unity license here):

```bash
IOS_BUNDLE_ID=com.warumiyo.tamingmassageparlor IOS_BUNDLE_VERSION=1.0.0 \
IOS_BUILD_NUMBER=1 IOS_TARGET_OS=15.0 \
python3 scripts/taming/verify_ipa.py Taming-unsigned.ipa
# [verify-ipa] RESULT: OK
```

## Blockers / handoff

- **Unity macOS CI-PENDING:** this Windows agent has Unity `6000.0.85f1`
  installed (`C:\Unity6000\Editor`, installer sha256
  `E1FEB2552505E78A229178F32566199800376EBFC09ADEB1E73C971707403B5F`), but
  batchmode exits `198` without a license; `UNITY_EMAIL`/`UNITY_PASSWORD`/
  `UNITY_LICENSE` are absent and no macOS runner is available. Full project
  import, IL2CPP build, `xcodebuild archive`, unsigned packaging and the real
  `verify_ipa.py` pass must run on GitHub Actions macOS.
- **Overlay content pending:** `taming-overrides/` is empty in the reference
  repo. The workflow will fail at the overlay step until tam01-tam05 take
  ownership of populating it (starting with tam02's 16 hard-marker files and
  clean DOTween firstpass modules). Merge order recommendation: install this
  CI patch set, then populate `taming-overrides/` and bump `overlay_revision`.
- `validate_taming_project.py --strict` is available for future gating once
  dummy stubs/empty scripts/dummy shaders are replaced; the workflow currently
  uses default mode so only hard compile markers block.
