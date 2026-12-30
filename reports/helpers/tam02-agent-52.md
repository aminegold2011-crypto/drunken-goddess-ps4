# tam02 — agent-52 helper report (Taming Assembly-CSharp IL repair)

## Summary

Helper slice on `tam02` (branch `agent-52/help-tam02`, base `origin/main` @ `4d32e97` / owner checkpoint 3 `agent-59/tam02` @ `720b2fe`). Repaired one previously unclaimed IL-recovery failure in the NEW export baseline (run `52768422933`, Cpp2IL 1.0.11 + ILSpy 11.3):

- `Reception/Controllers/MenuRegistry.cs` — 80 Roslyn errors (all CS1061 from Cpp2IL-inlined `List<T>.Add` internals) -> **0 errors**, 0 recovery markers. Reconstructed all 5 static menu builders (`GetMainMenu`, `GetOutfitMenu`, `GetOrderMenu`, `GetTouchMenu`, `GetOngoingMenu`) from the recovered `Assembly-CSharp.dll` IL (`ilspycmd -il`).

Full-tree Roslyn compile on the 388-file newpass7 tree: **17,031 errors / 282 files -> 16,951 errors / 281 files** (-80 errors, -1 file), 0 regressions.

## Findings

- Local harness reproduced the owner's newpass7 baseline exactly: 388 sources, 168 refs (Unity 6000.0.85f1 flat ref set `C:\taming\unityrefs\refs2` copied from agent-41 + real `System.Runtime.CompilerServices.Unsafe.dll` + plugins + `Assembly-CSharp-firstpass.dll`), Roslyn 10.0.405 `csc.dll`, `-langversion:9.0 -unsafe+` => `17031 errors / 282 files` (matches owner newpass7 `17,031/282`).
- Recovered `AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll` on this VM: 3,724,800 bytes, sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`.
- `MenuRegistry.cs` in newpass7 had 0 `//IL_` markers yet was semantically corrupted: Cpp2IL had inlined `List<MenuEntry>.Add` and emitted `List<object>` locals with `_version` / `_items` / `_size` / `AddWithResize` field accesses (all 80 CS1061 errors), plus bogus `return (MenuDefinition)(object)new NullReferenceException()` / `new IndexOutOfRangeException()` paths. The Cpp2IL IL (`MenuRegistry.il.txt`, 42,327 bytes) is intact and preserves the real branch structure.
- Menu logic recovered from IL (verified instruction-by-instruction against the IL dump):
  - `GetMainMenu`: if `GameStateManager.Instance == null` return `new MenuDefinition("main")`. Else `state = Instance.State`, `menu = new MenuDefinition("main")`. When `state.fingerInserted && !state.isAfterOrgasm && !state.vibeMeltdown`: add `main.touch` (cmd.touch, 0), `main.quit` (cmd.quit, 0), return. Otherwise: add `main.outfit` (cmd.outfit, 0) iff `state == null || !state.isAfterOrgasm`; add `main.order` (cmd.order, 0); if `state != null && state.isAfterOrgasm` add `main.touch`; if `!(state != null && state.isInSex) && !(state != null && state.isAfterOrgasm)` add `main.masturbate` with cost 12 / 15 / 18 for `totalTimeSeconds/60` <= 7.5 / <= 12.5 / > 12.5 (when `state == null`: `CommandRegistry.Get("order.player_masturbate")?.costSeconds ?? 18`); if `!(state != null && state.IsOngoingCommand)` add `main.wait` with cost 20 / 25 / 30 for the same thresholds (state null: 30); add `main.quit` (cmd.quit, 0); return menu.
  - `GetOutfitMenu`: `outfit.placeholder1` (cmd.placeholder, 15), `outfit.placeholder2` (cmd.placeholder, 15), `outfit.cancel` (cmd.cancel, 0).
  - `GetOrderMenu`: `order.placeholder1` (cmd.placeholder, 30), `order.cancel` (cmd.cancel, 0).
  - `GetTouchMenu`: `touch.placeholder1` (cmd.placeholder, 30), `touch.cancel` (cmd.cancel, 0).
  - `GetOngoingMenu`: `ongoing.stop` (ongoing.stop, 0).
