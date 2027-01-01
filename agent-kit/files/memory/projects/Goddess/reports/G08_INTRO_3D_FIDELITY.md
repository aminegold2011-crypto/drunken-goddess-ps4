# G08 — Intro 3D fidelity: EV walk lighting, MG backlight/WallGlow, post-process, guide & subtitle

Agent: G08 (Windows RDP) · Workspace: `C:\agent-kit` · Date: 2026-12-26
Status: **source edits complete on Windows (static checks only). `xcrun swiftc -parse`, simulator build/run and
before/after screenshots are PENDING MAC** (no Xcode / Metal compiler on this host). No task/progress files touched.

---

## 1. Scope and evidence used

Assigned area only: `Sources/BarRenderer.swift`, `Sources/BarShaders.swift`, `Sources/BarView.swift`,
`Sources/Flow.swift` (walk/intro/bar + select glass), `Sources/WBView.swift` (guide glyph), `Sources/Widgets.swift`
(`StoryText`). No match rules, menus or data touched.

Evidence read for this report (all pre-existing in the kit):

| Evidence | Used for |
|---|---|
| `reference/bar-json/bar_orig_mats.json` (`bottlelight_Inst`, `MI_BottleLight_Event000`, `MI_Floor01`, `MI_SRS_Env_Pillarach`, `MI_Tiles01`) | unlit flags, tints, alpha, `bottlelight_Inst` is `unlit:true`, tint `[2.51652,0.61272,1.60603,0.46087]`; `MI_Floor01` tint `[0.29167,0.21558,0.26154]` rough .55 (no normal); corridor floor actor 86 `SM_Floor01`→`MI_Floor01`, corridor pillars 107/108/13/14→`MI_SRS_Env_Pillarach` tint `[0.60718,0.65579,0.95652]` |
| `reference/bar-json/bar_layout.json` (lights/pp/actors, dump in `g08/lights.out`, `g08/corr2.out`, `g08/pp.out`) | EV lights = `DirectionalLight_2` + `SpotLight_16..29` tagged `L.Light_Event000`; `SpotLight_23` 1800 Cd 80° fill at (-3.8,-439.2,233) aiming +y/down; `SpotLight_25` 22700.1 Cd 7.75°/4.49° straight down at (-2,-78,420); `SpotLight_22` 200 Cd straight down at (464.18,-118.88,363.7); 9 `bottlelight_Inst` panels/planes at (±140.07,-347.73,343.44)…(±150.44,-404.45,143.94); `eventPP[0]` post settings |
| `reference/reflux-player/.../DGMatch.cpp:323-330, 366-368` | `WallGlow(Dt)`: collects all static meshes whose material name starts with `bottlelight_Inst`; `Param = (68.330666,16.63703,43.608406) * K`; `K = 1` outside picking; while picking `WallT = Fmod(WallT+Dt, .5); K = Lerp(.3,1, WallT<.1 ? 1-WallT/.1 : (WallT-.1)/.4)`; `WallT = 0` when picking starts |
| `reference/reflux-player/.../DGScript.cpp:565-578` | `M_DG_Dof`: `Focal = max((FamSpot-P)·Q, 1)`; `Mm = 6.912/(tan(F/2)/Asp)`; `D10 = Focal*10`; `CocRadius = Mm*Mm/max(Fstop,.1)/(max(D10, Mm+1)-Mm)*.036169/Asp*1.5*DofK`; "blurs only what lies behind the one in focus"; `Fstop` default 1.4, `SetDepthOfField` (CS_EVENT_000_01 line 10) sets `Fstop .45, Duration 0`; `FogCol` bar (2.478,2.177,2.381) / Event (1.859,1.632,1.786) |
| `reference/reflux-player/.../DGSearch.cpp:434`, `DGUI.cpp:278-283` | `ShowInputGuide`: opens `WB_InteractInputButton`, shows `Overlay_31`, sets `TextBlock_55`, **`Gl->Action = 4; Gl->Refresh()`**, `FadeIn`, HideOnMove; `Glyph(4) = "WASD"` (touch builds return "" — no keys to name) |
| `Resources/wb/WB_InteractInputButton.json`, `WB_MainGame_DialogueText.json`, `WB_SharedDialogue.json`, `WB_MainGame_SelectGlassGuide.json` | guide `Overlay_31` anchor (0.5,1) Top −200 align (0.5,0.5), `DialogueBox` `daialgue_0316` 492×58.5, `KeyGlyph` `Action=3` asset default / promptfont 30 / pad-right 12, `TextBlock_55` Font_Main + RenderTransform (0,5), anims `FadeIn`/`FadeOut`; dialogue text `Font_Main` + `MI_FontGlow_Outline`, `OutlineSettings {OutlineSize 4, OutlineColor 0}`, `SkewAmount 0.15`, `LineHeightPercentage 0.8`, `Justification 1` (centre) |
| `Resources/data/Scripts.json` `CS_EVENT_000_00` / `_01` | walk is sharp (no DOF); CS_EVENT_000_01: `SetDepthOfField MainGameFam Fstop .45`, camera offsets (100,-55,25) → (0,0,0) → (20,0,-20), `SetVignette 1.25/.5` |

