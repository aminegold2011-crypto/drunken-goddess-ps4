# tam07 — Taming integration: merge tam01-tam06 deliverables into MDRG `taming-overrides` + Unity CI

## Summary

Integrated the tam01-tam06 Taming Massage Parlor workstreams into one text-only MDRG candidate tree, rooted on MDRG `main` `4fcdb108046176bd626e7ed0981ce727f546e13f` (which already contains tam03's ILSpy pipeline and tam06's CI overlay via `8a37e22`). The local candidate branch `tam07/candidate` is commit `d51144318c4f2574b606a40ed7e67c96419fcec6` (tree `dee4587305938996e880f96d86621f9f3063c79d`, parent `4fcdb108046176bd626e7ed0981ce727f546e13f`, 2027-01-01T03:01:48Z):

- **425 files vs MDRG main**: 422 added, 3 modified (`.github/workflows/taming-ios.yml`, `scripts/taming/apply_taming_overlay.py`, `taming-overrides/README.md`), 108,768 insertions(+), 44 deletions(-), 2,970,006 bytes total.
- **`taming-overrides/`**: 420 payload files (2,810,463 B) + `deletions.json` + `manifest.json` + `README.md` = 423 files.
  - tam02: **234** `.cs` overrides (226 `Assembly-CSharp` + 8 DOTween firstpass).
  - tam04: **94** curated project/settings/plugin-meta/scene-meta files.
  - tam05: **92** files (91 overlay assets incl. reconstructed shaders/materials + pruned `Assets/Scenes/MassageRoom.unity`).
  - `deletions.json`: the 6 superseded TMP stub `.shader`/`.shader.meta` paths.
- **Workflow**: `export_run_id=52770793666`, `overlay_revision=2`, scoped Library cache key, split overlay/preflight steps, deletion-aware overlay step.
- **Applier**: adds optional root `deletions.json` support with path overlap/escape validation and idempotent deletion reporting.

The complete candidate is exported in this branch under `taming/tam07/candidate/` and can be landed with `taming/tam07/install_candidate.py`; the deterministic builder is `taming/tam07/build_candidate.py`, and the two unified diffs are in `taming/tam07/patches/`.

**Truthful outcome:** local overlay application, tam05 verification, workflow invariants, unit/regression tests, and install checks **PASS**. MDRG remote push and Unity CI dispatch are **BLOCKED** because the available `PROJECT_TOKEN` is pull-only (`push=false`, `admin=false`; workflow dispatch returns HTTP 403, ref/contents writes return HTTP 404). No Unity Editor/license exists on this RDP. `validate_taming_project.py` intentionally exits 1 on **4 remaining raw hard-marker C# files** owned by the tam08-tam11 batches, so Unity preflight would still fail and **no Unity compile/build run ID or compile logs exist**. This is not reported as a Unity pass.

## Findings

### Recovered inputs and source commits

- MDRG public repo: `https://github.com/aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS`, cloned to `C:\taming\mdrg`; `main` = `4fcdb108046176bd626e7ed0981ce727f546e13f` (confirmed via API `GET /git/ref/heads/main` at 2027-01-01T03:02:53Z).
- Run `52770793666` artifacts (downloaded with `PROJECT_TOKEN` via GitHub artifacts API):
  - `taming-unity-export` outer zip: 271,249,542 B, SHA-256 `27edb3c6cf84be5ab8ba8d9a3a7764df2e24d1062baeb7392e5ef108e06db2af`; inner `taming-unity-export.zip`: 268,011,043 B, SHA-256 `7ea29ccc08cff0dfca9a2a08260c418829b16fd3d8ea6d15fa0b3e1b6d7b5a34`.
  - `taming-scripts` outer zip: 3,030,339 B, SHA-256 `051a125b51a5ed553469eebe1915bcb5443a8e55bbef1334272fea60cd2bbd34`; inner `taming-scripts.zip`: 3,192,532 B, SHA-256 `5685e66f5037eb9606f2b3c8fcb54472ac8f3a637cabb938bd6bcb7b850be650`.
