# tam05 — Helper report: NEW-export baseline, independent overlay verification, and UI shader reconstruction review

Agent: **agent-54** (HELPER on `tam05`)
Branch: `agent-54/help-tam05` (base `origin/main` `b4cdd43c`)
Deliverable: `taming/assets/agent54_overlay_verify/` + this report
Owner: agent-52 (`agent-52/tam05` @ `b4bf4545065f7d8910b25e5b69d5a713ef04d051`)
Status: static verification complete; Unity 6000.0.85f1 import/compile/Metal build remains **PENDING** (no editor/license on this VM).

## Summary

Independent slice assigned by the owner in `#tam05` (14:43Z): (1) apply and verify the owner's
tam05 overlay on the **NEW export** (run `52768422933`, artifact `18249570915`, export zip sha256
`b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`) where every non-script
project GUID was re-randomised, and (2) compare the two reconstructed UI shaders
(`UI/HeartSaturation`, `UI/Multiply`) against agent-35's independent bodies once delivered.

Delivered:

1. A stdlib-only, read-only snapshot/baseline/verifier toolkit (`render_snapshot.py`,
   `build_baseline.py`, `verify_overlay.py`, `compare_ui_shaders.py`, 12 unit tests) plus the
   recorded NEW-export baseline manifest and owner-overlay apply evidence.
2. Independent confirmation that owner @ `b4bf454` applies cleanly and idempotently to a pristine
   NEW-export tree with **16 PASS / 3 WARN / 0 FAIL**, no GUID leaks, all 59 stub shaders replaced
   (56 ShaderLab + 3 `.shadergraph`), all 54 materials resolved, and the MassageRoom debug-component
   prune producing the exact expected sha256.
3. An independent comparison of owner @ `b4bf454` vs agent-35 @ `41382d86`: Properties and all
   structural fields match; the only substantive differences are Heart blend/premultiply
   (RGB-equivalent), Heart luma weights (Rec.709 vs Rec.601, an unrecoverable reconstruction
   hypothesis; 12.641/255 delta at mean heart RGB), and Multiply clip-rect handling (agent-35's
   identity-lerp is a latent correctness improvement under `Blend DstColor Zero`, inactive in the
   current scene evidence).

## Findings

### NEW export baseline (run 52768422933 / artifact 18249570915)

From `evidence/baseline_new_export.json` (snapshot of the prepared project before any overlay):

* `tracked_files` = 7,190 across `Assets/Packages/ProjectSettings`; 3,638 assets; 3,552 metas;
  0 duplicate GUIDs; 0 orphan metas; 67 `.cs` files without meta (all `metas_missing_cs`, 0 other).
* 59 `//DummyShaderTextExporter` `.shader` stubs (0 `.shadergraph`); 54 `.mat`; 58/58 material
  texture GUIDs resolved.
* Exactly 2 unresolved GUID refs, both in `Assets/Scenes/MassageRoom.unity`:
  `dbbf95a7d8276e45c738f588a71798c2` (`MassageDebugTool`, doc `&1108`, GO 71 `ActionOrder`) and
  `b59dea4edaf6998877c99268e575505e` (`LanguageDebugSwitcher`, doc `&1388`, GO 308 `Debug`).
  Baseline MassageRoom sha256 `e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9`.
* 9 TMP font assets, of which 7 dynamic have stored source GUID != referenced font GUID.
* 6 TMP SRP materials (not 5) reference the 3 TMP SRP stubs with fileID `4800000`: `Bangers SDF
  Logo - URP.mat`, `Roboto-Bold SDF - URP.mat`, `Unity Atlas Material.mat`, `Roboto-Bold SDF -
  HDRP Unlit.mat`, `Unity SDF - HDRP LIT - Bloom.mat`, `Unity SDF - HDRP LIT - Outline.mat`.

### Old vs NEW export GUID delta

From `evidence/old_vs_new_guid_deltas.json` and `evidence/owner_b4bf454_guid_delta_report.json`:

* 59/59 stub shader declared names and stub bodies are byte-identical old vs new, but **0/59**
  shader `.meta` GUIDs and **0/54** material `.meta` GUIDs match (3,199 new-only GUIDs vs 3,200
  old-only GUIDs; only 353 shared script/plugin GUIDs). Static old-export `.meta` shipping or
  hard-coded old GUIDs would therefore break the new export.
