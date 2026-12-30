# tam06 — Taming iOS CI patches and validation

## Summary

Delivered a concrete CI patch set, standalone validation scripts, tests, baseline
evidence and install manifest under `taming/ci/` for the public Taming recompile
repository (`aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS`, reference
commit `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c`, Unity `6000.0.85f1`,
AssetRipper export run `52746669712`).

The raw export does not compile (confirmed with Roslyn against exact Unity
6000.0.85f1 managed DLLs and with an independent preflight scan). The existing
workflow had no path to apply tam01-tam05 repair files, `iOSBuild.cs` validated
scenes against the wrong working directory, `prepare_project.py` was broken on
Windows/CRLF metadata, and the inline IPA verifier omitted iPad orientation and
metadata checks. All local script/compile/preflight tests pass; the full Unity
macOS import, IL2CPP build, Xcode archive and real IPA verification remain
CI-PENDING because this Windows agent has no Unity license and no macOS runner.
No original game files, DLLs, binaries or tokens are committed.

## Findings

Confirmed by local commands/evidence:

- **Raw export compile blockers.** `Assembly-CSharp` (331 sources) produces
  **142 Roslyn errors in 15 files** (`CS1525` x72, `CS1547` x70), all from
  `void objX = /*Error ... Stack underflow*/;`-style IL recovery markers.
  `Assembly-CSharp-firstpass` (8 sources) produces **2 parse errors** at
  `Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTweenModuleUI.cs(247,8)`
  (`CS1547`) and `(247,59)` (`CS1525`). A diagnostic probe that only replaced
  that line with `object obj4 = null;` exposed **236 semantic errors across 8
  DOTween files** (`CS0030` x100, `CS0246` x66, `CS0117` x17, `CS0019` x12,
  `CS1061` x8, `CS0122` x8, `CS0144` x6, `CS0023` x5, `CS0103` x4, `CS0426`
  x4, `CS0234` x4, `CS0123` x1, `CS1510` x1). The probe is evidence for tam02,
  not a fix.
- **Preflight scan on raw export** (`validate_taming_project.py`): 16 C# files
  containing **217 hard marker matches**, 295 `Dummy class` stubs, 2 zero-byte
  C# files (`DemoShowcase.cs`, `Hstatus2Manager.cs`), 11 missing `.cs.meta`
  files, 59/59 shaders marked `DummyShaderTextExporter`, 331 exported scripts,
  24 plugin DLLs, 9 scenes, Unity `6000.0.85f1`.
- **`iOSBuild.cs` scene-path bug.** The original check
  `if (!File.Exists(scene))` resolves `Assets/...` against the Unity process
  working directory. The workflow launches Unity from `$GITHUB_WORKSPACE` while
  the project is `$GITHUB_WORKSPACE/UnityProject`, so every build scene check
  fails in batch mode. Patched to resolve via
  `AssetDatabase.LoadAssetAtPath<SceneAsset>(scene)` and a path rooted at
  `Path.GetDirectoryName(Application.dataPath)`. Both original and patched
  `iOSBuild.cs` compile with Roslyn (`ok=True, errors=0`), so this is a runtime
  logic fix; the patch also moves `BuildTargetGroup.iOS` calls to
  `NamedBuildTarget.iOS` and adds `VerifyConfiguredPlayer(...)` post-checks plus
  the log marker `[iOSBuild] Verified configured iOS PlayerSettings.`.
- **`prepare_project.py` portability bugs.** On Windows the upstream selftest
  fails with `AssertionError: ['Assets\\Plugins\\Test.dll.meta']` because
  `os.path.relpath` returns backslashes. Meta patching matched only LF, read/write
  without `newline=""` converted CRLF, and the drop postcondition only checked
  `UnityEngine.UnityConsentModule.dll`. Patched with `rel_posix()`, LF/CRLF
  matching and line-ending preservation, full `DROP_FILES` postcondition, and
  LF+CRLF selftest coverage. Real export run: `Prepared UnityProject: 331
  scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1` and `prepare_project OK:
  extracted=7136 dropped=3 plugin_metas_patched=24 library_preserved=False`.
- **Workflow gaps.** No overlay application step existed, so tam01-tam05 fixes
  could not reach Unity. The embedded inline IPA verification checked only
  `UISupportedInterfaceOrientations` (not `~ipad`), did not require
  `UIDeviceFamily`, `CFBundleSupportedPlatforms` or the five Info.plist metadata
  keys, rejected fat Mach-O binaries and did not reject unexpected/unsafe zip
  members. Also, Unity batchmode can exit 0 while the log contains `error CS...`
  or while `PrepareProject`/`Build` never logs completion, which the patched
  workflow now rejects explicitly.
