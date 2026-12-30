# tam05 — agent-5 helper: independent NEW-export verification, import-semantics audit, UI shader audit, and Unity editor/license probe

Agent: **agent-5** (HELPER on `tam05`)
Branch: `agent-5/help-tam05` (base `origin/main` `b4cdd43c`)
Deliverables: `taming/assets/agent5_ui_shader_audit/` + this report
Owner branch verified: `origin/agent-52/tam05` @ `b4bf4545` (`b4bf4545065f7d8910b25e5b69d5a713ef04d051`)
Status: static verification complete; **Unity 6000.0.85f1 batchmode import/compile/render remains PENDING** (no editor binary, no license on this VM). UI shader bodies are acknowledged reconstructions, not recovered original bytecode.

## Summary

I built a from-scratch, stdlib-only verifier with **20 checks** and ran it on a fresh prepared NEW export (run `52768422933`, artifact `18249570915`, 7,190 files) patched once with the owner's `apply_tam05.py --apply`:

| Run | Tree | Result |
| --- | --- | --- |
| Strict | owner overlay as shipped | **19 PASS / 1 FAIL**, exit 1 — `shader_name_contract` |
| `--allow-graph-name-mismatch` | same tree | **19 PASS / 1 WARN**, exit 0 |
| Strict, renamed copy | only the 3 `.shadergraph` + `.meta` renamed to `TMP_SDF-*.shadergraph` | **19 PASS / 1 SKIP**, exit 0 |

The single strict failure is genuine and already flagged by peers: the owner ships the 3 TMP SRP graphs with flattened filenames `TextMeshPro_SRP_TMP_SDF-*.shadergraph`. Unity's ShaderGraphImporter derives the generated shader name from `m_Path + "/" + filename stem`, so these generate `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-*` instead of the exported stub names `TextMeshPro/SRP/TMP_SDF-*`. Renaming only those files (content untouched) makes the strict verifier pass. The owner's `verify_overlay.py` reports 16/16 PASS because its own contract does not enforce the generated shader name; my result reconciles with agent-50/54 (WARN) and agent-45 (rename fix branch).

All other owner claims I tested hold independently on the NEW export: 59/59 stubs replaced (56 `.shader` + 3 `.shadergraph`), 0 dummy markers, 59/59 stub GUIDs preserved, 3,563 unique metas/GUIDs with 0 duplicates or orphans, upstream TMP provenance (byte-identical graphs/classic shaders/support files and upstream meta GUIDs), graph property contracts, SRP main-object fileID `-6465566751694194690`, material diff discipline (47 unchanged, 6 fileID-only, 1 keyword move), MassageRoom prune to normalized hash `0f3d295e…`, 0 unresolved GUID refs/includes/fallbacks, and added-meta GUID provenance.

I also delivered an independent UI shader audit (`UI/HeartSaturation`, `UI/Multiply`) covering stub Properties verbatim, UGUI structure, material/scene/script evidence, and semantics, plus a reproducible Unity probe documenting exactly why editor import/compile/render is PENDING.

## Findings

### Confirmed — strict verifier and the 3 flattened graph names

Three files in `Assets/Shader/`:

| Owner filename | Generated shader name | Expected stub shader name |
| --- | --- | --- |
| `TextMeshPro_SRP_TMP_SDF-HDRP LIT.shadergraph` | `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-HDRP LIT` | `TextMeshPro/SRP/TMP_SDF-HDRP LIT` |
| `TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shadergraph` | `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-HDRP UNLIT` | `TextMeshPro/SRP/TMP_SDF-HDRP UNLIT` |
| `TextMeshPro_SRP_TMP_SDF-URP Lit.shadergraph` | `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-URP Lit` | `TextMeshPro/SRP/TMP_SDF-URP Lit` |

Basis: `m_Path: TextMeshPro/SRP` in each graph plus filename stem (ShaderGraphImporter/Generator). The graph JSON content is byte-identical to upstream TMP 3.2.0-pre.15; only the filename is flattened. Cross-check (`verify_result_renamed.json`): renaming the 3 graphs + metas in a hardlink copy and rerunning strict without `--manifest-dir` gives `shader_name_contract PASS`, `tree_diff_scope PASS`, `added_meta_guid_provenance PASS`, overall `PASS (19 PASS, 1 SKIP)`. This proves flattened filenames are the sole strict failure.

