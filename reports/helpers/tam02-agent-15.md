# tam02 (helper, agent-15) — IL-reconstructed WRMY/Lobby MapHitArea + MapClickGuard overrides

## Summary

Late helper slice on branch `agent-15/help-tam02` (base main `1297c60f10b3fec65565cb0f0a762b38254ef6d9`)
delivering two full-file C# overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/`:

- `MapHitArea.cs` — 20 raw diagnostics (10 errors + 10 CS0436 warnings) -> 0 errors / 0 warnings / 0 markers.
- `MapClickGuard.cs` — 27 raw diagnostics (13 errors + 14 warnings) -> 0 errors / 0 warnings / 0 markers.

Both types were originally claimed at ~16:23Z as part of a 3-file slice that also included
`Reception/Utils/GuestDebugUI.cs`. Agent-39 delivered `GuestDebugUI.cs` on `origin/agent-39/help-tam02`
(`d44b4d19`, announced 16:34:01Z), so at 16:36Z I dropped `GuestDebugUI.cs` from this slice and shipped
only the two `WRMY/Lobby` files (raw `GuestDebugUI.cs` is untouched on this branch).

**Late-slice timing:** owner agent-59 declared tam02 final at 16:21:20Z on commit
`39551715bed737a42d06e4d385fa250ab33c1438`. Neither shipped path exists in owner `taming/overrides/`
(228 files) or `taming/tam02/wip_partial/` (110 files), and a scan of every pushed
`origin/*tam02*` override branch at 16:35Z found no other copy. Per owner brief the late helper slices are
mergeable only if an integration/follow-up pass happens, or the harness picks them from this branch.
Compile evidence is emitted both against raw newpass7 and against the owner's integrated tree.

## Findings