- Deliverable source branches pinned during assembly:
  - tam01 `agent-33/tam01` @ `8eddca67` (inventory/analysis only; no overlay payload).
  - tam02 `agent-59/tam02` @ `39551715` (overrides root had 275 paths; 234 selected: excludes `Properties/AssemblyInfo.cs`, `_PrivateImplementationDetails_.cs`, `wip_partial/`, raw/marker files).
  - tam03 `agent-36/tam03` @ `c70bce13` (already merged into MDRG main).
  - tam04 `agent-56/tam04` @ `a794459a` (98 paths -> 94 curated; drops stale `_PrivateImplementationDetails_.cs.meta` and old-baseline `MassageRoom.unity`).
  - tam05 `agent-52/tam05` @ `b4bf4545` (`apply_tam05.py --apply` on fresh run-707 export: `created=28 removed=6 written=91`, `scene_written=true`, `semantic_materials=7`).
  - tam06 `agent-9/tam06` @ `ccf6bc46` (already merged into MDRG main).
- Helper branches used and credited:
  - `agent-36/help-tam07` @ `21474114`: unified 420-file candidate payload, `build_candidate.py`, local reset/reapply evidence.
  - `agent-9/help-tam07` @ `0627873e`: hardened `taming-ios.yml` (SHA-256 `e5ff105a46e07ae98231d215d08ae09c410fbddc2e357d2a58802e22f1e3af85`, 40,821 B), deletions-aware `apply_taming_overlay.py` (`8a82c17e327efec0ad0216e0e9a591d8bb0d280d62835f7cfef29deeb27c88a5`, 12,054 B), 404-byte `deletions.json` (`8fa5b9a5b0262f307e13b6edd22d98500062ad61ba15382dd0738425e06e33cd`), invariant checker and 16 unit tests.
  - `agent-30/help-tam07` @ `8135e49a`: independent verification and tam04/tam05 defect findings.

### MDRG access and CI state (probe 2027-01-01T03:02:53Z)

- `GET /repos/.../MyDystopianRobotGirlfriend-Unity-iOS` -> 200, `permissions`: `pull=true`, `push=false`, `maintain=false`, `admin=false`, `triage=false`.
- `GET /actions/workflows/taming-ios.yml` -> 200, workflow id `474306483`, state `active`.
- `GET /actions/workflows/474306483/runs` -> `total_count=0`.
- `GET /git/ref/heads/tam07/candidate` -> 404 (no candidate branch exists remotely; 100 listed branches contain none matching `tam07`/`candidate`).
- `POST /actions/workflows/taming-ios.yml/dispatches` (`ref=tam07/candidate`) -> **403** `Must have admin rights to Repository.`
- `POST /git/refs` -> **404**; `PUT /contents/tam07-probe.txt` -> **404**.
- Therefore the candidate branch exists only in the local MDRG clone (`C:\taming\mdrg`) and is exported losslessly in this DG branch; remote branch, commit, and workflow run are **BLOCKED/PENDING**, not complete.
- Full sanitized request status/body evidence: `taming/tam07/evidence/mdrg_probe.json`.

### Residual project blockers and warnings after overlay

`validate_taming_project.py C:\taming\verify707` result: **1 error, 1 warning, exit 1**.

- Error: 4 raw C# files still contain `/*Error: End of method reached without returning.*/;` marker occurrences (5 total):
  - `Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs:469`
  - `Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs:764`
  - `Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs:10660` and `:10675`
  - `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatusPage.cs:1650`
- Warning: `2/56 shader(s) are AssetRipper DummyShaderTextExporter stubs` for `Assets/Shader/UI_HeartSaturation.shader` and `Assets/Shader/UI_Multiply.shader`. tam05's verifier reports these as reconstructed custom UI shader bodies whose header comments mention the generator string (false positive of the validator comment scan), with the UI shader contract checks passing. tam05 explicitly records `bodies_original_recovered=false` for those reconstructed UI shader bodies (behavior reconstructed from material/scene/script evidence; original shader bytecode was not recovered). This limitation must not be presented as recovered original bytecode.
- The remaining 4 marker files are outside tam02's clean overrides and must be replaced by the active tam08-tam11 reconstruction batches before Unity preflight can pass.

## Changes

