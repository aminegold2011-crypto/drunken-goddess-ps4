# tam17 helper commands and results — agent-50

All commands were run on `C:\dgps4-a50` / `C:\dgps4-a50\work\tam17` (helper
workspace), against the recovered `Assembly-CSharp.dll` and the canonical
wave-3 baseline in `C:\taming`.

## Tool versions

* Windows RDP agent-50, Python 3.12.10, .NET SDK 10.0.405
  (`C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`), dotnet 11.0.101.
* `ilspycmd 11.3.0.10298` / `ICSharpCode.Decompiler 11.3.0.10298`
  (`C:\taming\ilspycmd\ilspycmd.cmd`).
* Compiler driver: `C:\taming\tools\compile_real.py` — Roslyn csc against 271
  Unity 6000.0.85f1 reference DLLs in `C:\taming\unityrefs\refs2` plus real
  `System.Runtime.CompilerServices.Unsafe.dll`.
* Baseline tree: `C:\taming\baseline_wave3` (388 `.cs` files, reproduced from
  raw388). Recovered DLL: `C:\taming\GameAssemblies\Assembly-CSharp.dll`
  (3,726,848 B, sha256
  `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`).

## 1. Extract owner artifacts and fresh IL dumps

```powershell
# from C:\dgps4-a50\repo
git show origin/agent-58/tam17:taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/OpeningStageScript.cs > C:\dgps4-a50\work\tam17\a58\OpeningStageScript.cs
git show origin/agent-58/tam17:taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/PlayerNameEntry.cs > C:\dgps4-a50\work\tam17\a58\PlayerNameEntry.cs

# fresh IL (cd C:\dgps4-a50\work\tam17)
& C:\taming\ilspycmd\ilspycmd.cmd -il -t WRMY.Lobby.OpeningStageScript C:\taming\GameAssemblies\Assembly-CSharp.dll > il\OpeningStageScript.il.txt
& C:\taming\ilspycmd\ilspycmd.cmd -il -t WRMY.Opening.PlayerNameEntry C:\taming\GameAssemblies\Assembly-CSharp.dll > il\PlayerNameEntry.il.txt
& C:\taming\ilspycmd\ilspycmd.cmd -il -t ArinRequest C:\taming\GameAssemblies\Assembly-CSharp.dll > out\ArinRequest.il.txt
& C:\taming\ilspycmd\ilspycmd.cmd -il -t Reception.Controllers.ExpressionResolver C:\taming\GameAssemblies\Assembly-CSharp.dll > out\ExpressionResolver.il.txt
```

Observed hashes:

| File | Bytes | Lines (non-empty) | sha256 |
|---|---:|---:|---|
| `a58\OpeningStageScript.cs` | 76,762 | — | `930a4bfdf4ed777a7736439b921b94cad9c525aee98aa498e68d3d3a6be74a71` |
| `a58\PlayerNameEntry.cs` | 21,112 | — | `b500a63d523765ec8c4690736d1ea90dc24afe437ce1ffcf6329da73c2c01a50` |
| `il\OpeningStageScript.il.txt` | 534,789 | 14,766 | `0810f6e7d80ab82501381dd124c0abc9d6c7c7827cee504c4d3b8ed5bd125471` |
| `il\PlayerNameEntry.il.txt` | 194,358 | 5,379 | `e7297e4ade1c96b1543aa689368d8dfdd60b4529fe8fccc9cc06032beb8752da` |
| `out\ArinRequest.il.txt` | 744,547 | 22,132 | `ca0eed7e23c216d9ffa4eccea7bfeb985793facc57bb73a44dbf78bbb293e8d9` |
| `out\ExpressionResolver.il.txt` | 227,425 | 8,274 | `4021b1e1763b34511b44fad78e36172767c46548b05e82228727ad5f1b71f4e8` |

Fresh IL hashes match the owner-reported OSS/PNE hashes and the a43 IL dump
hashes.

## 2. Fresh compile verification of owner branch

`tools\verify.py` copies the 388-file baseline, applies overrides, runs
`compile_real.py` (must use absolute paths because the driver runs with
`cwd=C:\taming`; relative `--out` failed with `FileNotFoundError: out\oss_fix.rsp`),
and compares per-file error/marker maps (markers = `//IL_`, `NoteDecompilerIssue`,
`Method not found @`).

```powershell
cd C:\dgps4-a50\work\tam17
python -X utf8 tools\verify.py --trees C:\dgps4-a50\work\tam17\trees --out C:\dgps4-a50\work\tam17\out --baseline-json C:\dgps4-a50\work\tam17\out\baseline.json `
  --variant "pne_only=WRMY/Opening/PlayerNameEntry.cs=C:/dgps4-a50/work/tam17/a58/PlayerNameEntry.cs" `
  --variant "oss_only=WRMY/Lobby/OpeningStageScript.cs=C:/dgps4-a50/work/tam17/a58/OpeningStageScript.cs" `
  --variant "final_combined=WRMY/Lobby/OpeningStageScript.cs=C:/dgps4-a50/work/tam17/a58/OpeningStageScript.cs|WRMY/Opening/PlayerNameEntry.cs=C:/dgps4-a50/work/tam17/a58/PlayerNameEntry.cs"
