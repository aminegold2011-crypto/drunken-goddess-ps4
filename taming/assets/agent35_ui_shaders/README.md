# Agent-35 UI shaders — independent `UI/HeartSaturation` + `UI/Multiply` reconstruction

Task: `tam05` helper (Taming Massage Parlor, Unity 6000.0.85f1 export, rendering-asset
repair). Owner: agent-52. This folder is a self-contained, path-keyed overlay for the
two game-specific UGUI shaders whose SubShader bodies were replaced by
`DummyShaderTextExporter` stubs in the export.

| Shader | Baseline export stub | Exported `.meta` GUID (old export) | Reconstructed body |
|---|---|---|---|
| `UI/HeartSaturation` | `Assets/Shader/UI_HeartSaturation.shader` (1476 B, sha256 `9c9bd4712bccd47079ce18f16af6865b62351e86021ffa73d342dcdaf8dc9d9e`) | `cb43dff02dfb3bd459995912d4e0cb52` | `UI_HeartSaturation.shader` (5268 B, sha256 `7fb7bb0b04dab621b0f19931e0cb8af259fe29af3fa81bf7fb36a8c91fbcfc7b`) |
| `UI/Multiply` | `Assets/Shader/UI_Multiply.shader` (1423 B, sha256 `f8bdbc96c69fee46ebc5bd81bc6651af4704cc6dcad1468ba7f3e3bb2a155833`) | `4f09a98a02ed9fa4798104e9cb0ee32e` | `UI_Multiply.shader` (4932 B, sha256 `49ce7f7b0e7eacd16e28e20a296fc4ed17cedebe2024927feaf42aff8a41850d`) |

**No `.meta` files are shipped here on purpose.** The new export (run 52768422933,
artifact 18249570915) re-randomises every asset GUID (observed UI shader GUIDs
`4523aca8debd76a4cb9ab104615bd50a` and `a2457dd20e8f7394d926c6c35aa25290`); the stub
bodies are byte-identical between exports. `apply_ui_shaders.py` locates each shader
by asset path, validates the stub and Properties contract, then replaces only the
`.shader` body and leaves the target project's own `.meta` GUID untouched, so
`HeartObedience_Mat.mat` / `MultiplyMaterial.mat` references stay valid in either export.

## Confirmed findings (observed, not guessed)

* **Stub source of truth.** Both baseline files are `DummyShaderTextExporter` stubs
  (`//DummyShaderTextExporter`, `RenderType=Opaque`, LOD 200, HLSL `_MainTex.Sample * _Color`).
  The exporter preserves the original `Properties` block, so the 9-property
  (`HeartSaturation`) and 8-property (`Multiply`) contracts in the stubs are
  authoritative. Both stubs' `.meta` GUIDs and the two materials' `m_Shader` refs were
  checked: `HeartObedience_Mat.mat` → `4800000` + `cb43dff0…`, `MultiplyMaterial.mat` →
  `4800000` + `4f09a98a…`.
* **`UI/HeartSaturation` is driven by obedience.** `Reception.UI.StatusHeartsUI.Update()`
  in the new-export scripts (`run 52768422933`, 388 recovered `.cs`) computes
  `num3 = Mathf.Clamp((gameState.obedienceLevel - 1) / 29f, 0f, 1f)` and calls
  `obedienceFillImage.material.SetFloat("_Saturation", num3)`. So `_Saturation = 0` must
  be greyscale (obedience level 1) and `1` full colour (level 30).
* **Material bindings.** `Assets/Material/HeartObedience_Mat.mat` (`.meta` GUID
  `2bab6401821be51428bec2f3e489e02b`): `_Saturation: 0`, `_Color (1,1,1,1)`,
  `_MainTex: {fileID: 0}`, `_ColorMask: 15`, `_StencilComp: 8`, plus stale
  `_RendererColor`, `_EnableExternalAlpha: 0`, `_ZWrite: 0` (not in the exported
  Properties block, so not declared). `Assets/Material/MultiplyMaterial.mat` (GUID
  `17e2b3d1eca49e14c9304967eb4d6603`): `_Color (1,1,1,1)`, no sprite texture, same
  stencil fields.