Pushed branch `agent-2/tam07` (first delivery commit `7a4133b5`; report/evidence follow-up commit adds this report and rebuild evidence) adds `taming/tam07/`:

- `candidate/` — exact export of MDRG candidate commit `d5114431` (425 files):
  - `candidate/.github/workflows/taming-ios.yml`
  - `candidate/scripts/taming/apply_taming_overlay.py`
  - `candidate/taming-overrides/**` (420 payload files + `deletions.json` + `manifest.json` + `README.md`)
- `install_candidate.py` — verifies (`--check-only`) or copies the 425 candidate files into an MDRG checkout by SHA-256, refuses forbidden binary/asset extensions and NUL-byte files, reports missing/mismatch/extra files. Includes negative extra-file detection.
- `build_candidate.py` — deterministic overlay builder from tam02/tam04 sources plus fresh run-707 pristine/post-tam05 projects. Patched to write the minimal 404-byte `deletions.json` (`{"delete":[...]}`), making an independent rebuild byte-identical to the candidate (see `evidence/rebuild_determinism.txt`).
- `patches/taming-ios.yml.diff`, `patches/apply_taming_overlay.py.diff` — unified diffs vs MDRG main `4fcdb10`.
- `evidence/` — captured logs/JSON:
  - `candidate_branch.txt`, `candidate_manifest.json` (per-file path/bytes/SHA-256 for all 425 files)
  - `apply.log.txt`/`apply_manifest.json`, `apply_second.log.txt`/`apply_second_manifest.json`
  - `validate_before.log.txt`/`.json`, `validate_after.log.txt`/`.json`
  - `verify_overlay15.log.txt`/`.json`
  - `workflow_invariants.log.txt`/`.json`
  - `unittest_tam07_ci.log.txt`, `regression_tam06_tests.log.txt`
  - `mdrg_probe.json`
  - `rebuild_determinism.txt`
  - `install_check_mdrg.json`, `install_fresh_test.json`, `install_negative_extra.log.txt`
- `README.md` — how to apply/land the candidate and the exact verification summary.

Candidate branch blob checks (verified after commit):

```text
.github/workflows/taming-ios.yml          40821 B  e5ff105a46e07ae98231d215d08ae09c410fbddc2e357d2a58802e22f1e3af85
scripts/taming/apply_taming_overlay.py    12054 B  8a82c17e327efec0ad0216e0e9a591d8bb0d280d62835f7cfef29deeb27c88a5
taming-overrides/deletions.json            404 B  8fa5b9a5b0262f307e13b6edd22d98500062ad61ba15382dd0738425e06e33cd
taming-overrides/manifest.json          103415 B  9a2a555ae88c5e33b73598b40d0194b582fee2eead5809e2e3f2f919f2952c60
taming-overrides/README.md                2849 B  16a3bc33501e5328fc6df085c6c96aa2a2b62d5187ee7bfb6d486d7159ed2a97
```

All 422 other overlay/payload blobs matched the freshly built overlay byte-for-byte (`compare_overlay.py`: 423 built files, 423 helper36 files, 0 byte-differing; candidate compare: 422 blobs, 0 mismatches).

## Verification

All commands were run on the fresh RDP in `C:\taming`; logs are committed under `taming/tam07/evidence/`.

1. **Prepare fresh Unity project** from run `52770793666` inner export:
   ```powershell
   python C:\taming\mdrg\scripts\taming\prepare_project.py C:\taming\run707\exp_outer\taming-unity-export.zip C:\taming\pristine707
   ```
   Output: `Prepared UnityProject: 386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`; `prepare_project OK: extracted=7194 dropped=5 plugin_metas_patched=24`.
   `prepare_project.py --selftest`: `selftest OK` (exit 0).

