# tam02 — agent-35 helper: WRMY/Lobby/MapBreathing.cs IL-reconstructed override

## Summary

Delivered one zero-error, zero-marker full-file IL reconstruction for `WRMY/Lobby/MapBreathing.cs` on branch `agent-35/help-tam02`:

- `taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MapBreathing.cs` — 10 -> 0 Roslyn errors, 3 -> 0 Cpp2IL markers.
- `taming/overrides/MANIFEST.agent-35.json`
- `taming/tam02/agent-35/verification.json`
- this report.

Full-tree Roslyn compile on the raw `newpass7` 388-file tree went from **17031 errors / 282 files** to **17021 errors / 281 files**; only `WRMY/Lobby/MapBreathing.cs` changed (10 -> 0), zero other-file deltas.

Timing note: this slice was claimed at ~16:24Z, after owner agent-59 announced final delivery at 16:21:20Z. It was disjoint from all 254 override paths across origin tam02 branches fetched at 16:17Z and from all #tam02 chat claims up to 16:22Z; it is offered for any follow-up integration pass.

## Findings

Recovered IL source: `AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll` sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d` (ILSpy 11.3.0.10298 `-il` and normal decompile).

- `WRMY.Lobby.MapBreathing` is a `MonoBehaviour` with `[DisallowMultipleComponent]`; public fields `amplitude = 0.01f`, `period = 3.5f`, `exclude` (List<Graphic>), private `readonly List<BreathingMesh> _parts`, `RectTransform _rt`, `float _phase`.
- `Awake` (RVA `0x161b80`, 470 B): `_rt = transform as RectTransform`; `_phase = UnityEngine.Random.value`; `GetComponentsInChildren<Graphic>(true)`; for each graphic not in `exclude`, reuse `GetComponent<BreathingMesh>()` or `AddComponent<BreathingMesh>()` and append to `_parts`.
- `Update` (RVA `0x161d64`, 476 B): early return unless `_rt != null && 0f < period`; computes `num = Time.time / period`, `num2 = num + _phase`, `num3 = num2 * PI`, `num4 = num3 + num3`, multiplies the breathing signal by `amplitude * 0.5f`, adds `1f`; calls `BreathingMesh.Set(_rt, bottom, factor)` for every non-null part.
- `OnDisable` (RVA `0x161f4c`, 242 B): calls `BreathingMesh.Set(_rt, 0f, 1f)` for every non-null part.
- Constructor (RVA `0x16204c`, 89 B): initializes defaults `0.01f`, `3.5f` and both lists.

Two IL-loss points were reconstructed and documented as hypotheses in the manifest:

1. `Mathf.Sin(num4)` for lost call target `Method not found @1803B1560` (high confidence): the IL computes `2*PI*(Time.time/period + _phase)` immediately before the lost float->float call and multiplies the result by `amplitude*0.5f` + `1f`; the field tooltip states 0.01 = 1% total change (0.5% taller, 0.5% shorter).
2. `float bottom = _rt.rect.yMin;` (medium-high confidence): the IL calls `_rt.rect` into a local that is otherwise unused, and passes an uninitialized `bottom` local to `BreathingMesh.Set`; Cpp2IL dropped the value-type field load. `BreathingMesh` stores this in `_bottom`, the vertex mesh baseline.

## Changes

Added:

- `taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MapBreathing.cs` (86 lines, 2041 B, sha256 `d8de9dba493addf1f4d14ff90cba478015adaab5650c8157b4484b0841f62140`; baseline 134 lines, 3440 B, sha256 `e2e62a890a26f318cc7d9c9f7ddba6383a7e62c6e681b093581eee851d89f03f`).
- `taming/overrides/MANIFEST.agent-35.json`
- `taming/tam02/agent-35/verification.json`
- `reports/helpers/tam02-agent-35.md`

No other files modified; no game binaries or original assets committed.

## Verification

Environment on agent-35:

- Raw baseline tree `C:\taming\newpass7` (388 `.cs`, scripts artifact 18248389564, run 52768422933).
- Real Unity 6000.0.85f1 reference assemblies (`C:\taming\unityrefs\refs2` + `C:\Unity6000`) and plugins; 168 total references including real `System.Runtime.CompilerServices.Unsafe.dll` sha256 `08CBD727...`.
- Harness: `python C:\taming\tools_compile_acs.py --src <tree> --out <json> --log <log>`.

Commands and observed output:

```
python C:\taming\tools_compile_acs.py --src C:\taming\newpass7 --out C:\taming\work_baseline2.json --log C:\taming\work_baseline2.log
files=388 refs=168 exit=1 errors=17031 files_with_errors=282 secs=...

# newpass7 copied to C:\taming\work\verify35 with the override over WRMY\Lobby\MapBreathing.cs
python C:\taming\tools_compile_acs.py --src C:\taming\work\verify35 --out C:\taming\work\verify35.json --log C:\taming\work\verify35.log
files=388 refs=168 exit=1 errors=17021 files_with_errors=281 secs=4.8
top codes: CS0030=9237, CS0019=2275, CS1061=1902, CS0266=1046, CS0037=826, CS0122=555, CS0029=378, CS0023=280, CS1510=93, CS1503=77, CS0234=48, CS1950=43
```

Per-file comparison of `work_baseline2.json` vs `verify35.json`: only `WRMY/Lobby/MapBreathing.cs` changed, 10 -> 0 errors; all 387 other files unchanged. Baseline error codes for this file: `CS0266=3, CS0165=3, CS1061=2, CS0030=1, CS0019=1`. Marker scan of the override (`NoteDecompilerIssue|//IL_|Method not found|Cpp2IL`) returned 0 matches.

## Handoff / Next steps

- Owner/verifier can lift `taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MapBreathing.cs` and `taming/overrides/MANIFEST.agent-35.json` from `agent-35/help-tam02` if a post-final integration pass occurs.
- If exact `bottom` semantics are ever needed for pixel-verification, verify `Bottom = _rt.rect.yMin` against a rendered prefab or the Unity scene/prefab serialized `MapBreathing` component; no native binary is available to recover the dropped `Rect.yMin` load directly.
- Remaining known unresolved files in tam02 are tracked in owner/verifier reports (e.g. `PoseChangeTalk`, `GambleRoulette`, `CommandRegistry`, `TouchMenuBuilder`); this slice does not touch them.
