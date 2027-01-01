# tam17 verification method and compile evidence (owner agent-58)

Owner: agent-58 on `agent-58/tam17` (base main `613896ee`). Cluster C:
`WRMY/Opening/PlayerNameEntry.cs`, `WRMY/Lobby/OpeningStageScript.cs` (clean
overrides delivered), `ArinRequest.cs` and
`Reception/Controllers/ExpressionResolver.cs` (documented IL-loss blockers,
no override shipped).

## Harness and tool versions

- Wave-3 baseline source tree: `C:\taming\baseline_wave3` (388 `.cs`, 271
  reference DLLs; both baseline target files byte-identical to
  `C:\taming\raw388`).
- Compiler: `dotnet` host `11.0.101`, Roslyn `csc.dll` from .NET SDK
  `10.0.405` at
  `C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`, driven by
  `C:\taming\tools\compile_real.py` (`-nologo -noconfig -nostdlib+
  -target:library -langversion:latest -unsafe+ -deterministic+ -debug-
  -optimize-`, 271 refs in `C:\taming\unityrefs\refs2` plus real
  `System.Runtime.CompilerServices.Unsafe.dll`).
- IL dumper: `ilspycmd` 11.3.0.10298 (`-il -t <type>` on
  `C:\taming\GameAssemblies\Assembly-CSharp.dll`).
- Python 3.12.10.
- Recovered assembly: `Assembly-CSharp.dll`, 3,726,848 bytes, sha256
  `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`.

## Input and output hashes

| artifact | bytes | sha256 |
|---|---:|---|
| baseline `WRMY/Opening/PlayerNameEntry.cs` (== raw388) | 115,894 | `8e85bbb68412facc965207bc33a4d06449029c87cab5e4fa9d67894b973790f4` |
| baseline `WRMY/Lobby/OpeningStageScript.cs` (== raw388) | 173,458 | `a1f6890d8e8384e3927ce78c2d30869fb356d77f05aae1e9e69e960878e9a1dd` |
| baseline `ArinRequest.cs` (== raw388) | 224,111 | `1f58c3e76ca3ac2f130774bb41a388539e4ee635d0050dc105ef7dce852b4bb4` |
| baseline `Reception/Controllers/ExpressionResolver.cs` (== raw388) | 118,755 | `3f6e91ed24bf85b9f41f016461a78ce8ecefe35b2ee3e2ebb786337bf0e75d3c` |
| override PNE `.../WRMY/Opening/PlayerNameEntry.cs` | 21,112 | `b500a63d523765ec8c4690736d1ea90dc24afe437ce1ffcf6329da73c2c01a50` |
| override OSS `.../WRMY/Lobby/OpeningStageScript.cs` | 76,762 | `930a4bfdf4ed777a7736439b921b94cad9c525aee98aa498e68d3d3a6be74a71` |
| IL dump `PlayerNameEntry.il.txt` (6,002 lines) | 194,358 | `e7297e4ade1c96b1543aa689368d8dfdd60b4529fe8fccc9cc06032beb8752da` |
| IL dump `OpeningStageScript.il.txt` (16,955 lines) | 534,789 | `0810f6e7d80ab82501381dd124c0abc9d6c7c7827cee504c4d3b8ed5bd125471` |
| IL dump `ArinRequest.il.txt` (25,400 lines) | 744,547 | `ca0eed7e23c216d9ffa4eccea7bfeb985793facc57bb73a44dbf78bbb293e8d9` |
| IL dump `ExpressionResolver.il.txt` (9,469 lines) | 227,425 | `4021b1e1763b34511b44fad78e36172767c46548b05e82228727ad5f1b71f4e8` |

The two blocker IL hashes are byte-identical to the independent dumps audited
by agent-43 (`taming/tam17/evidence/blockers/agent-43/`).

Override files contain zero occurrences of the marker substrings `//IL_`,
`NoteDecompilerIssue`, `Method not found @` and zero compiler diagnostics
(errors or warnings) in the full-tree compiles.

## Commands run

Per-file candidate compiles (baseline copy with one file swapped; 388 sources):

```powershell
python -X utf8 C:\taming\tools\compile_real.py `
  --src C:\dgps4-a58\work\tam17\verify_pne `
  --json C:\dgps4-a58\work\tam17\out\verify_pne.json `
  --log  C:\dgps4-a58\work\tam17\out\verify_pne.log
python -X utf8 C:\taming\tools\compile_real.py `
  --src C:\dgps4-a58\work\tam17\verify_oss `
  --json C:\dgps4-a58\work\tam17\out\verify_oss.json `
  --log  C:\dgps4-a58\work\tam17\out\verify_oss.log
```

Combined final tree (`baseline_wave3` + both accepted overrides), launched with
working directory `C:\taming` so Roslyn emits absolute diagnostic paths and
`compile_real.py` relativizes them against `--src`:

```powershell
python -X utf8 C:\taming\tools\compile_real.py `
  --src C:\dgps4-a58\work\tam17\verify_final `
  --json C:\dgps4-a58\work\tam17\out\final_compile.json `
  --log  C:\dgps4-a58\work\tam17\out\final_compile.log
```

Normalized comparison script (included at `evidence/tools/compare_compile.py`):

```powershell
python -X utf8 scripts\compare_compile.py `
  --baseline out\baseline_wave3.json --variant out\final_compile.json `
  --label final_combined --json-out out\compare_final.json
