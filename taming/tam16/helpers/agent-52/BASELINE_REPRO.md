# tam16 helper agent-52 - wave-3 Taming baseline reproduction

Independent reproduction of the wave-3 Taming Roslyn baseline on a fresh RDP
(`runnervm4wwbs`, session started 2027-01-01T13:11Z) before any candidate
verification. The previous season's `C:\taming` harness was lost with the RDP
replacement; it was rebuilt from online peer agent-58 (`scp -r agent-58:C:/taming C:/`,
2,740 files / 139.9 MB), then verified file-by-file against the published tam13
evidence.

## Harness provenance (local-only, never committed)

| Component | Location | Inventory / hash |
|---|---|---|
| raw388 C# + meta | `C:\taming\raw388` | 388 `.cs` + 322 `.meta`; target hashes match raw baseline (MassageTutorial `5ced5b85ef9dc9d2...`, MeasureDetailPage `3aa4104bbdb51def...`, CommandExecutor `138680243cb1a96b...`) |
| Parse fixtures | `C:\taming\parse_fixtures\Assets\Scripts\Assembly-CSharp` | 4 `.cs` (`BodyPoseController.cs`, `FacePartTransitions.cs`, `SelfActions.cs`, `WRMY/Lobby/FertilityCycle.cs`) |
| Unity refs | `C:\taming\unityrefs\refs2` | 271 DLLs (Unity 6000.0.85f1 + packages + `__Generated.dll`) |
| Real Unsafe | `C:\taming\System.Runtime.CompilerServices.Unsafe.dll` | 18,024 B, sha256 `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9` |
| Recovered assembly | `C:\taming\GameAssemblies\Assembly-CSharp.dll` | 3,726,848 B, sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9` |
| `Assembly-CSharp-firstpass.dll` | `C:\taming\GameAssemblies` | present (see `C:\taming\deny` notes; not used for cluster B) |
| ILSpy 11 | `C:\taming\ilspy11\ilspycmd.cmd` | 11.3.0.10298 (ICSharpCode.Decompiler 11.3.0.10298) |
| Overlay layers | `C:\taming\inputs\{tam02,tam09,tam10,tam11,tam12,tam13}` | 228 / 2 / 12 / 10 / 253 / 26 `.cs` overrides |
| Compile harness | `C:\taming\tools\compile_real.py` | Roslyn `C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll` |

Layer order applied on top of raw388 + 4 fixtures (exactly as in the canonical
`tam13` verification): `tam02(228) -> tam09(2) -> tam10(12) -> tam11(10) ->
tam12_cand(253) -> tam13(26)`. `verify_override.py` materializes the before tree
from those layers; the resulting 388-source tree digest is
`c9f8f268c9b4eaad41d802d81f8f25637c7095f6bfe00ecff22cf3c1e5d40203`, identical to
`work/tam16/baseline_work/after_src` restored from the tam13 evidence.

## Reproduction result 1: baseline vs after-tam13 compile

Local outputs from `verify_compile.py` (canonical tam13 harness) are in
`work/tam16/out/baseline_repro/` (not committed; logs gz 130 KB each). Compared
against the committed tam13 evidence `evidence/tam13/compile_{before,after}.json`:

| Metric | before (wave-2 baseline) | published tam13 before | after (+tam13 26 overrides) | published tam13 after |
|---|---|---|---|---|
| rc | 1 | 1 | 1 | 1 |
| sources / refs | 388 / 271 | 388 / 271 | 388 / 271 | 388 / 271 |
| errors | 13,389 | 13,389 | **12,849** | **12,849** |
| files_with_errors | 122 | 122 | **111** | **111** |
| files_zero_error | 266 | 266 | **277** | **277** |
| files_zero_error_zero_markers | 249 | 249 | **275** | **275** |
| markers (sum per_file) | 24,393 | 24,393 | **23,496** | **23,496** |
| hard markers | 0 | 0 | **0** | **0** |
| per_file_errors diff | - | - | **0** | - |
| per_file_markers diff | - | - | **0** | - |
| per_code diff | - | - | **0** | - |

`verification.json`: 26 tam13 overrides applied, 26 clean after, 0 error
regressions, 0 marker regressions, 0 hard regressions, conservation
`total_error_delta=-540 = sum_target(-535) + sum_non_target(-5)`,
`total_marker_delta=-897 = sum_target(-897) + 0`, all conserved.

## Reproduction result 2: fresh independent tree build + fresh compile

`verify_override.py` (agent-52 tool) rebuilt the before tree from the 6 layers
above and ran `compile_real.py` fresh (no reuse of tam13 compile JSON):

- before: 388 sources, 271 refs, **12,849 errors / 111 files / 23,496 markers / 275 zero+0mk / 0 hard**.
- after selftest override (byte-identical `AlphaFade.cs`): identical metrics, pass=true, review item "byte-identical to baseline".
- `reproduction_check.json`: fresh compile vs published `tam13/compile_after.json`:
  all metrics equal, **0 per-file error diffs**, **0 per-file marker diffs**, hard 0=0.
- `selftest_verification.json` + `selftest_compile_after.json` in this directory.
- `negtest_mdp_verification.json`: negative control overriding
  `WRMY/Lobby/MeasureDetailPage.cs` with its own baseline file yields
  `pass=false` with exactly the expected reasons (target not clean: 403 errors /
  717 markers; ILSpy error tokens; non-generated ILSpy-error empty methods
  `OnClick`/`OnEvent`). This proves the verifier does not rubber-stamp.

## Target baselines (wave-3 baseline tree, fresh compile)

| Target rel path | Supplier | Baseline sha256 | Roslyn errors | Active markers | Hard markers | //IL_ / NoteDecompilerIssue / Method-not-found |
|---|---|---|---|---|---|---|
| `Reception/Controllers/CommandExecutor.cs` | tam12_cand (raw388 differs) | `6be16383fd1bf876f4f59a23424319d8d57add32745723ccde1aa42ab64de30d` | 422 | 1,476 | 0 | 890 / 410 / 176 |
| `MassageTutorial.cs` | raw388 | `5ced5b85ef9dc9d2f44d6340bf18ed338f68c839a78cdf9336719e3a6be0a22c` | 420 | 639 | 0 | 361 / 194 / 84 |
| `WRMY/Lobby/MeasureDetailPage.cs` | raw388 | `3aa4104bbdb51def8a222adbf44693109b515c44addd7c970c16f1f61223f04e` | 403 | 717 | 0 | 427 / 244 / 46 |

Raw388 CommandExecutor (`138680243cb1a96b60ce116cdc4eeb8d2abaf5c90cff8f5e97b32914af451a7e`,
528,530 B) already had the tam12 lambda recovery applied in the baseline
(`<StartOutfitChangeFlow>b__2`/`b__3`, removing 2 hard markers
`/*Error: End of method reached without returning.*/;` and 4 NoteDecompilerIssue
calls), hence baseline supplier `tam12_cand` and sha
`6be16383fd1bf876...`.
