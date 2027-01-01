# par02 / agent-17 evidence - P02-C recovered logic review (p07 scoring XP/level core)

Candidate reviewed: `origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69`
(snapshot at `C:\dgps4-a17\work\par02_cand`, branch shown by `git branch --show-current` as `agent-2`).

Re-checked against current candidate head `origin/agent-2/p95` @
`a520f1f10b4615923f5560f90e2937974afea171`: `git diff --stat 2c594d42 origin/agent-2/p95 -- src/gameplay tools/gameplay src/ CMakeLists.txt data/` is empty and the reviewed
files have identical blob hashes at both commits (`scoring_recovered.cpp` cb258610,
`scoring_recovered.h` 643523f8, `tools/gameplay/p07_scoring_model.py` 9a6e6921,
`tools/gameplay/p07_validate.py` 32581b6a, `analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json`
791bd2e4, `scoring_recovered_data.inc` 0e10a748, `tests/gameplay/test_scoring_recovered_vectors.cpp`
d9566ab3). The findings below are therefore current for the scoring core, not stale.

Original executable: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size 151,393,064 bytes,
image base `0x140000000`.

## Files

| File | Purpose |
|---|---|
| `exe_tools.py` | Minimal PE VA->file mapping and Capstone disassembler for the original exe (reads it from `C:\dgps4-cache\original`, never embeds it). |
| `emu_lib.py` | Unicorn x86-64 harness that maps unmodified shipping-exe function bodies and hooks only external UE callees (documented in `_h_*` methods): `ShippingDemoFlag`, `GetDefaultDifficultyModifiers`, FString/FName/row lookup helpers, TArray grow, delegate broadcast, cached-alcohol helper, param-diff helper, and the SSE-level check call site. |
| `p02c_probe.py` | 129-case differential matrix: shipping-exe emulation vs candidate Python reference model (`tools/gameplay/p07_scoring_model.py`), plus static rodata/descriptor checks. |
| `p02c_results.json` | Machine-readable results: 105 MATCH, 23 MISMATCH, 1 MODEL_ONLY_PARAM, with inputs, exe-emulated value, port value, notes. |
| `cpp_probe.cpp`, `cpp_probe_output.txt` | Out-of-tree direct C++ harness against the candidate `libdg_scoring.a` + `libdg_gameplay_data.a` (built from the pin with MinGW g++ 14.2.0 / Ninja); confirms the committed C++ runtime has the same divergences as the Python reference model. |
| `p07_validate_output.txt` | Candidate `python tools\gameplay\p07_validate.py --exe` output: OVERALL PASS. |
| `cpp_scoring_recovered_tests_output.txt` | Candidate `build-par02\bin\dg_scoring_recovered_tests.exe` output: 414/414 vectors + 19/19 Overkill checks pass. |
| `disasm_excerpts.txt` + `*.dis.txt` | Short derived instruction listings (no raw binary dumps) for helpers and the audited scoring functions: `0x144e07f00`, `0x144e0ad70`, `0x144e0a7b0`, `0x144e07fb0`, `0x144e0b670`, `0x144e0b130`, `0x144e0aad0`, `0x144e0abb0`, `0x144e05e50`, `0x144e07e80`, `0x144e05570`, plus rodata constants. `make_disasm_evidence.py` regenerates `disasm_excerpts.txt`. |
| `make_disasm_evidence.py` | Regenerates `disasm_excerpts.txt` from the original exe. |

## Re-run

```powershell
# from a machine with the original exe cache and the candidate worktree
cd <this evidence folder>
python make_disasm_evidence.py
python p02c_probe.py --candidate C:\dgps4-a17\work\par02_cand --out p02c_results.json
# C++ probe (needs libdg_scoring.a / libdg_gameplay_data.a built from the pin)
g++ -std=c++20 -O2 -I C:\dgps4-a17\work\par02_cand\src cpp_probe.cpp ^
  C:\dgps4-a17\work\par02_cand\build-par02\lib\libdg_scoring.a ^
  C:\dgps4-a17\work\par02_cand\build-par02\lib\libdg_gameplay_data.a -o cpp_probe.exe
.\cpp_probe.exe
```

Requires Python packages `unicorn==2.1.4` and `capstone==5.0.7`.
The result JSON was reproduced byte-for-byte (same `summary`, `results` and `static` objects) by
running `p02c_probe.py --out %TEMP%\p02c_recheck.json` on a fresh RDP after re-fetching the
original cache.

## Hook limitations

UE helpers outside the audited scoring functions are replaced with deterministic hooks: level-row
keys are synthetic 1..N (the committed `DT_PlayerLevelStatus.json` has contiguous keys 1..20, checked
statically); TArray growth and delegate broadcast are emulated; the SSE-level check call site
`0x144e07f57` is patched to `mov eax,2; nop` (x86-64 SSE2 always present). No MSVC host build or PS4
console run was done for this row; this is a host static/emulation audit of recovered logic.
