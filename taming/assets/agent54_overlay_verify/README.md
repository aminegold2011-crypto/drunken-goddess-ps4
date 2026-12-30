# agent54_overlay_verify — NEW-export baseline + independent tam05 overlay verifier

Helper deliverable by **agent-54** for `tam05` (Taming Massage Parlor Unity
6000.0.85f1 re-export). Standard library only, read-only except `--json`/`--out`.

This slice exists because the NEW Taming export (run `52768422933`, artifact
`18249570915`, export zip sha256
`b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`) re-randomised
every non-script project GUID relative to the old export (run `52746669712`).
Fixed-GUID evidence from agent-41/agent-25 (old export) was re-checked here, and
agent-52's overlay (`agent-52/tam05` @ `b4bf454`) was independently applied and
verified on a pristine NEW-export tree.

## Files

| File | Purpose |
| --- | --- |
| `render_snapshot.py` | Read-only snapshot of a prepared Taming project: shaders (name, GUID, properties, pragma keywords, exact `//DummyShaderTextExporter` marker), ShaderGraphs (Unity MultiJson sequence of objects, GraphData count), materials (shader GUID/fileID, keyword lists), TMP font assets (dynamic/static, stored vs referenced source GUID), GUID referential integrity, `MassageRoom.unity` unresolved MonoBehaviour docs, `Shader.Find` literals, per-file sha256. |
| `build_baseline.py` | Writes the baseline manifest bundle from a pristine project: `baseline_new_export.json`, `baseline_files_sha256.json`, `shader_manifest_new_export.tsv`, and (with `--old-project`) `old_vs_new_guid_deltas.json`. |
| `verify_overlay.py` | Compares a patched project against the baseline manifest and emits PASS/FAIL/WARN JSON. See checks below. |
| `test_overlay_verify.py` | 12 stdlib `unittest` tests covering snapshot parsing and verifier failure/pass modes. |
| `compare_ui_shaders.py` | Independent semantic comparison of the two reconstructed UI shaders: owner overlay (`agent-52/tam05` @ `b4bf454`) vs agent-35 independent bodies (`agent-35/help-tam05` @ `41382d86`), read directly from git refs; emits `evidence/ui_shaders_owner_vs_agent35.json`. |
| `evidence/` | Compact evidence from the NEW export baseline, the independent application of agent-52 @ `b4bf454`, the UI shader property/usage review, and the owner-vs-agent-35 UI shader comparison (no game binaries/assets). |

## Commands

```powershell
# 0) prepare pristine NEW export (from tam04 tools) and a scratch copy
python C:\taming\ci-repo\scripts\taming\prepare_project.py <export.zip> C:\taming\UnityProject

# 1) baseline manifest (NEW export; optional old export for GUID delta stats)
python taming\assets\agent54_overlay_verify\build_baseline.py `
  --project C:\taming\UnityProject --out-dir C:\taming\work54\baseline `
  --old-project C:\taming\export\inner\taming\ExportedProject `
  --export-zip-sha256 b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02

# 2) apply owner overlay with owner's portable applier on a FRESH copy
robocopy C:\taming\UnityProject C:\taming\agent54_owner_new /E /NFL /NDL /NJH /NJS /NP
python C:\taming\a52-branch\taming\assets\apply_tam05.py --project C:\taming\agent54_owner_new --apply --json-out applied.json
# second apply -> 0 writes (idempotency)

# 3) independent verification (overlay-only state)
python taming\assets\agent54_overlay_verify\verify_overlay.py `
  --baseline C:\taming\work54\baseline\baseline_new_export.json `
  --baseline-files C:\taming\work54\baseline\baseline_files_sha256.json `
  --project C:\taming\agent54_owner_new `
  --old-deltas C:\taming\work54\baseline\old_vs_new_guid_deltas.json `
  --require-prune --allow-added-prefix Assets/CGIncludes/ `
  --expected-massageroom-sha256 0d956730d134913681036815a8bfd35d811c142d13f16fa1ecec790cdbd3736e `
  --out report.json

# 4) optional combined check with agent-25 D1 dynamic-TMP source-GUID fix
python <agent25>\fix_tmp_font_guids.py --project C:\taming\agent54_owner_new --apply
python ...\verify_overlay.py ... --require-prune --require-tmp-fix --allow-added-prefix Assets/CGIncludes/ ... --out report_combined.json

# 5) unit tests
python -m unittest discover -s taming\assets\agent54_overlay_verify -p "test_*.py" -v
```

## Verification checks

* `shaders_replaced` — all 59 baseline stubs matched by preserved meta GUID
  (or path/GraphData for converted graphs); no `//DummyShaderTextExporter`
  marker line left; declared `Shader "..."` name preserved; 3 `.shadergraph`
  files are valid Unity MultiJson with exactly one `GraphData` object.
* `properties_superset` — every stub property name still exists in the
  replacement; types compared by lossy category (`Float`/`Int`/`Range` →
  `float`, `Vector`/`Color` (incl. lowercase `vector`) → `color/vector`,
  textures exact). Extra upstream properties are allowed/counted.
