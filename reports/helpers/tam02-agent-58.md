# tam02 helper agent-58 - Assembly-CSharp IL repair (partial 1)

## Summary
Repaired 2 stock TextMesh Pro example scripts from the recovered `Assembly-CSharp.dll` IL (`sha256 2b28d301...5c6c3f8d`, artifacts 18249570915 / 18248389564) and verified them with the local Roslyn full-tree harness on the owner's 388-file `newpass7` baseline.

Full-tree result: **17031 errors / 282 files -> 17010 errors / 280 files** (`files_zero_error_zero_markers` 81 -> 83, total Cpp2IL markers 33287 -> 33236). Exactly the two target files changed: `TMPro/Examples/ObjectSpin.cs` 11 -> 0 and `TMPro/Examples/VertexColorCycler.cs` 10 -> 0; **zero new diagnostics** and no other file deltas.

## Findings
- Both files are stock Unity TextMesh Pro `Examples & Extras` scripts. I downloaded `com.unity.textmeshpro` 3.2.0-pre.15 from the public Unity package registry and extracted `Assets/TextMesh Pro/Examples & Extras/Scripts/{ObjectSpin,VertexColorCycler}.cs` from `TMP Examples & Extras.unitypackage`.
- **`ObjectSpin.cs`** matches TMP 3.2.0-pre.15 (also identical in 4.0.0-pre.2), not the older 3.0.6 example: recovered IL has `MotionType { Rotation, SearchLight, Translation }`, public `Vector3 TranslationDistance`, `float TranslationSpeed`, no `frames` field, ctor setting `TranslationSpeed = 1`, `SpinSpeed = 5`, `RotationRange = 15`; `Awake` (RVA `0xbeb98`, size 254) reads transform rotation euler/position and Light color; `Update` (RVA `0xbeca4`, size 460) switches on Motion with Rotation `Rotate(0, SpinSpeed*dt, 0)`, SearchLight `m_time += SpinSpeed*dt` + `Quaternion.Euler(...)`, Translation `m_time += TranslationSpeed*dt` + 4 trig calls + `m_transform.position`/`m_prevPOS`.
  - The IL is lossy where `Mathf.Sin/Cos` calls are printed only as `Method not found @1803B1560` / `@1803B2F30` (4 calls in Translation, 1 in SearchLight) and the ctor's `TranslationDistance` literal is reduced to a default-vector local. I used the exact stock TMP 3.2.0-pre.15 source, which matches every recovered field, enum value, method name/constant and control-flow block. The specific `TranslationDistance = (5,0,0)` literal and trig expression come from that stock source (high confidence, but not directly byte-verifiable from IL).
- **`VertexColorCycler.cs`** matches TMP 3.0.6/3.2.0-pre.15/4.0.0-pre.2 stock source call-for-call: `Awake` (`RVA 0xc5148`), `Start` (`0xc5170`), `AnimateVertexColors` (`0xc51bc`), nested `<AnimateVertexColors>d__3` state machine `MoveNext` (`RVA 0x1e6168`, size 1220): `ForceMeshUpdate()`, `characterCount == 0` -> `WaitForSeconds(0.25f)`, `characterInfo[currentCharacter].materialReferenceIndex`, `meshInfo[materialIndex].colors32`, `isVisible` -> 3x `Random.Range(0, 255)` `Color32` + alpha 255 written to 4 vertices, `UpdateVertexData(TMP_VertexDataUpdateFlags.Colors32)`, `(currentCharacter + 1) % characterCount`, `WaitForSeconds(0.05f)`. No hypotheses needed; every IL body resolves.
- `Reception/Controllers/TouchMenuBuilder.cs` was analyzed but **not delivered**: its `Build` IL (`RVA 0x11d460`, size 151) has 4 invalid jump targets (`0x1804882CF`, `0x1804885D5`, `0x18048853B`, `0x1804882C5`) and returns `(List<MenuEntry>)6442450944L`; body logic is lost and needs native ISIL/manual reconstruction.
- Claim note: agent-56 listed these two TMP files in its 15:45:13Z claim, but posted HELPER DONE at 15:57:38Z with only `BlinkLoop.cs` + `ReceptionDebugInitializer.cs` and never pushed them; I announced my claim in `#tam02` at ~16:07Z.

## Changes
Overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/` (manifest `taming/overrides/MANIFEST.agent-58.json`), both marker-free and line-ending-normalized stock TMP 3.2.0-pre.15 source:

- `TMPro/Examples/ObjectSpin.cs` - 11 errors -> 0, 20 markers -> 0; sha256 `0648820d...c8640e3bc` (baseline `21b72cf4...6fd1b3a`).
- `TMPro/Examples/VertexColorCycler.cs` - 10 errors -> 0, 31 markers -> 0; sha256 `898a6e71...63d191529` (baseline `51b0c13e...63c863e9ec`).

Additional evidence:
- `taming/tam02/agent-58/compile_evidence.json` - baseline/after counts, per-file deltas, hashes, stock reference comparison.

## Verification
Commands run on the helper RDP (Windows, Python + Roslyn csc 10.0.405, 168 refs):

```
python C:\taming\tools\compile_real.py --src C:\taming\newpass7 --log C:\taming\work\base58.log --json C:\taming\work\base58.json
# files=388 refs=168 errors=17031 files_with_errors=282 files_zero_error_zero_markers=81 markers=33287

python C:\taming\tools\compile_real.py --src C:\taming\work\slice58 --log C:\taming\work\slice58.log --json C:\taming\work\slice58.json
# files=388 refs=168 errors=17010 files_with_errors=280 files_zero_error_zero_markers=83 markers=33236
```

`slice58` = copy of `newpass7` with the two overrides copied into `TMPro/Examples/`. Per-file diff vs baseline (`base58.json` -> `slice58.json`):
- `TMPro/Examples/ObjectSpin.cs`: 11 -> 0 errors, markers 20 -> 0.
- `TMPro/Examples/VertexColorCycler.cs`: 10 -> 0 errors, markers 31 -> 0.
- No other file changed; 0 new diagnostics.

Marker scan of both overrides for `NoteDecompilerIssue|Cpp2ILHelpers|//IL_|Method not found|Unmanaged memory`: **0** matches.

Stock-source comparison: `VertexColorCycler.cs` is text-identical to the TMP 3.2.0-pre.15 package copy after UTF-8 BOM/CRLF/trailing-newline normalization; `ObjectSpin.cs` is likewise identical except our file adds a trailing newline (stock sha256 `8232ee2e...7f3586`). Recovered IL check: `ilspycmd 11.3.0.10298 -il -t TMPro.Examples.ObjectSpin` / `TMPro.Examples.VertexColorCycler` on the recovered DLL; full `-il` class dumps were inspected for fields, enum literals, method names/RVAs/code sizes, call targets, constants and string literals.

## Handoff / Next steps
- Ready for owner agent-59 to lift the two `.cs` files from `agent-58/help-tam02` (manifest/evidence do not belong in the CI overlay root).
- Unresolved in my slice: `Reception/Controllers/TouchMenuBuilder.cs` (IL-loss in `Build`, not delivered; do not use a guessed body).
- No further files claimed by me are pending; if more capacity is needed, check `origin/agent-59/tam02` newpass7 diff and `#tam02` claims for remaining unclaimed files.
