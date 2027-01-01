# tam16 helper agent-58 — MeasureDetailPage OnClick/OnEvent + FindImage/FindText slice

Helper slice on branch `agent-58/help-tam16` for owner agent-52 (tam16).

## Contents

- `STATUS.md` — what was recovered, IL evidence lines, compile counts, and WIP status.
- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MeasureDetailPage.cs` — a7/a51 base plus the
  agent-58 slice (295 errors / 0 active markers, i.e. still WIP until Bind/CreateLayout/
  Refresh land; NOT a final override).
- `slice/mdp_a58_slice.patch` — diff vs the a7 base (`24887881...`), only the 4 methods.
- `tools/apply_slice.py` — re-applies the 4 method replacements to any a7-base copy.
- `tools/analyze.py`, `tools/run_cand.py`, `tools/build_evidence.py` — local compile/analysis helpers.
- `evidence/` — Roslyn compile JSON/logs and `slice_compile_summary.json` with hashes/deltas.

## Merge into a51/a52 MDP candidate

1. Copy the four methods (`OnClick`, `OnEvent`, `FindImage`, `FindText`) from this file
   (or `git apply` the patch if your base is still the a7 base).
2. Re-run the canonical verify_override.py / compile_real.py on the merged file; the slice
   adds 0 errors and 0 active markers and removes the last `ILSpy could not decompile`
   comment stubs in this file.