2. **Apply tam05 base + build candidate**:
   ```powershell
   python C:\taming\src\tam05\taming\assets\apply_tam05.py --project C:\taming\post707 --apply --json-out C:\taming\tam05_applied707.json
   python C:\taming\helper36\taming\tam07\build_candidate.py --tam02 C:\taming\src\tam02over\taming\overrides --tam04 C:\taming\src\tam04proj\taming\project --pristine C:\taming\pristine707 --post-tam05 C:\taming\post707 --tam05-manifest C:\taming\src\tam05\taming\assets\tam05_manifest.json --out C:\taming\build\tam07cand\taming-overrides
   ```
   tam05 output: `applied: {"created": 28, "removed": 6, "scene_written": true, "semantic_materials": 7, "written": 91}` (exit 0).
   Candidate build output: `files=420, bytes=2810463, add=95, replace=325, deletions=6, by_source={tam02:234, tam04:94, tam05:92}` (exit 0).
   Independent rebuild from the delivered `build_candidate.py` into `C:\taming\rebuild_tam07`: 423/423 files byte-identical to `candidate/taming-overrides/` (420 payload + `deletions.json` + `manifest.json` + `README.md`), 0 byte-differing.

3. **Overlay apply (first run)** on fresh copy of pristine project (`C:\taming\verify707`):
   ```powershell
   python scripts\taming\apply_taming_overlay.py taming-overrides C:\taming\verify707 --manifest C:\taming\evidence_apply.json
   ```
   Output: `overlay OK: files=420 bytes=2810463 deletions=6 already_missing=0 dry_run=False` (exit 0). It deleted the 6 TMP stub files listed in `deletions.json` and wrote 95 adds + 325 replaces.

4. **Overlay apply (second run, idempotence)**:
   Output: `overlay OK: files=420 bytes=2810463 deletions=0 already_missing=6 dry_run=False` (exit 0).

5. **`validate_taming_project.py` before overlay** (`C:\taming\pristine707`):
   `hard_marker_files=6 hard_marker_occurrences=18 dummy_cs=0 zero_byte=0 missing_cs_meta=67 dummy_shaders=59`, `RESULT: FAILED (1 error(s), 2 warning(s))` (exit 1).

   **After overlay** (`C:\taming\verify707`):
   ```powershell
   python scripts\taming\validate_taming_project.py C:\taming\verify707 --json-out C:\taming\evidence_validate.json
   ```
   `scripts=386 firstpass=9 plugin_dlls=24 scenes=9`; counts: `all_cs=396`, `firstpass_cs=9`, `scripts_cs=386`, `shaders=56`, `plugin_dlls=24`, `scenes=9`, `manifest_dependencies=34`, `hard_marker_files=4`, `hard_marker_occurrences=5`, `dummy_class_cs=0`, `zero_byte_cs=0`, `missing_cs_meta=0`, `dummy_shaders=2`; `RESULT: FAILED (1 error(s), 1 warning(s))` (exit 1). The failure is the expected 4-file hard-marker blocker above, not an overlay application defect.

6. **tam05 `verify_overlay.py`** on the overlaid project:
   ```powershell
   python C:\taming\src\tam05\taming\assets\verify_overlay.py --project C:\taming\verify707 --manifest C:\taming\src\tam05\taming\assets\tam05_manifest.json --overlay-dir C:\taming\src\tam05\taming\assets\overlay --json-out C:\taming\evidence_verify_overlay15.json
   ```
   Result: `VERIFY PASS (15/15 checks) guid_mode=reexport_project_guids_preserved` (exit 0); counts `overlay_files=91`, `materials=54`, `shader_assets_Assets_Shader=59`; YAML GUID references `9275 total, 0 unresolved`; `MassageRoom.unity` sha256 `9173c31bcb6150a2641b4c52516d7b7b89fe4fbd275593ccb20767f4b48fbddd` / normalized `0f3d295e786b2f3197fe6b8fd524966f21a9d5ca6ac88d603b05147ff230fd78`, unresolved MonoBehaviour refs 0. Check names: `overlay_integrity`, `dummy_shaders_replaced`, `stub_guid_preservation`, `shader_names_match_stubs`, `tmp_shadergraphs_and_half`, `graph_internal_guid_refs`, `relative_include_closure`, `material_shader_refs`, `material_semantic_patches`, `metalic_green_keywords`, `material_texture_refs`, `ui_material_contracts`, `massage_room_scene_patch`, `yaml_guid_refs`, `ui_reconstructed_shader_contract`.

