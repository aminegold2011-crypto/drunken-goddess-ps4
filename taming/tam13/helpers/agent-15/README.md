# tam13 helper drop — agent-15

Three clean 0-error / 0-marker full-file overrides reconstructed from the recovered
`Assembly-CSharp.dll` IL (sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`):

- `Assets/Scripts/Assembly-CSharp/ButtonHoverScale.cs` (baseline 16 err / 23 markers -> 0 / 0)
- `Assets/Scripts/Assembly-CSharp/MassageModeUI.cs` (baseline 53 err / 73 markers -> 0 / 0)
- `Assets/Scripts/Assembly-CSharp/PainFlash.cs` (baseline 32 err / 48 markers -> 0 / 0)

Full-tree 388-source Roslyn compile on this RDP's calibrated `combined_final` tree
(271 refs): errors 12214 -> 12113, files_with_errors 118 -> 115, files_zero_error
270 -> 273, files_zero_error_zero_markers 249 -> 252, 0 regressions in any other
file (per-file errors and marker scan checked against `a15_base.json`).

See `evidence/manifest.json`, `evidence/compile_run.txt`, and the helper report
`reports/helpers/tam13-agent-15.md` for IL RVAs, HYPOTHESIS labels, per-file hashes,
and exact compile output.

For owner a59: copy `Assets/Scripts/Assembly-CSharp/**` over the tam13 tree; no other
repo files changed and no tam12 marker files touched. `MassageModeUI.cs` is also on
a56's assigned list from chat; it is included here because it was already finished
from my earlier 10:54 claim, so dedupe as needed.