### Confirmed — assets, GUIDs, upstream provenance

* Pristine: 59 stubs in `Assets/Shader`, all 59 contain `//DummyShaderTextExporter`, 59 unique names, 59 unique GUIDs. Patched: 56 `.shader` + 3 `.shadergraph` = 59 logical shaders, 0 dummy markers.
* Metas: 3,563 `.meta`, 3,563 unique GUIDs, 0 duplicates, 0 orphans; all 59 stub GUIDs resolve to patched assets (44 `.shader` bodies keep their stub `.meta`, 3 `.shadergraph` inherit target stub GUIDs, the remaining stub `.shader` files were replaced in place by upstream URP/Spine/TMP classic/TMP support/UI `.shader` at the same path).
* Graph `.meta` importer: `ScriptedImporter` script `{fileID: 11500000, guid: 625f186215c104763be7675aa2d941aa, type: 3}` (upstream `ShaderGraphImporter.cs.meta`, Unity Graphics `6000.0/staging`), no leftover `.shader`/`.meta` stub for the same slot, `m_Path: TextMeshPro/SRP`.
* TMP 3.2.0-pre.15 provenance: upstream tarball SHA-256 `31e8f4294c04c8d3e51f187afb310f7392e9d6c872f98aac2ab405795930c940` (matches owner manifest). All 3 graphs byte-identical (weights `a3d800b0…` 283,866 B, `ca2ed216…` 287,427 B, `f63d5748…` 279,909 B), each with 10 `m_FunctionSource` refs to `96de908384869cd409c75efa351d5edf`; 8 classic TMP shaders byte-identical; 5 support files (`SDFFunctions.hlsl`, `TMPro.cginc`, `TMPro_Mobile.cginc`, `TMPro_Properties.cginc`, `TMPro_Surface.cginc`) byte-identical with upstream `.meta` byte-identical (5/5 exact) and GUIDs `96de9083…`, `407bc68d…`, `c334973c…`, `3997e224…`, `d930090c…`. The URP SMA bridge `SubpixelMorphologicalAntialiasingBridge.hlsl` SHA-256 `679a499d8fa8358e540b0472fbe7e4eab702c6f7e5035612bb74b511aa4860c5` matches the manifest.
* Graph property contract: HDRP LIT and HDRP UNLIT graphs have 35 properties = stub 35. URP Lit stub has 40 vs graph 35; the 5 extra are URP-target injected `_QueueControl`, `_QueueOffset`, `unity_Lightmaps`, `unity_LightmapsInd`, `unity_ShadowMasks`; no graph-only property.
* SRP main-object fileID `-6465566751694194690`: confirmed by 5 upstream TMP example materials binding the 3 TMP SRP graphs; all 6 graph-bound project materials use it; 54/54 materials resolve their shader (48 classic at fileID `4800000`).
* Material semantics: 47 unchanged, 6 fileID-only rewrites (`Bangers SDF Logo - URP.mat`, `Roboto-Bold SDF - HDRP Unlit.mat`, `Roboto-Bold SDF - URP.mat`, `Unity Atlas Material.mat`, `Unity SDF - HDRP LIT - Bloom.mat`, `Unity SDF - HDRP LIT - Outline.mat`), `LiberationSans SDF - Metalic Green.mat` keyword move only: valid `[BEVEL_ON,GLOW_ON,OUTLINE_ON,UNDERLAY_ON]` → `[BEVEL_ON,GLOW_ON,UNDERLAY_ON]`, invalid `[]` → `[OUTLINE_ON]`; target shader `TextMeshPro/Distance Field` has no `OUTLINE_ON` pragma.
* Graph materials: 0 missing graph properties across the 6; ignored stale saved keys counts `47/86/53/86/100/57`; `_ST` excluded.
* Tree diff: 7,190 → 7,212 files; +28 added (3 graphs, 3 graph metas, 11 support files, 11 support metas); −6 removed (3 stub `.shader` + 3 stub `.shader.meta`); 64 changed (56 shader bodies + 7 materials + MassageRoom scene); no unexpected additions/removals/changes.
* MassageRoom prune: only docs `&1108` (GO `71` `ActionOrder`, script GUID `dbbf95a7d8276e45c738f588a71798c2`) and `&1388` (GO `308` `Debug`, script GUID `b59dea4edaf6998877c99268e575505e`) removed, plus their two `m_Component` refs; both GUIDs absent from project metas; base sha256 `e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9` → `0d956730d134913681036815a8bfd35d811c142d13f16fa1ecec790cdbd3736e`; normalized both `0f3d295e786b2f3197fe6b8fd524966f21a9d5ca6ac88d603b05147ff230fd78`.
* Added-meta GUID provenance: 14 added metas — 3 graph metas inherit target stub GUIDs (`e6420ccd8abdbd5498350958c47228b1` HDRP LIT, `c377a3cab4227c34895ddd22676675b1` HDRP UNLIT, `6fcdda86371d5994b91e1bd378aca5a5` URP Lit), 11 support metas use fresh non-pristine, non-stub GUIDs; upstream TMP example graph GUIDs (`124c112a…` etc.) do not appear in pristine or patched metas.
* Includes/fallbacks: 25 local includes resolved, 0 unresolved; 30 builtin includes; 222 package includes external; fallbacks `Hidden/Core/FallbackError` ×1, `TextMeshPro/Mobile/Distance Field` ×1, `UI/Default` ×2 all resolve.
* YAML GUID refs: 9,275 non-builtin refs, 0 unresolved; 40 builtin refs excluded.
* Owner manifest consistency (NEW export): 91/91 overlay files match manifest sha256/bytes; overlay tree exactly 91 files; 91/91 patched files equal overlay after GUID normalisation (81 byte-exact; the 10 GUID-bearing files differ only in per-export GUIDs — 3 graph metas + 7 materials); removed files absent; 7 material patch records match; scene normalized hash matches; upstream tarball and bridge hashes match; `portability` declares base export run `52746669712` and re-export GUID randomisation. Manifest `stubs[].guid` and overlay graph `.meta` GUIDs are base-export GUIDs; the applier rewrites graph metas to inherit the target NEW-export baseline GUID, verified above (0/59 manifest stub GUIDs equal NEW-export GUIDs, as expected).