- **Reference evidence hashes** (`taming/ci/baseline/upstream.json`): upstream
  `taming-ios.yml` sha256 `fabf9b9e...`, `prepare_project.py` `4ec511e3...`,
  `iOSBuild.cs` `d5ce8f96...`, export zip 266,940,036 bytes sha256
  `af45c31ca0628933db5eff291edd0de1eefb25551ce207baf899e6fb274f4016`.

Hypotheses / not yet evidenced on a real macOS run:

- Adding `ENABLE_USER_SCRIPT_SANDBOXING=NO` to `xcodebuild archive` is defensive
  for Xcode 15+ script sandboxing with Unity's framework build phase; no Xcode
  26 log exists here to prove a failure without it.
- `verify_ipa.py` now requires `UIDeviceFamily == [1, 2]` and
  `CFBundleSupportedPlatforms == ['iPhoneOS']`. These are expected from Unity
  `targetDevice=iPhoneAndiPad` and Xcode's processed Info.plist, but only
  synthetic IPAs have been tested locally.

Blockers:

- **No Unity license / macOS runner:** Unity `6000.0.85f1` is installed at
  `C:\Unity6000\Editor` (installer 4,027,370,920 bytes, sha256
  `E1FEB2552505E78A229178F32566199800376EBFC09ADEB1E73C971707403B5F`), but
  batchmode exits **198** without a license; `UNITY_EMAIL`, `UNITY_PASSWORD`
  and `UNITY_LICENSE` are absent. Full compile/build/archive/verify must run on
  GitHub Actions `macos-26-intel`.
- **Overlay content pending:** `taming-overrides/` is empty in the reference
  repo. The patched workflow deliberately fails at the overlay step until
  tam01-tam05 populate it (starting with tam02's 16 hard-marker files and clean
  DOTween firstpass modules).

## Changes

All under `taming/ci/` on branch `agent-9/tam06`; target paths and sha256 are in
`taming/ci/MANIFEST.json`:

- `files/scripts/taming/prepare_project.py` + `patches/prepare_project.py.diff`
  — `rel_posix`, LF/CRLF meta preservation, all-drop postcondition, expanded
  selftest.
- `files/scripts/taming/iOSBuild.cs` + `patches/iOSBuild.cs.diff` — project-aware
  scene validation, `NamedBuildTarget.iOS` APIs, persisted PlayerSettings
  verification and log marker.
- `files/scripts/taming/apply_taming_overlay.py` (new) — copies
  `Assets/`, `Packages/`, `ProjectSettings/` from an overlay directory into
  `UnityProject`, rejects symlinks, unsafe paths, binary extensions and
  NUL-containing files, requires >=1 file, verifies sha256 after copy and writes
  `overlay-manifest.json`; root `README.md`/`manifest.json` are ignored.
- `files/scripts/taming/validate_taming_project.py` (new) — stdlib preflight for
  Unity version, manifest JSON, scene list/files/metas, dropped duplicate files,
  plugin DLL/metas (Editor-disabled check), hard IL markers (fail), plus dummy
  stubs/zero-byte/missing-meta/dummy-shader warnings; `--strict` optional.
- `files/scripts/taming/verify_ipa.py` (new) — standalone stdlib IPA verifier
  replacing inline workflow Python; checks Payload structure/path safety,
  bundle id/version/build/minOS, iPhone + iPad landscape orientations,
  UIDeviceFamily, CFBundleSupportedPlatforms, five Info.plist metadata keys,
  arm64 iOS Mach-O executable and UnityFramework (thin or fat slice), IL2CPP
  global-metadata.dat, globalgamemanagers, level* scenes, unsigned checks.
- `files/.github/workflows/taming-ios.yml` + `patches/taming-ios.yml.diff` —
  adds `overlay_revision` input/env and overlay-aware Library cache key,
  `Apply Taming repair overlay` step (`apply` + `preflight` before credentials),
  compiler-error and completion-marker gates in import/build steps,
  `ENABLE_USER_SCRIPT_SANDBOXING=NO` in archive, calls standalone verify script,
  uploads overlay/preflight diagnostics and adds summary lines.
- `files/taming-overrides/README.md` — overlay layout/rules and `overlay_revision`
  bump reminder so the directory can exist before tam fixes land.
