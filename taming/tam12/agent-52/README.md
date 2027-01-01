# tam12 helper agent-52 — tam05 shaders / preflight validator / invariants

Deliverable for board task `tam12` (helper slice: tam05 shader/support overlay +
`validate_taming_project.py` preflight + workflow invariants/tests). Full
write-up: `reports/helpers/tam12-agent-52.md`.

## What is here

- `tam05/` — updated tam05 assets (107 files, copied from `agent-52/tam05`
  `taming/assets/` without `__pycache__`) with the reconstructed UI shader
  comment fix folded in. Run `python test_tam05.py`, `apply_tam05.py`,
  `verify_overlay.py` from this directory; `tam05_manifest.json` hashes match
  the two updated shader files.
- `candidate_fix/taming-overrides/Assets/Shader/UI_HeartSaturation.shader` and
  `UI_Multiply.shader` — drop-in replacement files for the tam07 candidate
  `taming-overrides/**` (or any combined wave-2 override tree built on it).
- `patches/*.diff` — clean unified diffs vs `origin/agent-52/tam05` for the five
  modified source files (`build_overlay.py`, `README.md`, `tam05_manifest.json`,
  the two overlay shaders).
- `evidence/` — preflight logs/JSON before and after the shader fix, tam05
  apply/verify logs for both export artifacts, unit-test logs, workflow
  invariant log/JSON and `summary.json` (hashes + counts).

## The fix in one paragraph

`validate_taming_project.py` (MDRG main `4fcdb10`, line 222) flags a `.shader`
as an AssetRipper stub whenever the string `DummyShaderTextExporter` appears
anywhere in the file. The two tam05-reconstructed UI shaders
(`UI/HeartSaturation`, `UI/Multiply`) are real bodies, but their header comment
said "Property block is verbatim from the DummyShaderTextExporter stub exported
by AssetRipper", tripping the substring check. Rewording that comment to
"AssetRipper placeholder shader" (code and property blocks untouched) removes
the warning: preflight on the tam07 candidate goes from `dummy_shaders=2`
(1 warning) to `dummy_shaders=0` (0 warnings); only the 4 unrecovered
hard-marker C# files owned by other helpers remain as an error.