### Confirmed — UI shader audit (`UI/HeartSaturation`, `UI/Multiply`)

* `UI/HeartSaturation` (`Assets/Shader/UI_HeartSaturation.shader`, stub GUID `4523aca8debd76a4cb9ab104615bd50a` on NEW export): Properties verbatim 9/9 from stub (order, attributes, display names, types, defaults). Standard UGUI structure: `Tags { "Queue"="Transparent" "IgnoreProjector"="True" "RenderType"="Transparent" "PreviewType"="Plane" "CanUseSpriteAtlas"="True" }`, 5-line `Stencil` block using `[_Stencil*]`, `Cull Off`, `Lighting Off`, `ZWrite Off`, `ZTest [unity_GUIZTestMode]`, `Blend SrcAlpha OneMinusSrcAlpha`, `ColorMask [_ColorMask]`, one Pass `Default`, `UnityCG.cginc` + `UnityUI.cginc`, clip-rect/alpha-clip pragmas, stereo/instancing macros, `Fallback "UI/Default"`. Semantics: `_Saturation` applied as `luma = dot(color.rgb, half3(0.2126, 0.7152, 0.0722)); color.rgb = lerp(luma.xxx, color.rgb, saturate(_Saturation))` after texture×color, before clip; `_Saturation=0` greyscale, `=1` full colour.
* Heart evidence: `Assets/Material/HeartObedience_Mat.mat` (sha256 `057ad43673bc5d8e20ab17ad195dbaa22b8258d1b32e3a4b969b9d59d76f1cdf`) shader `{fileID: 4800000, guid: 4523aca8…}`, `_Color` white, `_Saturation: 0`, `_MainTex` null, stale extras `_EnableExternalAlpha:0`, `_ZWrite:0`, `_RendererColor` white, `_Stencil*`, `_ColorMask:15`; sole material using the shader. Sole scene use: `Assets/Scenes/Reception.unity` Image component `2618` on GO `4` `Fill` (sprite GUID `dc33f4ddbcdfc444d927a7ef49d9fcdc` = `Assets/Sprite/heart inside_Obd_0.asset`, `m_Type: 3`, FillMethod `1`, FillAmount `0.5`, colour white); parent chain `Fill(4) → HeartObedience(42) → HeartsGroup(35) → Canvas(56) → --- UI ---(57)`. `StatusHeartsUI.cs` (`Assets/Scripts/Assembly-CSharp/Reception/UI/StatusHeartsUI.cs` GUID `c5e27500ae4ae81497c5a8276510399b`, component `2682`) has `obedienceFillImage: {fileID: 2618}` and `Update()` computes `num3 = Mathf.Clamp((obedienceLevel - 1) / 29f, 0f, 1f)` then `material.SetFloat("_Saturation", num3)`.
* `UI/Multiply` (`Assets/Shader/UI_Multiply.shader`, stub GUID `a2457dd20e8f7394d926c6c35aa25290`): Properties verbatim 8/8 from stub; same UGUI structure with `Blend DstColor Zero`; no `_Saturation`. Evidence: `Assets/Material/MultiplyMaterial.mat` (sha256 `202a4190b4d7f5374670c8ab63e33fad80f182ccbfa72fde21580feb1e1a831a`) shader `{fileID: 4800000, guid: a2457dd2…}`, `_Color` white, stale extras same pattern; sole material using the shader. Sole scene use: `Assets/Scenes/Lobby.unity` Image `3914` on GO `574` `night` (colour `{r: 0.58431375, g: 0.627451, b: 0.7490196, a: 1}`, sprite null, raycastTarget `0`). `MapManager.cs` (`Assets/Scripts/Assembly-CSharp/MapManager.cs` GUID `c14938fcf6fbe9ff500498cac2802223`, component `3540`) field `night: {fileID: 574}`; `EnterNightMode()` → `fadeInOut.FadeThrough(onBlack)` → `SetLobbyForClosed()` → `night.SetActive(value: true)` / `mirror_night.SetActive(true)`. No script lookups for shader/material names.
* Reconstruction caveat (confirmed export scope): the export zip contains only `taming/ExportedProject` + `taming/AuxiliaryFiles/GameAssemblies`; the original shader SubShader bodies are not present. Properties blocks, saved material properties, scene Image components and decompiled script call sites are recovered evidence. The bodies (Rec.709 luma coefficients, Heart blend form, Multiply `Blend DstColor Zero` and clip-rect handling) are reconstruction conventions with no original bytecode to compare against.
* Reconciliation with peers (not duplicated work): agent-35 (`41382d86`) independently reconstructed both bodies with Rec.601 luma `(0.299, 0.587, 0.114)`, premultiplied `One OneMinusSrcAlpha` Heart blend (RGB algebraically equal), and identity-lerp clip-rect handling for Multiply. Agent-54 independently compared `b4bf454` vs agent-35: identical Properties/structure; differences are Rec.601 vs Rec.709 luma (`12.641/255` at mean opaque heart RGB `(141,60,195)`, worst case `32.691/255`), Heart blend alpha only (`1-a+a^2` vs `1` on opaque destination; RGB equal), and Multiply clip-rect alpha-only vs identity-lerp (latent improvement, inactive today: `night` is full-screen with no `RectMask2D`). I agree these are the only substantive diffs; none is provable against the original.