Scratch analysis scripts/outputs live outside the workspace in
`C:\Users\RDP.runnervm4wwbs\AppData\Local\Temp\opencode\g08\` (`g08_check.py`, `g08_lines.py`, `pp.out`,
`corr2.out`, `lights.out`, `wb_show.py`).

---

## 2. What was changed (file:line)

### 2.1 `Sources/BarShaders.swift` (scene + post MSL)

| Lines | Change |
|---|---|
| 147-168 | **Backlight panel pleat/fabric modulation** for unlit objects with `flags & 64`. World-space vertical pleats using the panel tangent `cross(up, Nh)`, primary + secondary sine (`s`, `s2`), per-panel phase `emissiveColor.x`, frequency `emissiveColor.y` (rad/m), warm highlight tint `(1.05,0.94,0.90)`. Factor normalised (`* 1.2345679`, line 163) so the mean pleat factor is 1.0 and the existing `DG_WALLB`/`DG_BPALE` calibration is unchanged. |
| 225-230 | Legacy (non-inverse-square) falloff coefficient now read from `F.misc.w` (was the literal `0.15`): `atten = win / max(dist2 * max(F.misc.w, 0.0001) + 1.0, 1.0)`. Default `0.15` → identical output; `DG_EVK` can retune the EV fill slope without editing the shader. |
| 427-450 | `struct DofU { float4 p; }` + rewritten `combine_frag`: samples `sharpTex` (full-res linear scene), `blurTex` (half-res blurred scene) and `depthTex` (`sceneDepth`), reconstructs view-space distance from Metal depth `[0,1]` (`near*far / (far - d*(far-near))`), computes `coc = saturate((viewZ - focus)/max(viewZ,.05) * gain)` → **only what lies behind the focus plane is blurred**; foreground/focus plane stays crisp. `gain == 0` disables the mix (DOF off / special effects off). |
| 509-512 | **`ColorContrastMidtones`** (`P.p2.x`, previously parsed but unused) implemented as a mid-grey (0.18) pivot contrast masked to midtones (`smoothstep(0.02,0.18,l) * (1-smoothstep(0.55,0.95,l))`, gain `1.25*(mid-1)`), applied after saturation and before shadows gamma/gain. |
| 16, 37 | Comments updated (`misc.w` = legacy falloff coefficient; `emissiveColor` carries pleat phase/frequency when `flags & 64`). |

### 2.2 `Sources/BarRenderer.swift`

| Lines | Change |
|---|---|
| 72-75 | New `struct BarDofU { var p: SIMD4<Float> }` matching MSL `DofU` (16 bytes). |
| 145-148 | `BarDrawState` += `wallGlowK` (default 1) and `focusDistance` (metres, default 2.0). |
| 250-265 | Tuning fields: `evSpot23Scale = 0.6` (was 1.0), `evSpot25Scale = 0.12` (new), `evFalloffK = 0.15`, `evAmbientScale = 1.0`, `bloomMul = 1.0`, `bloomThreshold = 1.0`, `backlightPleatFreq = 70`, `bottleGlowCouple = 0.3`, `dofFstop = 0.45`. Every one has a documented rationale comment. |
| 351-358 | Env parsing: `DG_S25`, `DG_EVK`, `DG_EVAMB`, `DG_FSTOP`, `DG_BLOOM`, `DG_BLOOMT`, `DG_PLEAT`, `DG_BCOUPLE` (all pre-existing `DG_*` hooks preserved; `DG_S23`, `DG_S22`, `DG_DOF`, `DG_WALLB`, `DG_BPALE`, `DG_BOTTLEI`, `DG_LEGACY`… unchanged). |
| 659-665 | `applyOrigMaterial` leaf `bottlelight_Inst*`: adds `m.flags |= 64` (pleat modulation). Tint/alpha unchanged `(68.330666,16.63703,43.608406)*wallBoost, α .46087`. |
| 793-802 | `resolveMaterial` fallback (when `bar_orig_mats.json` lacks the entry): `bottlelight_Inst*` is unlit, two-sided, alpha .46087, same Param tint, `flags |= 4|16|64`. |
| 932-936 | `collectLights` Event mode: `SpotLight_25` intensity × `evSpot25Scale` (0.12). `SpotLight_22`/`23` existing scales kept (`23` now 0.6). `legacyEvLights` rule untouched (`SpotLight_25` stays inverse-square, all other EV spots legacy unless `inverseSquared == false`). |
| 1131 | `frame.misc.w = evFalloffK` (0.15 default). |
| 1132-1140 | Event-mode ambient fill: `frame.ambient += (2.4, 2.5, 3.2) * evAmbientScale` pre-exposure (≈ +0.16 display-linear after EV exposure 0.0664) to stand in for the missing GI bounce on camera-facing pillar faces. MG ambient untouched. |
| 1243-1266 | `drawList`: for `bottlelight_Inst*` objects sets `emissiveColor = (phase, backlightPleatFreq, 0, 0)` where phase = `wp.x*3.1 + wp.y*2.3 + wp.z*1.7` of the panel's world centroid (fixed per panel, mirrored panels differ) and multiplies tint by `state.wallGlowK`. After the existing `DG_BPALE` pale mix, so that still works. For MG shelf bottle cards (`MIS_T_*`/`MI_T_*`, unlit, non-event) tint is additionally multiplied by `1 - (1 - wallGlowK) * bottleGlowCouple` (0.3) so the shelf responds weakly to the WallGlow pulse. |
| 1299-1352 | **Depth-aware DOF**: replaces the fixed gaussian block. Computes `Mm`, `D10`, `CocRadius`, `cocGain` from `state.focusDistance`, `state.fovX`, aspect, `dofFstop` (0.45) and `dofAmount` (DofK) exactly per `DGScript.cpp:565-578`. Blur spreads `[1.2*a, 1.8*a]` with `a = clamp(cocRad*h*0.5/7.31, 0.2, 3.0)` (a≈1.0 reproduces the old 1.2/1.8 spreads at the default bar framing). Still downsample + two separable H/V gaussians into `dofA`. `dofOn` additionally requires `fxOn` (Settings.specialEffect), `dofAmount > 0.001`, `cocRad > 0`; walk keeps `setDof(0)`. |
| 1359-1378 | Combine pass now binds `sceneLinear` (sharp), `dofA` (blur; `sceneLinear` when DOF off), `sceneDepth` and `BarDofU(focus m, gain or 0, near 0.03, far 60)`. `combined` therefore has depth-dependent blur; Fam is still composited crisp after the post pass. |
| 1380-1391 | Bloom: `post.p0.x *= bloomMul`, `post.p0.y = bloomThreshold` (both default 1.0 → identical to before; knobs for Mac tuning). |

### 2.3 `Sources/BarView.swift`

| Lines | Change |
|---|---|
| 205-210 | WallGlow state: `wallGlowLoop`, `wallT`, `wallGlowK`. |
| 481-487 | `setWallGlowLoop(_ on:)`: entering select resets `wallT = 0` (DGMatch.cpp:366 `WallT = 0`); leaving restores `wallGlowK = 1`. |
| 551-570 | In `draw(in:)`: while `wallGlowLoop && state.specialEffects`, `wallT = (wallT + dt) mod 0.5`, `a = wallT < .1 ? 1 - wallT/.1 : (wallT-.1)/.4`, `wallGlowK = 0.3 + 0.7*clamp(a)`, then `state.wallGlowK = wallGlowK`; steady 1 otherwise (including special effects OFF). |
| 597-599 | `state.focusDistance = max(dot(famPosM - eye, fw), 0.01)` — Fam billboard centre projected on the camera forward axis in metres (M_DG_Dof `FocalDistance`). |

### 2.4 `Sources/Flow.swift`

| Lines | Change |
|---|---|
| 778-783 | Walk guide: after setting `TextBlock_55` to `SYS_05BTN_MOV_000`, `g.setProp("KeyGlyph", "Action", 4)` — matches `DGSearch.cpp:434` (`Gl->Action = 4` → `Glyph(4)="WASD"`), the asset's shipped `Action=3` is overridden. |
| 1038-1041 | `enterSelectStage`: `bar.setWallGlowLoop(true)` (PickGlass starts, `bWallLoop = true`, `WallT = 0`). |
| 1074-1077 | `pickGlass`: `bar.setWallGlowLoop(false)` (PickGlass resolves, `bWallLoop = false` → steady K=1). |

### 2.5 `Sources/WBView.swift`

| Lines | Change |
|---|---|
| 295-298 | `measure` for `BCS_ButtonGuideGlyph`: Action `3, 4, 5` produce a size (`4` was unhandled → zero size). |
| 839-866 | Glyph mapping doc + `case 3, 4: ["W","A","S","D"]` in both `guideGlyphSize` and `drawGuideGlyph` (Action 4 = `DGUI::Glyph(4)` "WASD"). Touch builds in the original return `""` (see disclosures). |

### 2.6 `Sources/Widgets.swift` (`StoryText` = WB_MainGame_DialogueText)

| Lines | Change |
|---|---|
| 124-129 | New `lineHeightFactor: CGFloat = 0.8` (`LineHeightPercentage 0.8`) and `outlineWidth: CGFloat = 4` (`OutlineSize 4`, `OutlineColor 0`). |
| 220 | `lh = font.lineHeight * lineHeightFactor + lineSpacing`. |
| 233-238 | Foreground draw now includes `.strokeColor = black α .92` and `.strokeWidth = -100*outlineWidth/fontSize` (negative = fill + stroke, i.e. a centred black outline) on top of the existing drop shadow and `.obliqueness 0.15`. Applies to walk / corridor / bar dialogue alike (same widget in the original). |

---

## 3. Deviation table (current port vs original evidence)

| Area | Original evidence | Before G08 | After G08 | Status |
|---|---|---|---|---|
| EV corridor: right pillar arch (actors 107/108, `MI_SRS_Env_Pillarach`) | Lit in UE by Lumen/dynamic GI bounce + specular; camera-facing faces get almost nothing from the authored spots (`Spot22` NdotL ≈ 0.09/0.15; `Spot23` points +y, away) | Near-black camera-facing faces (`ambient ≈ 0.02` pre-exposure ≈ invisible; no GI) | Small neutral-cool EV ambient fill `(2.4,2.5,3.2)` pre-exposure (≈ +0.16 display linear, ≈ sRGB 0.28 on a 0.3-albedo surface) | **Improved (approximation)**; exact GI contribution unknown; tune `DG_EVAMB` |
| EV corridor: floor (`SM_Floor01`, `MI_Floor01` tint [0.29,0.22,0.26], rough .55) | Lit mainly by `SpotLight_23` (1800 Cd, 80°) + `SpotLight_22` (200 Cd); not clipped in reference footage (per user report) | Legacy falloff (`win/(0.15d²+1)`) made the 1800 Cd fill 3.5-5.6× stronger than inverse-square; floor read near white/flat | `evSpot23Scale 0.6` (≈ −40 % fill on the floor); default `evFalloffK 0.15` unchanged | **Improved (calibrated from light dump)**; visual sign-off PENDING MAC |
| EV corridor: stool checker pool (`SpotLight_25`, 22700.1 Cd, 7.75°/4.49°, at z=4.2 m) | Narrow bright pool of light on stool/floor under the lamp (`MI_BottleLight_Event000` glow + `MI_LightShaftCone_Event000` shaft) | Inverse-square × 22700 → ~6.6 pre-ACES → pure white disc, all detail lost | `evSpot25Scale 0.12` → ~0.6-0.8 pre-ACES → bright but unclipped pool, shaft/glow intact | **Improved**; exact original luminance unknown; `DG_S25=1` restores old |
| EV corridor: over-bright source materials | `MI_Tiles01` is **not** used by corridor actors (only in `SM_Wall03` slots, unused in corridor); floor is `MI_Floor01` | Tiles over-brightness blamed on tiles; it is `MI_Floor01` under legacy falloff | Documented as inference; fixed via `evSpot23Scale` above (no material changed) | **Documented inference**; not cell-verified on device |
| EV lights falloff model | UE non-inverse-square spots use `LightFalloffExponent` (not exported) | Hard-coded legacy `0.15*d²+1` for EV+MG | Same formula, coefficient moved to `F.misc.w` (`evFalloffK`), `DG_EVK`; `DG_LEGACY` behaviour identical | **Unchanged baseline + knob** |
| EV exposure/lights scale | EV100 5 (bias 0.5) → 0.0369; CS scene exposure 1.8× | `eventExposureScale 1.8`, `eventLightScale 0.35` | Unchanged | Unchanged (kept the matched baseline) |
| MG backlight panels (`bottlelight_Inst`, 9 panels: 6 small `SM_lightplane_A` + 3 large `Plane`) | Unlit emissive planes driven by dynamic MID `Param = (68.330666,16.63703,43.608406)*K`; base texture not in pack (see PENDING ASSET) | One flat pink fill across all panels; static K=1 | Vertical pleat/fabric modulation with per-panel phase/frequency (procedural, mean-preserving) + exact WallGlow `K` curve during select only | **Improved (procedural approximation)**; base texture PENDING ASSET |
| WallGlow pulse while choosing a glass | `bWallLoop` true only inside `PickGlass`; `WallT=0` at start; `K`: 1→.3 over .1 s, .3→1 over .4 s, repeats every .5 s; steady K=1 otherwise | No pulse at all (static) | Exact curve in `BarStageView.draw`, wired `enterSelectStage`→true, `pickGlass`→false; gated by `specialEffect` (FX OFF ⇒ steady) | **Implemented from source evidence**; PENDING MAC |
| Shelf bottle cards (`MIS_T_*`/`MI_T_*`, unlit) | Lit/emissive response from real lights + GI; not exported | Static `bottleBoost` tint | Weak 0.3 coupling to WallGlow K while choosing (MG only), `DG_BCOUPLE=0` restores static | **Approximation**, disclosed |
| Tonemap | UE filmic: `FilmSlope 1.0, FilmToe 0.65, FilmWhiteClip 0.01` (`FilmShoulder`/LocalExposure keys not exported) | ACES Narkowicz fit; midtone contrast parsed but unused | ACES fit kept; **midtone contrast `1.1` now applied**; slope/toe/shoulder/white-clip controls **not** implemented (exact UE formula unverified on this host) | **Partial — deviation disclosed** |
| Bloom | `BloomIntensity 0.2` (Event), 0.2 (MG); threshold not exported (UE default) | Half-res bright pass threshold 1.0, 5-tap blur ×2, `+b*0.2` | Same; threshold & multiplier exposed (`DG_BLOOMT`, `DG_BLOOM`) | Unchanged look + knob; UE multi-mip bloom not replicated (disclosed) |
| DOF | `M_DG_Dof` DofMode 2: only behind focus plane; `Fstop .45` in bar, walk sharp; `CocRadius` formula `DGScript.cpp:578` | Uniform gaussian over whole 3D image whenever `dofAmount>0` (foreground blurred too); fixed spreads | Depth-aware: sharp foreground/focus, blur weight ramps behind the Fam focus plane via `sceneDepth`; spreads derived from `CocRadius`; `FocalDistance` from Fam billboard; `DG_DOF`, `DG_FSTOP` knobs | **Implemented (real gaussian, not M_DG_Dof's sampled bokeh)** |
| Walk guide (`WB_InteractInputButton`) | `ShowInputGuide`: glyph **Action 4** ("WASD"), asset default 3; FadeIn .3 / FadeOut .25; HideOnMove; touch builds show empty glyph | Used asset Action 3 (renders WASD in this port only because port mapped 3→WASD); Action 4 would have zero size | `Action = 4` set at runtime; port maps 4→WASD; layout/anim/text unchanged (already WB-driven) | **Fixed**; touch-empty-glyph behaviour not adopted (disclosed) |
| Subtitle / dialogue text (`WB_MainGame_DialogueText`) | `Font_Main`, `SkewAmount .15`, `OutlineSize 4 / OutlineColor 0` (+ `MI_FontGlow_Outline`), `LineHeightPercentage 0.8`, centred | Drop shadow + skew, no outline, line height ×0.95 | Black 4 px outline + line height ×0.8 + existing shadow/skew | **Improved**; glow-outline material and Wait icon not replicated; text frame/position not re-verified (no reference frames/images on Windows) |

---

## 4. Verification done on this host (Windows — static only)

No Swift/Metal toolchain exists here (`Get-Command swift,swiftc` → none, no Xcode).

1. `python ...\g08\g08_check.py` (bracket/paren/brace + string/comment-aware scan of all 6 edited Swift files,
   and of all 3 MSL string blocks in `BarShaders.swift`; no Swift-only tokens inside MSL): **PASS**
   - `BarShaders.swift` … `Widgets.swift`: brackets balanced; 3 MSL blocks balanced.
2. Uniform struct layout comparison Swift ↔ MSL (`BarFrameU/FrameU`, `BarLightU/LightU`, `BarObjectU/ObjectU`,
   `BarPostU/PostU`, `BarDofU/DofU`): **all MATCH** (offsets 0,64,128,144,160,176,192,208,272,336,400,464 for FrameU;
   0,16,32,48 for LightU; 0,64,128,144,160,176,192 for ObjectU; 0,16,32,48 for PostU; 0 for DofU).
3. Symbol audit: every new symbol / env var referenced at least twice and declared (`evSpot25Scale`, `evFalloffK`,
   `evAmbientScale`, `bloomMul`, `bloomThreshold`, `backlightPleatFreq`, `bottleGlowCouple`, `dofFstop`,
   `wallGlowK`, `focusDistance`, `BarDofU`, `setWallGlowLoop`, `state.focusDistance`, …); stale code removed
   (`dist2 * 0.15`, old `hs` spreads, `misc.w = 0`, `postC`) — **PASS**.
4. Manual review of all edited regions: pCombine still built with `postPipeline("combine_frag", .rgba16Float)`;
   combine pass binds textures 0/1/2 + buffer 0; DOF passes still bind `dir` buffer 0; `near`/`far` in scope;
   `sceneDepth` created with `[.renderTarget, .shaderRead]`.

**Not verified here:** compilation (`xcrun swiftc -parse`, `sh build.sh simulator`), Metal shader compilation
(runtime `makeLibrary(source:)`), runtime images, performance.

---

## 5. PENDING MAC — verification plan

### 5.1 Compile / parse (Mac host, full kit)

```sh
cd <mac-workspace>
xcrun swiftc -parse Sources/*.swift          # must be clean
sh build.sh simulator                         # compile only, then run
```

### 5.2 Screenshot matrix (simulator build; `DG_SCREEN` selects the stage; env vars on the scheme)

Baseline A/B pairs — capture **old** build first, then **new** build with the same envs:

| # | Shot | Env | What to check |
|---|---|---|---|
| 1 | Walk start | `DG_SCREEN=walk DG_WALKPOS=539.6,17.7,-160` | right pillar arch 107/108 no longer black; floor `MI_Floor01` pink-grey not white; `This way.` outlined text; guide shows WASD + label above bottom edge at −200 px |
| 2 | Walk mid-corridor | `DG_SCREEN=walk DG_WALKPOS=440,20` | floor brightness + pillar fill; no banding |
| 3 | Walk deep corridor | `DG_SCREEN=walk DG_WALKPOS=300,180` | stool light pool: bright but **not** a pure-white clipped disc; shaft cone visible |
| 4 | Walk, old EV baseline | `DG_SCREEN=walk DG_WALKPOS=440,20 DG_S23=1 DG_S25=1 DG_EVAMB=0` | must match old build (A/B confirmation that knobs reproduce old look) |
| 5 | Walk, falloff experiment | `DG_SCREEN=walk DG_WALKPOS=440,20 DG_EVK=0.05` | optional: flatter falloff, evaluate floor vs pillar |
| 6 | Bar scene (MainGame) | `DG_SCREEN=bar DG_BAROFF=1` (existing hooks) | backlight panels show pleat variation per panel, no harsh stripe aliasing/moire; bottle cards unchanged vs baseline (`DG_BCOUPLE=0`) |
| 7 | Bar: DOF focus | same as 6 with `DG_FAMHOME=0,-200,170` | Fam crisp; shelf/back wall behind Fam softly blurred; foreground in front of Fam **sharp** (old build blurred it too) |
| 8 | Bar: DOF off | same as 6 + `DG_DOF=0`, and separately with **SpecialEffect OFF** in Settings | crisp scene, no blur, no bloom/vignette/grain |
| 9 | Select-glass WallGlow phase | `DG_SCREEN=bar` step 2 (`step=2`) capture 3 frames ≈0.05 s apart, or `DG_BARMODE` | panels dim to ~30 % then recover over 0.5 s loop; cards dip ~21 % (`DG_BCOUPLE=0.3`); capture after pick → steady |
| 10 | Bloom/pos knobs | `DG_SCREEN=bar DG_BLOOMT=0.85 DG_BLOOM=0.25` | optional tuning only |
| 11 | Legacy EV | `DG_LEGACY=1 DG_S23=1 DG_S25=1 DG_EVAMB=0` | identical to pre-G08 |

Debug fallbacks if a shot looks wrong: `DG_BARMODE=8` (flat red), `DG_BPALE=0`, `DG_WALLB=0.3`,
`DG_SAT=1`, `DG_FSTOP=0.3`, `DG_PLEAT=45` (coarser pleats for small panels), `DG_NOGUIDE`.

### 5.3 Things to check in the Mac run logs

`dg.log` should still print `BarRenderer: actors=… evLights=… exposureBase=…`; verify no
`BarRenderer` init failure, no Metal pipeline compile error for `combine_frag`, and that `BarStage` log still
shows `fx=` flipping with the setting.

---

## 6. PENDING ASSET / known gaps / disclosures

**PENDING ASSET**
- `bottlelight_Inst` base texture / material graph (panel fabric/pleat artwork) — not in the pack; G08 pleat
  modulation is a procedural approximation (`emissiveColor.x/y` controllable via `DG_PLEAT`, phase fixed per panel).
- `M_DG_Dof` material (sample kernel / bokeh shape) — approximated by depth-weighted separable gaussian.
- `MI_FontGlow_Outline` font material (glow outline) — approximated by a 4 px black outline; `fam_serif_Wait_icon`
  38×18 "wait next" icon in `WB_MainGame_DialogueText` is not drawn.
- `bar_material_params.json` for `MI_PP_SRSOutline_Search` / `PP_GradientBG_Blue` / `MI_DG_Look_L3` (LevelLook
  blendables) and `LocalExposure*`/`FilmShoulder`/`BloomMethod` keys were not exported from the PP volumes.
- `daialgue_0316.png`, `promptfont.ttf`, `Font_Main` fonts and bar textures are not present in the minimal
  Windows workspace (`Resources/img`, `data`, `fonts`, `bar`, `frames` absent) — no visual check possible here.
- Dice, `M_DG_Tube`, `M_surgical_tools_02`, `MI_BoardLiquid_Fam/Player` (unchanged from prior gaps).

**Disclosures / deviations that remain**
1. No GI/Lumen: EV pillar fill is a constant ambient approximation, not bounce light; MG reflection is still the
   hemispheric ambient term in `bar_fragment`.
2. No area lights, no soft shadows; shadow atlas still 4 tiles.
3. Tonemap: ACES Narkowicz kept; UE filmic `FilmSlope/FilmToe/FilmShoulder/FilmWhiteClip` controls and Local
   Exposure are **not** implemented (only midtone contrast added). Bloom is a 2-iteration half-res gaussian, not
   UE's multi-mip pyramid.
4. DOF is a separable gaussian with depth-dependent mix (behind-focus only), not a disk/bokeh kernel; blur radius
   is derived from the original `CocRadius` formula but the constant mapping to half-res texels is calibrated
   against the previous port spreads (a≈1.0 at the default framing), so absolute blur size is an approximation.
5. EV defaults changed only for `SpotLight_23` (×0.6) and `SpotLight_25` (×0.12) + ambient fill; these are
   calibrated from the light dump and pre-ACES estimates on Windows, **not yet visually signed off**. All are
   reversible from env (`DG_S23=1 DG_S25=1 DG_EVAMB=0`) and listed with evidence in §2–§3.
6. Bottle-card coupling to WallGlow (`DG_BCOUPLE=0.3`) and panel pleat modulation are approximations; the original
   `wallGlow` only writes `Param` on `bottlelight_Inst*` materials.
7. Touch devices: original `UDGUI::Glyph` returns an empty string when touch input is active; this port keeps
   showing the WASD glyph on iOS. Left as-is (the port already showed WASD; changing it would remove the only
   key hint without a replacement wording in evidence).
8. Subtitle/dialogue frame positions were not changed: the reference frames (`r_056`/`r_062`) and UI images are not
   on this host, and the exported `WB_SharedDialogue` anchors (`Maximum [1,0]` with `Right/Bottom` offsets) could
   not be validated without rendering. Only evidence-backed typography (outline 4 px black, line height 0.8) and
   the guide glyph Action were changed.
9. `wallGlowK` loop is gated by `Settings.specialEffect` (FX OFF ⇒ steady panels); the original setting gating was
   not verified from source, chosen so "Special Effects OFF" yields a calm scene.

---

## 7. Suggested next steps on the Mac host

1. Run §5.1 and fix any compiler diagnostics (none expected from the static audit; risk areas: MSL `combine_frag`
   parameter renames and `BarDofU` buffer).
2. Capture shots 1-3 and 6-9, compare pixel means on the floor region / stool pool / pillar faces and set final
   values for `DG_S23`, `DG_S25`, `DG_EVAMB`, `DG_PLEAT`, `DG_BCOUPLE` (then fold chosen values into the defaults
   in `BarRenderer.swift:250-265`).
3. If the 4 px outline looks too heavy on the 1:1 1920×1080 canvas, adjust `StoryText.outlineWidth`.
4. Decide whether to pursue a true UE filmic curve once `FilmShoulder`/PP blendables can be exported.