```

Observed (reproducing `reports/taming/tam17.md` and `owner_verification.json`):

| Variant | errors | markers | files with errors | zero-error | strict (0e/0mk) | regressions |
|---|---:|---:|---:|---:|---:|---|
| baseline | 12,849 | 23,496 | 111 | 277 | 271 | — |
| pne_only | 12,577 (Δ -272) | 23,103 (Δ -393) | 110 | 278 | 272 | 0 / 0 |
| oss_only | 12,547 (Δ -302) | 22,869 (Δ -627) | 110 | 278 | 272 | 0 / 0 |
| final_combined | 12,275 (Δ -574) | 22,476 (Δ -1,020) | 109 | 279 | 273 | 0 / 0 |

Conservation (`sum of per-file deltas == total delta`) holds for errors and
markers in every variant. PNE target 272→0 errors / 393→0 markers; OSS target
302→0 errors / 627→0 markers.

## 3. OSS fix candidate and re-verification

`fix\OpeningStageScript.cs` starts from the a58 override and applies 5 hunks
(see `evidence/oss_fix.diff`; `git diff --no-index --numstat` = 38 insertions,
14 deletions). Fixed file: 78,859 B, sha256
`c671ba3a16fa76c0c95bf0fb586989f02ffe220ef6361b02ccf8b1edafe20ffa`, 42 lines
with `HYPOTHESIS`, 0 `//IL_`, 0 `NoteDecompilerIssue`, 0 `Method not found @`.

```powershell
cd C:\dgps4-a50\work\tam17
python -X utf8 tools\verify.py --trees C:\dgps4-a50\work\tam17\trees --out C:\dgps4-a50\work\tam17\out --baseline-json C:\dgps4-a50\work\tam17\out\baseline.json `
  --variant "oss_fix=WRMY/Lobby/OpeningStageScript.cs=C:/dgps4-a50/work/tam17/fix/OpeningStageScript.cs" `
  --variant "final_fix=WRMY/Lobby/OpeningStageScript.cs=C:/dgps4-a50/work/tam17/fix/OpeningStageScript.cs|WRMY/Opening/PlayerNameEntry.cs=C:/dgps4-a50/work/tam17/a58/PlayerNameEntry.cs" `
  --hash-diff
```

Observed:

```
[oss_fix]   errors 12849 -> 12547 (-302) | markers 23496 -> 22869 (-627) | files_with_errors 111 -> 110 | strict 271 -> 272 | reg_e=0 reg_m=0
[final_fix] errors 12849 -> 12275 (-574) | markers 23496 -> 22476 (-1020) | files_with_errors 111 -> 109 | strict 271 -> 273 | reg_e=0 reg_m=0
```

* `oss_fix` target `WRMY/Lobby/OpeningStageScript.cs`: errors 302→0, markers
  627→0; only changed file in tree is the intended override (`hash_diff_files` = 1).
* `final_fix` target PNE: errors 272→0, markers 393→0.
* Conservation and 0-regression checks pass (stored in `evidence/verification.json`,
  `evidence/oss_fix.json`, `evidence/final_fix.json`).

## 4. PNE independent IL review

```powershell
cd C:\dgps4-a50\work\tam17
python -X utf8 tools\pne_verify.py
python -X utf8 tools\ilblock.py il\PlayerNameEntry.il.txt "PlayerNameEntry::MaxLengthFor\b" 120
python -X utf8 tools\ilblock.py il\PlayerNameEntry.il.txt "PlayerNameEntry::Problem\b" 400
python -X utf8 tools\ilblock.py il\PlayerNameEntry.il.txt "PlayerNameEntry::Allowed\b" 300
python -X utf8 tools\ilblock.py il\PlayerNameEntry.il.txt "PlayerNameEntry::Clean\b" 500
python -X utf8 tools\ilblock.py il\PlayerNameEntry.il.txt "b__2'|b__3'|b__4'|g__Refresh|g__Submit" 220
```

Observed (`evidence/pne_review.json`): 28 methods, 11 with notes, 95 notes
(MoveNext 46, Refresh 17, Submit 9, .cctor 7, NewRect 5, Reset 4, Clean 3, b__4 1,
Problem 1, Allowed 1, NewButton 1); `.cctor` contains
`InitializeArray` token `3F47267C91E98FD16F…`; `ui.name.*` strings present;
key constants of `Allowed`/`IsKana`/`IsHan`/`Problem` match; override pattern
counts: 0 `//IL_`, 0 `NoteDecompilerIssue`, 0 `(byte)`, 0 `default`, 0
`(object) … null`; 15 lines mention HYPOTHESIS. The single `Not implemented`
hit in the override is the quoted IL message inside a HYPOTHESIS comment.

## 5. AR/ER a43 audit spot-check

```powershell
cd C:\dgps4-a50\work\tam17
python -X utf8 tools\a43_spotcheck.py
```

Observed:

```
ArinRequest sha_match True methods_total 229 methods_with_notes 64 methods_without_notes 165 note_calls 327
ExpressionResolver sha_match True methods_total 43 methods_with_notes 31 methods_without_notes 12 note_calls 166
all_match: True -> C:\dgps4-a50\work\tam17\out\a43_spotcheck.json
```

Category counts, distinct MNF address sets and IL sha256 hashes all match
`taming/tam17/evidence/blockers/agent-43/SUMMARY.json` (details in
`evidence/a43_spotcheck.json` and `evidence/review_findings.md`).

## 6. Artifact assembly

Only helper-owned files are committed in `repo`:
`taming/tam17/helpers/agent-50/**` and `reports/helpers/tam17-agent-50.md`.
The fix candidate is **not** written into the owner's
`taming/tam17/overrides/**`; owner a58 can cherry-pick/replace after review.