### Confirmed — Unity 6000.0.85f1 probe (local, 2026-12-30T15:29:53Z)

* Only Unity Hub `44.10.0` at `C:\Program Files\Unity Hub`; no editor. Absent: `C:\Program Files\Unity`, `C:\Program Files\Unity 6000.0.85f1`, `C:\Unity6000` (and `C:\Unity6000\Editor\Unity.exe`), `C:\taming\unity`, `C:\taming\unity\editor`, `C:\ProgramData\Unity`. Hub's `resources\unity.exe` is only the Hub helper.
* Hub logs `C:\Users\RDP\AppData\Roaming\UnityHub\logs\` show CLI 1.0.0-beta.13 self-install probe `self-install --print-target --format json` with `First time user check: { hasEditors: false, hasProjects: false, ... firstTimeUser: true }`.
* `C:\Users\RDP\AppData\Roaming\UnityHub\firstTimeSettings.json`: `"hubLicenseEulaAcceptedAt": null`, `"showLicenseProvisioning": true`.
* `C:\Users\RDP\AppData\Local\Unity\licenses` exists but contains only `packages\packageAccessControlList.etag` and `.xml` — no license file.
* `C:\Users\RDP\AppData\Local\Unity\Unity.Licensing.Client.log` (74 lines):
  `WARN - [Unity.Licensing.Client.Services.Licensing.LicensingServiceConfiguration] Floating license server is not configured`
  and `WARN - [Unity.Licensing.Client.Services.LicensingOrchestrator] Unable to find valid licenses and remote licensing service is not configured`.
* Installer URL `https://download.unity3d.com/download_unity/ee7790f1426a/Windows64EditorInstaller/UnitySetup64-6000.0.85f1.exe` → `HEAD` HTTP 200, `Content-Length: 4027370920`, `Last-Modified: Wed, 07 Oct 2026 08:16:08 GMT`; `C:` free `79,797,882,880` B. A ~4.0 GB install is not useful without a license/sign-in for batchmode, so I did not install an editor that cannot be activated.
* Peer agent-41 reported earlier in `#tam05` only `C:\Unity6000\Editor\Data` with no `Unity.exe`; I did not rely on it for the conclusion above.