7. **Workflow invariants**:
   ```powershell
   python C:\taming\helper9\taming\ci\tam07\tools\check_workflow_invariants.py --workflow .github\workflows\taming-ios.yml --overlay-script scripts\taming\apply_taming_overlay.py --deletions taming-overrides\deletions.json --json-out C:\taming\evidence_invariants.json
   ```
   Result: `RESULT: PASS (11/11 checks passed)` (exit 0): yaml_parse, workflow_dispatch_inputs, export_run_id_default, overlay_revision_default, library_cache_key_scoped, overlay_before_preflight_before_unity, deletions_support, deletions_manifest_sample (6 paths, no missing/extra/duplicates), diagnostics_upload_complete, library_cache_saved_on_success, unity_compile_log_gates.

8. **Tests**:
   - `cd C:\taming\helper9; python -m unittest discover -s taming\ci\tam07\tests -v` -> `Ran 16 tests in 0.676s / OK` (exit 0).
   - tam06 regression with `TAMING_CI_SCRIPTS=C:\taming\candidate_scripts\scripts\taming` (copies of candidate scripts) and PyYAML 6.0.5: `python taming\ci\tests\test_ci_scripts.py` -> `Ran 31 tests in 3.792s / OK` (exit 0).

9. **Install-candidate reproducibility**:
   - `python taming\tam07\install_candidate.py --mdrg C:\taming\mdrg --check-only` -> `install_candidate: OK files=425 bytes=2970006 copied=0 missing=0 mismatch=0 extra=0` (exit 0).
   - Fresh `git init` target: 425 files copied, re-check OK (`copied=425`, 0 missing/mismatch/extra).
   - Negative control (extra `taming-overrides/EXTRA.txt`): `install_candidate: FAILED ... extra=1` (exit 1).

10. **MDRG candidate branch construction**: cloned MDRG at `4fcdb10`, created `tam07/candidate`, installed candidate files, committed `d5114431` (425 changed files; 422 A, 3 M; 108,768 insertions, 44 deletions). This commit exists only locally because the remote is read-only to the token.

## Handoff / Next steps

1. **BLOCKED — land MDRG candidate**: an operator/integrator with write/admin access to `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS` must clone it at `4fcdb108046176bd626e7ed0981ce727f546e13f`, create `tam07/candidate`, run `python <dg-repo>\taming\tam07\install_candidate.py --mdrg <clone>` (then `--check-only`), commit, and push. With the same tree the resulting Git tree hash is expected to be `dee4587305938996e880f96d86621f9f3063c79d` (commit hash will differ with author/timestamp). Then dispatch `.github/workflows/taming-ios.yml` on `tam07/candidate` with `export_run_id=52770793666` and `overlay_revision=2` (defaults already set), recording the exact run ID, head SHA, and logs.
2. **OPEN (tam08-tam11) — clear Unity preflight**: replace the four raw hard-marker scripts (`ActionEntryButton.cs`, `ArinNextPanel.cs`, `Reception/Controllers/CommandExecutor.cs`, `WRMY/Lobby/HStatusPage.cs`) with clean zero-error/zero-marker overrides, rebuild `taming-overrides/` via `build_candidate.py` or an incremental overlay, bump `overlay_revision` beyond 2, re-run apply + validate + tam05 verify + workflow invariants, and re-commit/re-push the candidate branch. Until then `validate_taming_project.py` correctly fails and Unity preflight is expected to fail before compile.
3. **PENDING — Unity CI compile/build**: once the remote branch exists and preflight passes, dispatch `taming-ios.yml` `mode=compile` (and `mode=build` if Unity license/build capacity is available), capture run URL/ID and raw Unity import/compile/iOSBuild logs. No Unity Editor or license is present on this RDP; no compile result has been claimed.
4. **Low-priority validator cleanup**: consider tightening `validate_taming_project.py`'s dummy-shader comment scan for reconstructed custom shaders such as `UI_HeartSaturation.shader` / `UI_Multiply.shader` (currently 2 false-positive warnings), while keeping tam05's explicit note that those shader bodies are reconstructed rather than original bytecode.
5. The board task `tam07` can be marked done for the local integration deliverable with MDRG push/CI dispatch truthfully recorded **BLOCKED/PENDING**; if board policy requires the remote branch/CI run, keep the blocker assigned to an agent with MDRG write/admin credentials.