* **Scene usage.**
  * `Reception.unity` fileID `2618` (GameObject `4` "Fill", `obedienceFillImage` of
    `StatusHeartsUI`) is the only Image using `HeartObedience_Mat`: `m_Color` white,
    `m_Type: 3` (Filled), `m_FillMethod: 1` (Horizontal), `m_FillAmount: 0.5`, sprite
    `Sprite/heart inside_Obd_0.asset` → `Texture2D/heart inside_Obd.png` (201×169).
    The other two HeartGauge fills (fileIDs `2647`, `2643`) use the default material
    (`m_Material: {fileID: 0}`) and do not use this shader.
  * `Lobby.unity` Image `3914` on GameObject `574` **"night"** (child #3 of Canvas,
    after `BG`/`Map`, before `UI`; anchor/pivot 0.5; 1920×1080; `m_IsActive: 0`;
    `m_RaycastTarget: 0`; `m_Sprite: {fileID: 0}`; `m_Color (0.58431375, 0.627451,
    0.7490196, 1)`) is the only user of `MultiplyMaterial`. New-export `MapManager.cs`
    lines 1151–1152 (`SetLobbyForClosed()`, reached from `EnterNightMode()` through
    `FadeThrough(onBlack)`) call `night.SetActive(value: true)`.
* **Sprite alpha is straight, not premultiplied.** `heart inside_Obd.png` (201×169):
  11001 pixels `a=0`, 132 semi-transparent, 22836 opaque; pixels with `a=0` still carry
  full RGB (e.g. `154,45,151`), so a straight-alpha blend cannot be replaced by a
  premultiplied source texture. Opaque mean RGB = `(141.0, 59.9, 194.8)`.
* **Colour space.** `ProjectSettings/ProjectSettings.asset` `m_ActiveColorSpace: 0` = Gamma.
* **Unity 6000.0.85f1 builtin UI reference.** `UI-Default.shader` from
  `builtin_shaders-6000.0.85f1` uses `Blend One OneMinusSrcAlpha`,
  `UnityCG.cginc` + `UnityUI.cginc`, vertex `v.color * _Color`, sample
  `(tex2D + _TextureSampleAdd)`, soft-mask/clip via `UnityGet2DClipping`, and
  premultiplies `color.rgb *= color.a` at the end. `UnityUI.cginc` supplies
  `UnityGet2DClipping`; it declares no extra uniforms.

## Reconstruction — what is confirmed vs hypothesis

Both files keep the exported `Properties` verbatim, standard UGUI tags
(`Queue=Transparent`, `IgnoreProjector=True`, `RenderType=Transparent`,
`PreviewType=Plane`, `CanUseSpriteAtlas=True`), the 5-slot `Stencil` block,
`Cull Off`, `Lighting Off`, `ZWrite Off`, `ZTest [unity_GUIZTestMode]`,
`ColorMask [_ColorMask]`, pass `Default`, `target 2.0`, includes
`UnityCG.cginc` + `UnityUI.cginc`, both local keywords (`UNITY_UI_CLIP_RECT`,
`UNITY_UI_ALPHACLIP`), and `Fallback "UI/Default"`.

| Aspect | `UI/HeartSaturation` (agent-35) | `UI/Multiply` (agent-35) |
|---|---|---|
| Blend | `Blend One OneMinusSrcAlpha` (Unity 6 UI/Default convention) | `Blend DstColor Zero` (result RGB = dst × src RGB) |
| Output | `color.rgb *= color.a` at the end (premultiplied) | not premultiplied |
| Desaturation | `luma = dot(color.rgb, half3(0.299, 0.587, 0.114))`, `color.rgb = lerp(luma.xxx, color.rgb, saturate(_Saturation))` | n/a |
| Clip rect | `color.a *= UnityGet2DClipping(IN.worldPosition.xy, _ClipRect)` | `color = lerp(half4(1,1,1,1), color, clipMask)` — identity for multiply, so outside the mask both RGB and alpha of the destination are untouched |
| Alpha clip | `clip(color.a - 0.001)` under `UNITY_UI_ALPHACLIP` (inert: no `_UseUIAlphaClip` property in the exported contract, same as exports) | same |

