# tam16 WIP / negative-control verification probes

None of the files in this directory are delivered overrides. They are fresh full-tree Roslyn
verification runs (`taming/tam16/tools/verify_override.py`, 388 sources / 271 refs, baseline
12849 errors / 23496 markers / 0 hard markers) used as evidence for the two blocked targets
(`Reception/Controllers/CommandExecutor.cs`, `MassageTutorial.cs`). Every probe is listed in
`../blockers.json` under `targets[*].wip_verifications` and in `../blockers.md`.

| dir | candidate | candidate sha256 | target result |
|---|---|---|---|
| `ce_a45/` | agent-45 CE slice WIP (origin `agent-45/help-tam16` @ `31b0bbae`, `taming/tam16/helpers/agent-45/wip/CommandExecutor.cs`) | `c37f9dcaea9b4f5849136967d7f9cf4e56ae687e34dcbb52a781aaa7150a8c13` (435628 B) | CE 422e/1476mk -> **208e/4mk** (tree 12849->12635e, 23496->22024mk, 0 regressions, 50 HYPOTHESIS lines). Remaining errors: 114 CS0030 state-cast/nint artifacts, 55 CS0019, 21 CS0266, 8 CS0023, 5 CS0122, 3 CS1061, 2 CS1510 across ExecuteOrder/ExecuteTouch/OnSexTick/StartOutfitChangeFlow/coroutine MoveNext methods. The 4 markers are `Method not found @` strings quoted inside HYPOTHESIS comments, not live calls. Not clean -> not merged. |
| `mt_ilspy/` | fresh `ilspycmd -il -t MassageTutorial` C# decompile `C:\taming\ilspy_all\MassageTutorial.cs` (ILSpy 11.3.0.10298 of recovered `Assembly-CSharp.dll` sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`) | `177df2d834ef5cf5b9387847a22a8498a158632fdab8e2337f72089f0b9d7256` (198226 B) | MT 420e/639mk -> 11 parse errors / 741 compile errors / 893 markers (11 CS1525 from ILSpy `(Rect)(ref obj)` artifacts). Not clean. |
| `mt_syntaxfix2/` | same ILSpy C# after mechanical fixes only: 11 `(T)(ref local)` -> `default(T)`, `using Object = UnityEngine.Object;`, `.X__BackingField` -> `.X` | `3060638b9a9a7598747ffaa8b59ca1c99871d11c94b1f746055046b35c7ef5b3` (190972 B) | MT 420e/639mk -> **397e/893mk** (181 CS0030 NullReferenceException-cast artifacts, 91 CS0122 accessibility, 45 CS1061 private BCL fields `_size/_version/_items`, 24 CS0019, 20 CS0266, 13 CS0029, 3 CS1661/CS1678, ...). Not clean. |
| `mt_stripped/` | raw388 `MassageTutorial.cs` baseline with only the mechanical marker strip (361 `//IL_` comment lines + 185 standalone `Cpp2ILHelpers.NoteDecompilerIssue("...");` lines removed; 9 inline notes commented out) | `cf5724318064e1c9a5f996b7e94e5966c1cba8c56279dffbe61f882bf1c84ea9` (133945 B) | MT 420e/639mk -> **420e/9mk** (0 error delta, -630 markers). Proves marker stripping alone leaves all 420 compile errors; a clean 0e/0mk override requires recovering the lost logic, not deleting markers. Not clean. |

Reproduce any probe with:

```powershell
python work\tam16\tools\verify_override.py --label <label> --override-root <candidate>\Assets\Scripts\Assembly-CSharp --expect <rel> --out-dir <out>
```

`compile_after.json` and `compile_after.log.gz` are the per-file / raw Roslyn outputs of the probe
(`compile_before` is identical to `final/compile_before.*`, baseline 12849e/23496mk).