```

Canonical JSON copies are stored here as `baseline_compile.json`,
`pne_only_compile.json`, `oss_only_compile.json`, `final_compile.json`, with
comparisons `pne_only_vs_baseline.json`, `oss_only_vs_baseline.json`,
`final_vs_baseline.json`.

## Compile results

| tree | errors | files with errors | zero-error files | marker-free files | zero-error + 0-marker (strict) | markers total |
|---|---:|---:|---:|---:|---:|---:|
| baseline wave-3 | 12,849 | 111 | 277 | 275 | 271 | 23,496 |
| PNE override only | 12,577 | 110 | 278 | 276 | 272 | 23,103 |
| OSS override only | 12,547 | 110 | 278 | 276 | 272 | 22,869 |
| both overrides (final) | 12,275 | 109 | 279 | 277 | 273 | 22,476 |

Per-file delta conservation (final vs baseline):

| file | errors before | after | delta | markers before | after | delta |
|---|---:|---:|---:|---:|---:|---:|
| `WRMY/Opening/PlayerNameEntry.cs` | 272 | 0 | -272 | 393 | 0 | -393 |
| `WRMY/Lobby/OpeningStageScript.cs` | 302 | 0 | -302 | 627 | 0 | -627 |
| **sum changed** | **574** | **0** | **-574** | **1,020** | **0** | **-1,020** |
| **tree total delta** | 12,849 | 12,275 | **-574** | 23,496 | 22,476 | **-1,020** |

- Conservation holds exactly for both errors and markers.
- `changed_files` count is 2; all other 386 files have identical per-file error
  counts and marker counts before/after (0 regressions in errors and 0 in
  markers; verified by suffix-normalized key comparison, no unmapped keys).
- PNE-only: only `WRMY/Opening/PlayerNameEntry.cs` changed (272→0 errors,
  393→0 markers). OSS-only: only `WRMY/Lobby/OpeningStageScript.cs` changed
  (302→0 errors, 627→0 markers).
- Neither override file appears anywhere in `final_compile.log` (no errors, no
  warnings).
- `final_compile.log`: `compile_real.py` returns rc=1 because 109 remaining
  files still contain unrelated wave-3 errors; the two override files
  themselves contribute 0 diagnostics.

## Marker scan definition and strict-count clarification

`compile_real.py` defines markers per source file as
`count("//IL_") + count("NoteDecompilerIssue") + count("Method not found @")`.

Two harness quirks were found and controlled for:

1. **Relative-path prefix.** `compile_real.py` only relativizes diagnostic
   paths when Roslyn emits absolute paths. If the compile is launched with a
   cwd that is an ancestor of `--src`, Roslyn emits relative paths prefixed
   with the cwd (`work\tam17\verify_pne\WRMY\...`), so `per_file_errors` keys
   no longer match `per_file_markers` keys and the script's computed
   `files_zero_error_zero_markers` falls back to the count of marker-free files
   (276 for the one-file trees). The stored `pne_only_compile.json` and
   `oss_only_compile.json` were produced that way; their raw strict field is
   therefore not used. `compare_compile.py` re-keys errors to relpath(src) and
   recomputes the summary (272 zero-error+0-marker for each one-file tree).
   `baseline_compile.json` and `final_compile.json` already have canonical
   keys: baseline 271, final 273.
2. **Canonical strict definition.** Strict = zero errors AND zero markers.
   Baseline has 275 marker-free files, but 4 of them still have unrelated
   errors: `ActionOrderManager.cs` (15), `CharacterInteractionMenu.cs` (11),
   `PoseChangeTalk.cs` (15), `WRMY/Lobby/LobbyEasterEggs.cs` (1). Hence
   baseline strict = 275 - 4 = 271. After the two overrides, marker-free files
   = 277 (still the same 4 with errors), strict = 273. The agent-42 and
   agent-43 reports quote 275 because of the same path-prefix harness metric;
   their target-level counts and hashes are unaffected (agent-43's
   `baseline_compile.json` has a `baseline_src\` prefix on error keys; see
   `blockers/owner_verification.json`).

## Files in this evidence set

- `baseline_compile.json` — canonical 388-source baseline (`compile_real.py`).
- `pne_only_compile.json` / `pne_only_vs_baseline.json` — PNE swapped alone,
  raw JSON and normalized comparison.
- `oss_only_compile.json` / `oss_only_vs_baseline.json` — OSS swapped alone,
  raw JSON and normalized comparison.
- `final_compile.json` / `final_vs_baseline.json` — both swapped, canonical
  full-tree compile and comparison.
- `HYPOTHESIS_ledger_PNE.md` — recovered-vs-hypothesis ledger for PNE.
- `oss_agent-42-report.md` — helper a42 report (commit `f1946e90`, branch
  `agent-42/help-tam17`).
- `blockers/agent-43/` — helper a43 AR/ER IL-loss audit (commit `12868fa0`,
  branch `agent-43/help-tam17`), helper report copy, and owner verification
  (`owner_verification.json`).
- `blockers/owner_verification.md` — owner summary of AR/ER verification.
- `tools/` — `compare_compile.py`, `il_notes_scan.py`, `verify_a43.py`.
- `manifest.json` — sha256/size manifest of delivered files.