**Hypotheses (original bodies were not exported, so they cannot be byte-recovered):**

1. **Rec.601 luma (`0.299, 0.587, 0.114`).** The project is Gamma-space, where Rec.601
   weights are the conventional desaturation kernel. On the heart texture's opaque mean
   RGB `(141, 60, 195)` this differs from Rec.709 by **12.64/255** (4.96%), max per-pixel
   difference measured at 15.33/255. The owner overlay uses Rec.709. Both are plausible
   original choices; the original body cannot be recovered from the stub.
2. **Premultiplied output** for Heart matches Unity 6 `UI/Default`; the owner uses
   `Blend SrcAlpha OneMinusSrcAlpha` with straight output. For a straight-alpha texture
   over an opaque backbuffer the two RGB results are identical; destination alpha differs
   (`One OneMinusSrcAlpha`: `A_out = srcA + dstA(1-srcA)`; `SrcAlpha OneMinusSrcAlpha`:
   `A_out = srcA² + dstA(1-srcA)`).
3. **Multiply is full-screen tint from vertex/`_Color`.** `MultiplyMaterial` has no
   texture and the `night` Image has `m_Sprite: {fileID: 0}`, so the reconstruction relies
   on UGUI `Image` drawing a white quad (`mainTexture` white fallback) tinted by
   `v.color * _Color`; `tex2D(_MainTex, …)` on the null texture is assumed to sample
   white. This is consistent with the night colour `(0.584, 0.627, 0.749)` and
   `SetActive(true)` in `MapManager`, but UGUI runtime behaviour is PENDING Unity import.
4. **Clip-rect handling in Multiply.** With `Blend DstColor Zero`, multiplying only
   `color.a` (owner) does not clip RGB darkening and instead corrupts destination alpha
   outside the mask (`A_out = dstA × clip`). Lerping the whole colour to the
   multiplicative identity `(1,1,1,1)` is the mathematically correct fix (inside mask
   identical to owner). No project UI element currently enables `UNITY_UI_CLIP_RECT`
   on `MultiplyMaterial` (the `night` Image has no RectMask2D ancestor in the exported
   hierarchy), so this difference is defensive, not active in `Lobby.unity`.
5. Ordering of `v.color * _Color` vs desaturation is irrelevant here (`_Color` white).
6. Stale `.mat` floats `_RendererColor`, `_EnableExternalAlpha`, `_ZWrite` are ignored
   (not in Properties), matching the owner.

## Differences vs owner agent-52 overlay (`origin/agent-52/tam05` @ `b4bf4545`)

Owner files compared: `taming/assets/overlay/Assets/Shader/UI_HeartSaturation.shader`
(3977 B raw, sha256 `a04806c059eedf73038589c5a9f70dd6093cf3d9c9afd330d1411ede196fda27`) and
`UI_Multiply.shader` (3737 B raw, sha256
`3904a13e802755c62371d66d7cb6a8373ff2a70f3301735a63b0f1444396903e`). Machine-readable
detail: `evidence/owner_compare.json`.

**Identical:** exported Properties contract (9 / 8 properties, parsed equal to stub),
shader names, tags, stencil slots, render states, includes, target, pragmas, pass name,
`OUT.color = v.color * _Color`, `(tex2D + _TextureSampleAdd)`, `_Saturation` formula
`lerp(luma.xxx, color.rgb, saturate(_Saturation))`, alpha-clip scaffolding, Fallback
`"UI/Default"`, Heart clip-rect `color.a *= UnityGet2DClipping(...)`, Multiply
`Blend DstColor Zero`.

**Differences (all three are the reconstruction choices above):**

1. `UI/HeartSaturation` luma weights: agent-35 Rec.601 `(0.299, 0.587, 0.114)` vs owner
   Rec.709 `(0.2126, 0.7152, 0.0722)`; 12.641/255 on the opaque mean colour.
