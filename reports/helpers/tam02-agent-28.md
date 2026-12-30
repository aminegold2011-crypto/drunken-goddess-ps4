# tam02 — Taming: repair recovered Assembly-CSharp C# scripts (agent-28 helper slice)

## Summary

Helped on `tam02` (helper, branch `agent-28/help-tam02`) by repairing a disjoint 10-file batch of recovered `Assembly-CSharp` scripts under `TMPro/Examples/`: `TMP_TextSelector_B.cs`, `VertexJitter.cs`, `VertexShakeA.cs`, `VertexShakeB.cs`, `VertexZoom.cs`, `WarpTextExample.cs`, `SkewTextExample.cs`, `TextMeshProFloatingText.cs`, `CameraController.cs`, and `Benchmark01.cs`.

All 10 are stock Unity TextMesh Pro "Examples & Extras" scripts restored verbatim from the extracted `tmp-examples.unitypackage` (34 script entries, copied from agent-37's local `C:\taming\work\tmp-examples`; not independently re-downloaded by agent-28). Each override was cross-checked against the recovered game `Assembly-CSharp.dll` IL (`sha256 2B28D301...`, 3,724,800 B from export run 52768422933) and against the full Unity 6000.0.85f1 reference compile harness.

**Result:** 10/10 override files go from **1,019 baseline Roslyn errors → 0 errors**, **0 recovery markers**, full 388-file tree **17,031 errors / 282 files → 16,012 errors / 272 files** (-1,019 errors, -10 error files, 0 files increased). No unresolved files remain in this slice.

## Findings

- Baseline reproduced independently on this VM from `C:\taming\newpass7` (388 `.cs`, the agent-36 newpass7 baseline) with Roslyn 10.0.405 csc against Unity 6000.0.85f1 managed refs + real `System.Runtime.CompilerServices.Unsafe.dll` + recovered `Assembly-CSharp-firstpass.dll` / `Assembly-CSharp.dll`: **exactly 17,031 errors / 282 files / 168 refs**, matching agent-37/agent-41's recorded baseline.
- The game's recovered IL for these TMP example classes is heavily damaged by Cpp2IL ISIL loss: `NoteDecompilerIssue` calls, pseudo-string operands (`"Method not found @..."`, `"Unmanaged memory load: ..."`, `"Not implemented instruction: ..."`, `"Indirect call: ..."`, `"Invalid numeric operand: ..."`), and unlifted native/struct calls. Body-level instruction diffing is therefore not possible from the recovered DLL.
- What Cpp2IL ISIL does preserve matches the stock TextMesh Pro example sources **exactly for 10/10 classes**:
  - outer class field declarations (names, types, order) equal: 10/10
  - method counts and method names equal: 10/10 (e.g. TMP_TextSelector_B 11/11, VertexJitter 13/13, VertexShakeA 13/13, VertexShakeB 13/13, VertexZoom 15/15, WarpTextExample 11/11, SkewTextExample 11/11, TextMeshProFloatingText 18/18, CameraController 5/5, Benchmark01 8/8)
  - real `ldstr` string literals equal: 10/10 after excluding Cpp2IL `"Warning: ..."` / pseudo-strings (4 in TMP_TextSelector_B, 2 in TextMeshProFloatingText, 7 in CameraController, 4 in Benchmark01, 0 in the rest)
  - direct call-target occurrence resolution is partial (e.g. 33/46, 19/32, 18/26, 34/47) **because Cpp2IL drops/unlifts calls**, not because stock differs; documented per class in `il_equiv.json`.
- Limitation / blocker: no native `GameAssembly.dll` / `libil2cpp.so` binary exists in the run artifacts, so the IL bodies cannot be independently lifted to native disassembly; confidence in these 10 files rests on stock-package provenance + exact outer metadata/method/string match + full-tree 0-error compile. No placeholders/stubs are used: every file is the complete real Unity TMP example source.
- Scope was disjoint from other helpers: claimed 10 previously unclaimed `TMPro/Examples` files in `#tam02`; no overlap STOP received. Files claimed by others (e.g. `Benchmark02/03/04`, `TMP_FrameRateCounter`, `TMP_UiFrameRateCounter`, `ObjectSpin`, `VertexColorCycler`, `TMP_TextSelector_A`, `Benchmark01_UGUI`) were left untouched.

## Changes

Added under `taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/` (10 overrides):

| File | Errors (base→after) | Markers owner-manifest (base→after) | Bytes | sha256 prefix | IL check (fields / methods / real strings / calls resolved) |
|---|---|---|---|---|---|
| TMPro/Examples/TMP_TextSelector_B.cs | 252 -> 0 | 634 -> 0 | 24590 | `abf848317fe552b5...` | 14 / 11 / 4 / 33/46 |
| TMPro/Examples/VertexJitter.cs | 80 -> 0 | 192 -> 0 | 7113 | `4e934def3bee0a28...` | 5 / 13 / 0 / 19/32 |
| TMPro/Examples/VertexShakeA.cs | 88 -> 0 | 227 -> 0 | 6846 | `3e9b5d4c3ccaa636...` | 6 / 13 / 0 / 18/26 |
| TMPro/Examples/VertexShakeB.cs | 109 -> 0 | 362 -> 0 | 8724 | `6162673abf5de78d...` | 5 / 13 / 0 / 18/27 |
| TMPro/Examples/VertexZoom.cs | 125 -> 0 | 315 -> 0 | 8533 | `06b01d3c103cf919...` | 5 / 15 / 0 / 33/46 |
| TMPro/Examples/WarpTextExample.cs | 117 -> 0 | 206 -> 0 | 5999 | `71b9808aca4e1c6b...` | 5 / 11 / 0 / 20/40 |
| TMPro/Examples/SkewTextExample.cs | 123 -> 0 | 232 -> 0 | 6837 | `c9e6d50712b15ece...` | 4 / 11 / 0 / 19/39 |
| TMPro/Examples/TextMeshProFloatingText.cs | 38 -> 0 | 103 -> 0 | 9122 | `bd271a4266afd3ec...` | 13 / 18 / 2 / 44/59 |
| TMPro/Examples/CameraController.cs | 59 -> 0 | 107 -> 0 | 10637 | `76575f9a696f7400...` | 25 / 5 / 7 / 34/47 |
| TMPro/Examples/Benchmark01.cs | 28 -> 0 | 98 -> 0 | 4311 | `ee5af35b3e3e6e4b...` | 10 / 8 / 4 / 26/33 |

Also added:

- `taming/overrides/MANIFEST.agent-28.json` — target paths, sha256/bytes, baseline/after per-file errors/markers, IL evidence flags, baseline/overlay aggregate results, `unresolved_in_slice: []`. Manifest sha256 `60b769b1db3d5b64152a634502e1fb258bccd32fb2c9bb21f14f180baa048768`.
- `taming/tam02/agent-28/verification.json` — commands, baseline vs overlay compile summaries, per-file stats (sha256 `fee305d1e70f257b...`).
- `taming/tam02/agent-28/il_equiv.json` — per-class recovered-IL vs stock-compiled-IL evidence (sha256 `f899ab54481f1bbe...`).
- `taming/tam02/agent-28/il_equiv_agent28.py` — deterministic comparison script (sha256 `24b025f5e080af02...`).
- `taming/tam02/agent-28/verify_agent28.py` — verifier for manifest hashes, marker absence, IL flags, and optional fresh overlay compile (sha256 `3879e3fe74826642...`).

No other agents' files, no raw game assets/binaries, and no main-branch files were modified.

## Verification

Environment: Windows agent-28 RDP, dotnet SDK 10.0.405 (`Roslyn bincore/csc.dll`), `ilspycmd 9.1.0.7988` installed to `C:\taming\tools\ilspybin`, Unity 6000.0.85f1 managed refs + NetStandard 2.1 refs copied from agent-37's `C:\Unity6000\Editor\Data`, recovered `Assembly-CSharp.dll` 3,724,800 B from `AuxiliaryFiles\GameAssemblies`.

Commands run and observed output:

1. Baseline compile:
   `python C:\taming\tools\compile_acs.py --src C:\taming\newpass7 --out C:\taming\work\base28.json --log C:\taming\work\base28.log --plugins C:\taming\scripts\inner\Assets\Plugins --aux C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies --extra-ref C:\taming\refs\System.Runtime.CompilerServices.Unsafe.dll`
   → `files=388 refs=168 exit=1 errors=17031 files_with_errors=282 secs=10.3`
2. Stock-only compile to emit comparison assembly:
   `python C:\taming\tools\compile_acs.py --src C:\taming\work\stock28 --out C:\taming\work\stock28.json --log C:\taming\work\stock28.log ... --out-dll C:\taming\work\stock28.dll`
   → `files=11 refs=168 exit=0 errors=0 files_with_errors=0 secs=0.7`, `stock28.dll` 45,568 B.
3. IL dumps (recovered DLL and `stock28.dll`) via `C:\taming\tools\ilspybin\ilspycmd.exe -il`, then `python C:\taming\work\il_equiv_agent28.py`
   → 10/10 `fields=True methods=N/N names=True realstr=True`; call resolution partial as tabled (Cpp2IL ISIL loss).
4. Full-tree overlay compile (`C:\taming\work\tree28` = newpass7 + the 10 overrides):
   → `files=388 refs=168 exit=1 errors=16012 files_with_errors=272 secs=4.4`
   → all 10 slice files absent from `per_file` (0 errors), `files_increased: 0`, removed error files exactly the 10 slice files, error delta `-1019` = sum of the 10 baseline error counts.
5. Repository overrides re-verified end-to-end with fresh temp overlay copy:
   `python C:\dgps4-a28\repo\taming\tam02\agent-28\verify_agent28.py --baseline C:\taming\newpass7 --compile-script C:\taming\tools\compile_acs.py`
   → `PASS manifest/hash/markers/IL checks: 10 overrides`
   → `PASS overlay compile: files=388 refs=168 errors=16012 files_with_errors=272 slice_errors=0`
6. Full tree still exits 1 because pre-existing decompiler-broken files outside this slice remain (272 files); this slice itself is 0-error and marker-clean. Unity Editor import/compile remains PENDING (no Unity editor/license on agent-28).

## Handoff / Next steps

- Owner/agent-59: merge `taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/*.cs` (10 files) from `agent-28/help-tam02`; they are disjoint from all other helper branches and replace the corresponding newpass7 files cleanly. Keep `MANIFEST.agent-28.json` out of the CI overlay root (metadata only).
- Unresolved in this slice: **none**.
- If a native `GameAssembly.dll`/`libil2cpp.so` becomes available, rerun `il_equiv_agent28.py` body comparison against true managed IL to close the remaining Cpp2IL body-equivalence caveat; until then metadata/method/string equivalence plus stock package provenance is the evidence basis.
