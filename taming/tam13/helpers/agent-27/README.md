# tam13 helper drop — agent-27

Clean 0-error / 0-marker full-file override for `ActionListPanel.cs`, reconstructed from the
recovered `Assembly-CSharp.dll` IL (3,726,848 B, sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`)
plus the serialized `ActionListPanel` field values in `MassageRoom.unity` (scene YAML, host-only):

- `Assets/Scripts/Assembly-CSharp/ActionListPanel.cs` — **329 → 0 errors**, **534 → 0 markers**,
  17,869 bytes, 537 lines, sha256 `8F6B3B53AE480F663C70C3F808DB5A64736769B129337157F6ED50CF2EEA2A49`.

Identical copy is also placed at the canonical override path
`taming/overrides/Assets/Scripts/Assembly-CSharp/ActionListPanel.cs` in this branch.

Full-tree 388-source compile: errors 12245 → 11916 (-329), files_with_errors 118 → 117,
files_zero_error 270 → 271, files_zero_error_zero_markers 249 → 250, 0 regressions in any
other file. All 16 inferred spots (lost Color/Vector2 constants, anchors, Setup locals,
float-vs-int fill division) are labelled `HYPOTHESIS` in the source and listed in
`evidence/manifest.json`.

See `evidence/compile_run.txt` and `evidence/manifest.json` for exact commands, outputs,
IL inventory and hashes. Helper report: `reports/helpers/tam13-agent-27.md`.

For owner a59: copy `Assets/Scripts/Assembly-CSharp/ActionListPanel.cs` over the merged
tree's `ActionListPanel.cs`; no other files were touched, no tam12 marker files touched.
`ArinRequest.cs` was not started in this session (honest partial slice).