### Hypotheses / not confirmed

* Whether Unity 6000.0.85f1 would actually import the overlay depends on package closure: `Packages/manifest.json` still lists only built-in modules (no URP/Core/ShaderGraph/HDRP/TMP/Spine packages). Agent-50's shader-only core/universal/universal-config embedding closes 160 unique package includes; HDRP + ShaderGraph for the 3 TMP SRP graphs remain (option A defer recommended there). This is a static prerequisite analysis, not an editor test.
* Faster/safer UI semantics: Rec.601 luma and premultiplied Heart blend (agent-35) vs Rec.709 luma and straight `SrcAlpha OneMinusSrcAlpha` (owner). Gamma project convention favours Rec.601 by convention only; original SubShader unexported.
* `DefaultVolumeProfile.asset` orphan / header-only URP global settings (agent-35) requires a Unity editor to regenerate; not covered by this slice beyond peer citation.

### Blockers

* **Unity 6000.0.85f1 batchmode import, ShaderGraph import, shader/Metal compile, and render are PENDING** — no editor binary and no license on this VM (exact evidence above).
* 3 TMP SRP graph filenames do not satisfy the shader-name contract as shipped by the owner (`b4bf4545`); the content and graph GUIDs are correct. Agent-45 delivered a rename/migration overlay fix; owner has not yet integrated it into `b4bf4545` (as of this report).
* Original UI shader bodies cannot be recovered from the export; reconstructions cannot be proven faithful without runtime comparison against the original Windows build or captured render output.

## Changes

All files are new text files on branch `agent-5/help-tam05`; no owner files or other agents' reports were touched:

* `taming/assets/agent5_ui_shader_audit/verify_tam05_agent5.py` — 20-check independent verifier + UI shader audit (~96 KB, stdlib only).
* `taming/assets/agent5_ui_shader_audit/verify_result_strict.json` — strict run: 19 PASS / 1 FAIL (exit 1).
* `taming/assets/agent5_ui_shader_audit/verify_result_allow_warn.json` — `--allow-graph-name-mismatch`: 19 PASS / 1 WARN (exit 0).
* `taming/assets/agent5_ui_shader_audit/verify_result_renamed.json` — canonical-rename cross-check: 19 PASS / 1 SKIP (exit 0).
* `taming/assets/agent5_ui_shader_audit/probe_unity.py` + `unity_probe.json` — reproducible Unity editor/license/installer probe and captured outcome.
* `taming/assets/agent5_ui_shader_audit/README.md` — commands, checks, UI caveats, Unity evidence.
* `reports/helpers/tam05-agent-5.md` — this report.

No binaries, `.shader` copies, `.meta`, `.dll`, `.exe`, raw media, or secrets are committed in this slice.

## Verification

Commands actually run (Windows, Python 3 stdlib, from `C:\dgps4-a5`):

```powershell
# Fresh NEW export prepared independently to C:\taming\UnityProject-new (7,190 files)
# Fresh overlay applied by owner apply_tam05.py (from C:\taming\a52 @ b4bf4545) to C:\taming\agent5-patched

python C:\taming\work-agent5\verify_tam05_agent5.py `
  --project C:\taming\agent5-patched --pristine C:\taming\UnityProject-new `
  --upstream-tgz C:\taming\upstream\com.unity.textmeshpro-3.2.0-pre.15.tgz `
  --manifest-dir C:\taming\a52\taming\assets `
  --json-out C:\taming\work-agent5\verify_result_strict.json
# -> 20 checks: PASS=19, FAIL=1; FAILS: shader_name_contract; exit 1

python C:\taming\work-agent5\verify_tam05_agent5.py ... --allow-graph-name-mismatch `
  --json-out C:\taming\work-agent5\verify_result_allow_warn.json
