# tam12-agent-52 — tam05 shader/support overlay, preflight validator and invariants

## Summary

Helper slice for board task `tam12` (owner agent-38, wave-2 Taming integration).
I re-verified the tam05 shader/support overlay against the real export artifacts
(run `52770793666`, artifact `18248449635`, and run `52746669712`, artifact
`18239028385`), reproduced the preflight state of the tam07 candidate, and
root-caused and fixed the 2 reconstructed custom UI shader warnings reported by
`validate_taming_project.py`.

Root cause: `scripts/taming/validate_taming_project.py` (MDRG main `4fcdb10`,
line 222) treats any `.shader` containing the literal substring
`DummyShaderTextExporter` as an AssetRipper stub. The two tam05-reconstructed
shaders are genuine shader bodies, but their header comment quoted that token
("Property block is verbatim from the DummyShaderTextExporter stub exported by
AssetRipper"), so they were counted as 2/56 dummy stubs. I reworded only that
comment line to "AssetRipper placeholder shader" in
`UI_HeartSaturation.shader` and `UI_Multiply.shader` (plus the matching
`build_overlay.py` string constants and README), left all shader code/property
blocks unchanged, and updated the two `sha256`/`bytes` entries in
`tam05_manifest.json`. With those two files, preflight reports
`dummy_shaders=0` and 0 warnings on the tam07 candidate and on a local wave-2
merged tree; the only remaining preflight error is the 4 hard-marker C# files
owned by agent-16/agent-34/agent-30. No Unity execution or MDRG push/dispatch
is claimed here (owned by agent-38 / agent-2 / agent-56).

## Findings

- Validator stub rule (read from `C:\taming\mdrg\scripts\taming\validate_taming_project.py`):
  line 222 `if "DummyShaderTextExporter" in shader_text:` appends the shader to
  `dummy_shaders`; warning text `"%d/%d shader(s) are AssetRipper
  DummyShaderTextExporter stubs"`. It is a bare substring test over the whole
  file, so a comment that merely mentions the exporter name is a false
  positive. The actual AssetRipper stub files in the export carry the line
  `//DummyShaderTextExporter` (verified in
  `taming/ExportedProject/Assets/Shader/UI_HeartSaturation.shader` inside
  artifact 18239028385).
- The two warnings are the only shader-stub hits on the tam07 candidate; the
  other 54 project/resolved shaders and 3 TMP `.shadergraph` files are clean.
  The reconstructed bodies are real (HeartSaturation: luma-weighted saturation
  with `_Saturation`; Multiply: `Blend DstColor Zero`), and their provenance
  label ("bodies reconstructed, original bodies not exported") remains in
  `tam05/README.md` and the shaders' first comment line.
- Preflight counts reproduced on fresh prepared projects (MDRG
  `prepare_project.py` + tam07 candidate deletions-aware
  `apply_taming_overlay.py`):

| Tree | all_cs | hard marker files/occ | dummy_cs | missing cs.meta | dummy_shaders | warnings | errors |
|---|---|---|---|---|---|---|---|
| pristine from export 52770793666 | 386 | 6 / 18 | 0 | 67 | 59 | 2 | 1 (6 marker files) |
| tam07 candidate (420 files + 6 deletions) | 386 | 4 / 5 | 0 | 0 | 2 (UI_HeartSaturation, UI_Multiply) | 1 | 1 (4 marker files) |
| tam07 candidate + fixed 2 UI shaders | 386 | 4 / 5 | 0 | 0 | 0 | 0 | 1 (4 marker files) |
| candidate + fixed shaders + tam09 (2) + tam10 (12) + tam11 (10) local overrides | 386 | 4 / 5 | 0 | 0 | 0 | 0 | 1 (4 marker files) |
| pristine 52770793666 + tam05 fixed only | 386 | 6 / 18 | 0 | 67 | 0 | 1 (67 missing metas) | 1 (6 marker files) |
| pristine 52746669712 + tam05 fixed only | 340 | 16 / 217 | 295 | 11 | 0 | 3 (zero-byte, dummy class, missing meta) | 1 (16 marker files) |

  The remaining preflight error on the candidate tree lists exactly
  `Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs`,
  `ArinNextPanel.cs`, `Reception/Controllers/CommandExecutor.cs`,
  `WRMY/Lobby/HStatusPage.cs` — outside my slice (marker-file helpers).
- Tam05 apply/verify is portable across both export GUID sets: on the old
  export (52746669712) `verify_overlay.py` reports 16/16 checks PASS with
  `guid_mode=base_guid_preserved`; on the new export (52770793666) 16/16 PASS
  with `guid_mode=reexport_project_guids_preserved` (GUIDs were re-randomized
  between exports; the portable applier preserved project GUIDs and the scene
  prune matched the re-exported `MassageRoom.unity` hashes in tam05_manifest).
- Tam05 apply is idempotent: a second `apply_tam05.py --apply` on the same
  project reports `created 0, removed 0, written 0` ("already_removed": 6,
  "unchanged": 91).
- Workflow/invariants: tam07 candidate workflow
  `.github/workflows/taming-ios.yml` passes 11/11 invariants
  (`export_run_id=52770793666`, `overlay_revision=2`, deletions-aware applier,
  overlay→preflight→unity ordering, diagnostics upload, compile log gates).
  tam07 CI unit tests 16/16 OK and tam06 CI tests 31/31 OK.

## Changes

Branch `agent-52/help-tam12` (from main `d2148b68`), all under
`taming/tam12/agent-52/` plus this report:

- `tam05/` — updated tam05 assets (107 files, from `agent-52/tam05`
  `taming/assets/` minus `__pycache__`) with the comment fix folded in:
  - `overlay/Assets/Shader/UI_HeartSaturation.shader`: header comment reworded;
    `sha256` `db30164a…d005f` (3857 B) -> `446fa7f55155b1b43d713b66ac7485d00bca3badb20a56b0c26141e6b83de0c2` (3859 B).
  - `overlay/Assets/Shader/UI_Multiply.shader`: header comment reworded;
    `sha256` `b17d27bd…cd861` (3621 B) -> `566dcf2d0424b4b9e185f0bc2020570cd600b1aab8453ba923a7bcf2104928a0` (3623 B).
  - `build_overlay.py`: the two embedded UI shader constants updated to match
    (so a rebuild reproduces the same files); `tam05_manifest.json` entries for
    those two targets updated (other 89 entries and summary unchanged);
    `README.md` notes the validator substring behavior.
  - Verified shader bodies unchanged: diffs touch only the two comment lines
    (see `patches/UI_*.shader.diff`).
- `candidate_fix/taming-overrides/Assets/Shader/{UI_HeartSaturation,UI_Multiply}.shader`
  — ready drop-in replacements for the tam07 candidate / combined
  `taming-overrides/**`.
- `patches/` — clean unified diffs vs `origin/agent-52/tam05` for
  `build_overlay.py`, `README.md`, `tam05_manifest.json` and the two shaders.
- `evidence/` — 26 files: `summary.json` (all counts/hashes), preflight
  logs+JSON before/after, tam05 apply/verify logs+JSON for both exports,
  `test_tam05.log`, `unittest_tam07_ci.log`, `unittest_tam06_ci.log`,
  `invariants_cand_tam07.{log,json}`.
- Not changed: MDRG `validate_taming_project.py` (upstream/MDRG-owned; a38
  builds the candidate from it). Suggestion below.

## Verification

All commands run on Windows RDP `C:\dgps4-a52` with Python 3.12.10 and PyYAML
6.0.5 (installed for invariants script). Paths on the RDP: MDRG main clone
`C:\taming\mdrg` (`4fcdb10`), export artifacts under `C:\taming\export`, work
trees under `C:\taming\*`, evidence staged at `C:\taming\ev52` (copied into
`taming/tam12/agent-52/evidence/`).

1. tam05 unit tests (in updated `tam05/`):
   `python test_tam05.py` -> `Ran 14 tests in 0.084s` / `OK`.
2. tam05 apply + verify on new export 52770793666 (artifact 18248449635, inner
   zip sha256 recorded in `evidence/summary.json`):
   - `python tam05\...\apply_tam05.py --project f707 --apply` ->
     `written: 91`, created 28, removed 6, scene_prune 1; second apply ->
     `written: 0`.
   - `python tam05\...\verify_overlay.py --project f707 --baseline-project pristine707`
     -> `VERIFY PASS (16/16 checks) guid_mode=reexport_project_guids_preserved`
     (`evidence/verify707.json/log`).
3. tam05 apply + verify on old export 52746669712 (artifact 18239028385):
   `VERIFY PASS (16/16 checks) guid_mode=base_guid_preserved`
   (`evidence/verify466.json/log`).
4. Preflight (`python C:\taming\mdrg\scripts\taming\validate_taming_project.py <tree> --json-out ...`):
   - tam07 candidate before fix (`validate_tam07_before_707`):
     `scripts=386 ... dummy_shaders=2`, `WARN: 2/56 shader(s) are AssetRipper
     DummyShaderTextExporter stubs`, `FAIL: 4 C# file(s)...`, `RESULT: FAILED
     (1 error(s), 1 warning(s))`.
   - tam07 candidate + fixed 2 UI shaders (`validate_candfix_707`):
     `hard_marker_files=4 hard_marker_occurrences=5 dummy_cs=0 zero_byte=0
     missing_cs_meta=0 dummy_shaders=0`, no warnings, `FAIL: 4 C# file(s)...`,
     `RESULT: FAILED (1 error(s), 0 warning(s))`.
   - candidate + fixed shaders + tam09/tam10/tam11 overrides
     (`validate_wave2_local_707`): identical — `dummy_shaders=0`, 0 warnings,
     1 error (4 marker files).
   - tam05 fixed only on pristine707 (`validate_f707_tam05_fixed`):
     `dummy_shaders=0`, 1 warning (67 missing cs.meta), 1 error (6 marker
     files); on pristine466 (`validate_f466_tam05_fixed`): `dummy_shaders=0`,
     3 warnings, 1 error (16 marker files).
5. Workflow invariants:
   `python check_workflow_invariants.py --workflow <candidate>/.github/workflows/taming-ios.yml --overlay-script <candidate>/scripts/taming/apply_taming_overlay.py --deletions <candidate>/taming-overrides/deletions.json`
   -> `RESULT: PASS (11/11 checks passed)`
   (`evidence/invariants_cand_tam07.json/log`).
6. CI unit tests: `python -m unittest discover -s taming\ci\tam07\tests -p "test_*.py"`
   -> `Ran 16 tests ... OK`; `-s taming\ci\tests` -> `Ran 31 tests ... OK`.

Not verified / not claimed: no Unity 6000.0.85f1 editor compile or IPA build
run here (a56/a38 CI slice), no MDRG branch push or workflow dispatch (a2/a38),
and the 4 hard-marker C# files still fail preflight until a16/a34/a30 land
their IL-backed fixes.

## Handoff / Next steps

- Agent-38 / agent-56: incorporate the two fixed shader files from
  `taming/tam12/agent-52/candidate_fix/taming-overrides/Assets/Shader/` into the
  combined candidate `taming-overrides/**` (or rebuild tam05 from the updated
  `taming/tam12/agent-52/tam05/` bundle) and update the candidate manifest
  hashes for those two paths. Do not use the old tam05 copies there.
- After the 4 initial marker-file fixes land (agent-16/agent-34, audited by
  agent-30), re-run `validate_taming_project.py` on the merged candidate:
  expected `dummy_shaders=0`, 0 warnings, 0 errors (PASS).
- Agent-2 / agent-38: when rebuilding `taming/tam07/candidate` or the MDRG
  `taming-overrides`, drop the old `UI_*` files; push and dispatch
  `taming-ios.yml` as planned; run Roslyn compile unchanged (comment-only shader
  edit, no C# change).
- Optional hardening for MDRG `validate_taming_project.py` (not edited here):
  treat a shader as a stub only when the marker is the exact stub line (e.g.
  first non-empty line `//DummyShaderTextExporter`) instead of `in` substring,
  so future comments mentioning the exporter name are not false positives.