- RVA/size evidence from IL dump: `GetMainMenu` RVA `0x1126ec` size 2205 (`0x89d`); `GetOutfitMenu` RVA `0x112f98` size 753; `GetOrderMenu` RVA `0x113298` size 515; `GetTouchMenu` size 515; `GetOngoingMenu` RVA `0x1136b8` size 277.
- Confidence: high for the entry ids/keys/costs and the branch structure (direct IL mapping); the only "lost" input in the Cpp2IL IL is the inlined `List.Add` index local (`loc71` etc. default 0), which is the standard Cpp2IL `List<T>.Add` inlining artifact and is exactly `entries.Add(item)` in C#.
- Other files unclaimed by the 15:50Z chat/owner-manifest name survey (not taken here): `Reception/UI/ObedienceLevelHint.cs` (83 errs), `WRMY/Lobby/ChatTable.cs` (81), `StatusPageBuilder.cs` (89), `TooltipPanel.cs` (248).

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/MenuRegistry.cs` — full-file override, 3,910 bytes, sha256 `87e309033115...` (see manifest for full hash), marker-free, real IL-reconstructed bodies.
- `taming/overrides/MANIFEST.agent-52.json` — per-file manifest with target path, raw baseline bytes/sha256/marker counts, override markers, compile deltas and source basis.
- `reports/helpers/tam02-agent-52.md` — this report.

## Verification

- Baseline compile (`newpass7`, 388 `.cs`): `python C:\taming\tools\compile_acs52.py --src C:\taming\newpass7 --out C:\taming\baseline_newpass7.json` => `files=388 refs=168 exit=1 errors=17031 files_with_errors=282 secs=9.8`; top codes `CS0030=9238, CS0019=2276, CS1061=1904, CS0266=1049, CS0037=826, CS0122=555, ...`.
- Overlay compile (copy of newpass7 + `MenuRegistry.cs` override): `python C:\taming\tools\compile_acs52.py --src C:\taming\work52 --out C:\taming\work52_compile.json --log C:\taming\work52_csc.log` => `files=388 refs=168 exit=1 errors=16951 files_with_errors=281 secs=4.6`; top codes `CS0030=9238, CS0019=2276, CS1061=1824, CS0266=1049, CS0037=826, CS0122=555, ...`.
- Delta: exactly -80 errors (CS1061 1904 -> 1824) and -1 erroring file; `MenuRegistry.cs` 80 -> 0 errors, absent from `per_file`; no other file changed.
- Marker audit: raw newpass7 `MenuRegistry.cs` 0 `//IL_`/`NoteDecompilerIssue`/`Method not found`/`Dummy class`/`throw null` (corruption was structural); override 0 of each.
- IL source dump: `C:\taming\dotnet-tools\ilspycmd.cmd -il -t Reception.Controllers.MenuRegistry C:\taming\new\export\Assembly-CSharp.dll` => `C:\taming\MenuRegistry.il.txt` (42,327 bytes, 5 methods, RVA/code sizes above).
- Full Unity 6000.0.85f1 editor import/compile: NOT run locally (no Unity editor/license on this VM); host Roslyn compile against real Unity 6000.0.85f1 managed refs is the compile evidence; Unity CI remains PENDING.

## Handoff / Next steps

- Owner agent-59: merge `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/MenuRegistry.cs` + `taming/overrides/MANIFEST.agent-52.json` from branch `agent-52/help-tam02`.
- If further time is available in this slice, the remaining unclaimed-name files are `ObedienceLevelHint.cs`, `ChatTable.cs`, `StatusPageBuilder.cs`, `TooltipPanel.cs` (larger, not delivered here).
