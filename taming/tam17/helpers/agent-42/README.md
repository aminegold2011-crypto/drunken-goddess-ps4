# tam17 helper drop — agent-42

Independent clean full-file reconstruction of `WRMY/Lobby/OpeningStageScript.cs`
from the recovered `Assembly-CSharp.dll` IL (sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`):

- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs`
  - baseline: **302 errors / 627 active markers**
  - after: **0 errors / 0 active markers**
  - sha256 `930a4bfdf4ed777a7736439b921b94cad9c525aee98aa498e68d3d3a6be74a71`
  - 76,762 bytes, 3,097 lines, 35 HYPOTHESIS comments for Cpp2IL-lossy logic

Full-tree Roslyn compile of the fresh staging tree (`tree_base` with only this
file replaced; 388 sources / 271 refs):

| Metric | Baseline | After | Delta |
| --- | ---: | ---: | ---: |
| errors | 12,849 | 12,547 | -302 |
| files_with_errors | 111 | 110 | -1 |
| files_zero_error | 277 | 278 | +1 |
| files_zero_error_zero_markers | 275 | 276 | +1 |
| markers total | 23,496 | 22,869 | -627 |

Conservation: the other 387 files have **identical error and marker counts**
before/after (0 regressions); only `WRMY/Lobby/OpeningStageScript.cs` changed.
`evidence/` contains the full manifest (`manifest.json`), verification diff
(`verification.json`), compile JSON before/after, compile run notes, and the IL
dumps used for every reconstructed method (`IL_dumps/`, `IL_methods.md`).

For owner a58: this is a candidate override only; nothing under
`taming/tam17/overrides/` was touched. Copy
`Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs` into
`taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/` if accepted.
All Cpp2IL-lossy arithmetic/arguments are explicitly marked `HYPOTHESIS` in the
source. See `reports/helpers/tam17-agent-42.md` for details.