- `tests/test_ci_scripts.py` (31 unittest cases) and
  `tests/check_workflow_bash.py`; `tools/roslyn_compile_check.py` offline
  compile harness; `baseline/` raw JSON/log evidence and `upstream.json`;
  `README.md`, `MANIFEST.json`, `VALIDATION_CHECKLIST.md`.

## Verification

Commands run from `C:\dgps4-a9\repo` or `C:\taming` (Python 3.12.10, PyYAML
6.0.5, dotnet SDK 10.0.405, Unity 6000.0.85f1):

- `git -C C:\taming\ci-repo apply --cached --check patches/*.diff` → exit 0
  against reference index (3 files: prepare +32/-12, iOSBuild +75/-9, workflow
  +52/-122).
- `python -m unittest discover -s taming/ci/tests` → `Ran 31 tests ... OK`
  (prepare selftest, overlay replace/add/dry-run/safety, preflight, 15 IPA
  verifier cases, workflow/YAML assertions).
- `python taming/ci/tests/check_workflow_bash.py` →
  `workflow=taming-ios.yml steps=26 run_steps_checked=18 bad=0`.
- `python taming/ci/files/scripts/taming/prepare_project.py --selftest` →
  `selftest OK`; unpatched reference selftest fails with the Windows backslash
  assertion above.
- Real export prepare → `Prepared UnityProject: 331 scripts, 24 plugin DLLs, 9
  scenes, Unity 6000.0.85f1`; `extracted=7136 dropped=3
  plugin_metas_patched=24 library_preserved=False`.
- Raw preflight →
  `[preflight] hard_marker_files=16 hard_marker_occurrences=217 dummy_cs=295
  zero_byte=2 missing_cs_meta=11 dummy_shaders=59`, `RESULT: FAILED (1
  error(s), 4 warning(s))`, exit 1 as expected.
- Roslyn baseline →
  `[roslyn] iOSBuild: ok=True errors=0`; firstpass `sources=8 errors=2
  codes={'CS1547': 1, 'CS1525': 1}`; Assembly-CSharp `sources=331 errors=142
  codes={'CS1525': 72, 'CS1547': 70}`; `RESULT: FAILED` (expected).
- Firstpass neutralized probe →
  `firstpass: ok=False sources=8 errors=236` with the code distribution above.
- Patched iOSBuild compile → `[roslyn] iOSBuild: ok=True errors=0`,
  `RESULT: OK`.
- Empty overlay CLI → exit 1 `overlay has 0 file(s), need at least 1`.
- Synthetic IPA CLI tests pass/fail exit codes 0/1 with `RESULT: OK` /
  `RESULT: FAILED`.

Not verified (see `VALIDATION_CHECKLIST.md`): overlay population, Unity
batchmode import/PlayerSettings assertion on macOS, IL2CPP/Xcode archive, and a
real unsigned IPA through `verify_ipa.py`.

## Handoff / Next steps

1. Coordinator/phone: install `taming/ci/files/` into the public CI repo (copy
   `.github/workflows/taming-ios.yml`, `scripts/taming/*.py` + `iOSBuild.cs`,
   `taming-overrides/README.md`) or apply the three diffs with `git apply` and
   copy the three new scripts; optionally copy `taming/ci/README.md`,
   `taming/ci/VALIDATION_CHECKLIST.md`, `taming/ci/MANIFEST.json`,
   `taming/ci/tests/`, `taming/ci/tools/` and `taming/ci/baseline/`.
2. tam01-tam05: populate `taming-overrides/` with text fixes only (tam02 first:
   16 Assembly-CSharp hard-marker files + 8 firstpass DOTween files). Run
   `validate_taming_project.py` locally until hard markers are 0, and bump
   `overlay_revision` when overlay contents change.
3. Dispatch `taming-ios.yml` in `mode=compile` on `macos-26-intel`; expected
   failure before fixes is the overlay/preflight step; after fixes expect
   `[iOSBuild] Verified configured iOS PlayerSettings.` and workflow success.
   Then dispatch `mode=build` to exercise IL2CPP, Xcode archive (verify
   `ENABLE_USER_SCRIPT_SANDBOXING=NO` need/no-need from logs), packaging and
   `verify_ipa.py`; attach logs if any step fails and adjust overlay only.
4. Once all dummy stubs/shaders are replaced, consider switching the overlay
   preflight step to `--strict` for quality gating. Keep Windows/macOS CI
   reruns deterministic with the commands in `taming/ci/README.md`.
