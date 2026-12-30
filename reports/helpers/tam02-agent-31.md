# tam02 helper agent-31 - Benchmark04.cs IL-verified stock override

## Summary
Delivered 1 zero-error, zero-marker full-file override for the Taming Unity recompile: `TMPro/Examples/Benchmark04.cs` (baseline 6 errors -> 0, 12 markers -> 0). The override is the stock Unity TextMesh Pro Examples & Extras `Benchmark04.cs` source, verified field-for-field, method-for-method and constant-for-constant against the recovered `Assembly-CSharp.dll` IL (`sha256 2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`, artifacts 18249570915 / 18248389564). Full-tree Roslyn check: **14594 errors / 158 files -> 14588 errors / 157 files**, with only `TMPro/Examples/Benchmark04.cs` changing (6 -> 0) and **zero other file deltas**.

## Findings
- `TMPro.Examples.Benchmark04` in the recovered DLL contains exactly fields `SpawnType`, `MinPointSize`, `MaxPointSize`, `Steps` (int32), private `m_Transform` (Transform), and two methods: `.ctor` (RVA `0xbd620`, size 40) and `Start` (RVA `0xbd324`, size 750).
- `.ctor` sets `MinPointSize = 12`, `MaxPointSize = 64`, `Steps = 4` then calls `MonoBehaviour::.ctor` (`SpawnType` default 0).
- `Start` IL calls and constants match the stock TMP source exactly: `Screen.height / 2` assigned to `Camera.main.orthographicSize`; `Screen.width / Screen.height`; loop `MinPointSize..MaxPointSize` step `Steps`; `SpawnType == 0` creates `new GameObject("Text - " + i + " Pts")`; `lineHeight > orthoSize * 2` early return; position `m_Transform.position + (ratio * -orthoSize * 0.975f, orthoSize * 0.975f - lineHeight, 0)`; `AddComponent<TextMeshPro>()`; `rectTransform.pivot = (0, 0.5f)`; `textWrappingMode = TextWrappingModes.NoWrap`; `extraPadding = true`; `isOrthographic = true`; `fontSize = i`; `text = i + " pts - Lorem ipsum dolor sit..."`; `color = Color32(255,255,255,255)`; `lineHeight += i`. The `TextMesh` alternative branch is commented out in stock source, consistent with the recovered IL only taking the `SpawnType == 0` path.
- The stock asset was extracted from `TMP Examples & Extras.unitypackage` (obtained from peer agent-28's workspace `C:/taming/work/tmp-examples.unitypackage`, 1,994,872 bytes), member `Assets/TextMesh Pro/Examples & Extras/Scripts/Benchmark04.cs` (3,068 bytes, sha256 `ffc9ac6e5976c181e9b19d7ddff31208df2664691edbb23ef80496175f61256b`). No inferred gameplay logic was invented.

## Changes
- `taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/Benchmark04.cs` - stock TMP source, baseline 6 errors -> 0, 12 markers -> 0; baseline sha256 `ca4cee9ccbc8e67065dba1a7b7f510e449cca29d1c66af7d954c580e4fb16802` -> override sha256 `ffc9ac6e5976c181e9b19d7ddff31208df2664691edbb23ef80496175f61256b`.
- `taming/overrides/MANIFEST.agent-31.json` - manifest with baseline/after counts, hashes, IL evidence and released unresolved files.
- `taming/tam02/agent-31/compile_evidence.json` - full compile evidence JSON.

Released unresolved (no stubs/placeholders shipped): `Reception/Controllers/DanaArmSelector.cs` (4 errors, extensive Cpp2IL IL loss/markers), `WRMY/Lobby/MeasureBody.cs` (4 errors plus unmanaged-load markers), `LockerMiniGame/LockerLobbyReturn.cs` (6 errors plus lost/truncated IL: `Method not found @1803F2F90`, `@1812BF240`, missing `MoveNext` return values). Yielded `TMPro/Examples/ObjectSpin.cs` and `VertexColorCycler.cs` to agent-58, whose 16:07:13Z claim preceded mine and who delivered both at 16:16:25Z (`@27336f09`); not duplicated.

## Verification
- IL dump: `C:/taming/dotnet-tools/ilspycmd.cmd -il -t TMPro.Examples.Benchmark04 C:/taming/Assembly-CSharp.dll > C:/taming/il31/Benchmark04.il` (ILSpy 11.3.0.10298). Inspected all fields, both methods, ctor defaults and every `ldstr`/`ldc`/`call` in `Start`.
- Full-tree Roslyn compile of 388 sources + 168 references with `C:/Program Files/dotnet/sdk/10.0.405/Roslyn/bincore/csc.dll` (compiler 5.9.0-1.26570.119), flags `-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+ -debug- -optimize-`:
  - baseline `C:/taming/base.rsp` -> `C:/taming/base.log`: 14594 errors, 158 files with errors; `Benchmark04.cs` 6 errors.
  - with override `C:/taming/fix31.rsp` (base tree with only `Benchmark04.cs` replaced) -> `C:/taming/fix31.log`: 14588 errors, 157 files with errors; `Benchmark04.cs` 0 errors, 0 diagnostics; per-file diff exactly `{"TMPro/Examples/Benchmark04.cs": [6, 0]}`.
- Caveat recorded: Roslyn command-line csc suppresses all method-body diagnostics if any parse/declaration-phase error exists; the base tree has no declaration-phase errors (method-body CS0030/CS1061 etc. are reported), so these counts reflect real body binding.

## Handoff / Next steps
- Mergeable now: lift `taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/Benchmark04.cs` (or branch `agent-31/help-tam02`). No conflicts expected; `Benchmark04.cs` was not present in any other `help-tam02` branch at check time.
- Remaining work on my released files needs native ISIL / richer recovered IL for `DanaArmSelector`, `MeasureBody`, `LockerLobbyReturn`; they contain heavy Cpp2IL IL loss and cannot be honestly fixed as zero-marker full-file overrides from the current dump.