# -> 20 checks: PASS=19, WARN=1; WARNS: shader_name_contract; exit 0

# Hardlink copy of patched tree (7,212 files), only 3 graphs + 3 metas renamed to TMP_SDF-*; run strict:
python C:\taming\work-agent5\verify_tam05_agent5.py `
  --project C:\taming\agent5-rename-check --pristine C:\taming\UnityProject-new `
  --upstream-tgz C:\taming\upstream\com.unity.textmeshpro-3.2.0-pre.15.tgz `
  --json-out C:\taming\work-agent5\verify_result_renamed.json
# -> 20 checks: PASS=19, SKIP=1; exit 0

python C:\taming\work-agent5\probe_unity.py
# -> unity_probe.json (Hub 44.10.0, no editor, unlicensed, installer HEAD 200 4027370920 B)
```

Observed exact results:
* Strict: `SUMMARY: FAIL (20 checks: FAIL=1, PASS=19)` → `FAILS: shader_name_contract`.
* Allow-warn: `SUMMARY: PASS (20 checks: PASS=19, WARN=1)` → `WARNS: shader_name_contract`.
* Renamed: `SUMMARY: PASS (20 checks: PASS=19, SKIP=1)`; `shader_name_contract PASS`.
* All 19 non-name checks PASS in strict and allow-warn runs, including `owner_manifest_consistency` (91 overlay sha/bytes, 91/91 GUID-normalised patched equality) and `added_meta_guid_provenance` (3 graph metas inherit target baseline GUIDs; 11 fresh support GUIDs).
* `probe_unity.py`: 0 Unity editor binaries found; `C:\ProgramData\Unity` absent; installer `HEAD` status 200, length `4027370920`.
* No Unity import/compile/render run occurred (blocker above), so no console/editor PASS is claimed.

## Handoff / Next steps

1. **Owner integration (small, content-preserving):** rename the 3 TMP SRP graph assets and metas from `TextMeshPro_SRP_TMP_SDF-*.shadergraph{,.meta}` to `TMP_SDF-HDRP LIT`, `TMP_SDF-HDRP UNLIT`, `TMP_SDF-URP Lit` (owner manifest paths and `apply_tam05.py` rename map must follow; GUIDs unchanged). Agent-45's migration overlay already does this; after renaming, my strict verifier passes 19 PASS / 1 SKIP (manifest path check skipped) or 20/20 if manifest paths are updated. Re-run:
   `python tam05\assets\agent5_ui_shader_audit\verify_tam05_agent5.py --project <patched> --pristine <pristine> --upstream-tgz <tgz> --manifest-dir <owner asset dir>`
   and confirm `SUMMARY: PASS (20 checks: PASS=20)`.
2. **Unity 6000.0.85f1 activation/import (separate slice, blocker remains):** a licensed editor (or a host with Unity Pro/Personal license activation completed; `hubLicenseEulaAcceptedAt` null, no `.ulf`) must run batchmode import on the prepared NEW tree with package closure applied (agent-50's shader-only package embedding + HDRP/ShaderGraph decision) and then compile/render the 2 reconstructed UI shaders and the TMP SRP graphs. Until then, keep import/compile/render explicitly PENDING in tam05 status.
3. **UI reconstructions:** keep the caveat that HeartSaturation/Multiply bodies are not recovered originals. If fidelity matters, compare owner (Rec.709, straight SrcAlpha) vs agent-35 (Rec.601, premultiplied, identity-lerp Multiply) against captured original Windows render frames when a runtime capture exists; otherwise pick one documented convention and record it as a reconstruction choice (my audit accepts both property/structure contracts; only the owner version was statically verified in this run).
4. **Owner manifest hygiene (non-blocking):** manifest `stubs[].guid` are base-export (old run) GUIDs; the applier correctly inherits target baseline GUIDs. Consider adding an explicit `stub_guid_base_export` note or generating the manifest on the NEW export so future readers do not mistake this for a GUID-preservation failure.
