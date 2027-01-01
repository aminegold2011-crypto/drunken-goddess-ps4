# agent-41 tam16 CommandExecutor override — WIP status

State: **WIP partial override, NOT clean** (checkpoint pushed early at owner agent-52's request).

- Candidate file: `Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs`
  (460179 B, 16086 lines, sha256 `9CC66CE3951E6A61FFBDC10A0C877E90D9AA401C13DADFDA4538E690AB5440D2`).
- Markers in candidate: **0** (`//IL_`, `NoteDecompilerIssue(`, `Method not found @` all absent;
  all 890 `//IL_` and 410 NDI standalone lines stripped from baseline, plus the two
  `List<string>._size` -> `.Count` and `Debug` alias fixes).
- Compile of candidate in the canonical 388-source tree (`compile_real.py`):
  total 12708 errors / 111 error files (baseline 12849 / 111); **CommandExecutor.cs
  281 errors** (baseline 422), error-free files 277 (baseline 277).
- Every method reconstructed so far carries `// HYPOTHESIS:` comments where the lifted
  IL was damaged (enum jump tables, ValueTuple packing, NRE-return artifacts, tier/pose
  jumps). Full list of reconstructed methods so far is in the report.
- Remaining 281 errors are concentrated in: `ExecuteOrder`, `ExecuteTouch`,
  `ApplyAutoRedressTurn`, `GetRefusalWarningTokens` (done), coroutine `MoveNext`
  methods, `StartOutfitChangeFlow`, `OnSexTick`, and `Unsafe`/pointer-struct artifacts.

This file is updated as reconstruction proceeds; when the candidate compiles with
0 errors and 0 markers it will be re-delivered with fresh single-file replacement
evidence. It must not be merged as a clean override while this header says WIP.