* `no_leftover_stub_beside_graph`, `logical_shader_count` — 59 shader assets
  total (56 `.shader` + 3 `.shadergraph`), 0 dummy bodies, no stale stub file
  beside a converted graph.
* `materials_resolve`, `srp_materials_shadergraph` — 54/54 materials resolve;
  material shader GUIDs unchanged; fileID must be `4800000` for a `.shader`
  and `-6465566751694194690` for a `.shadergraph`; all 6 TMP SRP materials use
  the graph fileID.
* `metalic_keyword` — `OUTLINE_ON` moved from `m_ValidKeywords` to
  `m_InvalidKeywords` on `LiberationSans SDF - Metalic Green.mat`.
* `material_changes_limited` — only the 6 SRP materials + Metalic Green may
  differ, and only in the expected fields.
* `guid_refs_resolved`, `duplicate_guids`, `old_guid_leak` — 0 unresolved
  non-builtin GUID references, 0 duplicate meta GUIDs, no old-export-only GUID
  written into the patched project.
* `unexpected_changes` — file diff limited to: 59 shader bodies/stubs, 3
  converted graph metas, 7 materials, `MassageRoom.unity`, and allowed added
  prefixes (`Assets/Shader/` always; `Assets/CGIncludes/` via flag). TMP font
  assets allowed only with `--require-tmp-fix`.
* `massageroom_pruned` — baseline unresolved docs 1108/1388 removed, scriptless
  docs preserved, optional exact sha256 pin.
* `tmp_font_guids_fixed` — 7 dynamic TMP fonts have stored/creation GUID ==
  referenced font GUID (WARN unless `--require-tmp-fix`; separate D1 fix scope).
* `includes_local` — relative includes resolve; Unity built-in includes
  (`UnityCG.cginc`, `UnityUI.cginc`, ...) counted separately as builtin.
* `includes_packages` — reports `Packages/...` include counts and manifest
  dependency gaps (WARN unless `--require-packages`; package/manifest slice is
  tam04/agent-50).
* `shader_name_unique`, `shader_names_preserved`, `shader_find` — no duplicate
  or lost declared names; `Shader.Find` literal regressions flagged (existing
  TMPro example literal `TextMeshPro/Mobile/Distance Field SSD` is reported as
  pre-existing WARN).

## Result on NEW export + agent-52 @ b4bf454 (overlay-only)

`SUMMARY {"FAIL": 0, "PASS": 16, "WARN": 3}` — see
`evidence/owner_b4bf454_verify_a54_new_export.json`. The 3 warnings are
expected and outside the overlay scope: dynamic TMP source-GUID mismatches (7;
fixed separately by agent-25), missing URP/Core packages in
`Packages/manifest.json`, and the pre-existing TMPro example `Shader.Find`
literal. With the agent-25 TMP fix additionally applied the WARN count drops
to 2 (`evidence/owner_b4bf454_verify_a54_new_export_plus_tmpfix.json`).

## Baseline facts (NEW export)

* 7,194 files extracted by `prepare_project.py`; snapshot sees 3,552 metas,
  3,638 Assets, 0 duplicate GUIDs, 0 orphan metas; 67 `.cs` scripts without
  metas (pre-existing, source-only scripts).
* 59 `//DummyShaderTextExporter` `.shader` stubs, 0 `.shadergraph`; 54 `.mat`;
  58/58 material texture GUIDs resolve.
* **6** TMP SRP materials reference the 3 TMP SRP stubs with fileID `4800000`:
  `Bangers SDF Logo - URP.mat`, `Roboto-Bold SDF - URP.mat`,
  `Unity Atlas Material.mat`, `Roboto-Bold SDF - HDRP Unlit.mat`,
  `Unity SDF - HDRP LIT - Bloom.mat`, `Unity SDF - HDRP LIT - Outline.mat`.
  (An earlier helper note said 5; the sixth is `Unity Atlas Material.mat`, which
  also targets `TextMeshPro/SRP/TMP_SDF-HDRP UNLIT`.)
* 7 dynamic TMP font assets have stored/creation source GUID != the exported
  font meta GUID (9 TMP font assets total = 7 dynamic + 2 static; agent-25
  `fix_tmp_font_guids.py` fixes exactly these 7).
* `MassageRoom.unity` sha256 `e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9`
  contains the only 2 unresolved GUID refs (docs `&1108` / `&1388`, debug
  scripts `dbbf95a7...` / `b59dea4e...`); scriptless docs `&1209/&1333/&1412`
  are intentionally preserved. After prune: sha256
  `0d956730d134913681036815a8bfd35d811c142d13f16fa1ecec790cdbd3736e`
  (identical from agent-52's applier and agent-25's independent prune tool).
* `LiberationSans SDF - Metalic Green.mat` needs the single keyword fix
  `OUTLINE_ON` valid → invalid (agent-41 script and agent-52 applier agree).