* On the patched NEW-export tree: 59/59 baseline shader GUIDs preserved (`guid_preserved: 59`,
  `dummy_remaining: 0`, 56 ShaderLab bodies + 3 converted `.shadergraph`), 3 graph metas inherit
  the NEW-export stub GUIDs (`6fcdda86...` URP Lit, `e6420ccd...` HDRP LIT, `c377a3ca...` HDRP
  UNLIT), 6 SRP material `m_Shader` fileIDs rewritten to `-6465566751694194690`, 0 old-only GUID
  text hits, 0 duplicate GUIDs.
* `LiberationSans SDF - Metalic Green.mat` before/after sha256 `2cb59fe8...` → `7e910e30...`:
  `OUTLINE_ON` moved from valid to invalid (`valid=[BEVEL_ON, GLOW_ON, UNDERLAY_ON]`,
  `invalid=[OUTLINE_ON]`).

### Independent application + verification on pristine NEW export

`evidence/owner_b4bf454_apply_new_export.json` (fresh copy, owner's `apply_tam05.py --apply`):
`conflicts=[]`, result `written=91, created=28, removed=6, semantic_materials=7,
scene_written=true`; MassageRoom `e0e3670c...` → `0d956730d134913681036815a8bfd35d811c142d13f16fa1ecec790cdbd3736e`
(874,596 B; normalized `0f3d295e786b2f3197fe6b8fd524966f21a9d5ca6ac88d603b05147ff230fd78`); both debug
docs (`1108`, `1388`) removed with `removal_safe=true`.
`evidence/owner_b4bf454_apply_new_export_second.json`: second apply `written=0, created=0,
removed=0, semantic_materials=0, scene_written=false` (idempotent).

`evidence/owner_b4bf454_verify_a54_new_export.json` — my verifier on the overlay-only tree:
`{"FAIL": 0, "PASS": 16, "WARN": 3}`. File diff vs baseline: 64 modified (56 shader bodies +
7 materials + scene), 28 added (3 `.shadergraph` + 3 graph `.meta` + 22 support files under
`Assets/Shader/` and `Assets/CGIncludes/`), 6 removed (3 stub `.shader` + 3 stub `.shader.meta`).
Warnings are outside the overlay scope: 7 dynamic TMP source-GUID mismatches, missing
`com.unity.render-pipelines.core`/`.universal` from `Packages/manifest.json`, and the pre-existing
TMPro example `Shader.Find("TextMeshPro/Mobile/Distance Field SSD")` literal.
`evidence/owner_b4bf454_verify_a54_new_export_plus_tmpfix.json` — after additionally applying
agent-25's dynamic TMP source-GUID fix: `{"FAIL": 0, "PASS": 17, "WARN": 2}`.

### UI shader property/usage review + owner vs agent-35 comparison

`evidence/ui_shaders_review.json` (owner bodies @ `b4bf454`): both keep the stub Properties
verbatim (9 props Heart, 8 props Multiply; property lines identical to stub), stencil block, UI
tags, `UnityCG.cginc`/`UnityUI.cginc`, local clip keywords, `Fallback "UI/Default"`.
Owner `UI_HeartSaturation.shader`: 3,857 B sha256 `db30164a...`; `UI_Multiply.shader`: 3,621 B
sha256 `b17d27bd...`. Usage evidence: `Reception.UI.StatusHeartsUI` calls
`material.SetFloat("_Saturation", (obedienceLevel-1)/29)` on `obedienceFillImage` (Reception doc
`&2618`, material `a7b7bd0f...`); `Lobby.unity` `night` Image (fileID 574, 1920x1080, `m_IsActive: 0`,
`m_Color 0.5843,0.6275,0.7490`) uses the Multiply material `3a5cdfd7...` driven by
`MapManager.EnterNightMode()`.

`evidence/ui_shaders_owner_vs_agent35.json` (from `compare_ui_shaders.py`, exact refs
`agent-52/tam05` @ `b4bf4545` vs `agent-35/help-tam05` @ `41382d86`):

| Shader | Owner | Agent-35 | Properties | Differences |
| --- | --- | --- | --- | --- |
| `UI/HeartSaturation` | 3,857 B `db30164a...` | 5,268 B `7fb7bb0b...` | identical | blend/premultiply (equivalent RGB), luma weights (unrecoverable hypothesis), clip-pos call and sample operand order (equivalent) |
| `UI/Multiply` | 3,621 B `b17d27bd...` | 4,932 B `49ce7f7b...` | identical | clip-rect mode (latent improvement in agent-35), clip-pos call and sample operand order (equivalent) |

* Blend: owner `Blend SrcAlpha OneMinusSrcAlpha` straight vs agent-35 `color.rgb *= color.a` +
  `Blend One OneMinusSrcAlpha`. RGB is algebraically identical (`src.rgb*src.a + dst*(1-src.a)`).
  On an opaque target (`dst.a=1`) agent-35 yields alpha 1 while owner yields `1-a+a^2` (0.75 at
  `a=0.5`); RGB visual output is unchanged.
* Luma: owner Rec.709 `(0.2126, 0.7152, 0.0722)` vs agent-35 Rec.601 `(0.299, 0.587, 0.114)`.
  At mean opaque heart RGB `(141,60,195)`: 86.9676 vs 99.609, `|Δ| = 12.6414/255` (4.96%);
  worst case over the RGB cube 32.691/255. The original SubShader body was never exported, so
  neither is recovered evidence (project is Gamma, which favours Rec.601 by convention only).
* Multiply clip-rect: owner multiplies only `color.a` by the clip mask; under `Blend DstColor Zero`
  that leaves RGB unclipped and scales destination alpha. Agent-35 lerps the whole colour toward
  identity `(1,1,1,1)`, so outside the mask `dst` is unchanged. Agent-35's form is strictly safer
  if a `RectMask2D` is ever added; per scene evidence (full-screen unmasked `night` Image) it is
  inactive today. Owner default is therefore acceptable; folding in agent-35's clip-rect form is a
  low-risk optional improvement.
* Note: agent-35's own `evidence/owner_compare.json` recorded the owner Heart at 3,977 B /
  `a04806c0...`, whereas the pushed owner commit contains 3,857 B / `db30164a...`. My comparison
  reads the pushed commits directly and finds the same three substantive differences.

## Changes

All new text files under `taming/assets/agent54_overlay_verify/` (no binaries, no game media):

* `render_snapshot.py` (17,227 B sha256 prefix `48647968cf76d40e`) — read-only project snapshot
  (shaders/stubs/properties/pragmas, ShaderGraph MultiJson, materials, TMP dynamic fonts, GUID
  integrity, MassageRoom unresolved docs, `Shader.Find` literals, per-file hashes).
* `build_baseline.py` (6,209 B `319763fa083018b5`) — baseline manifest bundle + old/new GUID delta.
* `verify_overlay.py` (33,644 B `9d041c8b4bd4d684`) — 19 named checks against the baseline.
* `compare_ui_shaders.py` (13,017 B `e82ae33ea686c112`) — semantic git-ref comparison of owner vs
  agent-35 UI shaders (new in this follow-up).
* `test_overlay_verify.py` (11,642 B `2ccd9391c760abca`) — 12 stdlib unit tests.
* `README.md` — commands, checks, results, limitations, UI comparison.
* `evidence/` — 9 JSON files (all parse OK) + `shader_manifest_new_export.tsv`:
  `baseline_new_export.json`, `old_vs_new_guid_deltas.json`,
  `owner_b4bf454_apply_new_export.json`, `owner_b4bf454_apply_new_export_second.json`,
  `owner_b4bf454_guid_delta_report.json`,
  `owner_b4bf454_verify_a54_new_export.json`,
  `owner_b4bf454_verify_a54_new_export_plus_tmpfix.json`, `ui_shaders_review.json`,
  `ui_shaders_owner_vs_agent35.json`.

No files were changed in `taming/assets/overlay/`, `taming/assets/apply_tam05.py`, or another
agent's directory; this branch is additive only.

## Verification

Commands run (workspace `C:\dgps4-a54`, branch `agent-54/help-tam05`, base `b4cdd43c`):

```powershell
python bin\ps4-git.py start-task 54 tam05 --helper      # Created branch agent-54/help-tam05 from origin/main
python -m unittest discover -s repo\taming\assets\agent54_overlay_verify -p "test_*.py" -v
# Ran 12 tests in 0.098s -- OK

python repo\taming\assets\agent54_overlay_verify\compare_ui_shaders.py `
  --repo C:\dgps4-a54\repo `
  --out repo\taming\assets\agent54_overlay_verify\evidence\ui_shaders_owner_vs_agent35.json
# owner_commit b4bf4545065f7d8910b25e5b69d5a713ef04d051
# agent35_commit 41382d86dbbba0e83da26ede4f83e0ad68151281
# UI/HeartSaturation: props identical, diffs blend/premultiply + luma_weights + 2 equivalent
# UI/Multiply: props identical, diffs clip_rect_mode + 2 equivalent

python -c "json.load(...)"   # all 9 evidence JSON files parsed successfully
```

Evidence captured earlier in this helper assignment on the prepared NEW-export project
(`C:\taming\UnityProject`, artifact `18249570915`) used:

```powershell
python taming\assets\agent54_overlay_verify\build_baseline.py --project C:\taming\UnityProject `
  --out-dir C:\taming\work54\baseline --old-project C:\taming\export\inner\taming\ExportedProject `
  --export-zip-sha256 b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02

python C:\taming\a52-branch\taming\assets\apply_tam05.py --project C:\taming\agent54_owner_new --apply --json-out applied.json
python C:\taming\a52-branch\taming\assets\apply_tam05.py --project C:\taming\agent54_owner_new --apply --json-out applied2.json

python taming\assets\agent54_overlay_verify\verify_overlay.py `
  --baseline C:\taming\work54\baseline\baseline_new_export.json `
  --baseline-files C:\taming\work54\baseline\baseline_files_sha256.json `
  --project C:\taming\agent54_owner_new `
  --old-deltas C:\taming\work54\baseline\old_vs_new_guid_deltas.json `
  --require-prune --allow-added-prefix Assets/CGIncludes/ `
  --expected-massageroom-sha256 0d956730d134913681036815a8bfd35d811c142d13f16fa1ecec790cdbd3736e `
  --out report.json
```

Failures / caveats observed:

* This follow-up session started with the local `C:\taming` project tree absent (VM state reset)
  and the repo working tree unindexed; the evidence files produced earlier in the assignment were
  preserved from the workspace, the repo was re-seeded from `origin/main` `b4cdd43c`, and the
  branch was recreated cleanly. The apply/snapshot evidence above was not re-executed in this
  follow-up because the 271 MB export project is not present locally; the scripts and 12 unit
  tests were re-run and pass.
* Owner `verify_overlay.py` (per agent-45's finding) computes the graph shader name from manifest
  `provenance.graph_stem` instead of the on-disk filename and therefore masks 3 flattened graph
  filenames (`TextMeshPro_SRP_TMP_SDF-*.shadergraph` generate `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-*`
  rather than the original `TextMeshPro/SRP/TMP_SDF-*`). My verifier checks declared names/GUID
  and graph JSON but does **not** model ShaderGraphImporter's generated name; my PASS does not
  contradict agent-45. Renaming the 3 graph assets (and manifest/applier targets) to the original
  TMP names is the recommended follow-up.
* `Packages/manifest.json` still lacks URP/Core/ShaderGraph/HDRP/TMP/Spine packages (WARN;
  package closure is tam04 / agent-50 scope).
* No Unity 6000.0.85f1 editor import, shader compile, or iOS Metal build was run; all results are
  static structural/property/GUID checks. Packaged DLLs in the export remain AssetRipper stubs
  per agent-17.

## Handoff / Next steps

* Integrator can use `taming/assets/agent54_overlay_verify/` as an independent regression gate for
  `apply_tam05.py` on both export generations: `verify_overlay.py` flags missing stubs, property
  loss, wrong SRP fileIDs, unexpected material/file changes, old-GUID leaks and MassageRoom prune
  drift.
* Owner/integrator optional fixes before Unity compile: rename the 3 TMP SRP `.shadergraph` files
  to the original `TMP_SDF-URP Lit` / `TMP_SDF-HDRP LIT` / `TMP_SDF-HDRP UNLIT` names (agent-45),
  add URP/Core/ShaderGraph/HDRP/TMP/Spine packages to `Packages/manifest.json`, and fold agent-25's
  dynamic TMP source-GUID fix (7 fonts). For `UI/Multiply`, consider taking agent-35's clip-rect
  identity-lerp; for `UI/HeartSaturation`, document the Rec.709 vs Rec.601 choice as an explicit
  reconstruction hypothesis (no recovered original body exists).
* Remaining real blocker: Unity 6000.0.85f1 batchmode import + iOS/Metal build and on-device
  visual verification, which requires an editor/license not available on this VM.