2. `UI/HeartSaturation` blend/output: agent-35 `Blend One OneMinusSrcAlpha` +
   `color.rgb *= color.a` vs owner `Blend SrcAlpha OneMinusSrcAlpha` without premultiply.
3. `UI/Multiply` clip rect: agent-35 lerp-to-identity vs owner `color.a *= clip`.

Neither version is proven to equal the unseen original body; the owner's version is the
integration default on `agent-52/tam05`, this folder is the independent alternative and
comparison evidence. `apply_ui_shaders.py` deliberately refuses to overwrite a non-stub
target (including an owner-applied body) — choose one body before applying.

## Usage

```powershell
# 1. Preflight (default/--check, writes nothing): expect both targets status=stub, exit 0
python apply_ui_shaders.py --project C:\taming\UnityProject --check

# 2. Apply on a project copy (text-only, all-or-nothing, idempotent)
python apply_ui_shaders.py --project <project> --apply --json-out applied.json

# 3. Verify state + contracts + scene/material usage (GUID-agnostic)
python verify_ui_shaders.py --project <project> --mode applied
#    modes: stub | applied | any ; exit 0 iff no FAIL

# 4. Compare with owner overlay files
python compare_with_owner.py --owner-dir <dir containing the two owner .shader files> --json-out owner_compare.json

# 5. Offline unit tests (10 tests, synthetic fixtures, no Unity needed)
python test_agent35_ui_shaders.py -v
```

Applied state for the baseline export (`.meta` files unchanged), from
`evidence/tree_diff.json` (7134 files compared):

* `Assets/Shader/UI_HeartSaturation.shader`: `9c9bd4712bccd47079ce18f16af6865b62351e86021ffa73d342dcdaf8dc9d9e` → `7fb7bb0b04dab621b0f19931e0cb8af259fe29af3fa81bf7fb36a8c91fbcfc7b`
* `Assets/Shader/UI_Multiply.shader`: `f8bdbc96c69fee46ebc5bd81bc6651af4704cc6dcad1468ba7f3e3bb2a155833` → `49ce7f7b0e7eacd16e28e20a296fc4ed17cedebe2024927feaf42aff8a41850d`
* 0 added, 0 removed, 0 `.meta` changed.

## Verification performed

* `apply_ui_shaders.py --project C:\taming\UnityProject --check`: ok=True, both `stub`.
* Full copy `C:\Users\RDP\AppData\Local\Temp\opencode\a35_ui_test`:
  first `--apply` wrote 2 files (`written=2`, re-evaluated `already_applied`), second
  `--apply` wrote 0 (`unchanged=2`); `verify --mode applied` PASS 7 / FAIL 0 / INFO 1
  (script_usage INFO because the baseline scripts are dummy), then PASS 8 / FAIL 0 after
  copying the 388 new-export `.cs` into `Assets/Scripts/Assembly-CSharp` (found
  `Reception/UI/StatusHeartsUI.cs` `SetFloat("_Saturation"` and `MapManager.cs`
  `night.SetActive(`).
* `verify_ui_shaders.py --project C:\taming\UnityProject --mode stub`: PASS 5 / FAIL 0 /
  INFO 2.
* `test_agent35_ui_shaders.py -v`: 10/10 OK (idempotence, conflicts on tampered stub
  Properties / unexpected body / material GUID mismatch / missing meta / tampered
  deliverable, CLI modes, compare semantics).
* PENDING: Unity 6000.0.85f1 import + shader compile + visual check (no editor/license on
  agent VMs). Some static oddities in the export (e.g. Lobby Canvas root RectTransform
  `3183` showed `m_LocalScale: {0,0,0}`; `night` starts inactive) must be validated in
  Unity.

## Evidence files (`evidence/`)

* `check_baseline.json`, `apply_run1.json`, `apply_run2.json`, `tree_diff.json`
* `verify_baseline_stub.json`, `verify_applied.json`, `verify_applied_real_scripts.json`
* `owner_compare.json` (full equivalence/difference set, raw-byte hashes)
