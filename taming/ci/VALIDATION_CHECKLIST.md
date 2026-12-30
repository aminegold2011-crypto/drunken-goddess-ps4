# tam06 validation checklist

Status legend: **PASS** = observed locally in this slice; **PENDING** = requires
GitHub Actions macOS runner / Unity license or tam01-tam05 overlay content.
No item is marked PASS without a command and output in the report `tam06.md`.

| Check | Command | Result | Status |
| --- | --- | --- | --- |
| Patch set applies cleanly to reference `c0f9f1e` | `git apply --check patches/*.diff` in public CI checkout | exit 0; 3 files changed (`prepare_project.py` +32/-12, `iOSBuild.cs` +75/-9, `taming-ios.yml` +52/-122) | PASS |
| Patched workflow parses as YAML | `python -c "import yaml; yaml.safe_load(open('.github/workflows/taming-ios.yml'))"` | valid; job `build`, 26 steps, new `overlay` step + `overlay_revision` input | PASS |
| Workflow shell blocks are valid bash | `python taming/ci/tests/check_workflow_bash.py` | `steps=26 run_steps_checked=18 bad=0` | PASS |
| Unit/regression tests | `python -m unittest discover -s taming/ci/tests -v` | `Ran 31 tests ... OK` | PASS |
| Upstream `prepare_project.py --selftest` on Windows | `python scripts/taming/prepare_project.py --selftest` (unpatched) | fails: `AssertionError: ['Assets\\Plugins\\Test.dll.meta']` (backslash path) | PASS (reproduced bug) |
| Patched `prepare_project.py --selftest` | `python scripts/taming/prepare_project.py --selftest` | `selftest OK` (LF + CRLF meta coverage) | PASS |
| Patched prepare on real export | `python scripts/taming/prepare_project.py taming-unity-export.zip UnityProject` | `Prepared UnityProject: 331 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`; `extracted=7136 dropped=3 plugin_metas_patched=24 library_preserved=False` | PASS |
| Preflight on raw prepared project | `python scripts/taming/validate_taming_project.py UnityProject` | exit 1 expected: 16 files / 217 hard markers, 295 dummy stubs, 2 zero-byte, 11 missing metas, 59/59 dummy shaders | PASS (baseline captured) |
| Empty overlay rejected | `python scripts/taming/apply_taming_overlay.py <empty> UnityProject` | exit 1: `overlay has 0 file(s), need at least 1` | PASS |
| Overlay apply/add/manifest + safety tests | `python -m unittest ... OverlayTests` | replace/add actions, dry-run, rejects unknown root, binary extension, NUL file, symlink | PASS |
| Raw export compile baseline | `python taming/ci/tools/roslyn_compile_check.py ... --project UnityProject` | iOSBuild OK; `Assembly-CSharp` 142 errors/15 files; firstpass 2 errors in `DOTweenModuleUI.cs:247` | PASS (baseline captured) |
| Firstpass diagnostic probe | `roslyn_firstpass_probe.json` (line 247 replaced locally, not a fix) | 236 semantic errors across 8 DOTween files | PASS (diagnostic) |
| Patched `iOSBuild.cs` compiles | `roslyn_compile_check.py --iosbuild scripts/taming/iOSBuild.cs` | `iOSBuild: ok=True errors=0`, `RESULT: OK` | PASS |
| Standalone IPA verifier synthetic matrix | `VerifyIpaTests` in unittest run | 15 cases: XML/binary plist/fat arm64 pass; wrong id, portrait, missing `~ipad`, signed, non-arm64, missing metadata/device family/platforms/executable, wrong minOS, unexpected member fail | PASS |
| Populate `taming-overrides/` with tam01-tam05 text fixes | tam01-tam05 handoff | overlay empty in reference repo | PENDING (tam02 etc.) |
| Preflight passes after overlay | `validate_taming_project.py UnityProject --json-out project-preflight.json` | depends on tam02 removing all 16 hard-marker files | PENDING (overlay) |
| Unity batchmode import + PlayerSettings verification | `taming-ios.yml` `unity-import` step on `macos-26-intel` | local Unity exits 198 (no license); requires `UNITY_EMAIL`/`UNITY_PASSWORD`/`UNITY_LICENSE` secrets | PENDING (CI) |
| Unity iOS IL2CPP build + shaders | `taming-ios.yml` `unity` step (`mode=build`) | macos-26-intel + license required | PENDING (CI) |
| Xcode archive with `ENABLE_USER_SCRIPT_SANDBOXING=NO` | `taming-ios.yml` `Archive unsigned app` step | macos Xcode required; flag is defensive (unverified on Xcode 26) | PENDING (CI) |
| Real unsigned IPA passes `verify_ipa.py` | `python3 scripts/taming/verify_ipa.py "$IPA"` | synthetic matrix passed; real archive pending | PENDING (CI) |

## Acceptance mapping

- Concrete CI fixes are in `files/` and `patches/` with line-level diffs
  against reference `c0f9f1e38e36bbff98a52f58dc1d636683dffc9c`.
- Local scripts/tests/selftests/baselines are runnable on any runner with
  Python 3 stdlib + PyYAML (tests) and dotnet SDK + Unity Editor data (Roslyn
  harness).
- No original game files, DLLs, binaries or tokens are included.
- Remaining console/macOS items are listed as PENDING above and in
  `reports/taming/tam06.md`; no hardware/CI PASS is claimed.