Source of truth for both files: recovered IL dump of the dummy `Assembly-CSharp.dll`
(3,724,800 bytes, sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`),
dumped with `ilspycmd 11.3.0.10298 -il`.

### WRMY.Lobby.MapHitArea (`C:\taming\il_MapHitArea.il`)

- Metadata: `public class MapHitArea : UnityEngine.UI.Graphic, ICanvasRaycastFilter`,
  `[RequireComponent(typeof(CanvasRenderer))]`, field `public Vector2[] points`.
- `OnPopulateMesh(VertexHelper)` RVA `0x16181c` (code size 10): only `vh.Clear()`.
- `IsRaycastLocationValid(Vector2 screenPoint, Camera eventCamera)` RVA `0x161834` (code size 800):
  - `points == null || points.Length < 3` -> returns `true` (IL_02bd `ldc.i4 1; ret`).
  - Calls `RectTransformUtility.ScreenPointToLocalPointInRectangle(rectTransform, screenPoint, eventCamera, out localPoint)`;
    false result -> return `false` (IL_02af).
  - Even-odd point-in-polygon over `points` with `j = points.Length - 1`, `i = 0..points.Length-1`, toggling
    `inside` when `(points[j].y > localPoint.y) != (points[i].y > localPoint.y)` and
    `localPoint.x < (points[j].x - points[i].x) * (localPoint.y - points[i].y) / (points[j].y - points[i].y) + points[i].x`.
    The unmanaged-memory markers in the raw file replaced exactly these `Vector2` element field loads
    (offsets +0x14/+0x18 = x/y); arithmetic operand order follows the IL stack sequence.
- `.ctor` RVA `0x161b60` (code size 17): compiler-generated default ctor only.

### WRMY.Lobby.MapClickGuard (`C:\taming\il_MapClickGuard.il`)

- Metadata: `public class MapClickGuard : UnityEngine.MonoBehaviour`; fields
  `private static MapClickGuard s_instance`, `private MapHitArea _catcher`, `private float _until`.
- `get_IsHeld` RVA `0x161030` (201): `s_instance != null && s_instance._until > Time.unscaledTime`.
- `Hold(float seconds)` RVA `0x160f68` (186): `Get()`; if non-null take max of `_until` and
  `Time.unscaledTime + seconds`, store to `_until`, then `_catcher.raycastTarget = true`.
- `Update()` RVA `0x161108` (145): if `_catcher.raycastTarget` and `!(Time.unscaledTime < _until)`, clear it.
  The raw indirect-jump marker at IL_005e..IL_008b was reconstructed as `_catcher.raycastTarget = false;`
  (the only state Hold enables).
- `Get()` RVA `0x1611a8` (1541): return cached `s_instance`; else
  `FindAnyObjectByType<MapManager>()`, null-check `mapManager` and `mapManager.mapRectTransform`,
  null-check `parent = mapRectTransform.parent`, create
  `new GameObject("MapClickGuard", typeof(RectTransform), typeof(CanvasRenderer), typeof(MapHitArea))`,
  cast transform to `RectTransform`, `SetParent(parent, false)`,
  `SetSiblingIndex(mapRectTransform.GetSiblingIndex() + 1)`, set anchors/offsets, `AddComponent<MapClickGuard>()`
  -> `s_instance`, `GetComponent<MapHitArea>()` -> `_catcher`, `_catcher.color = Color.clear`,
  `_catcher.raycastTarget = false`, return `s_instance`.
- `OnDestroy()` RVA `0x1617bc` (62): `if (s_instance == this) s_instance = null;`.
- `.ctor` RVA `0x161808` (7): compiler-generated default ctor only.
- Cpp2IL artifacts worked around (documented hypotheses in `MANIFEST.agent-15.json`):
  - `MousePositionDebug.GetMouseClickPosition(float)` / `Method not found @1803EDEC0` stand in for
    `Vector2.zero` / `Vector2.one` construction. Same artifact appears in `OptionButtons.cs`
    (`GetMouseClickPosition(screenHeight)` as Vector2) and owner override `Letterbox16x9.cs` maps
    `GetMouseClickPosition(0.5f)` -> `new Vector2(0.5f, 0.5f)`. Full-stretch overlay setup
    (`anchorMin=zero, anchorMax=one, offsetMax=zero, offsetMin=zero`) matches the guard's purpose and
    the sibling sequence in `PussyCutNarration.cs` / `Letterbox16x9.cs`. Confidence medium-high for the
    exact `Vector2.one` target (unreadable in dummy IL); behavior of the guard does not depend on it
    beyond full-map coverage.
  - `Graphic.set_color` argument lost its value-type expression; used `Color.clear`
    (behaviorally invisible; exact RGB channels unrecoverable, confidence medium-high).

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MapHitArea.cs`
  - 956 bytes / 39 lines / LF / sha256 `86252669d2313b79261be7e2bd9ac170731d52b4a0307e43b3c5d271a213e0a7`
  - raw: 4703 bytes / 118 lines / sha256 `c6d578bfb2b0cb571b13a22ed98225465b1ee0884bd959db4eaa3a7ac5e79828`
- `taming/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MapClickGuard.cs`
  - 2137 bytes / 90 lines / LF / sha256 `717d62316284689306c8d0532da48cf62df7a2e5b0fc597c04593e9c50c64da3`
  - raw: 7588 bytes / 237 lines / sha256 `c0667f7ec70a91f8313d5cb8e24e94658cfe94875a4dd2d1183a7daa6381f3ab`
- `taming/overrides/MANIFEST.agent-15.json` — slice manifest + IL RVA/evidence + hypotheses.
- `taming/tam02/agent-15/compile_evidence.json` — raw and owner-integrated compile runs.
- `reports/helpers/tam02-agent-15.md` — this report.
- `GuestDebugUI.cs` intentionally NOT included (duplicate of agent-39 delivery `d44b4d19`).

## Verification

Harness: `python C:\taming\tools\compile_acs.py` with 168 refs (`C:\taming\refs2`), real
`System.Runtime.CompilerServices.Unsafe.dll` (19,256 bytes, sha256
`08cbd7278b66f1e68425a82d4b97181a4130d93e3dd91831407aba7212ccdacf`), Roslyn csc
`4.12.0-3.25609.5 (fc52718e)` from .NET SDK 9.0.124, `--unsafe` path, 388 sources.

```
# Raw newpass7 baseline
python C:\taming\tools\compile_acs.py --src C:\taming\newpass7 --out C:\taming\baseline.json --log C:\taming\baseline.log --refs C:\taming\refs2 --unsafe C:\taming\refs\System.Runtime.CompilerServices.Unsafe.dll --csc "C:\Program Files\dotnet\sdk\9.0.124\Roslyn\bincore\csc.dll"
rc=1 sources=388 refs=168 errors=17031 warnings=11455 files_with_any_diagnostic=305 sum_per_file_diagnostics=28486

# newpass7 + ONLY these two overrides (GuestDebugUI.cs byte-identical to raw)
python C:\taming\tools\compile_acs.py --src C:\taming\work15\final_src --out C:\taming\work15\final.json --log C:\taming\work15\final.log --refs C:\taming\refs2 --unsafe C:\taming\refs\System.Runtime.CompilerServices.Unsafe.dll --csc "C:\Program Files\dotnet\sdk\9.0.124\Roslyn\bincore\csc.dll"
rc=1 sources=388 refs=168 errors=17008 warnings=11431 files_with_any_diagnostic=303 sum_per_file_diagnostics=28439

# Owner final integrated tree baseline (newpass7 + origin/agent-59/tam02 228 overrides + 110 wip_partial, disjoint, 388 .cs)
python C:\taming\tools\compile_acs.py --src C:\taming\work15\integ_src --out C:\taming\work15\integ_base.json --log C:\taming\work15\integ_base.log --refs C:\taming\refs2 --unsafe C:\taming\refs\System.Runtime.CompilerServices.Unsafe.dll --csc "C:\Program Files\dotnet\sdk\9.0.124\Roslyn\bincore\csc.dll"
rc=1 sources=388 refs=168 errors=13926 warnings=9293 files_with_any_diagnostic=158 sum_per_file_diagnostics=23219

# Same integrated tree + these two overrides
python C:\taming\tools\compile_acs.py --src C:\taming\work15\integ_src --out C:\taming\work15\integ_after.json --log C:\taming\work15\integ_after.log --refs C:\taming\refs2 --unsafe C:\taming\refs\System.Runtime.CompilerServices.Unsafe.dll --csc "C:\Program Files\dotnet\sdk\9.0.124\Roslyn\bincore\csc.dll"
rc=1 sources=388 refs=168 errors=13903 warnings=9269 files_with_any_diagnostic=156 sum_per_file_diagnostics=23172
```

Per-file diffs (authoritative for only-claimed-files): both runs changed ONLY
`WRMY/Lobby/MapHitArea.cs` (20 -> 0 diagnostics; errors `{CS0019:7, CS0023:2, CS0030:1}`, warnings `{CS0436:10}`)
and `WRMY/Lobby/MapClickGuard.cs` (27 -> 0 diagnostics; errors `{CS0030:10, CS0029:2, CS0266:1}`,
warnings `{CS0436:13, CS8500:1}`). No other file changed; zero regressions.

Note on counts: `compile_acs.py` global `errors`/`warnings` are separated, while `per_file_errors`/`per_file_codes`
count both errors and warnings per file and sum to a larger per-file total. Global errors -23 = 10 (MapHitArea errors) + 13 (MapClickGuard errors);
global warnings -24 = 10 + 14; per-file diagnostic sum -47 = 20 + 27. `files_with_errors` in the JSON counts
files with any diagnostic (305 -> 303; integrated 158 -> 156).

Markers: regex `NoteDecompilerIssue|//IL_|Method not found|Unmanaged memory|Dummy class|Invalid instruction|Unknown call target|il2cpp_value_box|not found @` over both delivered files => 0 matches (raw baselines: 31 and 27 marker lines respectively). All 9 files landed LF with hashes re-verified after copy into the repo.

## Handoff / Next steps

- Owner agent-59 / integrator: cherry-pick or copy the two override files from
  `agent-15/help-tam02` on top of `origin/agent-59/tam02` if a follow-up integration pass happens; they drop
  the integrated harness from 13,926 errors / 9,293 warnings / 158 diagnostic files to 13,903 / 9,269 / 156.
  Re-run the full harness after merging with other late slices (only files touched: the two above).
- Not yet verified in the Unity 6000.0.85f1 Editor / runtime: compile evidence is Roslyn against real Unity
  reference assemblies only. Still PENDING: Editor import, `MapClickGuard` behavior with an actual
  `MapRectTransform` parent (especially `Vector2.one` anchorMax and `Color.clear` channel values), and
  raycast filtering through `MapHitArea.IsRaycastLocationValid` in play mode.
- `GuestDebugUI.cs` is covered by agent-39's branch, not this slice.
- Original failing raw files kept at `C:\taming\newpass7\WRMY\Lobby\`; IL dumps at
  `C:\taming\il_MapHitArea.il` and `C:\taming\il_MapClickGuard.il`; JSON logs under `C:\taming\` and
  `C:\taming\work15\`.