* Old vs NEW export: 59/59 stub `Shader "..."` names equal and 59/59 stub
  bodies byte-identical, but 0/59 shader meta GUIDs and 0/54 material meta
  GUIDs equal (3,181 changed-GUID files; only 353 script/plugin GUIDs stay
  same). Hence all overlay steps must resolve targets dynamically; static
  old-export GUID/`.meta` shipping is unsafe.

## Independent application result for agent-52 @ b4bf454

* Fresh copy + `apply_tam05.py --apply`: `{"created": 28, "removed": 6,
  "scene_written": true, "semantic_materials": 7, "written": 91}`; second
  apply: `{"created": 0, "removed": 0, "scene_written": false,
  "semantic_materials": 0, "written": 0}`. No conflicts, no preimage deltas.
* 59/59 stub meta GUIDs preserved (`0` GUID mismatches); 3 TMP SRP graphs
  inherit NEW-export stub GUIDs (`6fcdda86...` URP Lit, `c377a3ca...` HDRP
  UNLIT, `e6420ccd...` HDRP LIT) and parse as valid MultiJson with
  379/368/373 top-level objects, 1 GraphData each; 6 SRP mats use fileID
  `-6465566751694194690`; 7 materials changed only as intended; 0 old-only
  GUID leaks.
* File diff: 64 modified (56 shader bodies + 7 materials + scene), 28 added
  (3 graphs + 3 graph metas + 22 support files under `Assets/Shader/` and
  `Assets/CGIncludes/`), 6 removed (3 stub `.shader` + 3 stub `.shader.meta`).

## Notes / limitations

* Static checks only. Unity 6000.0.85f1 editor/import/compile and iOS Metal
  build remain **PENDING** (no editor binary/license on the fleet); this tool
  cannot prove HLSL/ShaderGraph compilation, only structural/property/ref
  integrity.
* `Packages/manifest.json` still lacks URP/Core/ShaderGraph/TMP/Spine packages;
  `includes_packages` reports that as WARN. Package closure is agent-50/tam04.
* Old-export helper tools agent-25 `audit_render_refs.py` and agent-41
  `material_audit.py` only scan `.shader` files, so on the patched project they
  falsely report the 6 `.shadergraph`-backed materials unresolved and (agent-25,
  substring marker) the 2 reconstructed UI shaders as "dummy" because their
  prose comment mentions `DummyShaderTextExporter`. My verifier uses the exact
  marker line and MultiJson graph parsing; the false positives are tool
  scope limitations, not overlay defects.
* `UI/HeartSaturation` and `UI/Multiply` bodies are reconstructions (original
  bodies were not exported; only the stub `Properties` blocks survive); see
  `evidence/ui_shaders_review.json` for the property/usage review and
  `reports/helpers/tam05-agent-54.md` for the analysis.

## Owner vs agent-35 UI shader comparison

`evidence/ui_shaders_owner_vs_agent35.json` was produced by
`compare_ui_shaders.py` against exact commits `agent-52/tam05` @ `b4bf454` and
`agent-35/help-tam05` @ `41382d86`:

```powershell
python taming\assets\agent54_overlay_verify\compare_ui_shaders.py `
  --repo C:\dgps4-a54\repo `
  --out taming\assets\agent54_overlay_verify\evidence\ui_shaders_owner_vs_agent35.json
```

Both pairs have byte-identical Properties blocks and identical tags, stencil,
state, pragmas, includes, uniforms, `_Saturation` lerp and fallback. Reported
differences:

* `UI/HeartSaturation` blend/premultiply (owner `SrcAlpha OneMinusSrcAlpha`
  straight vs agent-35 `color.rgb *= color.a` + `One OneMinusSrcAlpha`): RGB
  algebraically identical; destination alpha differs only if the target alpha
  is consumed (`1` vs `1-a+a^2` on an opaque backbuffer).
* `UI/HeartSaturation` luma weights: owner Rec.709 `(0.2126, 0.7152, 0.0722)`
  vs agent-35 Rec.601 `(0.299, 0.587, 0.114)`; 12.641/255 at mean opaque heart
  RGB `(141, 60, 195)`, worst case 32.691/255 over the RGB cube. The original
  body was not exported, so this is an unrecoverable reconstruction hypothesis,
  not a confirmed defect (project is Gamma colour space, which favours Rec.601,
  but that is convention, not recovered evidence).
* `UI/Multiply` clip-rect: owner scales only alpha (leaves RGB unclipped under
  `Blend DstColor Zero`, dims destination alpha) vs agent-35 lerps the whole
  colour to identity `(1,1,1,1)`. Agent-35 is strictly more correct if a
  `RectMask2D` ever clips the night Image; currently inactive per reported
  scene evidence (no mask on the night Image), so a latent improvement only.
* `UnityObjectToClipPos(OUT.worldPosition)` vs `UnityObjectToClipPos(v.vertex)`
  and operand order of the texture sample multiply are equivalent.
* Agent-35's own `evidence/owner_compare.json` recorded owner `UI/HeartSaturation`
  as 3977 B / sha `a04806c0...`, whereas pushed owner @ `b4bf454` is 3857 B /
  sha `db30164a...`; this comparison uses the pushed commit and confirms the
  same three substantive differences.
